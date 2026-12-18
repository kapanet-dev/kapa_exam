# SPDX-License-Identifier: AGPL-3.0-only
import tempfile
import unittest
from pathlib import Path

import export


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = export.bundle()

    def test_lock(self):
        self.assertEqual(self.files["manifest.json"], (export.HERE / "expected.txt").read_bytes().removeprefix(export.HEADER.encode()))

    def test_scope_and_totals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, data in self.files.items():
                (root / name).write_bytes(data)
            export.verify(root, self.files)
            for name in ("categories.csv", "totals.csv"):
                counts = export.Counter()
                for row in export.rows(root / name):
                    counts[row["subject"], row["metric"]] += int(row["total"])
                self.assertEqual(counts["compensation_law", "questions"], 72)
                self.assertEqual(counts["compensation_law", "subquestions"], 127)
                self.assertEqual(counts["appraisal_law", "questions"], 760)
                self.assertEqual(counts["appraisal_practice", "unallocated_points"], 10)
                self.assertEqual(sum(n for (_, m), n in counts.items() if m == "known_points"), 2590)
            for row in export.rows(root / "valuation.csv"):
                if int(row["round"]) < 25:
                    self.assertFalse(row["subquestions"] or row["known_points"] or row["unallocated_points"])
            extra = root / "evidence.csv"
            extra.touch()
            with self.assertRaises(ValueError):
                export.verify(root, self.files)
            extra.unlink()
            for name, data in self.files.items():
                (root / name).write_bytes(data + b"x")
                with self.assertRaises(ValueError):
                    export.verify(root, self.files)
                (root / name).write_bytes(data)
