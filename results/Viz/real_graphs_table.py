"""LaTeX table of the real-world graph properties (results/Viz/figures/real_graphs.tex).

Usage:
    python3 results/Viz/real_graphs_table.py

n, m and the largest SCC come from the result CSVs (first run); the number of SCCs of the Gnutella graphs is not
in Gnutella.csv, so it is computed here from p2p-Gnutella/*.txt (Tarjan).
"""
import csv, os, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
from plot_real_lines import SNAP_NAMES


def scc_count(path):
    adj, top = defaultdict(list), 0
    for line in open(path):
        if line.startswith("#"):
            continue
        a, b = map(int, line.split())
        adj[a].append(b)
        top = max(top, a, b)
    n = top + 1
    idx, low, on, st, c, cnt = [-1] * n, [0] * n, [False] * n, [], 0, 0
    for s in range(n):
        if idx[s] != -1:
            continue
        work = [(s, 0)]
        while work:
            v, i = work.pop()
            if i == 0:
                idx[v] = low[v] = c; c += 1; st.append(v); on[v] = True
            if i < len(adj[v]):
                work.append((v, i + 1))
                w = adj[v][i]
                if idx[w] == -1:
                    work.append((w, 0))
                elif on[w]:
                    low[v] = min(low[v], idx[w])
                continue
            if low[v] == idx[v]:
                while True:
                    w = st.pop(); on[w] = False
                    if w == v:
                        break
                cnt += 1
            if work:
                u = work[-1][0]; low[u] = min(low[u], low[v])
    return cnt


def num(x):
    return f"{x:,}".replace(",", r"\,")


def main():
    rows = {"SNAP": {}, "Gnutella": {}}
    with open(os.path.join(ROOT, "results", "SNAP_data.csv")) as f:
        for r in csv.DictReader(f, skipinitialspace=True):
            g = SNAP_NAMES.get(r["graph"], r["graph"])
            rows["SNAP"].setdefault(g, (int(r["N"]), int(r["E"]), int(r["sccCount"]), int(r["largestSCCVertices"]),
                                        int(r["largestSCCEdges"])))
    with open(os.path.join(ROOT, "results", "Gnutella.csv")) as f:
        for r in csv.DictReader(f, skipinitialspace=True):
            i = int(float(r["id"]))
            g = "G%02d" % i
            if g not in rows["Gnutella"]:
                t = scc_count(os.path.join(ROOT, "p2p-Gnutella", "%02d.txt" % i))
                rows["Gnutella"][g] = (int(r["V"]), int(r["E"]), t, int(r["sccV"]), int(r["sccE"]))
    lines = [r"\begin{tabular}{l rrr rrr}", r"\toprule",
             r"Graph & $n$ & $m$ & density [\%] & $t$ & $n_{\max}$ & $m_{\max}$ \\", r"\midrule"]
    for k, (name, graphs) in enumerate(rows.items()):
        if k:
            lines.append(r"\midrule")
        for g, (n, m, t, nv, ne) in sorted(graphs.items(), key=lambda x: x[1][0]):
            lines.append(rf"\texttt{{{g}}} & {num(n)} & {num(m)} & {100 * m / (n * (n - 1)):.2f} & {num(t)} & "
                         rf"{num(nv)} ({100 * nv / n:.0f}\%) & {num(ne)} \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    out = os.path.join(HERE, "figures", "real_graphs.tex")
    open(out, "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
