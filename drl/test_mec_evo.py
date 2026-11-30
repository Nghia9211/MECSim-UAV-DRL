"""H6 evolutionary policy search: warm start = SHORTEST_FINISH, optimiser mechanics. Needs build-mec.ps1."""
import math
import unittest

import numpy as np

from .mec_env import MecEnv, shortest_finish
from .mec_evo import (ALGOS, CLASS0, CLASS1, CLASS2, LOCAL_FINISH, N, PRIORITY, SIZES, UAV_ALIVE, UAV_FINISH,
                      chooser, class_excess, initial_theta, objective_key, objective_scores, parse_class_caps,
                      reduce_linear_weights, schedule_hash, score_fn, split_rngs, training_schedule)
from .mec_rl import class_pooled, run_episode


class WarmStartTests(unittest.TestCase):
    def test_initial_policies_decide_like_shortest_finish(self):
        rng = np.random.default_rng(0)
        for policy in SIZES:
            choose = chooser(policy, initial_theta(policy))
            for _ in range(2000):
                x = rng.random(N)
                x[UAV_ALIVE] = float(rng.random() < 0.9)
                want = int(x[UAV_ALIVE] == 1 and x[UAV_FINISH] < x[LOCAL_FINISH])
                self.assertEqual(choose(x, {}, None), want, policy)

    def test_sizes(self):
        self.assertEqual(SIZES["linear"], 20)
        self.assertEqual(SIZES["linear-reduced"], 17)
        self.assertEqual(SIZES["mlp8"], 19 * 8 + 8 + 8 + 1)
        for policy, n in SIZES.items():
            self.assertEqual(initial_theta(policy).shape, (n,))

    def test_reduce_linear_weights_preserves_scores_and_dead_uav_guard(self):
        rng = np.random.default_rng(29)
        for category, priority in zip((CLASS0, CLASS1, CLASS2), (1, 2 / 3, 1 / 3)):
            full = rng.normal(size=N + 1)
            reduced = reduce_linear_weights(full)
            choose_full, choose_reduced = chooser("linear", full), chooser("linear-reduced", reduced)
            score_full, score_reduced = score_fn("linear", full), score_fn("linear-reduced", reduced)
            for _ in range(20):
                x = rng.random(N)
                x[[CLASS0, CLASS1, CLASS2]] = 0
                x[category], x[PRIORITY], x[UAV_ALIVE] = 1, priority, 1
                self.assertAlmostEqual(score_full(x), score_reduced(x), places=12)
                self.assertEqual(choose_full(x, {}, None), choose_reduced(x, {}, None))
                x[UAV_ALIVE] = 0
                self.assertEqual(choose_reduced(x, {}, None), 0)

    def test_initial_policy_matches_java_shortest_finish(self):
        env = MecEnv(model_file="experiments/v21-main-model.json", model={"preemptive": True, "arrival_window_s": 60},
                     layout_seed=51)
        try:
            ref = run_episode(env, lambda o, i, e: shortest_finish(i), 51, 503)["metrics"]
            for policy in SIZES:
                got = run_episode(env, chooser(policy, initial_theta(policy)), 51, 503)["metrics"]
                ref["decision_ns_mean"] = got["decision_ns_mean"]
                self.assertEqual(got, ref, policy)
        finally:
            env.close()


