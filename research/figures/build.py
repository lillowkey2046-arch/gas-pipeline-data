"""Render dataset composition, diameter, segment and stress figures from fixed records."""

import sys
import argparse
from pathlib import Path
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "benchmark"))
from figure import GRID, INK, SOFT, TEAL, ORANGE, BLUE, mpl, plt, heading  # noqa: E402
from matplotlib.patches import Rectangle, FancyArrowPatch  # noqa: E402
from prepare import DIAMETERS, check, matrix, read, require_version, write  # noqa: E402

TABLES = ROOT / "research/characterization/tables"
ZIP = ROOT / "管道工况数据集.zip"
mpl.rcParams["path.simplify"] = False


def save(fig, out, name):
    fig.savefig(out / f"{name}.pdf", metadata={"CreationDate": None})
    fig.savefig(out / f"{name}.svg", metadata={"Date": None})
    fig.savefig(out / f"{name}.png", dpi=600)
    plt.close(fig)


def grey_grid(ax):
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=GRID, lw=0.55)


def workflow(out, rows):
    cov = read(TABLES / "coverage.csv")
    split = read(ROOT / "metadata/split.csv")
    check(len(rows) == sum(int(r["total"]) for r in cov) == 1786, "record counts")
    check(len({r["pressure_sha256"] for r in rows.values()}) == 1784, "distinct matrices")
    check(
        [sum(r["split"] == s for r in split) for s in ("train", "validation", "test")]
        == [944, 200, 200],
        "partition",
    )
    check(sum(bool(r["quality_flags"]) for r in rows.values()) == 178, "flags")
    fig = plt.figure(figsize=(183 / 25.4, 130 / 25.4))
    heading(fig, 0.015, 0.957, "a", "From simulation to the diameter benchmark")
    ax = fig.add_axes([0, 0.57, 1, 0.36])
    ax.axis("off")

    def box(x, y, w, h, label, t1, t2, highlight=False):
        fill, edge = ("#E5F3F2", TEAL) if highlight else ("#F4F7F9", BLUE)
        ax.add_patch(Rectangle((x, y), w, h, color=fill))
        ax.plot([x, x + w], [y + h] * 2, color=edge, lw=1.25)
        for off, s in zip((0.776, 0.467, 0.192), (label, t1, t2)):
            ax.text(
                x + 0.018,
                y + off * h,
                s,
                fontsize=7.45 if off > 0.7 else 7,
                weight="bold" if off > 0.7 else "normal",
                color=edge if off > 0.7 else INK,
                va="center",
            )

    def arrow(x, y, u, v):
        ax.add_patch(
            FancyArrowPatch(
                (x, y),
                (u, v),
                arrowstyle="-|>",
                mutation_scale=8,
                lw=0.8,
                color=SOFT,
                shrinkA=0,
                shrinkB=0,
            )
        )

    box(
        0.019,
        0.57,
        0.282,
        0.398,
        "PipelineStudio 4.2.1.0",
        "Reported solver step  0.05 s",
        "Event onset  40 s where applicable",
    )
    box(
        0.352,
        0.57,
        0.28,
        0.398,
        "1,786 pressure exports",
        "39 channels × 3,001 samples",
        "0–300 s at 10 Hz",
    )
    box(
        0.683,
        0.57,
        0.296,
        0.398,
        "Indexed archive",
        "1,784 distinct pressure matrices",
        "All 178 flagged records retained",
        True,
    )
    arrow(0.305, 0.77, 0.348, 0.77)
    arrow(0.636, 0.77, 0.679, 0.77)
    box(
        0.683,
        0.009,
        0.296,
        0.398,
        "1,344 base leaks",
        "168 locations × 8 diameters",
        "One inlet setting",
        True,
    )
    box(
        0.352,
        0.009,
        0.28,
        0.398,
        "Split by segment",
        "Training  944   ·   Validation  200",
        "Test  200 in 5 held-out segments",
        True,
    )
    box(
        0.019,
        0.009,
        0.282,
        0.398,
        "Diameter classification",
        "Known onset, 60 s of response",
        "One prediction per simulation",
        True,
    )
    arrow(0.828, 0.557, 0.828, 0.418)
    arrow(0.679, 0.21, 0.636, 0.21)
    arrow(0.348, 0.21, 0.305, 0.21)
    ax.set(xlim=(0, 1), ylim=(0, 1))
    heading(fig, 0.015, 0.496, "b", "Available records by inlet setting")
    ax = fig.add_axes([0.018, 0.054, 0.964, 0.403])
    fields = list(cov[0])
    names = [
        "Pressure\n(MPa)",
        "Flow\n(10⁴ m³/d)",
        "Steady",
        "Pressure\nchange",
        "Flow\nchange",
        "Valve\nclosure",
        "All leaks",
        "Base\nleaks",
        "Extra\nleaks",
        "Total",
    ]
    check(fields[-4:] == ["leak", "leak_base", "leak_supplementary", "total"], "coverage order")
    for i, r in enumerate(cov):
        hi = int(r["leak_base"]) > 0
        ax.add_patch(
            Rectangle(
                (0, i), 10, 1, color=("#DDF0EF" if hi else ("#F2F6F8" if i % 2 == 0 else "white"))
            )
        )
        for j, k in enumerate(fields):
            v = r[k]
            strong = hi or j == 9 or (6 <= j <= 8 and v != "0")
            ax.text(
                j + 0.5,
                i + 0.5,
                format(int(v), ",") if j >= 2 else v,
                va="center",
                ha="center",
                color=TEAL if strong and j != 9 else (INK if v != "0" else SOFT),
                weight="bold" if strong else "normal",
            )
    for j, v in enumerate(names):
        ax.text(j + 0.5, -0.94, v, va="center", ha="center", weight="bold")
    for x in [2, 6, 9]:
        ax.plot([x, x], [-1.77, 10], c=GRID, lw=0.6)
    ax.axhline(0, c=SOFT, lw=0.65)
    ax.axhline(10, c=SOFT, lw=0.65)
    ax.set(xlim=(0, 10), ylim=(10.05, -1.85))
    ax.axis("off")
    fig.text(
        0.019,
        0.016,
        "All leaks = base leaks + extra leaks. The other 442 records are outside the diameter benchmark.",
        fontsize=6.8,
        color=SOFT,
    )
    save(fig, out, "workflow")


