"""Contract tests for the Ale et al. (2021) adapted published comparator."""
import math
import unittest

from .mec_ale2021 import NET_ARCH, objective, paper_options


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


if __name__ == "__main__":
    unittest.main()
