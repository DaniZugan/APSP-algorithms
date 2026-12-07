"""Real-world graphs for the paper: running time per graph, Gnutella (left) and SNAP (right), same style as
plot_equal_lines.py.

Usage:
    python3 results/Viz/plot_real_lines.py

Output:
    results/Viz/figures/real_lines.pdf, results/Viz/figures/real_lines.png (600 dpi)

Every point is the mean over the runs of one graph; graphs are sorted by n. A timeout counts as the time
limit (180 s, dashed line), so a point on the line is a lower bound. Crashes (-1) are left out.
"""
import csv, os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

from plot_equal_lines import ALGS, INK, GRID, setup_style

HERE = os.path.dirname(os.path.abspath(__file__))
LIMIT = 180.0
SNAP_NAMES = {"email-Eu-core": "email-Eu", "soc-sign-bitcoinalpha.csv": "btc-alpha",
              "soc-sign-bitcoinotc.csv": "btc-otc", "Wiki-Vote.txt": "wiki-Vote",
              "wikiElec.ElecBs3.txt": "wiki-Elec", "wiki-RfA.txt": "wiki-RfA", "Cit-HepTh.txt": "cit-HepTh"}


def mean(xs):
    return sum(xs) / len(xs)


def load_gnutella():
    times, ns = defaultdict(list), {}
    with open(os.path.join(HERE, "..", "Gnutella.csv")) as f:
        for r in csv.DictReader(f, skipinitialspace=True):
            g = "G%02d" % int(float(r["id"]))
            ns[g] = int(r["V"])
            t = float(r["time"])
            if t >= 0:
                times[(r["algorithm"], g)].append(t)
    return times, ns


def load_snap():
    times, ns = defaultdict(list), {}
    with open(os.path.join(HERE, "..", "SNAP_data.csv")) as f:
        for r in csv.DictReader(f, skipinitialspace=True):
            g = SNAP_NAMES.get(r["graph"], r["graph"])
            ns[g] = int(r["N"])
            for col, *_ in ALGS:
                t = float(r[col])
                if t >= 0:
                    times[(col, g)].append(t)
    return times, ns


def draw(ax, title, times, ns):
    graphs = sorted(ns, key=ns.get)
    x = list(range(len(graphs)))
    ax.axhline(LIMIT, color=INK, lw=1.2, ls=(0, (3, 2)), zorder=1)
    for col, name, color, marker in ALGS:
        y = [mean(times[(col, g)]) for g in graphs]
        hyb = name == "Hybrid"
        ax.plot(x, y, color=color, lw=2.0 if hyb else 2.6, ls=(0, (3, 1.5)) if hyb else "-", marker=marker,
                ms=6 if hyb else 7, mec="white", mew=1.0, label=name,
                zorder={"Hybrid": 4, "TwoStep-T": 3}.get(name, 2))
    ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels([r"\texttt{%s}" % g + "\n" + r"$%s$" % f"{ns[g]:,}".replace(",", r"\,") for g in graphs],
                       fontsize=8.5, rotation=0)
    ax.set_xlim(-0.4, len(graphs) - 0.6)
    ax.set_xlabel(r"graph and $n$")
    ax.set_title(title, fontsize=12, color=INK)
    ax.grid(axis="y", which="major", color=GRID, lw=0.8)
    ax.tick_params(length=2)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def main():
    out = os.path.join(HERE, "figures", "real_lines.pdf")
    setup_style()
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 3.6), sharey=True, gridspec_kw={"wspace": 0.06})
    data = [("Gnutella", *load_gnutella()), ("SNAP", *load_snap())]
    all_times = defaultdict(list)
    for ax, (title, times, ns) in zip(axes, data):
        draw(ax, title, times, ns)
        for (col, _), ts in times.items():
            all_times[col].append(mean(ts))
    ticks = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200]
    axes[0].yaxis.set_major_locator(FixedLocator(ticks))
    axes[0].yaxis.set_minor_locator(NullLocator())
    axes[0].yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:g}$"))
    axes[0].set_ylabel("time [s]")
    axes[0].text(len(axes[0].get_xticks()) - 0.65, LIMIT * 0.9, "time limit", ha="right", va="top", fontsize=9,
                  color=INK)
    # Legend from the slowest to the fastest (geometric mean of the per-graph means)
    from plot_equal_lines import geomean
    handles, labels = axes[0].get_legend_handles_labels()
    order = sorted(range(len(ALGS)), key=lambda i: -geomean(all_times[ALGS[i][0]]))
    print("legend order:", ", ".join(f"{labels[i]} ({geomean(all_times[ALGS[i][0]]):.1f} s)" for i in order))
    fig.legend([handles[i] for i in order], [labels[i] for i in order], loc="lower center",
               bbox_to_anchor=(0.5, 0.95), ncol=len(ALGS), frameon=False, fontsize=10.5, handlelength=2.4,
               columnspacing=1.6)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fig.savefig(out, bbox_inches="tight")
    png = out.replace(".pdf", ".png")
    fig.savefig(png, bbox_inches="tight", dpi=600, facecolor="white")
    print("wrote", out, "and", png)


if __name__ == "__main__":
    main()
