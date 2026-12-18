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

    def test_renewal_scope(self):
        files = build.build()

        def rows(name):
            return csv.DictReader(files[name + ".csv"].decode().splitlines()[1:])

        law = "도시 및 주거환경정비법"
        parents = {"25/01": "조합설립인가", "28/03": "매도청구와 수용재결"}
        leaves = {
            "25/01#q1": (parents["25/01"], "20"),
            "28/03#q1": (parents["28/03"], "10"),
            "28/03#q2": (parents["28/03"], "10"),
            "33/01#q1": ("분양신청 통지와 이전고시", "10"),
        }
        with (build.HERE.parent / "second-details/compensation_law.csv").open(
            encoding="utf8"
        ) as stream:
            next(stream)
            details = list(csv.DictReader(stream))
        topics = {r["id"]: r["topic"] for r in details}
        by_detail = {}
        for row in details:
            self.assertEqual(
                by_detail.setdefault(row["detail"], row["topic"]),
                row["topic"],
                row["id"],
            )
        areas = {}
        for row in rows("evidence"):
            key = row["leaf_id"]
            areas[key] = row["leaf_law"]
            areas[key.split("#")[0]] = row["question_law"]
        self.assertCountEqual([r["id"] for r in details], list(areas))
        expected = parents | {k: v[0] for k, v in leaves.items()}
        for key, area in areas.items():
            short = key.split("/", 1)[1]
            if area == law or short in expected or topics[key] in expected.values():
                self.assertEqual(area, law)
                self.assertEqual(topics[key], expected[short])
        self.assertEqual(
            {
                r["leaf_id"].split("/", 1)[1]: r["points"]
                for r in rows("points-evidence")
                if r["bucket"] == law
            },
            {k: v[1] for k, v in leaves.items()},
        )
        for unit in ("questions", "subquestions"):
            row = next(r for r in rows(unit) if r["law"] == law)
            self.assertEqual([row[str(i)] for i in range(19, 25)], ["0"] * 6)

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
            [425, 50, 45, 140, 15, 40, 450, 25, 35, 75, 0, 1300, 1300],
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
