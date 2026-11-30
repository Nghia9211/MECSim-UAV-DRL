"""Development-validation (VAL, 150 pairs) report for the frozen best checkpoints of finished runs.

  python -m scripts.eval_val run  --out DIR RUN_DIR [RUN_DIR ...] [--workers 6]
  python -m scripts.eval_val stat --out DIR [--base SHORTEST_FINISH] [--cap 5.0] [--boot 10000]

`run` writes DIR/episodes.csv (one row per policy x pair, all scalar episode metrics) and is resumable: policies
already present are skipped. It evaluates the checkpoint recorded as best_checkpoint in each train.json (chosen on
selection-v1), the two Java-parity heuristics, and nothing from final-holdout-v1. VAL is report-only.
`stat` writes DIR/summary.json and DIR/summary.md: per group (algorithm) seed mean+-sd, and paired differences to a
baseline with two bootstraps: over pairs, and over the 5 layouts (the 150 pairs are not independent: 30 per layout).
Group effect = mean over seeds of each pair's value, so the unit of resampling is the scenario, not the seed.
"""
import argparse
import csv
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from drl.mec_env import MecEnv, deadline_energy, shortest_finish
from drl.mec_rl import VAL, env_kwargs, run_episode

HEURISTICS = {"SHORTEST_FINISH": shortest_finish, "DEADLINE_ENERGY": deadline_energy}
_ENV, _CHOOSERS = None, {}


def _init():
    global _ENV
    _ENV = MecEnv(**env_kwargs())


def _chooser(spec):
    key = spec["name"]
    if key not in _CHOOSERS:
        if spec["kind"] == "heuristic":
            fn = HEURISTICS[spec["run"]]
            _CHOOSERS[key] = lambda obs, info, env: fn(info)
        elif spec["kind"] == "evo":
            from drl.mec_evo import chooser, load_best
            log, theta = load_best(spec["run"])
            _CHOOSERS[key] = chooser(log["args"]["policy"], theta)
        else:
            from stable_baselines3 import DQN
            from drl.mec_rl import policy_chooser
            log = json.loads((Path(spec["run"]) / "train.json").read_text(encoding="utf-8"))
            _CHOOSERS[key] = policy_chooser(DQN.load(Path(spec["run"]) / log["best_checkpoint"], device="cpu"))
    return _CHOOSERS[key]


def _job(job):
    spec, layout, task = job
    m = run_episode(_ENV, _chooser(spec), layout, task)["metrics"]
    scalar = {k: v for k, v in m.items() if isinstance(v, (int, float, bool))}
    return dict(policy=spec["name"], group=spec["group"], seed=spec["seed"], layout=layout, task=task, **scalar)


def specs_for(runs):
    specs = [dict(name=f"{h}+EDF", kind="heuristic", run=h, group=h, seed=-1) for h in HEURISTICS]
    for r in runs:
        log = json.loads((Path(r) / "train.json").read_text(encoding="utf-8"))
        if "finished" not in log:
            print("skip unfinished", r, flush=True)
            continue
        if log.get("method") == "ALE2021_E2E_DQN_ADAPTED":
            specs.append(dict(name=Path(r).name, kind="ale", run=str(r), group="ale-dqn", seed=log["args"]["seed"]))
        else:
            specs.append(dict(name=Path(r).name, kind="evo", run=str(r), group=log["args"]["algo"],
                              seed=log["args"]["seed"]))
    return specs


