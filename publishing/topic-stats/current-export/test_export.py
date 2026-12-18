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
                self.assertEqual(counts["compensation_law", "known_points"], 1275)
                self.assertEqual(counts["compensation_law", "unallocated_points"], 25)
                self.assertEqual(sum(n for (_, m), n in counts.items() if m == "known_points"), 3865)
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

    def test_law_points(self):
        import csv
        import io

        table = csv.DictReader(io.StringIO(self.files["law.csv"].decode().split("\n", 1)[1]))
        known = export.Counter()
        pending = {}
        for row in table:
            r = int(row["round"])
            if r < 25 or row["law"] == "기타·대응 보류":
                self.assertFalse(row["known_points"] or row["unallocated_points"])
            elif row["law"] == "혼합미배분":
                self.assertFalse(row["known_points"] or row["questions"] or row["subquestions"])
                pending[r] = int(row["unallocated_points"])
            else:
                self.assertFalse(row["unallocated_points"])
                known[r] += int(row["known_points"])
        self.assertEqual(pending, {r: {27: 10, 30: 15}.get(r, 0) for r in range(25, 38)})
        self.assertEqual(known, {r: 100 - n for r, n in pending.items()})
