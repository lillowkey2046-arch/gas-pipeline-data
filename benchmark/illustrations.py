"""Make the channel map and two-channel pressure comparison from the pinned archive."""

import argparse
from pathlib import Path
import re
from zipfile import ZipFile

from figure import GRID, INK, SOFT, TEAL, ORANGE, mpl, plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Polygon, Rectangle
import numpy as np

from peak_pairs import FLOW, LEAK, trace
from prepare import HERE, check, matrix, read, require_version, write

ROOT = HERE.parent
ARCHIVE = ROOT / "管道工况数据集.zip"
NORMAL = "normal_P9.0_Q1400"
SEGMENTS = range(1, 35)
SHORT = {
    10: "RAQ",
    11: "RAQ",
    12: "RAQ out",
    24: "BWL in",
    25: "BWL",
    26: "BWL",
    38: "NK meter",
    39: "NK end",
}


def extract(out):
    require_version(ARCHIVE)
    rows = {r["case_id"]: r for r in read(ROOT / "metadata/manifest.csv")}
    sensors = read(ROOT / "metadata/sensors.csv")
    check([int(r["mat_row_1based"]) for r in sensors] == list(range(1, 40)), "row order")
    elapsed = np.full((39, len(SEGMENTS)), np.nan)
    with ZipFile(ARCHIVE, metadata_encoding="gb18030") as z:
        for s in SEGMENTS:
            row = rows[f"leak_S{s}_P3_D100_P9.0_Q1400"]
            p = matrix(z, row).astype(float)
            hits = np.abs(p[:, 400:] - p[:, 399:400]) * 1000 >= 1
            reached = hits.any(axis=1)
            elapsed[reached, s - 1] = hits[reached].argmax(axis=1) / 10
            check(np.nanmin(elapsed[:, s - 1]) == float(row["first_1kpa_delay_s"]), "onset")
        samples = [matrix(z, rows[k]).astype(float) for k in (FLOW, LEAK, NORMAL)]
    flow, leak, ref = samples
    for p, idx in [(flow, 16), (leak, 4)]:
        check(np.array_equal(p[:, :400], ref[:, :400]), "different initial state")
        check(np.abs(p[idx, 400:1001] - p[idx, 399]).max() * 1000 == trace(p).max(), "peak")
    write(
        out / "channel_delays.csv",
        [
            dict(
                row=i + 1,
                node=r["node_id"],
                name=r["sensor_name_zh"],
                **{
                    f"S{s}": "" if np.isnan(t) else float(t)
                    for s, t in zip(SEGMENTS, elapsed[i], strict=True)
                },
            )
            for i, r in enumerate(sensors)
        ],
    )
    write(
        out / "channel_pressures.csv",
        [
            dict(
                time_s=t / 10,
                **{
                    f"{name}_{j + 1}_mpa": float(p[j, t])
                    for name, p in zip(("flow", "leak", "normal"), samples, strict=True)
                    for j in (16, 4)
                },
            )
            for t in range(399, 1001)
        ],
    )
    return sensors, elapsed, samples


def save(fig, out, name):
    fig.savefig(out / (name + ".svg"), metadata={"Date": None})
    fig.savefig(out / (name + ".pdf"), metadata={"CreationDate": None})
    fig.savefig(out / (name + ".png"), dpi=600)
    plt.close(fig)


def sketch(fig, rect, label, name):
    a = fig.add_axes(rect, xlim=(0, 1), ylim=(0, 1))
    a.axis("off")
    a.text(0, 0.94, label, weight="bold", fontsize=10)
    a.text(0.075, 0.94, name, weight="bold", fontsize=8.5)
    return a


