# SPDX-License-Identifier: AGPL-3.0-only
import runpy
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
stats = runpy.run_path(str(HERE / "build.py"))


class CurrentFirst(unittest.TestCase):
    def test_replay(self):
        for name, data in stats["build"]().items():
            self.assertEqual(data.encode(), (HERE / name).read_bytes())
            for token in ("구법", "historical", "appraisal-law-old-"):
                self.assertNotIn(token, data)

    def test_rounds(self):
        rows = stats["read"](HERE / "1-appraisal_law-topic-matrix.csv")
        for i, r in enumerate(range(19, 38)):
            counts = [0] * 13
            for row in rows:
                if int(row["round"]) == r:
                    counts[int(row["major_order"])] += int(row["count"])
            self.assertEqual(sum(counts), 40)
            self.assertEqual(counts[7], {22: 4, 26: 5}.get(r, 3))
            self.assertEqual(counts[8], 5 if r < 26 and r != 22 else 3)
            self.assertEqual(counts[10], ([2, 4, 3, 2, 3, 1, 1, 2, 2] + [0] * 10)[i])
            if r <= 26:
                self.assertEqual(counts[3], 4)

    def test_boundaries(self):
        issues = {q["seq"]: q["topic"] for q in stats["read"](HERE / "issues.csv")}
        self.assertEqual(issues["19/17"], "individual-land")
        self.assertEqual(issues["19/39"], "registration-types")
        self.assertEqual(issues["22/19"], "compensation-litigation")
        self.assertEqual(issues["26/21"], "method")
        self.assertEqual(issues["28/40"], "street-renewal")
