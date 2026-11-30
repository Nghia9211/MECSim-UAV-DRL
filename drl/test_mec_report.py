"""Regression test for the energy denominators used by scripts/mec_report.py."""
import csv
import tempfile
import unittest
from pathlib import Path

from scripts.mec_report import main as report_main


class MecReportTests(unittest.TestCase):
    def test_reports_offered_energy_separately_from_on_time_energy(self):
        fields = ["variant", "policy", "layout", "seed", "dvr", "offered", "on_time", "marginal_j",
                  "total_j", "latency_mean_s", "latency_p95_s", "offload_ratio", "uav_queue_mean",
                  "uav_lifetime_s", "uav_death_observed", "drop_admission"]
        rows = []
        for seed in (1, 2):
            common = dict(variant="v", layout=0, seed=seed, offered=100, total_j=1000,
                          latency_mean_s=1, latency_p95_s=2, offload_ratio=0.5, uav_queue_mean=0,
                          uav_lifetime_s=10, uav_death_observed=0, drop_admission=0)
            rows.append(dict(common, policy="REF", dvr=0.10, on_time=90, marginal_j=100))
            rows.append(dict(common, policy="POL", dvr=0.05, on_time=95, marginal_j=80))
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            with open(run / "episodes.csv", "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
                writer.writeheader(); writer.writerows(rows)
            report_main([str(run), "--reference", "REF"])
            with open(run / "summary.csv", encoding="utf-8") as f:
                summary = {r["policy"]: r for r in csv.DictReader(f)}
            with open(run / "paired.csv", encoding="utf-8") as f:
                paired = list(csv.DictReader(f))[0]
            self.assertAlmostEqual(float(summary["POL"]["marginal_j_per_offered"]), 0.8)
            self.assertAlmostEqual(float(summary["POL"]["marginal_j_per_on_time"]), 160 / 190)
            self.assertAlmostEqual(float(paired["energy_offered_rel"]), -0.2)
            self.assertNotAlmostEqual(float(paired["energy_rel"]), -0.2)


if __name__ == "__main__":
    unittest.main()
