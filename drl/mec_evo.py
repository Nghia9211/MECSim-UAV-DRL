"""Evolutionary policy search for per-task offloading on v2.1-main. No RL.

  python -m drl.mec_evo train    --out DIR --algo cmaes|ga|de --policy linear|linear-reduced|mlp8 --seed S [--workers W]
  python -m drl.mec_evo select   --runs DIR [DIR ...] --out FILE.json
  python -m drl.mec_evo evaluate --runs DIR [DIR ...] --out RUN_DIR [--variant e0-pre-circle] [--with-baselines H4_RUN]

Same decision problem, observation (19 features), scheduler (EDF with preemption), seed partitions and checkpoint rule
as H5 (drl/mec_rl.py); only the optimiser differs. A policy is a deterministic score s(x); UAV iff s(x) > 0 and the UAV
is alive. Both policy classes start exactly at SHORTEST_FINISH (s = local_finish - uav_finish), the analogue of the
behaviour-cloning warm start of H5.
H6 keeps its registered deadline-only objective. Its energy-aware successor can instead minimise marginal joules per
offered task subject to a fixed DVR cap. All candidates of one generation share the same training episodes (common
random numbers), drawn afresh every generation. Every run gets the same budget in training episodes.
"""
import argparse
import atexit
import hashlib
import json
import math
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .mec_env import FEATURES, FLIGHT_FEATURES, MecEnv
from .mec_partitions import load_ready_partition
from .mec_rl import (CLASSES, TRAIN_LAYOUTS, TRAIN_TASKS, SELECT, SELECT_SUBSET, VAL, env_kwargs, run_episode, score,
                     write_evaluation)

N = len(FEATURES)
LOCAL_FINISH, UAV_FINISH, UAV_ALIVE = (FEATURES.index(f) for f in ("local_finish", "uav_finish", "uav_alive"))
PRIORITY, CLASS0, CLASS1, CLASS2 = (FEATURES.index(f) for f in ("priority", "class0", "class1", "class2"))
REDUCED_FEATURES = tuple(f for f in FEATURES if f not in ("priority", "class2", "uav_alive"))
REDUCED_INDICES = [FEATURES.index(f) for f in REDUCED_FEATURES]
HIDDEN = 8
SIZES = {"linear": N + 1, "linear-reduced": len(REDUCED_FEATURES) + 1, "mlp8": N * HIDDEN + HIDDEN + HIDDEN + 1}
FLIGHT_PARAMS = 2 * (len(FLIGHT_FEATURES) + 1)
FLIGHT_POLICIES = ("steered-offload", "flight-linear", "joint-linear")
POLICY_SIZES = SIZES | {"steered-offload": N + 1, "flight-linear": FLIGHT_PARAMS,
                       "joint-linear": N + 1 + FLIGHT_PARAMS}
OBJECTIVES = ("dvr", "energy-constrained", "total-energy-constrained", "class-capped")
RNG_PROTOCOL = "split-v1"
OPTIMIZER_STREAM = 0x4F5054  # ASCII OPT
SCENARIO_STREAM = 0x53434E  # ASCII SCN


def split_rngs(seed):
    """Independent deterministic streams: optimizer consumption can never move the scenario stream."""
    if seed < 0:
        raise ValueError("seed must be nonnegative")
    optimizer = np.random.default_rng(np.random.SeedSequence([seed, OPTIMIZER_STREAM]))
    scenario = np.random.default_rng(np.random.SeedSequence([seed, SCENARIO_STREAM]))
    return optimizer, scenario


def training_schedule(seed, generations, episodes):
    """Fixed common-random-number schedule shared by all algorithms for a training seed."""
    if generations < 0 or episodes <= 0:
        raise ValueError("generations must be nonnegative and episodes must be positive")
    _, rng = split_rngs(seed)
    return [[(int(rng.integers(*TRAIN_LAYOUTS)), int(rng.integers(*TRAIN_TASKS)))
             for _ in range(episodes)] for _ in range(generations)]


