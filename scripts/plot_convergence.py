"""Convergence curves of evolutionary runs from their train.json files.

  python scripts/plot_convergence.py --out fig.png RUN_DIR_OR_train.json [...]

Per run: training-generation means (noisy, 16 random scenarios per generation), selection-subset checkpoints
(fixed 20 scenarios, the quantity used to pick the checkpoint) and, for CMA-ES, the step size sigma.
Prints a plateau summary: the last generation whose checkpoint J is more than --tol above the final best.
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def load(path):
    p = Path(path)
    p = p / "train.json" if p.is_dir() else p
    return p.stem if p.name != "train.json" else p.parent.name, json.loads(p.read_text(encoding="utf-8"))


def summary(name, log, tol):
    gens = log["generations"]
    per_gen = log["generations"][0]["train_episodes"]
    val = log["validation"]
    best_ep = log.get("best_train_episodes")
    best_j = min(v["j_per_offered"] for v in val if v["dvr"] <= 0.05) if any(v["dvr"] <= 0.05 for v in val) else None
    within = [v["train_episodes"] for v in val if best_j is not None and v["dvr"] <= 0.05 and v["j_per_offered"] <= best_j + tol]
    first = min(within) / per_gen if within else None
    print(f"{name}: {len(gens)} gens, best checkpoint at gen {best_ep / per_gen:.0f}, first feasible checkpoint within "
          f"{tol} J of best at gen {first}, final sigma {gens[-1].get('sigma', float('nan')):.3f}")


def aggregate(runs, a):
    """One line per algorithm: mean over seeds, shaded min-max band; x = training episodes (comparable across algos)."""
    import numpy as np
    by = {}
    for path in runs:
        _, log = load(path)
        by.setdefault(log["args"]["algo"], []).append(log)
    fig, ax = plt.subplots(1, 3, figsize=(15, 4))
    for i, (algo, logs) in enumerate(by.items()):
        c = f"C{i}"
        xs = [r["train_episodes"] for r in logs[0]["validation"]]
        for k, (key, scale) in enumerate((("j_per_offered", 1), ("dvr", 100))):
            y = np.array([[scale * r[key] for r in l["validation"]] for l in logs])
            ax[k].plot(xs, y.mean(0), color=c, lw=2, label=f"{algo} (n={len(logs)})")
            ax[k].fill_between(xs, y.min(0), y.max(0), color=c, alpha=.15)
        if "sigma" in logs[0]["generations"][0]:
            sg = np.array([[r["sigma"] for r in l["generations"]] for l in logs])
            gx = [r["train_episodes"] * (r["gen"]) for r in logs[0]["generations"]]
            gx = [r["gen"] * logs[0]["generations"][0]["train_episodes"] for r in logs[0]["generations"]]
            ax[2].plot(gx, np.median(sg, 0), color=c, lw=2, label="median")
            ax[2].fill_between(gx, sg.min(0), sg.max(0), color=c, alpha=.15)
    ax[0].set(title="J/offered of checkpoint (selection subset)", xlabel="training episodes", ylabel="J per offered task")
    ax[1].axhline(a.cap, color="k", ls="--", lw=1)
    ax[1].set(title="Checkpoint DVR (selection subset)", xlabel="training episodes", ylabel="DVR (%)")
    ax[2].set(title="CMA-ES step size sigma (median, min-max)", xlabel="training episodes", ylabel="sigma")
    ax[0].legend(fontsize=8)
    fig.text(.5, .005, "line = mean over seeds, band = min-max over seeds", ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(a.out, dpi=150)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("runs", nargs="+")
    a.add_argument("--out", required=True)
    a.add_argument("--tol", type=float, default=0.1, help="J noise level treated as equal (registered: 0.1)")
    a.add_argument("--by-algo", action="store_true", help="one colour/legend entry per algorithm instead of per run")
    a.add_argument("--agg", action="store_true", help="mean and min-max band per algorithm over seeds")
    a.add_argument("--cap", type=float, default=5.0)
    a = a.parse_args()
    if a.agg:
        return aggregate(a.runs, a)
    fig, ax = plt.subplots(1, 3, figsize=(15, 4))
    algo_color, seen = {}, set()
    for i, path in enumerate(a.runs):
        name, log = load(path)
        algo = log.get("args", {}).get("algo")
        if a.by_algo and algo:
            color = algo_color.setdefault(algo, f"C{len(algo_color)}")
            label = algo if algo not in seen else None
            seen.add(algo)
        else:
            color, label = f"C{i}", name
        g = log["generations"]
        per_gen = g[0]["train_episodes"]
        x = [r["gen"] for r in g]
        ax[0].plot(x, [r["mean_j_per_offered"] for r in g], alpha=.3, color=color)
        v = log["validation"]
        vx = [r["train_episodes"] / per_gen for r in v]
        ax[0].plot(vx, [r["j_per_offered"] for r in v], marker="o", label=label, color=color)
        ax[1].plot(vx, [100 * r["dvr"] for r in v], marker="o", label=label, color=color)
        if "sigma" in g[0]:
            ax[2].plot(x, [r["sigma"] for r in g], label=label, color=color)
        summary(name, log, a.tol)
    ax[0].set(title="J/offered: generation mean (thin) and checkpoint (dots)", xlabel="generation", ylabel="J per offered task")
    ax[1].axhline(a.cap, color="k", ls="--", lw=1)
    ax[1].set(title="Checkpoint DVR on selection subset", xlabel="generation", ylabel="DVR (%)")
    ax[2].set(title="CMA-ES step size sigma", xlabel="generation", ylabel="sigma")
    ax[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(a.out, dpi=150)


if __name__ == "__main__":
    main()
