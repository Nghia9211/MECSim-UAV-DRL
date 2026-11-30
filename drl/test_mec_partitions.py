"""Final-holdout identity and seal tests; these tests never start the Java simulator."""
import json
import tempfile
import unittest
from pathlib import Path

from .mec_partitions import inspect_partition, load_ready_partition, partition_hash, partition_pairs
from .mec_rl import write_evaluation

ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / "experiments/final-holdout-v1.json"


class PartitionTests(unittest.TestCase):
    def test_final_holdout_identity_is_frozen_but_sealed(self):
        partition = inspect_partition(FINAL)
        self.assertEqual(partition["name"], "final-holdout-v1")
        self.assertEqual(partition["status"], "SEALED")
        self.assertEqual(partition["expected_episodes"], 150)
        self.assertEqual(len(set(partition["pairs"])), 150)
        with self.assertRaisesRegex(RuntimeError, "is SEALED"):
            load_ready_partition(FINAL)

    def test_hash_detects_any_seed_range_change(self):
        manifest = json.loads(FINAL.read_text(encoding="utf-8"))
        original = partition_hash(partition_pairs(manifest))
        manifest["tasks"]["start"] += 1
        changed = partition_hash(partition_pairs(manifest))
        self.assertNotEqual(original, changed)

    def test_ready_manifest_loads_only_with_matching_hash(self):
        manifest = json.loads(FINAL.read_text(encoding="utf-8"))
        manifest["status"] = "READY"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "partition.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            self.assertEqual(load_ready_partition(path)["expected_episodes"], 150)
            manifest["sha256"] = "0" * 64
            path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                load_ready_partition(path)

    def test_learned_evaluation_rejects_baseline_from_another_partition(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            baseline = root / "baseline"
            baseline.mkdir()
            (baseline / "manifest.json").write_text(json.dumps({
                "partition": "evaluation-v21", "partition_sha256": "legacy"
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "different evaluation partition"):
                write_evaluation(root / "out", "main", None, baseline, [], [], pairs=[(3000, 3000000)],
                                 partition="final-holdout-v1", partition_sha256="new-hash")


if __name__ == "__main__":
    unittest.main()


class SelectionPartitionTests(unittest.TestCase):
    def test_selection_is_ready_and_disjoint_from_report_and_holdout(self):
        from .mec_rl import EVAL, SELECT, SELECT_SUBSET, VAL
        selection = load_ready_partition(ROOT / "experiments/selection-v1.json")
        self.assertEqual(selection["pairs"], SELECT)
        self.assertTrue(set(SELECT_SUBSET) <= set(SELECT))
        final = inspect_partition(FINAL)["pairs"]
        for other in (VAL, EVAL, final):
            self.assertFalse(set(SELECT) & set(other))
            self.assertFalse({l for l, _ in SELECT} & {l for l, _ in other})
