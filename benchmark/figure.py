"""Draw the fixed benchmark and the paired pressure traces from CSV tables."""
import argparse
from pathlib import Path
from statistics import mean

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
import numpy as np

from prepare import DIAMETERS, HERE, read

INK = "#183344"
SOFT = "#496272"
TEAL = "#087779"
ORANGE = "#B55222"
BLUE = "#38578E"
GRID = "#D9E3E6"
METHODS = ["Peak", "1NN", "CNN", "LSTM", "GRU"]
DISPLAY = ["Peak", "1-NN", "1D CNN", "LSTM", "GRU"]
mpl.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7, "pdf.fonttype": 42,
                     "svg.fonttype": "none", "svg.hashsalt": "diameter-v02",
                     "text.color": INK, "axes.labelcolor": INK, "axes.edgecolor": SOFT,
                     "xtick.color": INK, "ytick.color": INK, "axes.linewidth": 0.6,
                     "axes.spines.right": False, "axes.spines.top": False,
                     "xtick.major.size": 2.2, "ytick.major.size": 2.2,
                     "xtick.major.width": .5, "ytick.major.width": .5,
                     "legend.frameon": False})


def heading(fig, x, y, label, title):
    fig.text(x, y, label, fontweight="bold", fontsize=9, va="baseline")
    fig.text(x+.026, y, title, fontweight="bold", fontsize=8, va="baseline")


def heat(ax, rows, column, categories, metric):
    z = np.array([[100 * mean(float(r[metric]) for r in rows if r["subset"] == "test"
                              and r["model"] == m and r[column] == str(k))
                   for k in categories] for m in METHODS])
    cmap = LinearSegmentedColormap.from_list("score", ["#F7FAFA", "#D4E9EA", "#79B9BC",
                                                       "#2B8089", "#095162"])
    ax.imshow(z, vmin=0, vmax=100, cmap=cmap, aspect="auto", interpolation="nearest")
    ax.set_yticks(range(5), DISPLAY)
    ax.set_xticks(range(len(categories)), [str(k) for k in categories])
    ax.tick_params(length=0, pad=4)
    for spine in ax.spines.values():
        spine.set_visible(False)
    for j in range(len(categories)-1):
        ax.axvline(j+.5, lw=.7, color="white")
    for i in range(4):
        ax.axhline(i+.5, lw=.7, color="white")
    for (i, j), v in np.ndenumerate(z):
        ax.text(j, i, f"{v:.1f}".removesuffix(".0"), ha="center", va="center", fontsize=6.6,
                color="white" if v >= 69 else INK)