def schedule_hash(schedule):
    canonical = json.dumps(schedule, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hashlib.sha256(canonical).hexdigest()


def class_excess(metrics, class_caps):
    """Sum over task classes of max(0, class DVR - class cap): 0 means every class cap is met."""
    if class_caps is None or len(class_caps) != len(CLASSES):
        raise ValueError("class-capped objective needs one cap per class (DETECT, SEGMENT, MAP)")
    return sum(max(0.0, metrics["class_dvr"][c] - cap) for c, cap in zip(CLASSES, class_caps)
               if metrics["class_offered"][c] > 0)


def objective_key(metrics, objective="dvr", dvr_cap=0.05, class_caps=None):
    """Lexicographic minimisation key; energy uses all offered tasks to avoid survivor bias."""
    if objective == "dvr":
        return round(metrics["dvr"], 12), metrics["j_per_on_time"]
    if objective not in OBJECTIVES:
        raise ValueError(f"unknown objective: {objective}")
    if objective == "class-capped":
        excess = class_excess(metrics, class_caps)
        return int(excess > 1e-12), round(excess, 12), metrics["j_per_offered"], metrics["dvr"]
    violation = max(0.0, metrics["dvr"] - dvr_cap)
    energy_metric = "total_j_per_offered" if objective == "total-energy-constrained" else "j_per_offered"
    return int(violation > 1e-12), round(violation, 12), metrics[energy_metric], metrics["dvr"]


def objective_scores(fitness, objective="dvr", dvr_cap=0.05, class_caps=None):
    """Convert lexicographic keys to stable ranks accepted by CMA-ES, GA and DE."""
    if objective == "dvr":
        return [float(item[0]) for item in fitness]  # exact registered H6 behaviour
    keys = [objective_key(item[2], objective, dvr_cap, class_caps) for item in fitness]
    order = sorted(range(len(keys)), key=lambda i: (keys[i], i))
    scores = [0.0] * len(keys)
    for rank, index in enumerate(order):
        scores[index] = float(rank)
    return scores


# ---------- policies ----------
def reduce_linear_weights(full):
    """Fold the v2.1 three-class priority encoding and live-UAV guard into a linear policy."""
    full = np.asarray(full, dtype=np.float64)
    if full.shape != (N + 1,):
        raise ValueError(f"expected {N + 1} full linear parameters")
    reduced = full[REDUCED_INDICES + [N]].copy()
    # MAP (class2, priority 1/3) is the reference; alive is always 1 when the score is used.
    reduced[REDUCED_INDICES.index(CLASS0)] += 2 * full[PRIORITY] / 3 - full[CLASS2]
    reduced[REDUCED_INDICES.index(CLASS1)] += full[PRIORITY] / 3 - full[CLASS2]
    reduced[-1] += full[CLASS2] + full[PRIORITY] / 3 + full[UAV_ALIVE]
    return reduced


def initial_theta(policy):
    """Parameters that reproduce SHORTEST_FINISH: UAV iff local_finish > uav_finish."""
    if policy == "linear-reduced":
        return reduce_linear_weights(initial_theta("linear"))
    th = np.zeros(POLICY_SIZES[policy])
    if policy in ("linear", "steered-offload", "joint-linear"):
        th[LOCAL_FINISH], th[UAV_FINISH] = 1.0, -1.0
    elif policy == "mlp8":  # hidden unit 0 reproduces the sign of local_finish - uav_finish
        W1 = th[:N * HIDDEN].reshape(HIDDEN, N)
        W1[0, LOCAL_FINISH], W1[0, UAV_FINISH] = 0.5, -0.5
        th[N * HIDDEN + HIDDEN] = 1.0  # first output weight w2[0]
    return th


def score_fn(policy, theta):
    theta = np.asarray(theta, dtype=np.float64)
    if policy == "linear":
        w, b = theta[:N], theta[N]
        return lambda x: float(x @ w + b)
    if policy == "linear-reduced":
        w, b = theta[:-1], theta[-1]
        return lambda x: float(x[REDUCED_INDICES] @ w + b)
    W1 = theta[:N * HIDDEN].reshape(HIDDEN, N)
    b1 = theta[N * HIDDEN:N * HIDDEN + HIDDEN]
    w2 = theta[N * HIDDEN + HIDDEN:N * HIDDEN + 2 * HIDDEN]
    b2 = theta[-1]
    return lambda x: float(np.tanh(W1 @ x + b1) @ w2 + b2)


def chooser(policy, theta):
    if policy in FLIGHT_POLICIES:
        offload_weights = initial_theta("linear") if policy == "flight-linear" else theta[:N + 1]
        offload = chooser("linear", offload_weights)
        if policy == "steered-offload":
            return lambda obs, info, env: 0 if info["decision_kind"] == "flight" else offload(obs, info, env)
        flight_weights = np.asarray(theta[-FLIGHT_PARAMS:]).reshape(2, len(FLIGHT_FEATURES) + 1)

        def choose_joint(obs, info, env):
            if info["decision_kind"] == "offload":
                return offload(obs, info, env)
            scores = flight_weights[:, :-1] @ obs[:len(FLIGHT_FEATURES)] + flight_weights[:, -1]
            return int(np.argmax([0.0, *scores]))

        return choose_joint
    s = score_fn(policy, theta)

    def choose(obs, info, env):
        if obs[UAV_ALIVE] < 0.5:
            return 0
        return 1 if s(np.asarray(obs, dtype=np.float64)) > 0 else 0
    return choose


# ---------- parallel episode evaluation ----------
_ENV = None


def _init_worker(model_patch):
    global _ENV
    kwargs = env_kwargs()
    if model_patch is not None:
        kwargs["model"] = kwargs["model"] | model_patch
    _ENV = MecEnv(**kwargs, flight_control=model_patch is not None)
    atexit.register(_ENV.close)


def _episode(job):
    policy, theta, layout, task = job
    return run_episode(_ENV, chooser(policy, theta), layout, task)["metrics"]


class Evaluator:
    def __init__(self, workers, model_patch=None):
        self.flight_control = model_patch is not None
        self.pool = ProcessPoolExecutor(max_workers=workers, initializer=_init_worker, initargs=(model_patch,))

    def fitness(self, policy, thetas, pairs):
        """Per candidate: (mean episode DVR, pooled marginal J per on-time task) on the given episodes."""
        jobs = [(policy, np.asarray(t), l, s) for t in thetas for l, s in pairs]
        metrics = list(self.pool.map(_episode, jobs, chunksize=4))
        out, k = [], len(pairs)
        for i in range(len(thetas)):
            candidate_metrics = metrics[i * k:(i + 1) * k]
            sc = score([dict(metrics=m) for m in candidate_metrics])
            if self.flight_control:
                sc["total_j_per_offered"] = sum(m["total_j"] for m in candidate_metrics) / sc["offered"]
            out.append((sc["dvr"], sc["j_per_on_time"], sc))
        return out

    def close(self):
        self.pool.shutdown()


# ---------- optimisers: ask() -> candidates, tell(fitness list), current() -> candidate to validate ----------
class CmaEs:
    def __init__(self, theta0, rng, popsize, sigma0):
        import cma
        self.es = cma.CMAEvolutionStrategy(theta0, sigma0, dict(popsize=popsize, seed=int(rng.integers(1, 2**31 - 1)),
                                                                 verbose=-9, CMA_diagonal=len(theta0) > 100))
        self.X = None

    def ask(self):
        self.X = self.es.ask()
        return self.X

    def tell(self, f):
        self.es.tell(self.X, list(f))

    def current(self):
        return np.array(self.es.mean)

    def state(self):
        return dict(sigma=float(self.es.sigma))


class Ga:
    """Real-coded GA: elitism 2, tournament 3, uniform crossover (p 0.9), Gaussian mutation (rate 1/n, scale 0.1).
    The whole population, elites included, is re-scored on each generation's episodes."""

    def __init__(self, theta0, rng, popsize, sigma0, elite=2):
        self.rng, self.n, self.elite = rng, len(theta0), elite
        self.pop = [theta0.copy()] + [theta0 + sigma0 * rng.standard_normal(self.n) for _ in range(popsize - 1)]
        self.f = None

    def ask(self):
        if self.f is None:
            return self.pop
        order = np.argsort(self.f, kind="stable")
        new = [self.pop[i].copy() for i in order[:self.elite]]
        while len(new) < len(self.pop):
            p1, p2 = self._tournament(), self._tournament()
            child = np.where(self.rng.random(self.n) < 0.5, p1, p2) if self.rng.random() < 0.9 else p1.copy()
            mask = self.rng.random(self.n) < max(1.0 / self.n, 0.05)
            child = child + mask * 0.1 * self.rng.standard_normal(self.n)
            new.append(child)
        self.pop = new
        return self.pop

    def _tournament(self, k=3):
        idx = self.rng.integers(0, len(self.pop), size=k)
        return self.pop[min(idx, key=lambda i: self.f[i])]

    def tell(self, f):
        self.f = list(f)

    def current(self):
        return self.pop[int(np.argmin(self.f))].copy()

    def state(self):
        return {}


class De:
    """DE/rand/1/bin, F 0.5, CR 0.9. Each generation scores targets and trials on the same episodes, so a trial
    replaces its target on a paired comparison (2 x popsize candidates per generation)."""

    def __init__(self, theta0, rng, popsize, sigma0, F=0.5, CR=0.9):
        self.rng, self.n, self.F, self.CR = rng, len(theta0), F, CR
        self.pop = [theta0.copy()] + [theta0 + sigma0 * rng.standard_normal(self.n) for _ in range(popsize - 1)]
        self.f, self.trials = None, None

    def ask(self):
        P = len(self.pop)
        self.trials = []
        for i in range(P):
            a, b, c = self.rng.choice([j for j in range(P) if j != i], size=3, replace=False)
            mutant = self.pop[a] + self.F * (self.pop[b] - self.pop[c])
            cross = self.rng.random(self.n) < self.CR
            cross[self.rng.integers(self.n)] = True
            self.trials.append(np.where(cross, mutant, self.pop[i]))
        return self.pop + self.trials

    def tell(self, f):
        P = len(self.pop)
        ft, fx = f[:P], f[P:]
        self.f = []
        for i in range(P):
            if fx[i] <= ft[i]:
                self.pop[i] = self.trials[i]
                self.f.append(fx[i])
            else:
                self.f.append(ft[i])

    def current(self):
        return self.pop[int(np.argmin(self.f))].copy()

    def state(self):
        return {}


ALGOS = {"cmaes": CmaEs, "ga": Ga, "de": De}


# ---------- train / select / evaluate ----------
def train(a):
    model_patch, validation = None, SELECT_SUBSET
    if a.policy in FLIGHT_POLICIES:
        config = json.loads(Path(a.flight_config).read_text(encoding="utf-8"))
        model_patch = config["model"]
        validation = [tuple(pair) for pair in config["checkpoint_pairs"]]
        if not validation or model_patch["trajectory"]["type"] != "STEERED":
            raise ValueError("flight config requires a STEERED model and checkpoint pairs")
        if a.budget > config["max_training_episodes_per_run"]:
            raise ValueError("training budget exceeds the registered flight pilot limit")
        if min(a.budget, a.popsize, a.episodes) <= 0 or a.budget % (a.popsize * a.episodes):
            raise ValueError("flight pilot needs a positive budget divisible by population times episodes")
    class_caps = parse_class_caps(a.class_caps) if a.objective == "class-capped" else None
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    rng, _ = split_rngs(a.seed)
    theta0 = initial_theta(a.policy)
    opt = ALGOS[a.algo](theta0, rng, a.popsize, a.sigma0)
    ev = Evaluator(a.workers, model_patch)
    max_generations = math.ceil(a.budget / (a.popsize * a.episodes))
    schedule = training_schedule(a.seed, max_generations, a.episodes)
    schedule_record = dict(protocol=RNG_PROTOCOL, seed=a.seed, generations=max_generations,
                           episodes_per_generation=a.episodes, sha256=schedule_hash(schedule), pairs=schedule)
    (out / "training-schedule.json").write_text(json.dumps(schedule_record, indent=2), encoding="utf-8")
    log = dict(args=vars(a), started=time.strftime("%Y-%m-%d %H:%M:%S"), params=len(theta0), validation=[],
               generations=[], rng_protocol=RNG_PROTOCOL,
               training_schedule=dict(file="training-schedule.json", sha256=schedule_record["sha256"],
                                      generations=max_generations, episodes_per_generation=a.episodes))
    best = None

    def checkpoint(theta, used):
        nonlocal best
        dvr, j, s = ev.fitness(a.policy, [theta], validation)[0]
        s["train_episodes"] = used
        log["validation"].append(s)
        if model_patch is not None and used == 0:
            log["teacher_validation"] = s.copy()
        path = out / f"ckpt-{used:08d}.npy"
        np.save(path, theta)
        key = objective_key(s, a.objective, a.dvr_cap, class_caps)
        if best is None or key < best[0]:
            best = (key, used, path)
        (out / "train.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
        rule = f"cap {100*a.dvr_cap:.2f}%" if a.objective != "dvr" else "deadline-only"
        if class_caps is not None:
            rule = "class caps " + "/".join(f"{100*c:g}" for c in class_caps) + "% excess " + \
                   f"{100*class_excess(s, class_caps):.2f}pp"
        total = f" total J/offered {s['total_j_per_offered']:.2f}" if model_patch is not None else ""
        print(f"episodes {used}: val DVR {100*dvr:.2f}% J/offered {s['j_per_offered']:.2f} "
              f"J/on {j:.2f}{total} ({rule}; teacher {100*log['teacher_validation']['dvr']:.2f}%)",
              flush=True)

    try:
        if model_patch is None:
            log["teacher_validation"] = ev_teacher(ev)
        checkpoint(theta0, 0)  # the warm start = SHORTEST_FINISH
        used, next_val, gen = 0, a.val_every, 0
        while used < a.budget:
            pairs = schedule[gen]
            X = opt.ask()
            fit = ev.fitness(a.policy, X, pairs)
            opt.tell(objective_scores(fit, a.objective, a.dvr_cap, class_caps))
            used += len(X) * len(pairs)
            gen += 1
            d = [f[0] for f in fit]
            metric = "total_j_per_offered" if a.objective == "total-energy-constrained" else "j_per_offered"
            energy = [f[2][metric] for f in fit]
            log["generations"].append(dict(gen=gen, train_episodes=used, best_dvr=float(min(d)), mean_dvr=float(np.mean(d)),
                                           best_j_per_offered=float(min(energy)), mean_j_per_offered=float(np.mean(energy)),
                                           **opt.state()))
            if used >= next_val or used >= a.budget:
                checkpoint(opt.current(), used)
                next_val += a.val_every
    finally:
        ev.close()
    log["training_schedule"]["consumed_generations"] = gen
    log["training_schedule"]["consumed_sha256"] = schedule_hash(schedule[:gen])
    log["best_train_episodes"], log["best_checkpoint"] = best[1], best[2].name
    log["training_schedule"]["consumed_generations"] = gen
    log["training_schedule"]["consumed_sha256"] = schedule_hash(schedule[:gen])
    log["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    (out / "train.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
    print("best checkpoint", best[2].name, flush=True)


def ev_teacher(ev):
    """SHORTEST_FINISH itself on the validation subset (reference line in the logs)."""
    return ev.fitness("linear", [initial_theta("linear")], SELECT_SUBSET)[0][2]


def parse_class_caps(text):
    """'0.01,0.05,0.10' -> (DETECT, SEGMENT, MAP) caps as fractions."""
    try:
        caps = tuple(float(x) for x in str(text).split(","))
    except ValueError:
        caps = ()
    if len(caps) != len(CLASSES) or not all(0 <= c <= 1 for c in caps):
        raise ValueError("--class-caps needs three fractions in [0,1]: DETECT,SEGMENT,MAP")
    return caps


def run_name(log):
    a = log["args"]
    prefix = {"energy-constrained": "EVO_EC", "class-capped": "EVO_CC"}.get(a.get("objective"), "EVO")
    return f"{prefix}_{a['algo'].upper()}_{a['policy']}_s{a['seed']}+EDF+NONE"


def load_best(run):
    log = json.loads((Path(run) / "train.json").read_text(encoding="utf-8"))
    return log, np.load(Path(run) / log["best_checkpoint"])


def select(a):
    """Full validation (150 episodes) of each run's best checkpoint, grouped by (algorithm, policy class).
    Ranking by mean DVR, then mean J; descriptive only, every finished run is evaluated."""
    from collections import defaultdict
    groups, skipped = defaultdict(list), []
    # selection-v1 for choosing configs; validation (VAL) is report-only
    pairs, full_key = (SELECT, "selection_full") if a.on == "selection" else (VAL, "validation_full")
    ev = Evaluator(a.workers)
    try:
        for run in a.runs:
            path = Path(run) / "train.json"
            log = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            if "finished" not in log:
                skipped.append(str(run)); continue
            if log["args"]["policy"] in FLIGHT_POLICIES:
                raise ValueError("steered runs require their dedicated development pilot pairs")
            if full_key not in log:
                theta = np.load(Path(run) / log["best_checkpoint"])
                log[full_key] = ev.fitness(log["args"]["policy"], [theta], pairs)[0][2]
                path.write_text(json.dumps(log, indent=2), encoding="utf-8")
            objective = log["args"].get("objective", "dvr")
            cap = float(log["args"].get("dvr_cap", 0.05))
            caps = parse_class_caps(log["args"]["class_caps"]) if objective == "class-capped" else None
            groups[(log["args"]["algo"], log["args"]["policy"], objective, cap, caps)].append(
                dict(run=str(run), **log[full_key]))
            print(run, "full %s DVR %.3f%%" % (a.on, 100 * log[full_key]["dvr"]), flush=True)
        teacher = ev.fitness("linear", [initial_theta("linear")], pairs)[0][2]
    finally:
        ev.close()
    summary = [dict(algo=k[0], policy=k[1], objective=k[2], dvr_cap=k[3], class_caps=k[4],
                    runs=[r["run"] for r in rs], seeds=len(rs),
                    mean_dvr=float(np.mean([r["dvr"] for r in rs])),
                    mean_j=float(np.mean([r["j_per_on_time"] for r in rs])),
                    mean_j_per_offered=float(np.mean([r["j_per_offered"] for r in rs])),
                    mean_class_dvr={c: float(np.mean([r["class_dvr"][c] for r in rs])) for c in CLASSES}
                    if k[2] == "class-capped" else None)
               for k, rs in groups.items()]
    def group_key(g):
        aggregate = dict(dvr=g["mean_dvr"], j_per_on_time=g["mean_j"],
                         j_per_offered=g["mean_j_per_offered"])
        if g["mean_class_dvr"] is not None:
            aggregate |= dict(class_dvr=g["mean_class_dvr"], class_offered={c: 1 for c in CLASSES})
        return objective_key(aggregate, g["objective"], g["dvr_cap"], g["class_caps"])
    summary.sort(key=group_key)
    out = dict(best=summary[0] if summary else None, groups=summary, teacher_validation_full=teacher, skipped=skipped)
    Path(a.out).write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


def evaluate(a):
    def policies():
        for run in a.runs:
            log, theta = load_best(run)
            if log["args"]["policy"] in FLIGHT_POLICIES:
                raise ValueError("steered runs require their dedicated development pilot pairs")
            yield run_name(log), chooser(log["args"]["policy"], theta)
            print("evaluated", run_name(log), flush=True)
    partition = load_ready_partition(a.partition_file)
    write_evaluation(a.out, a.variant, a.model_patch, a.with_baselines, a.runs, policies(),
                     pairs=partition["pairs"], partition=partition["name"],
                     partition_sha256=partition["sha256"], partition_file=partition["path"])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train")
    t.add_argument("--out", required=True)
    t.add_argument("--algo", choices=ALGOS, required=True)
    t.add_argument("--policy", choices=POLICY_SIZES, default="linear")
    t.add_argument("--seed", type=int, default=0)
    t.add_argument("--budget", type=int, default=57_600, help="training episodes per run")
    t.add_argument("--episodes", type=int, default=16, help="training episodes per candidate per generation")
    t.add_argument("--popsize", type=int, default=24)
    t.add_argument("--sigma0", type=float, default=0.2)
    t.add_argument("--objective", choices=OBJECTIVES, default="dvr")
    t.add_argument("--class-caps", default=None,
                   help="DETECT,SEGMENT,MAP caps as fractions; required by --objective class-capped")
    t.add_argument("--dvr-cap", type=float, default=0.05,
                   help="energy-constrained service cap; experimental non-inferiority threshold, not a real SLA")
    t.add_argument("--val-every", type=int, default=3_840, help="training episodes between validation checkpoints")
    t.add_argument("--workers", type=int, default=6)
    t.add_argument("--flight-config", help="registered STEERED pilot configuration")
    s = sub.add_parser("select")
    s.add_argument("--runs", nargs="+", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--workers", type=int, default=6)
    s.add_argument("--on", choices=("selection", "validation"), default="selection",
                   help="selection-v1 ranks configs; validation reports the frozen choice")
    e = sub.add_parser("evaluate")
    e.add_argument("--runs", nargs="+", required=True)
    e.add_argument("--out", required=True)
    e.add_argument("--variant", default="e0-pre-circle")
    e.add_argument("--with-baselines")
    e.add_argument("--model-patch")
    e.add_argument("--partition-file", default="experiments/final-holdout-v1.json",
                   help="READY frozen partition manifest; the default final holdout is currently SEALED")
    a = p.parse_args()
    if a.cmd == "train" and not 0 <= a.dvr_cap <= 1:
        p.error("--dvr-cap must be in [0, 1]")
    if a.cmd == "train" and a.objective == "class-capped":
        try:
            parse_class_caps(a.class_caps)
        except ValueError as error:
            p.error(str(error))
    if a.cmd == "train" and (a.policy in FLIGHT_POLICIES or a.flight_config or a.objective == "total-energy-constrained"):
        if a.policy not in FLIGHT_POLICIES or not a.flight_config or a.algo != "cmaes" or a.objective != "total-energy-constrained":
            p.error("steered pilot requires a flight policy, --flight-config, CMA-ES and total-energy-constrained")
    {"train": train, "select": select, "evaluate": evaluate}[a.cmd](a)


if __name__ == "__main__":
    main()
