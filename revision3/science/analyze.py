"""Describe simulated pressure responses. Python 3.12, NumPy, SciPy.

Run python3 analyze.py DATA_PROJECT NEW_OUTPUT_DIRECTORY.
Uses only metadata/manifest.csv and the original ZIP inside DATA_PROJECT.
"""
from argparse import ArgumentParser
from csv import DictReader, writer
from hashlib import sha256
from io import BytesIO
from itertools import combinations
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.io import loadmat

ZIP_SHA = 'fbdf2d8b588c1899f65f2f56e547b11eb6b94459ace861f6bafece41c83e1b73'
WINDOWS = (10, 20, 30, 60, 120, 260)
THRESHOLDS = (0.5, 1, 5, 10)
DIAMETERS = (25, 50, 100, 150, 200, 300, 400, 600)
NOMINAL = (9.0, 1400)
UNREACHED = 2601  # one past last valid post-onset index


def require(condition, message):
    if not condition:
        raise ValueError(message)


def export(folder, filename, header, rows):
    with (folder / (filename + '.csv')).open('x', newline='', encoding='utf-8-sig') as f:
        w = writer(f, lineterminator='\n')
        h = header.split()
        w.writerow(h)
        for row in rows:
            require(len(row) == len(h), 'field count in ' + filename)
            w.writerow(row)


def read_source(project):
    with (project / 'metadata' / 'manifest.csv').open(encoding='utf-8-sig', newline='') as f:
        index = list(DictReader(f))
    require(len(index) == len({r['case_id'] for r in index}) == len({r['zip_path'] for r in index}) == 1786,
            'Unexpected index')
    require(sum(r['leak_group'] == 'base' for r in index) == 1344, 'Main leak count')
    rows = [r for r in index if (float(r['inlet_pressure_mpa']),
                                int(r['inlet_flow_10k_m3_per_day'])) == NOMINAL]
    reference = [r for r in rows if r['case_type'] == 'normal']
    flows = sorted((r for r in rows if r['case_type'] == 'flow_adjustment'), key=lambda r: r['case_id'])
    leaks = sorted((r for r in rows if r['leak_group'] == 'base'),
                   key=lambda r: (int(r['segment_id'][1:]), int(r['leak_point_in_segment'][1:]),
                                  int(r['leak_diameter_mm'])))
    require((len(reference), len(flows), len(leaks)) == (1, 12, 1344), 'Nominal subsets')
    require(sorted(int(r['station_flow_change_pct']) for r in flows) == [-100]*4 + [-50]*4 + [20]*4,
            'Withdrawal design')
    locations = [r['leak_location_id'] for r in leaks[::8]]
    expected = [f'S{s}/P{p}' for s in range(1, 35) for p in range(1, 6)
                if (s, p) not in {(15, 1), (18, 1)}]
    require(locations == expected, 'Nominal sites')
    require([(r['leak_location_id'], int(r['leak_diameter_mm'])) for r in leaks]
            == [(loc, d) for loc in locations for d in DIAMETERS], 'Paired design')
    require(all(float(r['event_onset_s']) == 40 and float(r['sample_interval_s']) == 0.1
                and r['pressure_unit'] == 'MPa' for r in leaks + flows), 'Sampling or events')
    archive = project / '管道工况数据集.zip'
    require(sha256(archive.read_bytes()).hexdigest() == ZIP_SHA, 'Unexpected pressure archive')
    return archive, reference[0], flows, leaks, locations


def load(z, row):
    mat = loadmat(BytesIO(z.read(row['zip_path'])))
    require([key for key in mat if not key.startswith('__')] == [row['mat_variable']], row['case_id'])
    p = mat[row['mat_variable']]
    require(p.shape == (39, 3001) and p.dtype == np.float32 and np.isfinite(p).all(), row['case_id'])
    require(sha256(p.astype('<f4', copy=False).tobytes(order='C')).hexdigest() == row['pressure_sha256'],
            'Matrix hash ' + row['case_id'])
    return p.astype(np.float64)


def summary(v):
    """Min, lower quartile, median, upper quartile and max. Empty fields for empty sets."""
    if not len(v):
        return ('',)*5
    return tuple(round(float(x), 8) for x in np.quantile(v, [0, .25, .5, .75, 1], method='linear'))


def secs(i):
    return '' if i == UNREACHED else i / 10


