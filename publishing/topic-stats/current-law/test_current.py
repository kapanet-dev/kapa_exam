# SPDX-License-Identifier: AGPL-3.0-only
import csv
import unittest
from unittest.mock import patch
import build


class CurrentLaw(unittest.TestCase):
    def test_reproduction(self):
        for name, data in build.build().items():
            self.assertEqual(
                (build.HERE / name).read_bytes().replace(b"\r\n", b"\n"), data
            )

    def test_rounds(self):
        for unit, expected in (
            ("questions", [3] * 4 + [4] * 15),
            ("subquestions", [4, 6, 6, 6, 6, 6, 6, 7, 6, 8, 6, 7, 8, 8, 7, 7, 8, 8, 7]),
        ):
            rows = list(
                csv.reader(build.build()[unit + ".csv"].decode().splitlines()[1:])
            )
            self.assertEqual([r[0] for r in rows[1:-2]], list(build.LAWS.values()))
            self.assertEqual(
                [sum(map(int, col)) for col in zip(*(r[1:-1] for r in rows[1:-2]))],
                expected,
            )
            for row in rows[-2:]:
                self.assertEqual(list(map(int, row[1:])), expected + [sum(expected)])

    def test_original_issues(self):
        rows = list(
            csv.DictReader(build.build()["evidence.csv"].decode().splitlines()[1:])
        )
        self.assertEqual(len({r["source"] for r in rows}), 52)
        self.assertEqual(len({r["leaf_id"] for r in rows}), 93)
        for r in rows:
            for field in ("source", "leaf_id"):
                self.assertIn(
                    int(r[field].split("compensation_law/")[1][:2]), range(25, 38)
                )
            key = r["source"][-9:-4]
            if key == "25/02":
                self.assertIn("가격공시", r["question_law"])
            if key == "27/04":
                self.assertIn("감정평가사", r["question_law"])
        self.assertEqual(
            [r["anchor"] for r in rows if r["leaf_law"] == "행정기본법"], ["불가쟁력"]
        )

    def test_reject_private_input(self):
        with patch.object(build.Path, "read_text", return_value="24 forbidden"):
            with self.assertRaisesRegex(ValueError, "nonpublic review"):
                build.build()


class Points(unittest.TestCase):
    def test_public_scores(self):
        files = build.build()
        rows = list(csv.reader(files["points.csv"].decode().splitlines()[1:]))
        self.assertEqual(rows[0][1:-1], list(map(str, range(25, 38))))
        self.assertEqual(
            [int(row[-1]) for row in rows[1:]],
            [445, 45, 140, 15, 40, 480, 25, 35, 75, 0, 1300, 1300],
        )
        audit = list(
            csv.DictReader(files["points-evidence.csv"].decode().splitlines()[1:])
        )
        self.assertEqual(len(audit), 93)
        self.assertTrue(all(25 <= int(r["leaf_id"].split("/")[1]) <= 37 for r in audit))
        by_id = {r["leaf_id"]: (r["bucket"], r["points"]) for r in audit}
        self.assertEqual(by_id["compensation_law/27/02#q1"], ("토지보상법", "10"))
        for key in ("26/01", "33/02", "37/03"):
            self.assertEqual(by_id[f"compensation_law/{key}#q1"], ("행정법 일반", "20"))
        self.assertEqual(by_id["compensation_law/30/01#q3"], ("행정법 일반", "15"))

    def test_no_inference(self):
        for text in ("", "15점", "10점 10점"):
            with self.assertRaises(ValueError):
                build.printed(text, [0, len(text)], "10")
        with self.assertRaises(ValueError):
            build.leaf_points(
                "10점", {"nodes": [1, 2]}, {"points_origin": "question_total"}
            )
        with self.assertRaises(ValueError):
            build.points_table(
                build.Counter(), build.Counter({r: 100 for r in build.PUBLIC})
            )
