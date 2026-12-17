"""Leave one segment out within the development training pool, with or without its neighbours.
Run with Python 3.12 and the pinned NumPy and SciPy. No XML or site distances are used.
"""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.io import loadmat
from scipy.spatial.distance import cdist


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def save(path, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def report(y, pred):
    parts = []
    for k in [25, 50, 100, 150, 200, 300, 400, 600]:
        den = (y == k).sum() + (pred == k).sum()
        parts.append(2 * ((y == k) & (pred == k)).sum() / den)
    return dict(n=int(y.size), correct=int((y == pred).sum()), accuracy=round(float((y == pred).mean()), 8),
                macro_f1=round(float(np.mean(parts)), 8))


def main(root, dest):
    source = root / '管道工况数据集.zip'
    if hashlib.sha256(source.read_bytes()).hexdigest() != 'fbdf2d8b588c1899f65f2f56e547b11eb6b94459ace861f6bafece41c83e1b73':
        raise ValueError('Unexpected pressure archive')
    split = root / 'metadata/split.csv'
    if hashlib.sha256(split.read_bytes().replace(b'\r\n', b'\n')).hexdigest() != '54cd4372c2b6a65d5f74b0d3090aa00f8ee2fd63dcf99baf8662682af3dce9ef':
        raise ValueError('Unexpected split')
    train = [r for r in read_csv(split) if r['split'] == 'train']
    expected = {r['segment']: r for r in read_csv(root / 'results/development/train_loso.csv') if r['model'] == '1NN'}
    ids = [r['case_id'] for r in train]
    seg = np.array([int(r['segment_id'][1:]) for r in train])
    y = np.array([int(r['leak_diameter_mm']) for r in train])
    if len(set(ids)) != 944 or len(set(seg)) != 24:
        raise ValueError('Expected 944 observations on 24 segments')
    feat = []
    with ZipFile(source, metadata_encoding='gb18030') as z:
        for r in train:
            a = loadmat(io.BytesIO(z.read(r['zip_path'])))[r['mat_variable']][:, 399:1001].astype('f8')
            delta = np.abs(a[:, 1:] - a[:, :1]) * 1000
            trace = np.stack([delta.max(axis=0)[::10], delta[:, ::10].mean(axis=0)])
            feat.append(np.log1p(trace).astype('f4').ravel())
    x = np.stack(feat)
    scores, predictions, totals = [], [], []
    for gap in [0, 1]:
        pred = np.full_like(y, -1)
        overlaps = 0
        for s in sorted(set(seg.tolist())):
            fit = np.flatnonzero(abs(seg - s) > gap)
            ev = np.flatnonzero(seg == s)
            dist = cdist(x[ev], x[fit], metric='sqeuclidean')
            chosen = fit[dist.argmin(axis=1)]
            pred[ev] = y[chosen]
            same = np.all(x[ev] == x[chosen], axis=1)
            overlaps += int(same.sum())
            score = report(y[ev], pred[ev])
            if gap == 0 and int(expected[f'S{s}']['correct']) != score['correct']:
                raise RuntimeError(f'Historical score differs for S{s}')
            scores.append(dict(exclude_neighbours=gap, segment=f'S{s}', n_fit=len(fit),
                               exact_inputs=int(same.sum()), **score))
            for i, j, equal in zip(ev, chosen, same):
                predictions.append(dict(exclude_neighbours=gap, segment=f'S{s}', case_id=ids[i],
                                        nearest_id=ids[j], true_mm=int(y[i]), predicted_mm=int(y[j]),
                                        exact_input=int(equal)))
        if np.any(pred < 0):
            raise RuntimeError('Unassigned record')
        local = [r for r in scores if r['exclude_neighbours'] == gap]
        totals.append(dict(exclude_neighbours=gap, folds=len(local), exact_inputs=overlaps,
                           segments_with_errors=sum(r['correct'] < r['n'] for r in local),
                           segment_min_acc=min(r['accuracy'] for r in local),
                           segment_max_acc=max(r['accuracy'] for r in local), **report(y, pred)))
    dest.mkdir(exist_ok=False, parents=True)
    save(dest / 'segments.csv', scores)
    save(dest / 'predictions.csv', predictions)
    save(dest / 'scores.csv', totals)
    print(json.dumps(totals))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root', type=Path)
    cli.add_argument('dest', type=Path)
    args = cli.parse_args()
    main(args.root, args.dest)