def first_arrival(a, threshold):
    hit = a >= threshold
    return np.where(hit.any(axis=-1), hit.argmax(axis=-1), UNREACHED)


def polarity(x):
    pos, neg = x.max(), -x.min()
    if pos == neg:
        return 'both' if pos > 0 else 'zero'
    return 'positive' if pos > neg else 'negative'


def array_views(p):
    # Raw values in kPa. Tick values in 0.1 kPa units, rounded before subtraction.
    raw = (p[:, 400:] - p[:, 399:400]) * 1000
    ticks = np.rint(p[:, 399:] * 10000).astype(np.int32)
    return raw, ticks[:, 1:] - ticks[:, :1]


def match_flow(row, x, delay, measure, flow_data, pairs):
    """Compare equal maximum absolute excursions over the first 60 s."""
    z = x[:, :601]
    scale = 10 if measure == 'ticks' else 1
    peak = np.abs(z).max()
    for data in flow_data:
        if peak == data['peak']:
            f = data['matrix']
            pairs.append([measure, data['id'], row['case_id'], peak / scale, data['sign'], polarity(z),
                          secs(data['delay']), secs(delay),
                          np.abs(z - f).max() / scale, np.abs(np.abs(z) - np.abs(f)).max() / scale])


def collect(archive, reference, flows, leaks, out):
    # Axis order for leak tensors: case, time window or threshold, channel.
    peak = np.empty((1344, len(WINDOWS), 39), np.float64)
    arrival = np.empty((1344, len(THRESHOLDS), 39), np.int32)
    ticks_arrival = np.empty((1344, 39), np.int32)
    tick_peak = np.empty(1344, np.int32)
    pairs = []
    flow_data = {'raw': [], 'ticks': []}
    with ZipFile(archive, metadata_encoding='gb18030') as z:
        baseline = load(z, reference)[:, :400]
        for j, row in enumerate(flows + leaks):
            p = load(z, row)
            require(np.array_equal(p[:, :400], baseline), 'Pre-event discrepancy ' + row['case_id'])
            require(np.array_equal(np.round(p, 4).astype(np.float32), p), 'Precision ' + row['case_id'])
            raw, ticks = array_views(p)
            if j < len(flows):
                for key, x, scale in [('raw', raw, 1), ('ticks', ticks, 10)]:
                    f = x[:, :601].copy()
                    flow_data[key].append(dict(id=row['case_id'], pct=int(row['station_flow_change_pct']),
                                             matrix=f, sign=polarity(f), peak=np.abs(f).max(),
                                             delay=first_arrival(np.abs(x), scale).min()))
                continue
            i = j - len(flows)
            a = np.abs(raw)
            for h, window in enumerate(WINDOWS):
                peak[i, h] = a[:, :10*window+1].max(axis=1)
            for h, th in enumerate(THRESHOLDS):
                arrival[i, h] = first_arrival(a, th)
            ticks_arrival[i] = first_arrival(np.abs(ticks), 10)
            tick_peak[i] = np.abs(ticks[:, :601]).max()
            for period in (20, 60, 260):
                require(peak[i, WINDOWS.index(period)].max() == float(row[f'peak{period}_kpa']),
                        'Peak disagrees with metadata ' + row['case_id'])
            first = arrival[i, THRESHOLDS.index(1)].min()
            v = row['first_1kpa_delay_s']
            require(secs(first) == (float(v) if v else ''), 'Onset disagrees with index ' + row['case_id'])
            match_flow(row, raw, first, 'raw', flow_data['raw'], pairs)
            match_flow(row, ticks, ticks_arrival[i].min(), 'ticks', flow_data['ticks'], pairs)
    by_flow = []
    for key, F in flow_data.items():
        for f in F:
            m = [a for a in pairs if a[0] == key and a[1] == f['id']]
            by_flow.append([key, f['id'], f['pct'], f['peak'] / (10 if key == 'ticks' else 1),
                            f['sign'], secs(f['delay']), len(m), sum(a[4] == a[5] for a in m),
                            sum(a[6] == a[7] and a[6] != '' for a in m), sum(a[8] == 0 for a in m)])
    export(out, 'matched_pairs',
           'precision withdrawal_id leak_id peak60_kpa withdrawal_sign leak_sign withdrawal_first1_s '
           'leak_first1_s max_signed_diff_kpa max_magnitude_diff_kpa', sorted(pairs))
    export(out, 'withdrawal',
           'precision withdrawal_id change_pct peak60_kpa peak_sign first1_s n_equal_peak_leaks '
           'n_equal_peak_and_sign n_equal_peak_and_first1_observed n_identical_signed_windows', by_flow)
    # Rounding the nominal subset to four decimals and returning to float32
    # is a verified identity (checked above), so those matches are precisely the raw matches.
    pair_counts = []
    for mode in ('raw', 'round4_float32', 'ticks'):
        match = [a for a in pairs if a[0] == ('ticks' if mode == 'ticks' else 'raw')]
        pair_counts.append([mode, len(flows)*len(leaks), len(match), len({a[1] for a in match}),
                            len({a[2] for a in match}), sum(a[4] == a[5] for a in match),
                            sum({a[4], a[5]} == {'positive', 'negative'} for a in match),
                            sum(a[8] == 0 for a in match), sum(a[9] == 0 for a in match)])
    export(out, 'match_summary', 'precision n_compared n_equal_peak n_withdrawals n_leaks n_same_sign '
           'n_opposite_sign n_equal_signed_windows n_equal_magnitude_windows', pair_counts)
    return peak, arrival, ticks_arrival, tick_peak


