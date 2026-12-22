"""Line charts for the paper: running time vs p_out on equalSizeSCC graphs, one panel per k (columns) and
n (rows: n = 4096 on top, n = 8192 below).

Usage:
    python3 results/Viz/plot_equal_lines.py

Output:
    results/Viz/figures/equal_lines_pcomp1.{pdf,png}   (p_comp = 1, dense components)
    results/Viz/figures/equal_lines_pcomp2k.{pdf,png}  (p_comp = 2/k, sparse components; for k = 2 this is 1)

Every point is the geometric mean of the running time over the instances with that n, k, p_comp and p_out
(all runs). A timeout counts as the time limit (dashed line), so a point on the line is a lower bound.
FW, HiddenPaths and UniformPaths are left out: they are 3.5-5x slower than Tree and mostly time out.
"""
import csv, glob, math, os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

HERE = os.path.dirname(os.path.abspath(__file__))


def latest(prefix):
    """Newest timestamped result file results/<prefix>_YYYY-MM-DD_HH-MM.csv (falls back to <prefix>.csv)."""
    files = sorted(glob.glob(os.path.join(HERE, "..", prefix + "_20*.csv")))
    return files[-1] if files else os.path.join(HERE, "..", prefix + ".csv")


CSV = latest("equalSizeSCC_data")

# (CSV column, name in the paper, colour, marker); Tree is the reference and gets a neutral ink colour
ALGS = [("Tree", "Tree", "#00875a", "o"),
        ("Edge-SCC", "Edge", "#2b2b2b", "s"),
        ("VertexNaive-SCC", "TwoStep", "#d9a400", "v"),
        ("Adaptive-SCC", "Hybrid", "#d4461a", "^"),
        ("Dijkstra", "Dijkstra", "#a8327f", "P")]
POUT = [0.001, 0.01, 0.5, 1.0]
POUT_LABELS = [r"$10^{-3}$", r"$10^{-2}$", r"$0.5$", r"$1$"]
K_CLASSES = [("2", r"$k = 2$"), ("4", r"$k = 4$"), ("log", r"$k = \log_2 n$"),
             ("sqrt", r"$k = \lfloor\sqrt{n}\rfloor$")]
INK, MUTED, GRID = "#1a1a19", "#6b6a66", "#d6d5d0"


def limit(n):
    return 60.0 if n <= 4096 else 180.0


def k_class(k, n):
    if k <= 4:
        return str(k)
    return "log" if k == int(math.log2(n)) else "sqrt"


def load(n_sel, sparse):
    with open(CSV) as f:
        rows = [{k.strip(): v.strip() for k, v in r.items() if k} for r in csv.DictReader(f, skipinitialspace=True)]
    times = defaultdict(list)
    ks = {}
    for r in rows:
        n, k = int(r["N"]), int(r["comps"])
        # p_comp is 1 or 2/k; for k = 2 both are 1, so those instances belong to both figures
        if n != n_sel or (k > 2 and (float(r["componentProb"]) < 1.0) != sparse):
            continue
        ks[k_class(k, n)] = k
        for col, *_ in ALGS:
            t = float(r[col])
            times[(col, k_class(k, n), float(r["outProb"]))].append(t if t >= 0 else limit(n))
    return times, ks


def geomean(xs):
    return math.exp(sum(map(math.log, xs)) / len(xs))


NS = [4096, 8192]


def draw_row(axes, n, times, ks, show_x):
    lim = limit(n)
    x = list(range(len(POUT)))
    for ax, (kc, title) in zip(axes, K_CLASSES):
        ax.axhline(lim, color=INK, lw=0.8, ls=(0, (3, 2)), zorder=1)
        for col, name, color, marker in ALGS:
            y = [geomean(times[(col, kc, p)]) for p in POUT]
            ax.plot(x, y, color=color, lw=1.4, marker=marker, ms=4.0, mec="white", mew=0.5, label=name,
                    zorder=3 if name == "Hybrid" else 2)
        ax.set_yscale("log")
        ax.set_xticks(x)
        ax.set_xticklabels(POUT_LABELS, fontsize=5.5)
        ax.set_xlim(-0.4, len(POUT) - 0.6)
        if show_x:
            ax.set_xlabel(r"$p_{\mathrm{out}}$")
        ax.set_title(title + (f" $({ks[kc]})$" if kc in ("log", "sqrt") else ""), fontsize=8.5, color=INK, pad=4)
        ax.grid(axis="y", which="major", color=GRID, lw=0.5)
        ax.tick_params(length=2, pad=2)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    ticks = [t for t in (0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200) if t <= lim * 1.2]
    axes[0].yaxis.set_major_locator(FixedLocator(ticks))
    axes[0].yaxis.set_minor_locator(NullLocator())
    axes[0].yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:g}$"))
    axes[0].set_ylabel(f"$n = {n}$\n" + "time [s]")
    axes[0].set_ylim(top=lim * 1.9)
    axes[-1].text(len(POUT) - 0.6, lim * 1.12, "time limit", ha="right", va="bottom", fontsize=6.5, color=INK)


def setup_style():
    plt.rcParams.update({"text.usetex": True, "font.family": "serif", "font.serif": ["Computer Modern Roman"],
                         "text.latex.preamble": r"\usepackage{amsmath}",
                         "font.size": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
                         "axes.edgecolor": INK, "xtick.color": INK, "ytick.color": INK, "axes.linewidth": 0.7,
                         "xtick.major.width": 0.7, "ytick.major.width": 0.7, "axes.labelcolor": INK})


def main():
    setup_style()
    print("data:", CSV)
    draw_figure(False, os.path.join(HERE, "figures", "equal_lines_pcomp1.pdf"))
    draw_figure(True, os.path.join(HERE, "figures", "equal_lines_pcomp2k.pdf"))


def draw_figure(sparse, out):
    fig, axes = plt.subplots(len(NS), 4, figsize=(4.8, 3.7), sharey="row",
                             gridspec_kw={"wspace": 0.06, "hspace": 0.5})
    all_times = defaultdict(list)  # algorithm -> all its times (both n), for the legend order
    for r, n in enumerate(NS):
        times, ks = load(n, sparse)
        draw_row(axes[r], n, times, ks, show_x=(r == len(NS) - 1))
        for (col, _, _), ts in times.items():
            all_times[col].extend(ts)
    # Legend from the slowest to the fastest algorithm (geometric mean over all instances)
    handles, labels = axes[0][0].get_legend_handles_labels()
    order = sorted(range(len(ALGS)), key=lambda i: -geomean(all_times[ALGS[i][0]]))
    handles, labels = [handles[i] for i in order], [labels[i] for i in order]
    print("legend order:", ", ".join(f"{labels[j]} ({geomean(all_times[ALGS[i][0]]):.1f} s)" for j, i in enumerate(order)))
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.95), ncol=len(ALGS), frameon=False,
               fontsize=7.5, handlelength=2.0, columnspacing=0.9, handletextpad=0.4)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fig.savefig(out, bbox_inches="tight")
    png = out.replace(".pdf", ".png")
    fig.savefig(png, bbox_inches="tight", dpi=600, facecolor="white")
    print("wrote", out, "and", png)


if __name__ == "__main__":
    main()
