# SPDX-License-Identifier: AGPL-3.0-only
import csv
from collections import Counter
from decimal import Decimal
import unittest
from unittest.mock import patch

import build


class Statistics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = build.build()

    def test_reproduce(self):
        for name, (header, rows) in self.data.items():
            with (build.HERE / (name + ".csv")).open(encoding="utf8") as f:
                self.assertEqual(next(f).strip(), "# SPDX-License-Identifier: AGPL-3.0-only")
                self.assertEqual(list(csv.reader(f)), [header] + [
                    [str(x) if x is not None else "" for x in row] for row in rows])

    def test_units(self):
        for name, size in (("parents", 104), ("leaves", 230)):
            ids = [x[0] for x in self.data[name][1]]
            self.assertEqual(len(ids), size)
            self.assertEqual(len(set(ids)), size)
            self.assertTrue(all(25 <= int(k.split("/")[1]) <= 37 for k in ids))
        self.assertEqual(sum(x[-1] for x in self.data["aggregate_only"][1]), 53)
        self.assertEqual(sum(x[-1] for x in self.data["aggregate_only"][1]
                             if tuple(x[:3]) == ("appraisal_practice", 22, "유형별")), 1)

    def test_rounds(self):
        for subject in (build.P, build.T):
            for r in range(25, 38):
                prefix = f"{subject}/{r}/"
                rows = [x for x in self.data["rounds"][1] if x[:2] == [subject, r]]
                parents = Counter(x[2] for x in self.data["parents"][1] if x[0].startswith(prefix))
                leaves = Counter(x[1] for x in self.data["leaves"][1] if x[0].startswith(prefix))
                self.assertEqual(Counter({x[2]: x[3] for x in rows}), parents)
                self.assertEqual(Counter({x[2]: x[4] for x in rows}), leaves)
                self.assertEqual(sum(x[5] for x in rows), Decimal(100))
                self.assertEqual(rows[-1][-1], 10 if subject == build.P and r == 33 else 0)

    def test_repurchase_right(self):
        parents = {r[0]: r[2] for r in self.data["parents"][1]}
        for key, count in (("appraisal_practice/25/02", 4), ("appraisal_practice/36/03", 2)):
            self.assertEqual(parents[key], "보상평가")
            self.assertEqual({r[0]: r[1] for r in self.data["leaves"][1] if r[0].startswith(key + "#")},
                             {f"{key}#q{i}": "보상평가" for i in range(1, count + 1)})

    def test_decisions(self):
        parents = {x[0]: x[2] for x in self.data["parents"][1]}
        self.assertEqual(parents["appraisal_practice/35/01"], "보상평가")
        self.assertEqual(parents["appraisal_theory/26/01"], "유형별")
        self.assertEqual(parents["appraisal_theory/26/02"], "목적별")
        with patch.dict(build.REVIEW, {build.P: build.REVIEW[build.P].replace("PP:", "P:", 1)}):
            with self.assertRaises(ValueError):
                build.build()
