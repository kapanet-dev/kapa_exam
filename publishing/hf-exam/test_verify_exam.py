# SPDX-License-Identifier: AGPL-3.0-only
"""Small in-memory checks, without building a release or reading private labels."""

from pathlib import Path
import runpy
import unittest

verify = runpy.run_path(str(Path(__file__).with_name("verify_exam.py")))
check = verify["verify_rows"]


class ParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first, cls.second = verify["references"]()

    def test_public_generator(self):
        builder = runpy.run_path(str(Path(__file__).with_name("build_exam.py")))
        leaves, labels = builder["load_reviewed_topics"](builder["TOPICS_ROOT"])
        for exam, ref in enumerate((self.first, self.second), 1):
            for config in ("topic_stats", "topic_stats_full"):
                if exam == 2 and config == "topic_stats_full":
                    continue
                items = (
                    (s, n, row["primary"])
                    for (n, s, _), row in labels.items()
                    if s in builder["SUBJECTS"][exam - 1]
                    and (n >= 25 or config.endswith("_full"))
                )
                check(
                    config,
                    ref[config],
                    builder["topic_stats"](items, leaves).to_pylist(),
                )

    def test_corruption(self):
        for config, fields in (
            ("taxonomy", ("id", "label_ko", "path_ko", "area", "subject")),
            ("topic_stats_full", ("leaf", "area", "count", "share")),
        ):
            expected = self.second[config]
            rows = list(expected.values())
            check(config, expected, rows)
            for bad in (rows[1:], [rows[1], *rows[1:]]):
                with self.assertRaises(ValueError):
                    check(config, expected, bad)
            for field in fields:
                value = {"count": 999, "share": -1.0}.get(field, "wrong")
                with self.subTest(field=field), self.assertRaises(ValueError):
                    check(config, expected, [{**rows[0], field: value}, *rows[1:]])

    def test_question_scope(self):
        expected = self.second["original"]
        rows = [
            dict(round=n, subject=s, question_no=q, **v)
            for (n, s, q), v in expected.items()
        ]
        check("original", expected, rows)
        for change in (
            {"round": 19},
            {"round": 24},
            {"topic_primary_id": "wrong"},
            {"topic_primary_path_ko": "wrong"},
            {"topic_secondary_ids": ["wrong"]},
        ):
            with self.assertRaises(ValueError):
                check("original", expected, [{**rows[0], **change}, *rows[1:]])
        full = self.second["topic_stats_full"]
        with self.assertRaises(ValueError):
            check(
                "topic_stats_full",
                full,
                [dict(row, question_no=1) for row in full.values()],
            )