def diameter_effects(peak, tick_peak, out):
    order, steps = [], []
    rows = [('raw', w, peak[:, i].max(axis=1)) for i, w in enumerate(WINDOWS)]
    rows += [('ticks', 60, tick_peak)]
    for mode, w, v in rows:
        m = v.reshape(-1, 8)
        differences = np.diff(m, axis=1)
        strict = (differences > 0).all(axis=1)
        down = (differences < 0).any(axis=1)
        order.append([mode, w, strict.sum(), (~strict & ~down).sum(), down.sum()])
        for a, b in list(zip(range(7), range(1, 8))) + [(0, 7)]:
            d = m[:, b] - m[:, a]
            scale = 10 if mode == 'ticks' else 1
            # All sites are paired within columns. Strict reversal across different sites excludes diagonal.
            reversal = (m[:, a, None] > m[None, :, b])
            np.fill_diagonal(reversal, False)
            steps.append([mode, w, DIAMETERS[a], DIAMETERS[b], len(d), (d > 0).sum(),
                          (d == 0).sum(), (d < 0).sum(), *summary(d / scale),
                          int(min(m[:, a].max(), m[:, b].max()) >= max(m[:, a].min(), m[:, b].min())),
                          reversal.sum(), len(d)*(len(d)-1)])
    export(out, 'ordering', 'precision window_s n_strict n_tied_no_decrease n_any_decrease', order)
    export(out, 'diameter_steps',
           'precision window_s smaller_mm larger_mm n_sites n_increasing n_ties n_decreasing '
           'min_delta_kpa q25_delta_kpa median_delta_kpa q75_delta_kpa max_delta_kpa '
           'overlapping_ranges cross_site_reversals cross_site_pairs', steps)