class OptimiserTests(unittest.TestCase):
    def test_scenario_schedule_is_independent_of_optimizer_consumption(self):
        opt_a, scenario_a = split_rngs(7)
        opt_b, scenario_b = split_rngs(7)
        opt_a.standard_normal(10)
        opt_b.standard_normal(10_000)
        self.assertEqual(scenario_a.integers(0, 2**31), scenario_b.integers(0, 2**31))

    def test_all_algorithms_share_the_same_fixed_schedule_for_a_seed(self):
        schedules = {name: training_schedule(3, generations=4, episodes=5) for name in ALGOS}
        self.assertTrue(all(schedule == schedules["cmaes"] for schedule in schedules.values()))
        self.assertNotEqual(schedules["cmaes"], training_schedule(4, generations=4, episodes=5))
        for generation in schedules["cmaes"]:
            for layout, task in generation:
                self.assertTrue(1000 <= layout < 2000)
                self.assertTrue(1_000_000 <= task < 2_000_000)

    def test_schedule_hash_is_canonical_and_prefix_sensitive(self):
        schedule = training_schedule(0, generations=3, episodes=2)
        self.assertEqual(schedule_hash(schedule), schedule_hash([list(g) for g in schedule]))
        self.assertNotEqual(schedule_hash(schedule), schedule_hash(schedule[:2]))

    def test_each_optimiser_improves_a_noisy_quadratic(self):
        target = np.linspace(-1, 1, 20)
        f = lambda th: float(np.sum((th - target) ** 2))
        for name, cls in ALGOS.items():
            rng = np.random.default_rng(1)
            opt = cls(np.zeros(20), rng, 24, 0.2)
            start = f(np.zeros(20))
            for _ in range(60):
                X = opt.ask()
                opt.tell([f(x) + 0.01 * rng.standard_normal() for x in X])
            self.assertLess(f(opt.current()), 0.5 * start, name)

    def test_de_keeps_the_better_of_target_and_trial(self):
        rng = np.random.default_rng(2)
        opt = ALGOS["de"](np.zeros(5), rng, 6, 0.2)
        X = opt.ask()
        self.assertEqual(len(X), 12)
        f = [1.0] * 6 + [0.0, 2.0, 0.0, 2.0, 0.0, 2.0]
        before = [p.copy() for p in opt.pop]
        trials = [t.copy() for t in opt.trials]
        opt.tell(f)
        for i in range(6):
            np.testing.assert_array_equal(opt.pop[i], trials[i] if i % 2 == 0 else before[i])


class ObjectiveTests(unittest.TestCase):
    @staticmethod
    def result(dvr, offered_j, on_time_j=20.0):
        return dict(dvr=dvr, j_per_offered=offered_j, j_per_on_time=on_time_j)

    def test_deadline_objective_preserves_h6_order(self):
        low_dvr_high_energy = self.result(0.01, 30.0, 30.0)
        high_dvr_low_energy = self.result(0.02, 10.0, 10.0)
        self.assertLess(objective_key(low_dvr_high_energy), objective_key(high_dvr_low_energy))
        fit = [(0.02, 10.0, high_dvr_low_energy), (0.01, 30.0, low_dvr_high_energy)]
        self.assertEqual(objective_scores(fit), [0.02, 0.01])

    def test_energy_objective_minimises_j_per_offered_inside_cap(self):
        lower_dvr = self.result(0.01, 20.0, on_time_j=1.0)
        lower_energy = self.result(0.04, 10.0, on_time_j=1000.0)
        self.assertLess(objective_key(lower_energy, "energy-constrained", 0.05),
                        objective_key(lower_dvr, "energy-constrained", 0.05))

    def test_feasible_candidate_beats_infeasible_low_energy_candidate(self):
        feasible = self.result(0.05, 30.0)
        infeasible = self.result(0.051, 1.0)
        self.assertLess(objective_key(feasible, "energy-constrained", 0.05),
                        objective_key(infeasible, "energy-constrained", 0.05))

    def test_infeasible_candidates_reduce_constraint_violation_first(self):
        near = self.result(0.06, 30.0)
        far = self.result(0.10, 1.0)
        self.assertLess(objective_key(near, "energy-constrained", 0.05),
                        objective_key(far, "energy-constrained", 0.05))

    def test_scores_follow_lexicographic_order(self):
        metrics = [self.result(0.06, 1.0), self.result(0.04, 20.0), self.result(0.03, 10.0)]
        fit = [(x["dvr"], x["j_per_on_time"], x) for x in metrics]
        self.assertEqual(objective_scores(fit, "energy-constrained", 0.05), [2.0, 1.0, 0.0])


