"""v2 Gym bridge: API conformance, published reward, and Java baseline parity. Needs scripts/build-mec.ps1."""
import math
import unittest

from gymnasium.utils.env_checker import check_env

from .mec_env import MecEnv, ale2021_reward, deadline_energy, shortest_finish

SMALL = {"arrival_window_s": 60}


def play(env, seed, chooser):
    obs, info = env.reset(options=dict(task_seed=seed))
    total, steps = 0.0, 0
    while True:
        obs, reward, done, _, info = env.step(chooser(info))
        total += reward; steps += 1
        if done:
            return info, total, steps


class MecEnvTests(unittest.TestCase):
    def test_joint_flight_events_and_offloading(self):
        model = SMALL | {"trajectory": {"type": "STEERED", "speed_mps": 10,
                                        "decision_interval_s": 10, "turn_deg": 30}}
        env = MecEnv(model=model, flight_control=True)
        try:
            obs, info = env.reset(options={"task_seed": 0})
            self.assertEqual((info["decision_kind"], info["now"]), ("flight", 0))
            start_x, start_y = info["x_m"], info["y_m"]
            flight = []
            offloads = 0
            while True:
                if info["decision_kind"] == "flight":
                    flight.append(info)
                    action = 1 if info["now"] == 0 else (2 if info["now"] == 10 else 0)
                else:
                    if offloads == 0:
                        with self.assertRaises(ValueError):
                            env.step(2)
                    offloads += 1
                    action = 1
                obs, _, done, _, info = env.step(action)
                if done:
                    break
            self.assertGreater(offloads, 0)
            self.assertEqual([event["now"] for event in flight[:3]], [0, 10, 20])
            self.assertAlmostEqual(flight[1]["x_m"], start_x + 100 * math.cos(math.pi / 6))
            self.assertAlmostEqual(flight[1]["y_m"], start_y + 50)
            self.assertAlmostEqual(flight[2]["heading_rad"], 0)
            self.assertTrue(any(event["speed_mps"] == 0 for event in flight[1:]))
            self.assertEqual(info["model_version"], "v2.2")
        finally:
            env.close()

    def test_ale2021_reward_uses_selected_route_and_deadline(self):
        info = dict(uav_alive=True, local_finish=12.0, uav_finish=8.0, deadline=10.0,
                    local_energy_j=25.0, uav_energy_j=100.0)
        self.assertAlmostEqual(ale2021_reward(info, 0), -0.5 * math.log2(1.25))
        self.assertAlmostEqual(ale2021_reward(info, 1), 0.5 - 0.5 * math.log2(2.0))

    def test_ale2021_reward_matches_kernel_forced_local(self):
        info = dict(uav_alive=False, local_finish=8.0, uav_finish=1.0, deadline=10.0,
                    local_energy_j=25.0, uav_energy_j=0.0)
        self.assertEqual(ale2021_reward(info, 1), ale2021_reward(info, 0))

    def test_ale2021_reward_rejects_unregistered_parameters(self):
        info = dict(uav_alive=True, local_finish=8.0, uav_finish=8.0, deadline=10.0,
                    local_energy_j=25.0, uav_energy_j=25.0)
        with self.assertRaises(ValueError):
            ale2021_reward(info, 0, eta=1.1)
        with self.assertRaises(ValueError):
            ale2021_reward(info, 0, energy_scale_j=0)

    def test_teachers_match_java_on_v21_main(self):
        env = MecEnv(model_file="experiments/v21-main-model.json", model={"preemptive": True, "arrival_window_s": 60}, layout_seed=51)
        try:
            for name, chooser in (("SHORTEST_FINISH", shortest_finish), ("DEADLINE_ENERGY", deadline_energy)):
                info, _, _ = play(env, 503, chooser)
                ref = env.java_reference(name, 503)
                self.assertEqual(info["metrics"], ref["metrics"] | {"decision_ns_mean": info["metrics"]["decision_ns_mean"]}, name)
        finally:
            env.close()

    def test_gymnasium_api(self):
        env = MecEnv(model=SMALL)
        try:
            check_env(env, skip_render_check=True)
        finally:
            env.close()

    def test_python_decisions_match_java_baselines(self):
        env = MecEnv(model=SMALL, scheduler="EDF", layout_seed=2)
        try:
            for seed in (0, 1):
                for name, chooser in (("ALL_LOCAL", lambda i: 0), ("ALL_UAV", lambda i: 1), ("DEADLINE_ENERGY", deadline_energy),
                                     ("SHORTEST_FINISH", shortest_finish)):
                    info, total, steps = play(env, seed, chooser)
                    ref = env.java_reference(name, seed)
                    self.assertEqual(info["workload_sha256"], ref["workload_sha256"])
                    for key in ("on_time", "dvr", "marginal_j", "offloaded", "latency_mean_s"):
                        self.assertEqual(info["metrics"][key], ref["metrics"][key], f"{name} seed {seed} {key}")
                    self.assertEqual(steps, info["metrics"]["offered"])
                    # rewards telescope to on_time - violations when energy_weight = 0
                    self.assertAlmostEqual(total, info["metrics"]["on_time"] - (info["metrics"]["offered"] - info["metrics"]["on_time"]))
        finally:
            env.close()


if __name__ == "__main__":
    unittest.main()
