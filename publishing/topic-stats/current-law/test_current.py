# SPDX-License-Identifier: AGPL-3.0-only
import csv
import unittest
import build


class CurrentLaw(unittest.TestCase):
    def test_reproduction(self):
        for name, data in build.build().items():
            self.assertEqual((build.HERE / name).read_bytes().replace(b"\r\n", b"\n"), data)

    def test_rounds(self):
        for unit, expected in (
            ("questions", [3]*4 + [4]*15),
            ("subquestions", [4,6,6,6,6,6,6,7,6,8,6,7,8,8,7,7,8,8,7]),
        ):
            rows = list(csv.reader(build.build()[unit+".csv"].decode().splitlines()[1:]))
            self.assertEqual([r[0] for r in rows[1:-2]], list(build.LAWS.values()))
            self.assertEqual([sum(map(int, col)) for col in zip(*(r[1:-1] for r in rows[1:-2]))], expected)
            for row in rows[-2:]:
                self.assertEqual(list(map(int, row[1:])), expected + [sum(expected)])

    def test_original_issues(self):
        rows = list(csv.DictReader(build.build()["evidence.csv"].decode().splitlines()[1:]))
        self.assertEqual(len({r["source"] for r in rows}), 72)
        self.assertEqual(len({r["leaf_id"] for r in rows}), 127)
        for r in rows:
            key = r["source"][-9:-4]
            if key in ("19/02", "21/02", "25/02"):
                self.assertIn("가격공시", r["question_law"])
            if key in ("20/03", "21/03", "24/03", "27/04"):
                self.assertIn("감정평가사", r["question_law"])
        self.assertEqual([r["anchor"] for r in rows if r["leaf_law"] == "행정기본법"], ["불가쟁력"])
