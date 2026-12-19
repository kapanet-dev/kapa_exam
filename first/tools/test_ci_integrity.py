# SPDX-License-Identifier: AGPL-3.0-only
"""Regression checks for ignored files, committed symlinks and stale blobs."""

from pathlib import Path
import runpy
import unittest


SCRIPT = Path(__file__).with_name("ci_integrity.py")


class IntegrityTests(unittest.TestCase):
    def test_generated_files(self):
        scenarios = (
            Path(__file__).resolve().parents[2] / "shared" / "tools" / "ci_scenarios.py"
        )
        runpy.run_path(str(scenarios))["check_integrity"](self, SCRIPT)


if __name__ == "__main__":
    unittest.main()
