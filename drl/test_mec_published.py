"""Contract tests for the Ale et al. (2021) adapted published comparator."""
import math
import unittest

from .mec_ale2021 import CLASS_SHARES, NET_ARCH, class_weights, objective, paper_options, validation_pair_hash
from .mec_env import ale2021_reward
from .mec_rl import VAL


class PublishedComparatorTests(unittest.TestCase):
    def test_paper_stated_dqn_parameters_are_locked(self):
        options = paper_options()
        self.assertEqual(options["learning_rate"], 5e-4)
        self.assertEqual(options["batch_size"], 256)
        self.assertEqual(options["gamma"], 0.9)
        self.assertEqual(options["policy_kwargs"]["net_arch"], [256, 512, 512, 512, 256])
        self.assertIsNot(options["policy_kwargs"]["net_arch"], NET_ARCH)

    def test_validation_objective_rewards_completion_and_penalizes_energy(self):
        base = dict(on_time=80, offered=100, j_per_offered=20.0)
        self.assertGreater(objective(base | {"on_time": 90}, 0.5, 100), objective(base, 0.5, 100))
        self.assertLess(objective(base | {"j_per_offered": 30.0}, 0.5, 100), objective(base, 0.5, 100))
        self.assertAlmostEqual(objective(base, 0.5, 100), 0.4 - 0.5 * math.log2(1.2))

    def test_priority_weights_follow_inverse_cap_and_have_unit_share_mean(self):
        weights = class_weights("0.01,0.05,0.10")
        self.assertAlmostEqual(sum(CLASS_SHARES[c] * weights[c] for c in weights), 1.0)
        self.assertAlmostEqual(weights["DETECT"] / weights["SEGMENT"], 5.0)
        self.assertAlmostEqual(weights["SEGMENT"] / weights["MAP"], 2.0)

    def test_priority_reward_scales_only_the_completion_term(self):
        info = dict(uav_alive=True, local_finish=5.0, uav_finish=1.0, deadline=2.0, local_energy_j=0.0,
                    uav_energy_j=100.0, **{"class": "DETECT"})
        plain, weighted = ale2021_reward(info, 1), ale2021_reward(info, 1, class_weights={"DETECT": 3.0})
        self.assertAlmostEqual(weighted - plain, 0.5 * (3.0 - 1.0))

    def test_weighted_validation_objective_matches_unweighted_when_weights_are_one(self):
        base = dict(on_time=80, offered=100, j_per_offered=20.0,
                    class_dvr=dict(DETECT=0.2, SEGMENT=0.2, MAP=0.2), class_offered=dict(DETECT=40, SEGMENT=40, MAP=20))
        ones = dict(DETECT=1.0, SEGMENT=1.0, MAP=1.0)
        self.assertAlmostEqual(objective(base, 0.5, 100, ones), objective(base, 0.5, 100))

    def test_development_validation_partition_is_locked(self):
        self.assertEqual(len(VAL), 150)
        self.assertEqual(
            validation_pair_hash(),
            "51274fe548a6f0637852c00333010760d0832c18d28f283a7d14d0e27794969a",
        )


if __name__ == "__main__":
    unittest.main()
