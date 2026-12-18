# SPDX-License-Identifier: AGPL-3.0-only
"""Empty-tree fallback must still reject whitespace in authored files."""

from pathlib import Path
import runpy
import unittest

SCRIPT = Path(__file__).with_name("ci_whitespace.sh")


class WhitespaceTests(unittest.TestCase):
    def test_empty_tree_checks_authored_files(self):
        scenarios = (
            Path(__file__).resolve().parents[2] / "shared" / "tools" / "ci_scenarios.py"
        )
        runpy.run_path(str(scenarios))["check_whitespace"](self, SCRIPT)


if __name__ == "__main__":
    unittest.main()