def run(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "episodes.csv"
    rows = []
    if path.exists():
        with open(path, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    done = {r["policy"] for r in rows}
    todo = [s for s in specs_for(a.runs) if s["name"] not in done]
    print(f"{len(todo)} policies to evaluate on {len(VAL)} VAL pairs ({len(done)} already done)", flush=True)
    if not todo:
        return
    jobs = [(s, l, t) for s in todo for l, t in VAL]
    with ProcessPoolExecutor(max_workers=a.workers, initializer=_init) as pool:
        new = list(pool.map(_job, jobs, chunksize=5))
    rows = [dict(r) for r in rows] + new
    header = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print("wrote", path, len(rows), "rows", flush=True)


def _load(out):
    with open(Path(out) / "episodes.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in ("layout", "task", "seed"):
            r[k] = int(r[k])
        for k in r:
            if k not in ("policy", "group", "layout", "task", "seed"):
                r[k] = float(r[k]) if r[k] not in ("", "nan") else math.nan
    return rows


def _per_pair(rows, group):
    """{(layout, task): (dvr, j_per_offered)} averaged over the group's seeds."""
    acc = {}
    for r in rows:
        if r["group"] == group:
            acc.setdefault((r["layout"], r["task"]), []).append((r["dvr"], r["marginal_j"] / r["offered"]))
    return {k: np.mean(v, axis=0) for k, v in acc.items()}


def _boot(delta, layouts, n, rng):
    """95% CI of the mean of delta, resampling pairs and resampling layouts (clusters)."""
    pair = [delta[rng.integers(0, len(delta), len(delta))].mean() for _ in range(n)]
    ul = np.unique(layouts)
    cluster = []
    for _ in range(n):
        pick = rng.choice(ul, len(ul))
        cluster.append(np.concatenate([delta[layouts == l] for l in pick]).mean())
    q = lambda x: [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]
    return q(pair), q(cluster)


def stat(a):
    rows = _load(a.out)
    rng = np.random.default_rng(0)
    groups = list(dict.fromkeys(r["group"] for r in rows))
    pairs = sorted({(r["layout"], r["task"]) for r in rows})
    layouts = np.array([l for l, _ in pairs])
    base = _per_pair(rows, a.base)
    out = []
    for g in groups:
        runs = {}
        for r in rows:
            if r["group"] == g:
                runs.setdefault(r["policy"], []).append(r)
        per_run = [(100 * np.mean([x["dvr"] for x in v]),
                    sum(x["marginal_j"] for x in v) / sum(x["offered"] for x in v),
                    sum(x["marginal_j"] for x in v) / max(sum(x["on_time"] for x in v), 1)) for v in runs.values()]
        arr = np.array(per_run)
        pp = _per_pair(rows, g)
        entry = dict(group=g, runs=len(runs),
                     dvr_pct=[float(arr[:, 0].mean()), float(arr[:, 0].std(ddof=1)) if len(arr) > 1 else 0.0],
                     j_per_offered=[float(arr[:, 1].mean()), float(arr[:, 1].std(ddof=1)) if len(arr) > 1 else 0.0],
                     j_per_on_time=float(arr[:, 2].mean()),
                     runs_over_cap=int((arr[:, 0] > a.cap).sum()))
        if g != a.base:
            dj = np.array([pp[k][1] - base[k][1] for k in pairs])
            dd = np.array([100 * (pp[k][0] - base[k][0]) for k in pairs])
            entry["dJ_vs_base"] = dict(mean=float(dj.mean()), ci_pairs_cluster=_boot(dj, layouts, a.boot, rng),
                                       per_layout=[float(dj[layouts == l].mean()) for l in np.unique(layouts)])
            entry["dDVR_pp_vs_base"] = dict(mean=float(dd.mean()), ci_pairs_cluster=_boot(dd, layouts, a.boot, rng))
        out.append(entry)
    secondary = []
    for g in groups:
        rs = [r for r in rows if r["group"] == g]
        n_run = len({r["policy"] for r in rs})
        mean = lambda k: float(np.nanmean([r[k] for r in rs]))
        secondary.append(dict(
            group=g, latency_mean_s=mean("latency_mean_s"), latency_p95_s_mean_of_episodes=mean("latency_p95_s"),
            total_j_per_on_time=sum(r["total_j"] for r in rs) / sum(r["on_time"] for r in rs),
            marginal_j_per_on_time=sum(r["marginal_j"] for r in rs) / sum(r["on_time"] for r in rs),
            offload_ratio=mean("offload_ratio"),
            dvr_pct_by_class={c: 100 * mean(f"dvr_{c}") for c in ("DETECT", "SEGMENT", "MAP")},
            uav_death_episodes_per_run=sum(r["uav_death_observed"] for r in rs) / n_run))
    out_dir = Path(a.out)
    (out_dir / "summary.json").write_text(json.dumps(dict(base=a.base, pairs=len(pairs), cap_pct=a.cap, groups=out, secondary=secondary),
                                                     indent=2), encoding="utf-8")
    lines = [f"VAL, {len(pairs)} pairs; baseline {a.base}+EDF; dJ = group - baseline (J/offered, negative is better); "
             "CI = [pairs bootstrap | layout-cluster bootstrap]", "",
             "| group | runs | DVR % (mean ± sd over seeds) | J/offered (mean ± sd) | runs DVR>cap | dJ vs base [CI pairs] [CI layouts] | dDVR pp |",
             "|---|---|---|---|---|---|---|"]
    for e in out:
        d, dv = e.get("dJ_vs_base"), e.get("dDVR_pp_vs_base")
        cj = (f"{d['mean']:+.3f} {np.round(d['ci_pairs_cluster'][0], 3).tolist()} {np.round(d['ci_pairs_cluster'][1], 3).tolist()}"
              if d else "-")
        ddvr = f"{dv['mean']:+.2f}" if dv else "-"
        lines.append(f"| {e['group']} | {e['runs']} | {e['dvr_pct'][0]:.2f} ± {e['dvr_pct'][1]:.2f} | "
                     f"{e['j_per_offered'][0]:.3f} ± {e['j_per_offered'][1]:.3f} | {e['runs_over_cap']} | {cj} | {ddvr} |")
    lines += ["", "Chỉ số phụ (trung bình trên các seed; P95 là trung bình của P95 từng episode, không phải P95 gộp):", "",
              "| group | latency TB (s) | latency P95 (s) | J toàn hệ thống / tác vụ đúng hạn | J biên / tác vụ đúng hạn | tỷ lệ gửi UAV | DVR DETECT / SEGMENT / MAP (%) | episode UAV chết |",
              "|---|---|---|---|---|---|---|---|"]
    for e in secondary:
        c = e["dvr_pct_by_class"]
        lines.append(f"| {e['group']} | {e['latency_mean_s']:.2f} | {e['latency_p95_s_mean_of_episodes']:.2f} | "
                     f"{e['total_j_per_on_time']:.2f} | {e['marginal_j_per_on_time']:.2f} | {e['offload_ratio']:.3f} | "
                     f"{c['DETECT']:.2f} / {c['SEGMENT']:.2f} / {c['MAP']:.2f} | {e['uav_death_episodes_per_run']:.1f} |")
    (out_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--out", required=True)
    r.add_argument("--workers", type=int, default=6)
    r.add_argument("runs", nargs="+")
    s = sub.add_parser("stat")
    s.add_argument("--out", required=True)
    s.add_argument("--base", default="SHORTEST_FINISH")
    s.add_argument("--cap", type=float, default=5.0)
    s.add_argument("--boot", type=int, default=10000)
    a = p.parse_args()
    {"run": run, "stat": stat}[a.cmd](a)


if __name__ == "__main__":
    main()