def response_tables(leaks, peak, arrival, ticks_arrival, tick_peak, out):
    subset = [('raw', th, arrival[:, j]) for j, th in enumerate(THRESHOLDS)] + [('ticks', 1, ticks_arrival)]
    strata = [('all', slice(None))] + [(d, slice(k, None, len(DIAMETERS))) for k, d in enumerate(DIAMETERS)]
    rows, times = [], []
    for mode, th, a in subset:
        for d, select in strata:
            seen = a[select]
            first = seen.min(axis=1)
            hit = first != UNREACHED
            times.append([mode, th, d, len(seen), hit.sum(), (~hit).sum(), *summary(first[hit] / 10)])
            for window in WINDOWS:
                n = (seen <= window*10).sum(axis=1)
                rows.append([mode, th, d, window, len(n), (n > 0).sum(), (n == 0).sum(), (n >= 2).sum(),
                             (n >= 5).sum(), *summary(n)])
    export(out, 'coverage',
           'precision threshold_kpa diameter_mm window_s n_cases n_any n_none n_ge2 n_ge5 '
           'min_rows q25_rows median_rows q75_rows max_rows', rows)
    export(out, 'timing',
           'precision threshold_kpa diameter_mm n_cases n_reached n_unreached '
           'min_s q25_s median_s q75_s max_s', times)
    first1 = arrival[:, THRESHOLDS.index(1)]
    idx60 = WINDOWS.index(60)
    first_rows = (first1 == first1.min(axis=1, keepdims=True)) & (first1 < UNREACHED)
    channel_rows = []
    for d, select in strata:
        for k in range(39):
            times = first1[select, k]
            ok = times < UNREACHED
            channel_rows.append([d, k+1, len(times), ok.sum(), first_rows[select, k].sum(),
                                 *[(times <= 10*w).sum() for w in WINDOWS],
                                 *summary(times[ok] / 10), *summary(peak[select, idx60, k])])
    export(out, 'channels',
           'diameter_mm mat_row n_cases n_reached n_first_or_joint ' +
           ' '.join(f'n_by{w}s' for w in WINDOWS) +
           ' min_s q25_s median_s q75_s max_s min_peak60_kpa q25_peak60_kpa median_peak60_kpa '
           'q75_peak60_kpa max_peak60_kpa', channel_rows)
    export(out, 'leak_responses',
           'case_id location diameter_mm ' + ' '.join(f'peak{w}_kpa' for w in WINDOWS) +
           ' first0_5_s first1_s first5_s first10_s first1_rows ticks_peak60_kpa ticks_first1_s',
           ([r['case_id'], r['leak_location_id'], r['leak_diameter_mm'], *peak[i].max(axis=1),
             *[secs(v) for v in arrival[i].min(axis=1)], '|'.join(map(str, np.flatnonzero(first_rows[i])+1)),
             tick_peak[i]/10, secs(ticks_arrival[i].min())] for i, r in enumerate(leaks)))
    export(out, 'location_channels',
           'case_id ' + ' '.join(f'row{j:02d}_first1_s' for j in range(1, 40)),
           ([r['case_id'], *[secs(v) for v in first1[i]]] for i, r in enumerate(leaks)))


def spatial_tables(locations, arrival, ticks_arrival, out):
    # Compare two *different* diameters at a time. Count a joint-earliest channel as a shared row.
    segment = np.array([loc.split('/')[0] for loc in locations])
    same_segment = segment[:, None] == segment[None, :]
    same_site = np.eye(len(segment), dtype=bool)
    levels = [('same_site', same_site), ('same_segment_other_site', same_segment & ~same_site),
              ('other_segment', ~same_segment)]
    records = []
    for mode, v in [('raw', arrival[:, THRESHOLDS.index(1)]), ('ticks', ticks_arrival)]:
        t = v.reshape(len(segment), 8, 39)
        first_time = t.min(axis=2)
        earliest = (t == first_time[:, :, None]) & (t < UNREACHED)
        code = (earliest.astype(np.int64) << np.arange(39)).sum(axis=2)
        for limit in (60, 260):
            totals = {k: np.zeros(4, dtype=np.int64) for k, _ in levels}
            for a, b in combinations(range(8), 2):
                hit = (first_time[:, a, None] <= 10*limit) & (first_time[None, :, b] <= 10*limit)
                common = (code[:, a, None] & code[None, :, b]) != 0
                equal = code[:, a, None] == code[None, :, b]
                for group, group_mask in levels:
                    both = hit & group_mask
                    counts = [group_mask.sum(), both.sum(), (both & common).sum(), (both & equal).sum()]
                    totals[group] += counts
                    records.append([mode, limit, DIAMETERS[a], DIAMETERS[b], group, *counts])
            for group, counts in totals.items():
                records.append([mode, limit, 'all', 'all', group, *counts])
    export(out, 'earliest_overlap',
           'precision window_s smaller_mm larger_mm relation n_pairs n_both_reached '
           'n_pairs_with_common_first_row n_pairs_equal_first_set', records)


def main(project, out):
    archive, reference, flows, leaks, locations = read_source(project)
    out.mkdir(parents=True, exist_ok=False)
    peak, arrival, ticks_arrival, tick_peak = collect(archive, reference, flows, leaks, out)
    diameter_effects(peak, tick_peak, out)
    response_tables(leaks, peak, arrival, ticks_arrival, tick_peak, out)
    spatial_tables(locations, arrival, ticks_arrival, out)
    print(f'Checked {len(leaks)} main leaks, {len(flows)} withdrawals and 1 reference across 39 channels.')
    print(f'Wrote {len(list(out.glob("*.csv")))} CSV tables to {out}.')


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('project', type=Path)
    cli.add_argument('output', type=Path)
    args = cli.parse_args()
    main(args.project, args.output)
