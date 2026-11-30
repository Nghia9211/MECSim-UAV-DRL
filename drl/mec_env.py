"""Gymnasium environment for v2 (uav.mec.MecGymBridge): one step = offloading decision of one arriving task.

Action 0 = LOCAL, 1 = UAV. Scheduler and admission are fixed Java baselines. Observation = 19 features in [0,1]
built from the same policy view the Java baselines get (MODEL.md section 6).
The default reward is d(on-time tasks) - d(violated tasks) - energy_weight * d(marginal J) / 100, where d() is
the change since the previous step; the last step also receives what resolves after the final arrival.  The
``ale2021`` mode is the explicitly documented adaptation used by the published-method comparator.
Build once with scripts/build-mec.ps1 (writes target/drl-classpath.txt and target/drl-java.txt).
"""
import json
import subprocess
from pathlib import Path

import gymnasium as gym
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FEATURES = ("est_cycles", "input_bytes", "slack", "priority", "class0", "class1", "class2", "local_backlog_s",
            "local_speed", "local_tasks", "uav_alive", "uav_backlog_s", "uav_tasks", "uplinks", "distance",
            "local_finish", "uav_finish", "local_energy", "uav_energy")
FLIGHT_FEATURES = ("x", "y", "heading_cos", "heading_sin", "battery", "uav_queue", "active_tasks",
                   "demand_x", "demand_y", "speed")


class MecEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, model_file="experiments/base-model.json", model=None, scheduler="EDF", admission="NONE",
                 layout_seed=0, energy_weight=0.0, trace=False, reward_mode="legacy", reward_eta=0.5,
                 reward_energy_scale_j=100.0, flight_control=False, reward_class_weights=None):
        self.model_file, self.model, self.scheduler, self.admission = model_file, model or {}, scheduler, admission
        self.layout_seed, self.energy_weight, self.trace = layout_seed, energy_weight, trace
        if reward_mode not in ("legacy", "ale2021"):
            raise ValueError("reward_mode must be legacy or ale2021")
        if flight_control and reward_mode == "ale2021":
            raise ValueError("the Ale-2021 reward is defined for offloading only")
        if not 0 <= reward_eta <= 1:
            raise ValueError("reward_eta must be in [0,1]")
        if reward_energy_scale_j <= 0:
            raise ValueError("reward_energy_scale_j must be positive")
        self.reward_mode, self.reward_eta = reward_mode, reward_eta
        self.reward_energy_scale_j = reward_energy_scale_j
        self.reward_class_weights = reward_class_weights
        self.flight_control = flight_control
        self.action_space = gym.spaces.Discrete(3 if flight_control else 2)
        self.observation_space = gym.spaces.Box(0.0, 1.0, shape=(len(FEATURES),), dtype=np.float32)
        self._proc = None
        self._last = None
        self.final_info = None

    def _start(self):
        cp = (ROOT / "target/drl-classpath.txt").read_text(encoding="utf-8").strip()
        java = (ROOT / "target/drl-java.txt").read_text(encoding="utf-8").strip()
        self._proc = subprocess.Popen([java, "-Xmx512m", "-cp", cp, "uav.mec.MecGymBridge"], cwd=ROOT,
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", bufsize=1)
        hello = self._receive()
        if hello.get("protocol") != "mec-v2-1" or hello.get("features") != len(FEATURES):
            raise RuntimeError(f"unexpected bridge handshake {hello}")

    def _send(self, message):
        self._proc.stdin.write(json.dumps(message) + "\n")
        self._proc.stdin.flush()

    def _receive(self):
        line = self._proc.stdout.readline()
        if not line:
            raise RuntimeError("bridge exited")
        message = json.loads(line)
        if "error" in message:
            raise RuntimeError(message["error"])
        return message

    def _reset_command(self, task_seed, **extra):
        command = dict(cmd="reset", model_file=self.model_file, model=self.model, layout_seed=self.layout_seed,
                       task_seed=task_seed, scheduler=self.scheduler, admission=self.admission, trace=self.trace)
        if self.flight_control:
            command["flight_control"] = True
        return command | extra

    def save_trace(self, path):
        """Full trace of the last finished episode (needs trace=True), in uav.mec run format."""
        self._send(dict(cmd="save", path=str(path)))
        self._receive()

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        options = options or {}
        task_seed = int(options.get("task_seed", self.np_random.integers(0, 1_000_000)))
        if "layout_seed" in options:
            self.layout_seed = int(options["layout_seed"])
        if self._proc is None:
            self._start()
        self._send(self._reset_command(task_seed))
        message = self._receive()
        if message["done"]:
            raise RuntimeError("episode without tasks")
        self._last = message["info"]
        return np.asarray(message["observation"], dtype=np.float32), dict(message["info"], task_seed=task_seed)

    def step(self, action):
        is_flight = self._last.get("decision_kind") == "flight"
        if not self.action_space.contains(action) or (not is_flight and action == 2):
            raise ValueError("flight: 0 (straight), 1 (left), 2 (right); offload: 0 (LOCAL), 1 (UAV)")
        action = int(action)
        decision_info = self._last
        self._send(dict(cmd="step", action=action))
        message = self._receive()
        info = message["info"]
        if self.reward_mode == "ale2021":
            reward = ale2021_reward(decision_info, action, self.reward_eta, self.reward_energy_scale_j,
                                    self.reward_class_weights)
        else:
            reward = ((info["on_time"] - self._last["on_time"]) - (info["violated"] - self._last["violated"])
                      - self.energy_weight * (info["marginal_j"] - self._last["marginal_j"]) / 100)
        self._last = info
        if message["done"]:
            self.final_info = info
            return np.zeros(len(FEATURES), dtype=np.float32), float(reward), True, False, info
        return np.asarray(message["observation"], dtype=np.float32), float(reward), False, False, info

    def java_reference(self, offload, task_seed):
        """Metrics of a Java offloading baseline on the same episode (parity checks)."""
        if self._proc is None:
            self._start()
        self._send(self._reset_command(task_seed, java_offload=offload, flight_control=False))
        message = self._receive()
        return message["info"]

    def close(self):
        if self._proc is not None:
            try:
                self._send(dict(cmd="close"))
                self._proc.wait(timeout=10)
            except Exception:
                self._proc.kill()
            for stream in (self._proc.stdin, self._proc.stdout):
                try:
                    stream.close()
                except Exception:
                    pass
            self._proc = None


def shortest_finish(info):
    """Python copy of Policies SHORTEST_FINISH (teacher and parity check)."""
    if not info["uav_alive"]:
        return 0
    return 1 if info["uav_finish"] < info["local_finish"] else 0


def deadline_energy(info):
    """Python copy of Policies DEADLINE_ENERGY from the info fields (used to check parity)."""
    if not info["uav_alive"]:
        return 0
    local, uav = info["local_finish"] <= info["deadline"], info["uav_finish"] <= info["deadline"]
    if local and uav:
        return 1 if info["uav_energy_j"] < info["local_energy_j"] else 0
    if local != uav:
        return 0 if local else 1
    return 1 if info["uav_finish"] < info["local_finish"] else 0


def ale2021_reward(info, action, eta=0.5, energy_scale_j=100.0, class_weights=None):
    """Paper-shaped immediate reward for the Ale et al. (2021) adaptation.

    The source reward is ``(1-eta)*beta1*F - eta*beta2*log2(E) + C``.  In this model CPU frequencies are fixed,
    episodes have a fixed offered workload, and an action can have zero incremental energy.  We therefore use the
    decision-time forecast, normalize energy by a registered positive scale, use ``log2(1 + E/scale)``, and omit C.
    A UAV action while the UAV is dead is evaluated as LOCAL because the Java kernel enforces that same fallback.
    This function is intentionally pure so the adaptation can be unit tested independently of the simulator bridge.
    """
    if action not in (0, 1):
        raise ValueError("action must be 0 (LOCAL) or 1 (UAV)")
    if not 0 <= eta <= 1:
        raise ValueError("eta must be in [0,1]")
    if energy_scale_j <= 0:
        raise ValueError("energy_scale_j must be positive")
    use_uav = action == 1 and bool(info["uav_alive"])
    finish = info["uav_finish"] if use_uav else info["local_finish"]
    energy = info["uav_energy_j"] if use_uav else info["local_energy_j"]
    if not np.isfinite(energy) or energy < 0:
        raise ValueError("chosen forecast energy must be finite and nonnegative")
    completed_on_time = 1.0 if finish <= info["deadline"] else 0.0
    if class_weights is not None:  # priority-aware variant: the completion term is scaled by the task class weight
        completed_on_time *= class_weights[info["class"]]
    return (1 - eta) * completed_on_time - eta * np.log2(1 + energy / energy_scale_j)