def diameter(out, rows):
    require_version(ZIP)
    sensors = read(ROOT / "metadata/sensors.csv")
    with ZipFile(ZIP, metadata_encoding="gb18030") as z:
        data = {d: matrix(z, rows[f"leak_S16_P3_D{d}_P9.0_Q1400"]).astype(float) for d in DIAMETERS}
        ref = matrix(z, rows["normal_P9.0_Q1400"]).astype(float)
    p = data[100]
    ti, i = np.argwhere(np.abs(p[:, 400:] - p[:, 399:400]).T * 1000 >= 1)[0]
    check((i, ti) == (18, 478) and sensors[i]["node_id"] == "Node0033", "anchor channel")
    t = np.arange(3001) / 10
    write(
        out / "diameter_pressure.csv",
        [
            {
                "time_s": v,
                "row": i + 1,
                "steady_mpa": ref[i, k],
                **{f"d{d}_mpa": a[i, k] for d, a in data.items()},
            }
            for k, v in enumerate(t)
        ],
    )
    fig = plt.figure(figsize=(183 / 25.4, 126 / 25.4))
    for j, (left, start) in enumerate([(0.1, 0), (0.59, 4)]):
        heading(
            fig,
            left - 0.082,
            0.945,
            "ab"[j],
            f"S16/P3 at row 19, {DIAMETERS[start]}–{DIAMETERS[start + 3]} mm",
        )
        ax = fig.add_axes([left, 0.628, 0.374, 0.245])
        grey_grid(ax)
        ax.axvline(40, c=SOFT, ls=":", lw=0.8)
        for d, col, ls in zip(
            DIAMETERS[start : start + 4], [BLUE, TEAL, ORANGE, "#71457F"], ["-", "--", "-.", "-"]
        ):
            ax.plot(t, data[d][i], c=col, ls=ls, lw=1.05, label=str(d))
        ax.plot(t, ref[i], c=INK, lw=0.85, ls=(0, (1, 2)), label="Steady")
        ax.yaxis.set_major_formatter(mpl.ticker.FormatStrFormatter("%.3f" if not j else "%.1f"))
        ax.set(
            xlim=(0, 300),
            xlabel="Simulation time (s)",
            ylabel="Pressure (MPa)",
            xticks=[0, 40, 100, 200, 300],
        )
        ax.margins(y=0.115)
        ax.legend(
            loc="upper left",
            ncol=5,
            fontsize=6.5,
            handlelength=1.4,
            columnspacing=0.75,
            handletextpad=0.4,
            borderaxespad=0,
            bbox_to_anchor=(0, 1.145),
        )
    heading(fig, 0.018, 0.472, "c", "Peak change across 168 locations, 60 s")
    sel = [r for r in read(TABLES / "peak_summary.csv") if r["window_s"] == "60"]
    ax = fig.add_axes([0.101, 0.119, 0.405, 0.276])
    grey_grid(ax)
    for j, r in enumerate(sel):
        lo, q1, med, q3, hi = [float(r[k + "_kpa"]) for k in ["min", "q25", "median", "q75", "max"]]
        ax.plot([j, j], [lo, hi], c=SOFT, lw=0.9, marker="_", ms=5, mew=0.8)
        ax.add_patch(
            Rectangle((j - 0.25, q1), 0.5, q3 - q1, fc="#BDE0D9", ec=TEAL, lw=0.8, zorder=3)
        )
        ax.plot([j - 0.25, j + 0.25], [med, med], c=INK, lw=1.3, zorder=4)
    ax.set_yscale("symlog", linthresh=1, linscale=0.8)
    ax.set_yticks([0, 1, 10, 100, 1000], ["0", "1", "10", "100", "1,000"])
    ax.set_xticks(range(8), DIAMETERS)
    ax.set(
        xlim=(-0.55, 7.55),
        ylim=(-0.14, 5200),
        ylabel="Peak |ΔP| (kPa)",
        xlabel="Leak diameter (mm)",
    )
    heading(fig, 0.542, 0.472, "d", "Three locations after 260 s")
    ax = fig.add_axes([0.638, 0.119, 0.335, 0.276])
    grey_grid(ax)
    for key, color, ls, mark, lab in [
        ("S1_P1", ORANGE, "-", "o", "S1/P1"),
        ("S1_P2", BLUE, "--", "s", "S1/P2"),
        ("S16_P3", TEAL, "-.", "^", "S16/P3"),
    ]:
        ax.plot(
            range(8),
            [float(rows[f"leak_{key}_D{d}_P9.0_Q1400"]["peak260_kpa"]) for d in DIAMETERS],
            color=color,
            lw=1.05,
            ls=ls,
            marker=mark,
            ms=3.3,
            label=lab,
        )
    ax.set(
        xticks=range(8),
        xticklabels=DIAMETERS,
        ylabel="Peak |ΔP| (kPa)",
        xlabel="Leak diameter (mm)",
        ylim=(-50, 1550),
    )
    ax.legend(loc="upper left", fontsize=6.7)
    fig.text(
        0.101,
        0.018,
        "Boxes show quartiles and median. Whiskers span the range.",
        color=SOFT,
        fontsize=6.55,
    )
    fig.text(0.635, 0.018, "S1 curves nearly coincide above 200 mm.", color=SOFT, fontsize=6.55)
    save(fig, out, "diameter")