def channel_map(out, sensors, values):
    fig = plt.figure(figsize=(183 / 25.4, 222 / 25.4), facecolor="white")
    top = fig.add_axes([0.025, 0.891, 0.95, 0.09], xlim=(0, 1), ylim=(0, 1))
    top.axis("off")
    top.text(0, 0.84, "a", weight="bold", fontsize=10)
    top.text(0.036, 0.84, "Model boundaries", weight="bold", fontsize=8.5)
    top.plot([0.081, 0.919], [0.38, 0.38], color=SOFT, lw=1.3, zorder=0)
    for x, label, row in [(0.081, "JP inlet", "Row 1"), (0.919, "NK terminal", "Row 39")]:
        top.scatter(x, 0.38, marker="s", s=40, color=TEAL)
        top.text(x, 0.60, label, color=TEAL, weight="bold", ha="center")
        top.text(x, 0.09, row, color=SOFT, ha="center")
    top.add_patch(
        Rectangle((0.221, 0.08), 0.558, 0.58, edgecolor=GRID, facecolor="#F3F7F8", lw=0.7)
    )
    top.text(
        0.50,
        0.425,
        "34 pipe segments    /    28 valve closure sites",
        weight="bold",
        ha="center",
        fontsize=7.6,
    )
    top.text(0.50, 0.20, "Internal connections omitted", ha="center", color=SOFT, fontsize=6.6)
    a = sketch(fig, [0.025, 0.751, 0.455, 0.118], "b", "Local topology at valve F10")
    a.plot([0.07, 0.94], [0.53] * 2, lw=1.3, color=SOFT)
    for x, label in [(0.385, "S11/P5"), (0.695, "S12/P1")]:
        a.scatter(x, 0.53, marker="D", s=22, color=ORANGE, zorder=4)
        a.text(x, 0.69, label, ha="center", color=ORANGE, weight="bold")
    for x, label in [(0.11, "F09"), (0.54, "F10")]:
        for dx in [-0.042, 0.042]:
            a.add_patch(
                Polygon([(x + dx, 0.445), (x + dx, 0.615), (x, 0.53)], color=TEAL, zorder=3)
            )
        a.text(x, 0.31, label, ha="center", color=TEAL, weight="bold")
    a.text(0, 0.055, "Documented section only. Distances are schematic.", color=SOFT, fontsize=6.6)
    b = sketch(fig, [0.523, 0.751, 0.46, 0.118], "c", "Nominal leak positions per segment")
    xx = np.linspace(0.065, 0.925, 5)
    b.plot([xx[0], xx[-1]], [0.53] * 2, color=SOFT, lw=1.2)
    for k, x in enumerate(xx):
        b.scatter(x, 0.53, marker="D", s=22, color=ORANGE, zorder=4)
        b.text(x, 0.69, f"P{k + 1}", ha="center", color=ORANGE, weight="bold")
        b.text(x, 0.31, f"{k * 25}%", ha="center")
    b.text(0, 0.055, "S15 and S18 contain P2–P5 only.", fontsize=6.6, color=SOFT)
    fig.text(0.025, 0.72, "d", weight="bold", fontsize=10)
    fig.text(0.059, 0.72, "Pressure response by channel and segment", weight="bold", fontsize=8.5)
    fig.text(0.975, 0.72, "P3  /  100 mm  /  34 simulations", ha="right", fontsize=7.2, color=SOFT)
    ax = fig.add_axes([0.287, 0.122, 0.69, 0.555])
    cmap = LinearSegmentedColormap.from_list(
        "rise", ["#164466", "#187D89", "#51AD9F", "#B6D9B3", "#F4DC9B"]
    )
    cmap.set_bad("#EDF1F3")
    img = ax.imshow(
        values, aspect="auto", vmin=0, vmax=260, cmap=cmap, interpolation="nearest", resample=False
    )
    for k in np.arange(0.5, 34, 1):
        ax.axvline(k, color="white", lw=0.34)
    for k in np.arange(0.5, 39, 1):
        ax.axhline(k, color="white", lw=0.34)
    ax.set_xticks(range(34), [str(i) for i in SEGMENTS], fontsize=6.3)
    ax.xaxis.tick_top()
    ax.set_yticks([])
    ax.tick_params(axis="x", length=0, pad=3)
    for sp in ax.spines.values():
        sp.set_visible(False)
    for x, title in [
        (0.028, "Row"),
        (0.082, "Node"),
        (0.191, "Site"),
        (0.287, "Segment ID (S1–S34)"),
    ]:
        fig.text(x, 0.699, title, fontsize=6.5, weight="bold", color=SOFT)
    for i, r in enumerate(sensors):
        y = 0.122 + 0.555 * (1 - (i + 0.5) / 39)
        station = r["node_type_zh"] == "站场"
        label = SHORT.get(i + 1, re.match("[A-Z0-9]+", r["sensor_name_zh"])[0])
        fig.text(0.056, y, str(i + 1), va="center", ha="right", fontsize=6.45, color=SOFT)
        fig.text(0.082, y, r["node_id"].removeprefix("Node"), va="center", fontsize=6.45)
        fig.text(
            0.191,
            y,
            label,
            va="center",
            fontsize=6.45,
            weight="bold" if station else "normal",
            color=TEAL if station else INK,
        )
    fig.text(0.025, 0.096, "Time to 1 kPa (s)", fontsize=7.2, weight="bold")
    cbar = fig.colorbar(
        img,
        cax=fig.add_axes([0.287, 0.094, 0.422, 0.013]),
        orientation="horizontal",
        ticks=[0, 60, 120, 180, 260],
    )
    cbar.outline.set_visible(False)
    cbar.ax.tick_params(labelsize=6.5, pad=2)
    fig.add_artist(
        Rectangle(
            (0.75, 0.094),
            0.023,
            0.014,
            transform=fig.transFigure,
            facecolor="#EDF1F3",
            edgecolor=GRID,
            lw=0.5,
        )
    )
    fig.text(0.784, 0.096, "Not reached by 260 s", fontsize=6.6)
    fig.text(
        0.025,
        0.026,
        "Rows follow the exported matrix. Columns identify simulated segments. Neither axis encodes distance.",
        color=SOFT,
        fontsize=6.8,
    )
    save(fig, out, "network")


