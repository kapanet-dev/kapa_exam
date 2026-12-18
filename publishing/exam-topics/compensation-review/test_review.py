# SPDX-License-Identifier: AGPL-3.0-only
import csv
import json
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAWS = {"행정기본법", "행정절차법", "행정소송법", "행정심판법", "국가배상법"}


def read(name):
    with (HERE / name).open(encoding="utf-8", newline="") as f:
        next(f)  # SPDX
        return list(csv.DictReader(f))


def source(key):
    return (HERE.parents[2] / "second" / (key + ".tex")).read_text(encoding="utf-8")


class Review(unittest.TestCase):
    def test_coverage(self):
        originals = {}
        for number in range(25, 38):
            path = HERE.parent / "labels/final/compensation_law" / f"{number}.json"
            for row in json.loads(path.read_text(encoding="utf-8"))["rows"]:
                originals[row["id"]] = row["primary"]
        rows = read("classification.csv")
        self.assertEqual(len(rows), 52)
        self.assertEqual([r["id"] for r in rows], sorted(originals))
        for row in rows:
            self.assertTrue(source(row["id"]).strip())
            self.assertEqual(row["original"], originals[row["id"]])
            self.assertIn(row["counted"], LAWS | {row["original"]})
            self.assertTrue(row["issue"].strip())
            related = row["related"].split("|") if row["related"] else []
            self.assertLessEqual(set(related), LAWS - {row["counted"]})
            self.assertEqual(len(related), len(set(related)))

    def test_boundaries(self):
        rows = {r["id"][17:]: r for r in read("classification.csv")}
        for key, law in [
            ("34/02", "행정심판법"),
            ("34/03", "행정소송법"),
            ("27/01", "행정절차법"),
            ("31/02", "국가배상법"),
        ]:
            self.assertEqual(rows[key]["counted"], law)
        self.assertIn("행정소송법", rows["34/02"]["related"])
        self.assertIn("행정기본법", rows["35/01"]["related"])
        for key in ("33/04", "35/04"):
            self.assertNotEqual(rows[key]["counted"], "국가배상법")

    def test_appeal_decision_types(self):
        issues = {r["id"]: r["issue"] for r in read("classification.csv")}
        direct = "compensation_law/31/02"
        order = "compensation_law/36/03"
        self.assertIn("2,000,000원으로 하는 변경재결", source(direct))
        self.assertIn("변경재결", issues[direct])
        self.assertNotIn("변경명령재결", issues[direct])
        self.assertIn("변경하라”는 재결", source(order))
        self.assertIn("변경명령재결", issues[order])

    def test_crosswalk(self):
        rows = read("crosswalk.csv")
        expected = {
            "25/02": "부동산 가격공시에 관한 법률",
            "27/02": "",
            "27/04": "감정평가 및 감정평가사에 관한 법률",
        }
        self.assertEqual(
            [r["id"] for r in rows], ["compensation_law/" + k for k in expected]
        )
        for row in rows:
            self.assertIn(row["as_printed"], source(row["id"]))
            target = expected[row["id"][17:]]
            self.assertEqual(row["current"], target)
            self.assertEqual(row["status"], "topic_only" if target else "unresolved")
            if target:
                self.assertTrue(row["reference"].startswith("https://law.go.kr/"))
            else:
                self.assertEqual(row["reference"], "")


if __name__ == "__main__":
    unittest.main()
