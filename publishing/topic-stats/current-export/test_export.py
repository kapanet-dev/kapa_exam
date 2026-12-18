# SPDX-License-Identifier: AGPL-3.0-only
import tempfile
import unittest
from pathlib import Path

import export


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = export.bundle()

    def test_second_details(self):
        import csv
        def read(name):
            return list(csv.DictReader(self.files[name].decode().splitlines()[1:]))
        items = read("second_items.csv")
        topics_by_id = {r["id"]: r["minor"] for r in items}
        self.assertIn("증감소송", topics_by_id["compensation_law/26/01#q2"])
        self.assertIn("행정심판", topics_by_id["compensation_law/33/02#q2"])
        self.assertEqual(len({r["id"] for r in items}), len(items))
        self.assertTrue(all(25 <= int(r["round"]) <= 37 and r["minor"] and r["detail"] for r in items))
        self.assertEqual(export.Counter(r["unit"] for r in items), {"questions": 156, "subquestions": 323})
        self.assertEqual(sum(int(r["points"] or 0) for r in items), 3890)
        self.assertTrue(all(not r["points"] for r in items if r["unit"] == "questions"))
        topics = read("second_topics.csv")
        self.assertEqual(sum(int(r["questions"]) for r in topics), 229)
        self.assertEqual(sum(int(r["subquestions"] or 0) for r in topics), 323)
        self.assertTrue(all(not r["subquestions"] and not r["known_points"]
                            for r in topics if int(r["round"]) < 25))
        self.assertEqual(sum(int(r["known_points"] or 0) for r in topics), 3890)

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
                self.assertEqual(counts["compensation_law", "known_points"], 1300)
                self.assertEqual(counts["compensation_law", "unallocated_points"], 0)
                self.assertEqual(sum(n for (_, m), n in counts.items() if m == "known_points"), 3890)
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
        self.assertEqual(pending, {r: 0 for r in range(25, 38)})
        self.assertEqual(known, {r: 100 - n for r, n in pending.items()})

class AdminTopics(unittest.TestCase):
    def test_reference_and_counts(self):
        import csv
        files = export.bundle()
        def read(name):
            return list(csv.DictReader(files[name].decode().splitlines()[1:]))
        topics = read("admin_topics.csv")
        self.assertEqual(list(topics[0]), ["law", "category", "topic", "criterion"])
        self.assertEqual(len(topics), 18)
        self.assertEqual({r["topic"] for r in topics if r["law"] == "행정기본법"},
                         set("신뢰보호/평등의 원칙/권한남용금지 원칙/법치행정/비례/성실의무/부당결부금지".split("/")))
        for label, q, s in [("행정법 일반", "000101", "002201"), ("기타·대응 보류", "000000", "000000")]:
            rows = [r for r in read("law.csv") if r["law"] == label and int(r["round"]) <= 24]
            self.assertEqual("".join(r["questions"] for r in rows), q)
            self.assertEqual("".join(r["subquestions"] for r in rows), s)
