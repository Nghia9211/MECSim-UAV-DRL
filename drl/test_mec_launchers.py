"""Static safety contract for the cross-platform evolutionary launchers."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LauncherTests(unittest.TestCase):
    def test_launchers_do_not_delete_or_overwrite_runs(self):
        for relative in ("scripts/run-evo.sh", "scripts/run-evo.ps1", "scripts/h6_evo.sh"):
            text = (ROOT / relative).read_text(encoding="utf-8").lower()
            for forbidden in ("rm -rf", "remove-item", "rmtree", "exist_ok=true"):
                self.assertNotIn(forbidden, text, relative)
            self.assertIn("nothing was deleted" if "run-evo" in relative else "no deletion", text, relative)

    def test_bash_launcher_prefers_linux_venv_and_records_exit(self):
        text = (ROOT / "scripts/run-evo.sh").read_text(encoding="utf-8")
        self.assertLess(text.index(".venv-drl/bin/python"), text.index(".venv-drl/Scripts/python.exe"))
        self.assertIn("launcher-exit-code.txt", text)
        self.assertIn("set -Eeuo pipefail", text)
        self.assertIn("CMA-ES requires cma from drl/requirements.txt", text)

    def test_powershell_launcher_records_exit_and_fails_on_existing_output(self):
        text = (ROOT / "scripts/run-evo.ps1").read_text(encoding="utf-8")
        self.assertIn("launcher-exit-code.txt", text)
        self.assertIn("Test-Path $Output", text)
        self.assertNotIn("-Force -Path $Output", text)
        self.assertIn("CMA-ES requires cma from drl/requirements.txt", text)


if __name__ == "__main__":
    unittest.main()
