# SPDX-License-Identifier: AGPL-3.0-only
"""SPDX header exemptions for changelog fragments."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate  # noqa: E402


class FragmentExemptionTest(unittest.TestCase):
    def test_fragments_in_root_and_exam_changes_are_exempt(self):
        for path in ("changes/x.md", "first/changes/x.md", "second/changes/x.md"):
            self.assertTrue(validate.exempt(Path(path)), path)

    def test_other_paths_still_need_headers(self):
        for path in (
            "changes/README.md",
            "first/changes/sub/x.md",
            "first/docs/changes/x.md",
            "third/changes/x.md",
            "changes/x.txt",
            "first/x.md",
        ):
            self.assertFalse(validate.exempt(Path(path)), path)


if __name__ == "__main__":
    unittest.main()
