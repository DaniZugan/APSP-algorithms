"""Grid figure for the paper: speedup over Tree on equalSizeSCC graphs, by k (rows) and p_out (columns).

Usage:
    python3 results/Viz/plot_equal_grid.py

Output:
    results/Viz/figures/equal_grid.pdf

Every cell is the geometric mean of t_Tree / t_A over the instances with that k and p_out (both n, both p_comp,
all runs). A timeout counts as the time limit, so the speedup of a cell with timeouts is an upper bound; the
number of timeouts is shown in parentheses. Blue: faster than Tree, red: slower, gray: as fast.
"""
import csv, math, os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, LogNorm

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "..", "equalSizeSCC_data.csv")
OUT = os.path.join(HERE, "figures", "equal_grid.pdf")

# (CSV column, name in the paper)
ALGS = [("Dijkstra", "Dijkstra"), ("Edge-SCC", "Edge"), ("VertexNaive-SCC", "TwoStep"),
        ("Vertex-SCC", "TwoStep-T"), ("Adaptive-SCC", "Hybrid")]
POUT = ["0.001", "0.010", "0.500", "1.000"]
POUT_LABELS = [r"$10^{-3}$", r"$10^{-2}$", r"$0.5$", r"$1$"]
K_CLASSES = [("2", r"$2$"), ("4", r"$4$"), ("log", r"$\log_2 n$"), ("sqrt", r"$\lfloor\sqrt{n}\rfloor$")]

# Diverging: red (slower than Tree) <- neutral gray at 1 -> blue (faster)
CMAP = LinearSegmentedColormap.from_list(
    "speedup", ["#a8302f", "#e34948", "#f3b3a9", "#f0efec", "#9ec5f4", "#2a78d6", "#104281"])
NORM = LogNorm(vmin=1/5, vmax=5)
INK, INK_LIGHT = "#1a1a19", "#ffffff"


def limit(n):
    return 60.0 if n <= 4096 else 180.0


def k_class(k, n):
    if k <= 4:
        return str(k)
    return "log" if k == int(math.log2(n)) else "sqrt"


def load():
    with open(CSV) as f:
        rows = [{k.strip(): v.strip() for k, v in r.items() if k} for r in csv.DictReader(f, skipinitialspace=True)]
    cells = defaultdict(lambda: {"sp": [], "to": 0})
    for r in rows:
        n, k = int(r["N"]), int(r["comps"])
        tree = float(r["Tree"])
        for col, _ in ALGS:
            t = float(r[col])
            if t < 0:  # crash
                continue
            c = cells[(col, k_class(k, n), r["outProb"])]
            c["sp"].append(tree / t)
            if t >= limit(n) - 1e-3:
                c["to"] += 1
    return cells


def geomean(xs):
    return math.exp(sum(map(math.log, xs)) / len(xs))


def main():
    cells = load()
    plt.rcParams.update({"font.size": 8, "font.family": "serif", "mathtext.fontset": "cm"})
    fig, axes = plt.subplots(1, len(ALGS), figsize=(7.2, 2.0), sharey=True,
                             gridspec_kw={"wspace": 0.08})
    for ax, (col, name) in zip(axes, ALGS):
        grid = [[geomean(cells[(col, kc, p)]["sp"]) for p in POUT] for kc, _ in K_CLASSES]
        im = ax.imshow(grid, cmap=CMAP, norm=NORM, aspect="auto")
        for i, (kc, _) in enumerate(K_CLASSES):
            for j, p in enumerate(POUT):
                v, to = grid[i][j], cells[(col, kc, p)]["to"]
                dark = v >= 2.5 or v <= 0.4
                label = f"{v:.2f}" + (f"\n({to})" if to else "")
                ax.text(j, i, label, ha="center", va="center", fontsize=6.5, linespacing=0.9,
                        color=INK_LIGHT if dark else INK)
        # 2px surface gap between cells
        ax.set_xticks([x - 0.5 for x in range(1, len(POUT))], minor=True)
        ax.set_yticks([y - 0.5 for y in range(1, len(K_CLASSES))], minor=True)
        ax.grid(which="minor", color="white", linewidth=1.5)
        ax.tick_params(which="both", length=0)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.set_xticks(range(len(POUT)))
        ax.set_xticklabels(POUT_LABELS, fontsize=7)
        ax.set_title(r"\textsc{%s}" % name if plt.rcParams["text.usetex"] else name, fontsize=8)
        ax.set_xlabel(r"$p_{\mathrm{out}}$")
    axes[0].set_yticks(range(len(K_CLASSES)))
    axes[0].set_yticklabels([lab for _, lab in K_CLASSES])
    axes[0].set_ylabel(r"$k$")
    cb = fig.colorbar(im, ax=axes, fraction=0.025, pad=0.015)
    ticks = [0.2, 0.5, 1, 2, 5]
    cb.set_ticks(ticks)
    cb.set_ticklabels([f"{t:g}" for t in ticks])
    cb.ax.minorticks_off()
    cb.outline.set_visible(False)
    cb.set_label(r"speedup over Tree", fontsize=7)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    fig.savefig(OUT, bbox_inches="tight")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