def draw(folder, out):
    fig = plt.figure(figsize=(183/25.4, 123/25.4), facecolor="white")
    a = fig.add_axes([.092, .613, .354, .257])
    b = fig.add_axes([.578, .613, .376, .257])
    c = fig.add_axes([.092, .128, .354, .257])
    d = fig.add_axes([.578, .128, .376, .257])
    heading(fig, .02, .955, "a", "Pressure change reaching 1 kPa")
    heading(fig, .506, .955, "b", "Test performance at 60 s")
    heading(fig, .02, .438, "c", "Accuracy by held-out segment (%)")
    heading(fig, .506, .438, "d", "Recall by leak diameter (%)")
    cov = read(folder / "coverage.csv")
    for w, marker, color in [(20, "o", ORANGE), (60, "s", BLUE), (260, "^", TEAL)]:
        v = [next(100*float(r["fraction"]) for r in cov if r["window_s"] == str(w) and
                  int(r["diameter_mm"]) == diam) for diam in DIAMETERS]
        a.plot(np.arange(8) + {20: -.09, 60: 0, 260: .09}[w], v, marker=marker, color=color,
               markersize=3.3, lw=1.1, label=f"{w} s", markeredgewidth=.7,
               markerfacecolor="white" if w == 60 else color)
    a.set_xticks(range(8), DIAMETERS)
    a.set_xlabel("Leak diameter (mm)")
    a.set_ylabel("Records (%)")
    a.set_ylim(-3, 106)
    a.set_yticks([0, 25, 50, 75, 100])
    a.legend(ncol=3, loc="lower left", bbox_to_anchor=(0, 1.01), borderaxespad=0,
             fontsize=6.6, handletextpad=.4, handlelength=1.8, columnspacing=1.4)
    a.set_axisbelow(True)
    a.grid(axis="y", color=GRID, lw=.5)
    runs = read(folder / "fixed/runs.csv")
    for i, m in enumerate(METHODS):
        vals = [float(r["macro_f1"]) for r in runs if r["subset"] == "test" and r["model"] == m]
        if len(vals) > 1:
            b.hlines(i+.15, min(vals), max(vals), color=SOFT, lw=.65)
            b.scatter(vals, [i+.15]*len(vals), s=9, facecolors="white", edgecolors=SOFT, lw=.65, zorder=3)
        b.scatter([mean(vals)], [i-.14 if len(vals)>1 else i], marker="D", s=15, facecolors=TEAL, edgecolors="white", lw=.3, zorder=4)
        b.text(1.024, i, f"{mean(vals):.3f}", fontsize=6.6, ha="left", va="center", clip_on=False)
    b.set_yticks(range(5), DISPLAY)
    b.set_xlim(.5, 1.018)
    b.set_xticks([.5, .6, .7, .8, .9, 1])
    b.set_ylim(4.55, -.55)
    b.set_xlabel("Macro F1")
    b.set_axisbelow(True)
    b.grid(axis="x", color=GRID, lw=.5)
    b.legend(handles=[Line2D([], [], color=TEAL, marker="D", ms=3.5, linestyle="none",
                             label="Score or mean"),
                      Line2D([], [], color=SOFT, markerfacecolor="white", marker="o", ms=3.5,
                             lw=.6, label="Individual seeds")], ncol=2, fontsize=6.6,
             bbox_to_anchor=(0, 1.01), loc="lower left", borderaxespad=0, handletextpad=.5)
    heat(c, read(folder / "fixed/by_segment.csv"), "segment",
         ["S1", "S10", "S16", "S27", "S33"], "accuracy")
    heat(d, read(folder / "fixed/confusion.csv"), "true_mm", DIAMETERS, "recall")
    c.set_xlabel("Pipeline segment")
    d.set_xlabel("Leak diameter (mm)")
    fig.text(.02, .015, "a   168 simulations per diameter.      b–d   200 test simulations, 40 per segment and 25 per diameter. Neural models use three seeds.",
             color=SOFT, fontsize=6.45)
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "benchmark.svg", metadata={"Date": None})
    fig.savefig(out / "benchmark.pdf", metadata={"CreationDate": None})
    fig.savefig(out / "benchmark.png", dpi=600)
    plt.close(fig)


def draw_pair(folder, out):
    rows = read(folder / "example_traces.csv")
    t = np.array([float(r["elapsed_s"]) for r in rows])
    fig, ax = plt.subplots(figsize=(160/25.4, 66/25.4), facecolor="white")
    fig.subplots_adjust(left=.097, right=.966, bottom=.19, top=.92)
    ax.set(xlim=(0, 60), ylim=(-.12, 4.65),
           xlabel="Time since event onset (s)", ylabel="Max. absolute pressure change (kPa)")
    ax.set_xticks(np.arange(0, 61, 10))
    ax.set_yticks(np.arange(5))
    ax.set_axisbelow(True)
    ax.grid(axis="y", lw=.5, color=GRID)
    ax.axhline(1, color=SOFT, dashes=(3, 3), lw=.65)
    for key, label, color, symbol, pos in (
            ("flow_kpa", "Flow adjustment at DD", TEAL, "o", (8, 2.28)),
            ("leak_kpa", "50 mm leak at S3/P4", ORANGE, "s", (42, .35))):
        y = np.array([float(r[key]) for r in rows])
        ax.plot(t, y, color=color, lw=1.05)
        j = np.flatnonzero(y >= 1)[0]
        ax.scatter(t[j], y[j], marker=symbol, edgecolor="white", facecolor=color,
                   linewidth=.6, s=22, zorder=4)
        ax.annotate(f"{t[j]:.1f} s", (t[j], y[j]), xytext=(-5, 7),
                    textcoords="offset points", ha="right", color=color, weight="bold")
        ax.text(*pos, label, weight="bold", color=color, fontsize=7.8)
    ax.annotate(f"Shared peak  {y.max():.2f} kPa", xy=(59.9, y.max()), xytext=(35.5, 4.48),
                va="center", ha="left", color=INK, fontsize=7.4,
                arrowprops=dict(arrowstyle="-", lw=.65, color=SOFT, shrinkB=4,
                                connectionstyle="angle,angleA=0,angleB=90,rad=2"))
    fig.savefig(out / "example_traces.svg", metadata={"Date": None})
    fig.savefig(out / "example_traces.pdf", metadata={"CreationDate": None})
    fig.savefig(out / "example_traces.png", dpi=600)
    plt.close(fig)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("out", type=Path)
    a.add_argument("--results", type=Path, default=HERE.parent / "results")
    args = a.parse_args()
    draw(args.results, args.out)
    draw_pair(args.results, args.out)