class ClassCappedObjectiveTests(unittest.TestCase):
    CAPS = (0.01, 0.05, 0.10)

    @staticmethod
    def result(detect, segment, map_, j):
        return dict(dvr=0.4 * detect + 0.45 * segment + 0.15 * map_, j_per_offered=j,
                    class_dvr=dict(DETECT=detect, SEGMENT=segment, MAP=map_),
                    class_offered=dict(DETECT=100, SEGMENT=100, MAP=100))

    def test_excess_is_zero_when_every_class_meets_its_cap(self):
        self.assertEqual(class_excess(self.result(0.01, 0.05, 0.10, 9.0), self.CAPS), 0.0)

    def test_excess_sums_only_violations(self):
        # DETECT over by 1pp, SEGMENT under, MAP over by 5pp
        self.assertAlmostEqual(class_excess(self.result(0.02, 0.01, 0.15, 9.0), self.CAPS), 0.06)

    def test_feasible_beats_infeasible_even_with_higher_energy(self):
        feasible, infeasible = self.result(0.0, 0.05, 0.10, 30.0), self.result(0.0, 0.06, 0.10, 1.0)
        self.assertLess(objective_key(feasible, "class-capped", class_caps=self.CAPS),
                        objective_key(infeasible, "class-capped", class_caps=self.CAPS))

    def test_smaller_excess_wins_among_infeasible(self):
        near, far = self.result(0.0, 0.055, 0.10, 30.0), self.result(0.0, 0.08, 0.10, 1.0)
        self.assertLess(objective_key(near, "class-capped", class_caps=self.CAPS),
                        objective_key(far, "class-capped", class_caps=self.CAPS))

    def test_inside_caps_lower_energy_wins(self):
        cheap, dear = self.result(0.005, 0.04, 0.09, 10.0), self.result(0.0, 0.01, 0.0, 20.0)
        self.assertLess(objective_key(cheap, "class-capped", class_caps=self.CAPS),
                        objective_key(dear, "class-capped", class_caps=self.CAPS))

    def test_caps_are_required_and_validated(self):
        with self.assertRaises(ValueError):
            objective_key(self.result(0, 0, 0, 1.0), "class-capped")
        for bad in ("0.05", "0.01,0.05", "a,b,c", "0.01,0.05,1.5"):
            with self.assertRaises(ValueError):
                parse_class_caps(bad)
        self.assertEqual(parse_class_caps("0.01,0.05,0.10"), self.CAPS)

    def test_scores_rank_by_class_excess(self):
        metrics = [self.result(0.0, 0.08, 0.10, 1.0), self.result(0.0, 0.05, 0.10, 20.0), self.result(0.0, 0.06, 0.10, 1.0)]
        fit = [(x["dvr"], 0.0, x) for x in metrics]
        self.assertEqual(objective_scores(fit, "class-capped", class_caps=self.CAPS), [2.0, 0.0, 1.0])


class ClassPooledTests(unittest.TestCase):
    def test_class_dvr_is_pooled_over_episodes_not_averaged(self):
        episodes = [dict(offered_DETECT=100, dvr_DETECT=0.10, offered_SEGMENT=10, dvr_SEGMENT=0.0,
                         offered_MAP=0, dvr_MAP=float("nan")),
                    dict(offered_DETECT=300, dvr_DETECT=0.0, offered_SEGMENT=10, dvr_SEGMENT=0.5,
                         offered_MAP=0, dvr_MAP=float("nan"))]
        dvr, offered = class_pooled(episodes)
        self.assertAlmostEqual(dvr["DETECT"], 10 / 400)
        self.assertAlmostEqual(dvr["SEGMENT"], 0.25)
        self.assertTrue(math.isnan(dvr["MAP"]))
        self.assertEqual(offered, dict(DETECT=400, SEGMENT=20, MAP=0))


if __name__ == "__main__":
    unittest.main()
