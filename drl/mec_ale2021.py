"""Adapt Ale et al. (2021) E2E-DQN to the v2 LOCAL/UAV decision boundary.

This is an adapted published-method comparator, not a reproduction of the paper's multi-server and CPU-frequency
controller.  The simulator keeps EDF, CPU frequencies, trajectory, and admission fixed; DQN chooses LOCAL or UAV
for each arriving task from the same 19 causal features used by all learned v2 policies.

  python -m drl.mec_ale2021 train --out DIR --seed 0 [--steps 1000000]
  python -m drl.mec_ale2021 evaluate --runs DIR [DIR ...] --out EVAL_DIR --with-baselines H4_DIR
"""
import argparse
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np
import torch
from stable_baselines3 import DQN

from .mec_env import MecEnv, deadline_energy, shortest_finish
from .mec_evo import parse_class_caps
from .mec_partitions import load_ready_partition
from .mec_rl import SELECT_SUBSET, VAL, env_kwargs, evaluate_on, policy_chooser, train_env_class, write_evaluation

SOURCE = "https://arxiv.org/abs/2103.07811"
NET_ARCH = [256, 512, 512, 512, 256]


def paper_options():
    """Parameters stated by the paper; remaining SB3 controls are registered adaptation assumptions."""
    return dict(learning_rate=5e-4, batch_size=256, gamma=0.9, policy_kwargs=dict(net_arch=list(NET_ARCH)))


CLASS_SHARES = {"DETECT": 0.40, "SEGMENT": 0.45, "MAP": 0.15}  # docs/v2/MODEL.md section 4


def class_weights(class_caps):
    """Priority-aware variant: weight_c proportional to 1/cap_c, normalised so the share-weighted mean weight is 1."""
    caps = parse_class_caps(class_caps)
    inverse = {c: 1.0 / cap for c, cap in zip(CLASS_SHARES, caps)}
    norm = sum(CLASS_SHARES[c] * inverse[c] for c in CLASS_SHARES)
    return {c: inverse[c] / norm for c in CLASS_SHARES}


def objective(metrics, eta, energy_scale_j, weights=None):
    """Validation-only aggregate analogue of the registered paper-shaped step reward (higher is better)."""
    completion = metrics["on_time"] / metrics["offered"] if metrics["offered"] else 0.0
    if weights is not None:  # class-weighted on-time fraction, the analogue of the weighted step reward
        completion = sum(weights[c] * metrics["class_offered"][c] * (1 - metrics["class_dvr"][c])
                         for c in weights if metrics["class_offered"][c]) / metrics["offered"]
    return (1 - eta) * completion - eta * math.log2(1 + metrics["j_per_offered"] / energy_scale_j)