def stress(out):
    rows = read(ROOT / "research/sensitivity/tables/summary.csv")
    fig = plt.figure(figsize=(183 / 25.4, 116 / 25.4))
    for j, (key, subtitle, xlabel) in enumerate(
        [
            ("resolution_kpa", "Rounding of absolute readings", "Grid spacing (kPa)"),
            ("noise_sd_kpa", "Independent Gaussian noise", "Noise standard deviation (kPa)"),
            ("missing_rows", "Channel loss", "Unavailable channels out of 39"),
            ("interval_s", "Temporal thinning", "Sample interval (s)"),
        ]
    ):
        x = 0.099 + 0.49 * (j % 2)
        y = 0.598 - 0.45 * (j // 2)
        heading(fig, x - 0.082, y + 0.337, "abcd"[j], subtitle)
        ax = fig.add_axes([x, y, 0.366, 0.285])
        grey_grid(ax)
        for m, color, marker, ls, dx in [
            ("1NN", TEAL, "o", "-", -0.044),
            ("GRU", ORANGE, "s", "--", 0.044),
        ]:
            r = [s for s in rows if s["model"] == m and s["stress"] in ["clean", key]]
            levels = ["1" if key == "interval_s" else "Clean"] + [s["level"] for s in r[1:]]
            u = np.arange(len(r))
            y1, lo, hi = (
                np.array([float(s["macro_f1" + suffix]) for s in r])
                for suffix in ("", "_min", "_max")
            )
            ax.errorbar(
                u + dx,
                y1,
                yerr=np.abs([y1 - lo, hi - y1]),
                color=color,
                marker=marker,
                ls=ls,
                lw=1.15,
                elinewidth=0.75,
                capsize=2.1,
                capthick=0.75,
                ms=3.9,
                mec="white",
                mew=0.45,
                label="1-NN" if m == "1NN" else m,
            )
        ax.set(
            xlim=(-0.2, len(u) - 0.8),
            xticks=u,
            xticklabels=levels,
            ylim=(0, 1.04),
            yticks=np.arange(0, 1.01, 0.2),
            xlabel=xlabel,
            ylabel="Validation macro F1",
        )
        if j == 0:
            ax.legend(ncol=2, loc="lower left")
    fig.text(
        0.017,
        0.016,
        "Each setting reuses 200 validation cases. Bars show the range of ten draw means for noise and channel loss.",
        color=SOFT,
    )
    save(fig, out, "sensitivity")


def errors(out):
    rows = read(TABLES / "segment_errors.csv")
    fig = plt.figure(figsize=(183 / 25.4, 85 / 25.4))
    for j, (key, x, w, title) in enumerate(
        [
            ("test", 0.097, 0.215, "Fixed test"),
            ("train_loso", 0.397, 0.574, "Training segments held out in turn"),
        ]
    ):
        sel = [r for r in rows if r["cohort"] == key]
        heading(fig, x - 0.078, 0.935, "ab"[j], title)
        ax = fig.add_axes([x, 0.206, w, 0.64])
        grey_grid(ax)
        u = np.arange(len(sel))
        under, correct, over = [
            np.array([100 * int(r[k]) / int(r["n"]) for r in sel])
            for k in ("under", "correct", "over")
        ]
        check(np.allclose(under + correct + over, 100), "component scores")
        ax.bar(u, correct, 0.72, color=TEAL, label="Correct")
        ax.bar(
            u,
            under,
            0.72,
            bottom=correct,
            color=BLUE,
            label="Underestimated",
            edgecolor="white",
            lw=0.2,
            hatch="....",
        )
        ax.bar(
            u,
            over,
            0.72,
            bottom=correct + under,
            color=ORANGE,
            label="Overestimated",
            edgecolor="white",
            lw=0.2,
            hatch="////",
        )
        ax.set_xticks(u, [r["segment"] for r in sel], rotation=90 if j else 0, fontsize=6.6)
        ax.set(ylim=(0, 100), ylabel="1-NN predictions (%)", xlim=(-0.65, len(u) - 0.35))
    fig.legend(
        *ax.get_legend_handles_labels(), ncol=3, loc="lower center", bbox_to_anchor=(0.5, 0.006)
    )
    save(fig, out, "segments")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    rows = {r["case_id"]: r for r in read(ROOT / "metadata/manifest.csv")}
    workflow(out, rows)
    diameter(out, rows)
    stress(out)
    errors(out)
