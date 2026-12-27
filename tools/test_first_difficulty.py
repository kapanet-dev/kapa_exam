# SPDX-License-Identifier: AGPL-3.0-only
import unittest

import runpy
from pathlib import Path

original_scores = runpy.run_path(str(Path(__file__).with_name("first_difficulty.py")))[
    "original_scores"
]


class OriginalScoresTests(unittest.TestCase):
    def test_original_text_controls_scores(self):
        header = "%% kapa: exam=1 subject=civil_law seq=1\n"
        scores = original_scores(
            header + r"\begin{question}{1}甲乙丙丁 무권대리 취소 선의\end{question}"
        )
        self.assertEqual(scores, dict(steps=3, knowledge=3, reading=2, difficulty=3))
        self.assertTrue(all(type(v) is int for v in scores.values()))
        self.assertEqual(
            original_scores(header + r"\begin{question}{1}A\end{question}"),
            dict(steps=1, knowledge=1, reading=1, difficulty=1),
        )

    def test_missing_or_unknown_subject(self):
        for text in (
            "",
            "%% kapa: exam=1\nsubject=economics",
            "%% kapa: subject=other",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                original_scores(text)
