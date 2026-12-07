"""Bar charts for the paper: running time per real-world graph, one figure for Gnutella and one for SNAP.

Usage:
    python3 results/Viz/plot_real_bars.py

Output:
    results/Viz/figures/gnutella_bars.{pdf,png}, results/Viz/figures/snap_bars.{pdf,png}

Every bar is the mean over the runs of one graph; graphs are sorted by n. A timeout counts as the time limit
(180 s, dashed line); bars with at least one timed-out run are hatched. Crashes (-1) are left out.
FW, HiddenPaths and UniformPaths are left out (6-40x slower than Tree).
"""
import os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

from plot_equal_lines import ALGS, INK, GRID, setup_style, geomean
from plot_real_lines import LIMIT, load_gnutella, load_snap, mean

HERE = os.path.dirname(os.path.abspath(__file__))


def draw(name, times, ns, bottom):
    graphs = sorted(ns, key=ns.get)
    # Bars and legend from the slowest to the fastest algorithm (geometric mean of the per-graph means)
    algs = sorted(ALGS, key=lambda a: -geomean([mean(times[(a[0], g)]) for g in graphs]))
    fig, ax = plt.subplots(figsize=(4.8, 2.2))
    w = 0.8 / len(algs)
    ax.axhline(LIMIT, color=INK, lw=0.8, ls=(0, (3, 2)), zorder=1)
    for j, (col, label, color, _) in enumerate(algs):
        for i, g in enumerate(graphs):
            ts = times[(col, g)]
            to = any(t >= LIMIT - 1e-3 for t in ts)
            ax.bar(i - 0.4 + (j + 0.5) * w, mean(ts) - bottom, w, bottom=bottom, color=color, edgecolor="white",
                   linewidth=0.3, hatch="//////" if to else None, zorder=2, label=label if i == 0 else None)
    ax.set_yscale("log")
    ax.set_ylim(bottom, 300)
    ticks = [t for t in (0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200) if t >= bottom]
    ax.yaxis.set_major_locator(FixedLocator(ticks))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:g}$"))
    ax.set_ylabel("time [s]")
    ax.set_xticks(range(len(graphs)))
    ax.set_xticklabels([r"\texttt{%s}" % g for g in graphs], fontsize=7)
    ax.set_xlim(-0.55, len(graphs) - 0.45)
    ax.text(len(graphs) - 0.47, LIMIT * 1.08, "time limit", ha="right", va="bottom", fontsize=6.5, color=INK)
    ax.grid(axis="y", which="major", color=GRID, lw=0.5, zorder=0)
    ax.set_axisbelow(True)
    ax.tick_params(axis="x", length=0)
    ax.tick_params(axis="y", length=2, pad=2)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    handles, labels = ax.get_legend_handles_labels()
    if any(t >= LIMIT - 1e-3 for col, *_ in ALGS for g in graphs for t in times[(col, g)]):
        handles.append(Patch(facecolor="white", edgecolor=INK, hatch="//////", linewidth=0.5))
        labels.append("timeout")
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.95), ncol=len(handles),
               frameon=False, fontsize=7, handlelength=1.1, columnspacing=0.8, handletextpad=0.4)
    out = os.path.join(HERE, "figures", f"{name}_bars.pdf")
    fig.savefig(out, bbox_inches="tight")
    fig.savefig(out.replace(".pdf", ".png"), bbox_inches="tight", dpi=600, facecolor="white")
    print("wrote", out, "order:", ", ".join(a[1] for a in algs))


def main():
    setup_style()
    plt.rcParams["hatch.color"] = "white"
    plt.rcParams["hatch.linewidth"] = 0.5
    draw("gnutella", *load_gnutella(), bottom=0.5)
    draw("snap", *load_snap(), bottom=0.05)


if __name__ == "__main__":
    main()
