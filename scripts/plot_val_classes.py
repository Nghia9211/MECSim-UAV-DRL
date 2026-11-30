"""Per-class DVR (DETECT / SEGMENT / MAP) of each algorithm on VAL, from val-report/episodes.csv.

  python scripts/plot_val_classes.py --report DIR --out fig.png

Panel A: DVR per class (pooled over the 150 pairs per run; bar = mean over seeds, whisker = sd over seeds).
Panel B: share of all deadline violations that each class contributes (where the budget of violations is spent).
Panel C: marginal J per offered task vs overall DVR, one dot per run (energy bought per unit of violation).
Prints the table behind the plot.
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

CLASSES = ("DETECT", "SEGMENT", "MAP")
ORDER = ["SHORTEST_FINISH", "DEADLINE_ENERGY", "cmaes", "ga", "de", "ale-dqn"]
LABEL = {"SHORTEST_FINISH": "SHORTEST_\nFINISH+EDF", "DEADLINE_ENERGY": "DEADLINE_\nENERGY+EDF", "cmaes": "CMA-ES", "ga": "GA", "de": "DE",
         "ale-dqn": "Ale E2E-DQN"}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--report", required=True)
    a.add_argument("--out", required=True)
    a = a.parse_args()
    runs = defaultdict(list)
    with open(Path(a.report) / "episodes.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            runs[(r["group"], r["policy"])].append(r)
    groups = [g for g in ORDER if any(k[0] == g for k in runs)]
    stats = {}
    for g in groups:
        per_run = []
        for (gg, _), rows in runs.items():
            if gg != g:
                continue
            off = {c: sum(float(r[f"offered_{c}"]) for r in rows) for c in CLASSES}
            viol = {c: sum(float(r[f"dvr_{c}"]) * float(r[f"offered_{c}"]) for r in rows) for c in CLASSES}
            tot_off, tot_viol = sum(off.values()), sum(viol.values())
            per_run.append(dict(dvr={c: 100 * viol[c] / off[c] for c in CLASSES}, share={c: 100 * viol[c] / tot_viol for c in CLASSES},
                                all=100 * tot_viol / tot_off, j=sum(float(r["marginal_j"]) for r in rows) / tot_off))
        stats[g] = per_run
    x = np.arange(len(groups))
    w = 0.26
    colors = {"DETECT": "#4c72b0", "SEGMENT": "#dd8452", "MAP": "#55a868"}
    fig, ax = plt.subplots(1, 3, figsize=(17, 4.6), gridspec_kw=dict(width_ratios=[1.35, 1, 1]))
    for k, c in enumerate(CLASSES):
        m = [np.mean([r["dvr"][c] for r in stats[g]]) for g in groups]
        s = [np.std([r["dvr"][c] for r in stats[g]], ddof=1) if len(stats[g]) > 1 else 0 for g in groups]
        ax[0].bar(x + (k - 1) * w, m, w, yerr=s, capsize=2, label=c, color=colors[c])
        for xi, mi, si in zip(x + (k - 1) * w, m, s):
            ax[0].text(xi, mi + si + 0.3, f"{mi:.1f}", ha="center", fontsize=7)
    ax[0].axhline(5, color="k", ls="--", lw=1, label="cap 5% (DVR tổng)")
    ax[0].set(title="A. DVR theo lớp tác vụ (VAL)", ylabel="DVR của lớp (%)", xticks=x)
    ax[0].set_xticklabels([LABEL[g] for g in groups], fontsize=8)
    ax[0].legend(fontsize=8)
    bottom = np.zeros(len(groups))
    for c in CLASSES:
        m = np.array([np.mean([r["share"][c] for r in stats[g]]) for g in groups])
        ax[1].bar(x, m, 0.6, bottom=bottom, label=c, color=colors[c])
        for xi, b, mi in zip(x, bottom, m):
            if mi > 6:
                ax[1].text(xi, b + mi / 2, f"{mi:.0f}%", ha="center", va="center", fontsize=8, color="white")
        bottom += m
    ax[1].set(title="B. Vi phạm đến từ lớp nào (tỷ trọng)", ylabel="% tổng số vi phạm", xticks=x)
    ax[1].set_xticklabels([LABEL[g] for g in groups], fontsize=8)
    for i, g in enumerate(groups):
        c = f"C{i}"
        pts = np.array([[r["all"], r["j"]] for r in stats[g]])
        ax[2].scatter(pts[:, 0], pts[:, 1], s=22, alpha=.7, color=c, label=LABEL[g].replace("\n", " "))
        ax[2].scatter(*pts.mean(0), s=90, marker="D", color=c, edgecolor="k", zorder=3)
    ax[2].axvline(5, color="k", ls="--", lw=1)
    ax[2].set(title="C. Năng lượng đổi lấy vi phạm (mỗi chấm một seed)", xlabel="DVR tổng (%)", ylabel="J biên / tác vụ phát sinh")
    ax[2].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(a.out, dpi=150)
    print("| group | DETECT % | SEGMENT % | MAP % | tỷ trọng vi phạm D/S/M (%) | DVR tổng % | J/offered |\n|---|---|---|---|---|---|---|")
    for g in groups:
        r = stats[g]
        mm = lambda f: np.mean([f(x_) for x_ in r])
        print(f"| {g} | " + " | ".join(f"{mm(lambda q: q['dvr'][c]):.2f}" for c in CLASSES) + " | " +
              " / ".join(f"{mm(lambda q: q['share'][c]):.0f}" for c in CLASSES) + f" | {mm(lambda q: q['all']):.2f} | {mm(lambda q: q['j']):.2f} |")


if __name__ == "__main__":
    main()