def pressures(out, samples):
    fig, axes = plt.subplots(1, 2, figsize=(183 / 25.4, 73 / 25.4))
    fig.subplots_adjust(left=0.098, right=0.975, bottom=0.207, top=0.765, wspace=0.35)
    x = np.arange(601) / 10
    for ax, i, title in zip(
        axes, [16, 4], ["a    DD station  ·  row 17", "b    F03 valve  ·  row 5"], strict=True
    ):
        ax.set_title(title, loc="left", weight="bold", fontsize=8.5, pad=8)
        ax.set(xlim=(0, 60), xlabel="Time since event onset (s)")
        ax.set_xticks(range(0, 61, 10))
        ax.set_axisbelow(True)
        ax.grid(axis="y", color=GRID, lw=0.55)
        for p, lab, col, ls in zip(
            samples,
            ["Flow adjustment", "50 mm leak", "Steady reference"],
            [TEAL, ORANGE, SOFT],
            ["-", "--", ":"],
            strict=True,
        ):
            ax.plot(x, p[i, 400:1001], color=col, lw=1.15, ls=ls, label=lab)
        y0 = samples[-1][i, 399]
        ax.set_ylim(
            y0 - 0.0006 if i == 16 else y0 - 0.0048, y0 + 0.0048 if i == 16 else y0 + 0.0006
        )
        ax.yaxis.set_major_formatter(mpl.ticker.FormatStrFormatter("%.4f"))
        ax.set_ylabel("Pressure (MPa)")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=3, fontsize=7.5)
    save(fig, out, "pressures")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    s, times, pp = extract(args.out)
    channel_map(args.out, s, times)
    pressures(args.out, pp)