def train(a):
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    torch.manual_seed(a.seed)
    np.random.seed(a.seed)
    torch.set_num_threads(1)
    weights = class_weights(a.class_caps) if a.class_caps else None
    env = train_env_class()(reward_mode="ale2021", reward_eta=a.eta, reward_energy_scale_j=a.energy_scale_j,
                            reward_class_weights=weights, **env_kwargs())
    env.reset(seed=a.seed)
    options = paper_options()
    model = DQN("MlpPolicy", env, seed=a.seed, device="cpu", verbose=0, **options,
                buffer_size=a.buffer_size, learning_starts=a.learning_starts,
                target_update_interval=a.target_update_interval,
                exploration_initial_eps=1.0, exploration_final_eps=a.final_epsilon,
                exploration_fraction=a.exploration_fraction, train_freq=4, gradient_steps=1)
    log = dict(
        method="ALE2021_E2E_DQN_ADAPTED",
        source=SOURCE,
        status="adapted comparator; not an original-paper reproduction",
        args=vars(a),
        paper_parameters=dict(network=NET_ARCH, batch_size=256, learning_rate=5e-4, gamma=0.9),
        adaptation=dict(action="LOCAL/UAV only", observation="shared 19-feature causal view",
                        fixed_controls="EDF, CPU frequencies, admission, and UAV trajectory",
                        reward="(1-eta)*F - eta*log2(1+E/energy_scale); C omitted for fixed workload horizon"
                               + ("; F scaled by class weight (priority-aware variant)" if weights else ""),
                        class_weights=weights),
        assumptions=dict(buffer_size=a.buffer_size, learning_starts=a.learning_starts,
                         target_update_interval=a.target_update_interval,
                         exploration_fraction=a.exploration_fraction, final_epsilon=a.final_epsilon),
        started=time.strftime("%Y-%m-%d %H:%M:%S"), validation=[])
    best = None

    def checkpoint(step):
        nonlocal best
        metrics = evaluate_on(model, SELECT_SUBSET)
        value = objective(metrics, a.eta, a.energy_scale_j, weights)
        record = dict(step=step, objective=value, **metrics)
        log["validation"].append(record)
        path = out / f"ckpt-{step:08d}.zip"
        model.save(path)
        if best is None or value > best[0]:
            best = (value, step, path)
        (out / "train.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
        print(f"step {step}: objective {value:.6f}, DVR {100*metrics['dvr']:.3f}%, "
              f"J/offered {metrics['j_per_offered']:.3f}", flush=True)

    checkpoint(0)
    done = 0
    while done < a.steps:
        chunk = min(a.eval_every, a.steps - done)
        model.learn(total_timesteps=chunk, reset_num_timesteps=False)
        done += chunk
        checkpoint(done)
    env.close()
    log["best_step"], log["best_checkpoint"], log["best_validation_objective"] = best[1], best[2].name, best[0]
    log["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    (out / "train.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
    print("best checkpoint", best[2].name, flush=True)


def evaluate(a):
    def policies():
        for run in a.runs:
            log = json.loads((Path(run) / "train.json").read_text(encoding="utf-8"))
            if log.get("method") != "ALE2021_E2E_DQN_ADAPTED" or "finished" not in log:
                raise SystemExit(f"not a finished Ale-2021 adapted run: {run}")
            name = f"ALE2021_DQN_ADAPTED_eta{log['args']['eta']:g}_s{log['args']['seed']}+EDF+NONE"
            yield name, policy_chooser(DQN.load(Path(run) / log["best_checkpoint"], device="cpu"))
    partition = load_ready_partition(a.partition_file)
    write_evaluation(a.out, a.variant, a.model_patch, a.with_baselines, a.runs, policies(),
                     pairs=partition["pairs"], partition=partition["name"],
                     partition_sha256=partition["sha256"], partition_file=partition["path"])


def validation_pair_hash(pairs=VAL):
    canonical = json.dumps(list(pairs), separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hashlib.sha256(canonical).hexdigest()


def validate(a):
    """Report frozen checkpoints on development validation only; never open final holdout."""
    out = Path(a.out).resolve()
    if out.exists():
        raise SystemExit(f"validation output already exists: {out}")
    runs = []
    for run_name in a.runs:
        run = Path(run_name)
        log = json.loads((run / "train.json").read_text(encoding="utf-8"))
        if log.get("method") != "ALE2021_E2E_DQN_ADAPTED" or "finished" not in log:
            raise SystemExit(f"not a finished Ale-2021 adapted run: {run}")
        model = DQN.load(run / log["best_checkpoint"], device="cpu")
        runs.append(dict(run=str(run), seed=log["args"]["seed"],
                         checkpoint=log["best_checkpoint"], **evaluate_on(model, VAL)))
    report = dict(
        method="ALE2021_E2E_DQN_ADAPTED",
        purpose="development validation; checkpoints selected on selection-v1 subset",
        partition="development-validation-v1",
        pairs=len(VAL),
        pair_sha256=validation_pair_hash(),
        baselines={
            "SHORTEST_FINISH+EDF+NONE": evaluate_on(lambda _o, info, _e: shortest_finish(info), VAL),
            "DEADLINE_ENERGY+EDF+NONE": evaluate_on(lambda _o, info, _e: deadline_energy(info), VAL),
        },
        runs=runs,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)


def smoke(a):
    """Write one traced development episode for end-to-end verifier evidence; never an evaluation result."""
    run = Path(a.run)
    log = json.loads((run / "train.json").read_text(encoding="utf-8"))
    if log.get("method") != "ALE2021_E2E_DQN_ADAPTED" or "finished" not in log:
        raise SystemExit(f"not a finished Ale-2021 adapted run: {run}")
    model = DQN.load(run / log["best_checkpoint"], device="cpu")
    name = f"ALE2021_DQN_ADAPTED_eta{log['args']['eta']:g}_s{log['args']['seed']}+EDF+NONE"
    write_evaluation(a.out, "smoke", None, None, [a.run], [(name, policy_chooser(model))],
                     pairs=[(a.layout, a.task)], partition="development-smoke")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train")
    t.add_argument("--out", required=True)
    t.add_argument("--seed", type=int, default=0)
    t.add_argument("--steps", type=int, default=1_000_000)
    t.add_argument("--eval-every", type=int, default=100_000)
    t.add_argument("--class-caps", default=None,
                   help="DETECT,SEGMENT,MAP caps; enables the priority-aware reward variant (weights ~ 1/cap)")
    t.add_argument("--eta", type=float, default=0.5)
    t.add_argument("--energy-scale-j", type=float, default=100.0)
    t.add_argument("--buffer-size", type=int, default=100_000)
    t.add_argument("--learning-starts", type=int, default=1_000)
    t.add_argument("--target-update-interval", type=int, default=1_000)
    t.add_argument("--exploration-fraction", type=float, default=0.3)
    t.add_argument("--final-epsilon", type=float, default=0.05)
    e = sub.add_parser("evaluate")
    e.add_argument("--runs", nargs="+", required=True)
    e.add_argument("--out", required=True)
    e.add_argument("--variant", default="e0-pre-circle")
    e.add_argument("--with-baselines")
    e.add_argument("--model-patch")
    e.add_argument("--partition-file", default="experiments/final-holdout-v1.json",
                   help="READY frozen partition manifest; the default final holdout is currently SEALED")
    v = sub.add_parser("validate")
    v.add_argument("--runs", nargs="+", required=True)
    v.add_argument("--out", required=True)
    s = sub.add_parser("smoke")
    s.add_argument("--run", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--layout", type=int, default=50)
    s.add_argument("--task", type=int, default=500)
    a = p.parse_args()
    {"train": train, "validate": validate, "evaluate": evaluate, "smoke": smoke}[a.cmd](a)


if __name__ == "__main__":
    main()
