# SPDX-License-Identifier: AGPL-3.0-only
"""Synthetic overlay fixtures; no real question edits or network requests."""

import copy
from email.message import Message
from datetime import date
import io
from threading import Event
import json
import os
import sys
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unicodedata import normalize
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import (
        build,
        ci_changes,
        revised_blind,
        revised_build,
        revised_index,
        revised_issue,
        revised_recheck,
        validate_revised as v,
    )
else:
    import build
    import ci_changes
    import revised_blind
    import revised_build
    import revised_index
    import revised_issue
    import revised_recheck
    import validate_revised as v

QID = "civil_law/25/04"
SOURCE = v.ROOT / "revised"
HEADER = "%% kapa: exam=1 round=25 year=2014 period=1 form=A subject=civil_law subject_ko=민법 seq=4 number=4"
FRAGMENT = r"""\begin{question}{4}
합성 문항?
\begin{choices}
\item 가
\item 나
\item 다
\item 라
\item 마
\end{choices}
\end{question}"""
ORIGINAL = HEADER + "\n%% source: 합성\n" + FRAGMENT + "\n\\answer{1}\n"
REVISED = (
    HEADER
    + "\n%% revision: as_of=2026-11-20\n"
    + FRAGMENT.replace("합성 문항?", "새 합성 문항?")
    + "\n"
)
PEOPLE = [
    {"role": "author", "id": "model:gpt-6.2-sol"},
    {"role": "independent", "id": "model:gpt-6.2-astra"},
]


def revised_fragment(text):
    return (text.partition(r"\end{question}")[0] + "\\end{question}\n").replace(
        "\n", "\n%% revision: as_of=2026-11-20\n", 1
    )


def stem_edit(text):
    return re.sub(
        r"(\\begin\{question\}\{[0-9]+\}\n)",
        r"\1합성 점검.\n",
        revised_fragment(text),
        count=1,
    )


def links(*targets, role="direct"):
    return [{"target": target, "role": role} for target in targets]


def sample():
    return {
        "status": "answer-changed",
        "as_of": "2026-11-20",
        "original_sha256": v.digest(ORIGINAL.encode()),
        "context_sha256": v.digest(b""),
        "changes": [
            {"kind": "law-amendment", "target": "answer", "summary": "합성 기준 변경."}
        ],
        "basis": [
            {
                "type": "statute",
                "law_name": "가상법",
                "article": "제1조",
                "promulgation_number": "가상 제1호",
                "promulgated_on": "2026-01-01",
                "effective_on": "2026-02-01",
                "mst": "1",
                "source_url": "https://www.law.go.kr/example",
                "retrieved_at": "2026-10-01",
                "quote": "가상 원문.",
                "quote_sha256": v.digest("가상 원문.".encode()),
                "supports": links("change:1", *sorted(v.CHOICES)),
                "verified_by": copy.deepcopy(PEOPLE),
            }
        ],
        "answer": 2,
        "reviewers": copy.deepcopy(PEOPLE),
        "review_state": "draft",
        "revision": 1,
        "issue_history": [],
        "content_sha256": "0" * 64,
    }


def exam_date_sample():
    text = "가상 공고\n기준일 2001년 6월 1일\n제1차 시험: 2001.7.05 (목)"
    return {
        "round": 25,
        "first_exam_date": "2001-07-05",
        "source_kind": "secondary-repost",
        "notice": {"agency": "가상기관", "number": "가상 제1호", "date": "2001-06-01"},
        "sources": [
            {
                "url": "https://repost.example/notice",
                "retrieved_at": "2001-06-01",
                "quote": text,
                "quote_sha256": v.digest(text.encode("utf-8")),
            }
        ],
        "applicable_law_rule": None,
        "verified_by": copy.deepcopy(PEOPLE[:1]),
        "note": "합성 예시.",
    }


class OverlayTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.original = self.root / f"{QID}.tex"
        self.ledger = self.root / f"revised/{QID}.yaml"
        self.overlay_tex = self.ledger.with_suffix(".tex")
        self.original.parent.mkdir(parents=True)
        self.ledger.parent.mkdir(parents=True)
        self.original.write_bytes(ORIGINAL.encode())
        for name in (
            "subjects.json",
            "revised/ledger.schema.json",
            "revised/basis-hosts.json",
            "revised/reviewers.json",
            "revised/subject-policy.json",
            "revised/exam-dates.schema.json",
        ):
            shutil.copyfile(v.ROOT / name, self.root / name)
        self.registry = self.root / "revised/exam-dates.json"
        self.write_registry()
        self.data = sample()

    def write_registry(self, *rounds):
        self.registry.write_bytes(v.canonical_json({"rounds": list(rounds)}))

    def write(self):
        fragment = self.overlay_tex.read_bytes() if self.overlay_tex.exists() else None
        self.data["content_sha256"] = v.content_sha256(self.data, fragment)
        self.ledger.write_text(json.dumps(self.data), encoding="utf-8")

    def registry_error(self, pattern, **options):
        _, errors = v.load_overlay(self.root, **options)
        self.assertEqual(len(errors), 1, errors)
        self.assertRegex(errors[0], r"^revised/exam-dates\.json: .*" + pattern)

    def test_summary_by_round(self):
        capture = io.StringIO()

        def overlay(*args, warnings, **kwargs):
            detail = ": basis[1].source_url: RL001 private"
            warnings.extend(["revised/civil_law/20/01" + detail] * 2)
            warnings.append("revised/civil_law/20/02" + detail)
            warnings.append("revised/civil_law/21/01" + detail)
            return {}, ["private"]

        with (
            patch.object(v, "load_overlay", overlay),
            patch.object(capture, "reconfigure", create=True),
            redirect_stdout(capture),
        ):
            self.assertEqual(v.main(["--summary-by-round"]), 1)
        self.assertEqual(
            capture.getvalue(),
            "ERROR unknown other: 1\n"
            "WARN civil_law/20 RL001: 3 (questions: 2)\n"
            "WARN civil_law/21 RL001: 1 (questions: 1)\n"
            "revised ledgers: 0  errors: 1  warnings: 4\n",
        )

    def test_review_summary(self):
        capture = io.StringIO()
        finding = "revised/private: basis[1].source_url: RL001 detail"

        def overlay(*args, warnings, **kwargs):
            warnings.extend([finding, finding])
            return {}, ["private"]

        with (
            patch.object(v, "load_overlay", overlay),
            patch.object(capture, "reconfigure", create=True),
            redirect_stdout(capture),
        ):
            self.assertEqual(v.main(["--summary"]), 1)
        self.assertEqual(
            capture.getvalue(),
            "ERROR other: 1\nWARN RL001: 2\nrevised ledgers: 0  errors: 1  warnings: 2\n",
        )

    def test_review_dated_drf_target_and_mode(self):
        item = self.data["basis"][0]
        item["source_url"] = (
            "https://law.go.kr/DRF/lawService.do?efYd=20260201&target=law"
        )
        self.write()
        warnings = []
        self.assertEqual(
            v.load_overlay(self.root, warnings=warnings), ({QID: self.data}, [])
        )
        self.assertEqual(len(warnings), 1)
        self.assertIn(f"{QID}: basis[1].source_url: RL001", warnings[0])
        self.data.update(review_state="accepted", issue=1)
        self.write()
        path = f"revised/{QID}.yaml"
        for scope in ((), ["revised/civil_law/25/03.yaml"]):
            local = []
            self.assertEqual(
                v.load_overlay(
                    self.root, default_bound=True, review_paths=scope, warnings=local
                ),
                ({QID: self.data}, []),
            )
            self.assertEqual(local, warnings)
        self.assertEqual(
            v.load_overlay(self.root, default_bound=True, review_paths=[path]),
            ({}, warnings),
        )
        with (
            patch.object(ci_changes, "ROOT", self.root),
            self.assertRaisesRegex(SystemExit, "RL001"),
        ):
            ci_changes.review_policy([path], "HEAD", True)
        for url in (
            "https://www.law.go.kr/DRF/lawService.do?target=eflaw&efYd=20260201",
            "https://law.go.kr/DRF/lawService.do?target=law#efYd=20260301",
            "https://law.go.kr/LSW/lsInfoR.do?efYd=20260201",
        ):
            with self.subTest(url=url):
                item["source_url"] = url
                self.write()
                self.assertEqual(
                    v.load_overlay(self.root, default_bound=True, review_paths=[path]),
                    ({QID: self.data}, []),
                )

    def test_review_scope_uses_pr_head_not_checkout(self):
        def git(*args):
            return (
                subprocess.check_output(["git", *args], cwd=self.root).decode().strip()
            )

        path = f"revised/{QID}.yaml"
        git("init", "-q")
        git("config", "user.email", "test@example.invalid")
        git("config", "user.name", "CI test")
        git("add", ".")
        git("commit", "-qm", "base")
        ancestor = git("rev-parse", "HEAD")
        self.write()
        git("add", path)
        git("commit", "-qm", "PR adds ledger")
        head = git("rev-parse", "HEAD")
        git("checkout", "-q", "--detach", ancestor)
        # A base-only file must not be treated as a PR change.
        (self.root / "revised/base-only").touch()
        git("add", ".")
        git("commit", "-qm", "base advances")
        # patch.dict clears and repopulates the process environment on exit.
        # On Windows that can drop empty Git config values for later tests.
        env = dict(os.environ, CI_EVENT="", CI_BASE="", CI_PR_HEAD="")
        with patch.object(os, "environ", env):
            self.assertFalse(v._review_diff_paths(self.root))
            env.update(CI_BASE=git("rev-parse", "HEAD"), CI_PR_HEAD=head)
            self.assertEqual(set(filter(None, v._review_diff_paths(self.root))), {path})

    def test_review_efyd_shape_and_scope(self):
        item = self.data["basis"][0]
        for value in ("", "2026-02-01", "20260230", "20260201&efYd=20260101"):
            with self.subTest(value=value):
                self.assertRegex(
                    list(v._link_findings(item, "https://law.go.kr/?efYd=" + value))[0],
                    "^RL002",
                )
        self.assertEqual(
            list(v._link_findings(item, "https://example.org/?efYd=20260230")), []
        )

    def test_review_linked_date_basis_and_pending_location(self):
        item = self.data["basis"].pop()
        self.data["pending_amendments"] = [item]
        item["permalink"] = "https://www.law.go.kr/LSW/lsInfoR.do?efYd=20260201"
        for basis, day, code in (
            (None, "2026-01-31", "RL003"),
            ("version", "2026-02-02", "RL003"),
            ("version", "2026-02-01", None),
            ("provision", "2026-01-31", None),
            ("provision", "2026-02-01", None),
            ("provision", "2026-02-02", "RL004"),
        ):
            with self.subTest(basis=basis, day=day):
                item["effective_on"] = day
                if basis:
                    item["effective_on_basis"] = basis
                findings = list(v.review_findings(self.data, v.CHOICES))
                if code:
                    self.assertEqual(len(findings), 1)
                    self.assertIn(
                        f"pending_amendments[1].permalink: {code}", findings[0]
                    )
                else:
                    self.assertEqual(findings, [])

    def test_review_clause_grammar(self):
        item = self.data["basis"][0]
        for label, valid in (
            ("제2조", True),
            ("제16조의3제1항", True),
            ("제2조제19호의2", True),
            ("제16조의3 제1항 제19호의2 하목", True),
            ("제16조의31목", False),
            ("제2조제19의2호", False),
            ("제2조제2호제1항", False),
            ("제2조제2호각목", False),
            ("제2조제1 9호", False),
            ("제8조 1호", False),
            ("별표 1 제2호", True),
            ("별표 1의2", True),
            ("별표 1 비고 제3호", True),
            ("별표 3 제2호더목", True),
            ("별표 1 표 공장용지 행", True),
            ("제2조 표 (20미터 미만 행)", True),
            ("제2조 각 호 외의 부분", True),
            ("제2조제1항 각 호 외의 부분", True),
            ("제3조제2호가목 1)", True),
            ("별표 2 제1호다목(3)", True),
            ("제1조본문", True),
            ("제2조제1호 본문 및 단서", True),
            ("부칙(제21880호) 제5조", True),
            ("부칙(법률 제471호) 제14조", True),
            ("별표 3 제2호너목2) 행", True),
            ("별지 제3호서식 뒷면 제10조 본문", True),
            ("별지 제3호서식 뒷면 제10조제3호", True),
            ("별지 제2호서식(표준지공시지가 조사ㆍ평가보고서)", True),
            ("별표 2 제1의2호", False),
            ("별표 2 31목", False),
            ("제3조제2호가목 1) 설명 추가", False),
        ):
            with self.subTest(label=label):
                item["article"] = label
                findings = list(v.review_findings(self.data, v.CHOICES))
                if valid:
                    self.assertEqual(findings, [])
                else:
                    self.assertIn("basis[1].article: RL005", findings[0])

    def test_review_combination_truth_table(self):
        self.data.update(status="valid", answer=1)
        good = "공식 정답 ①: ㄱ○ ㄴ○ ㄷ× ㄹ× ㅁ×"
        bad = "공식 정답 ①: ①○ ②○ ③× ④× ⑤×"
        for targets, point, flagged in (
            (v.CHOICES, bad, False),
            ({"statement:ㄱ"}, bad, False),
            (None, good, False),
            (None, "공식 정답 ①○", False),
            (None, "정답: ①○ ②× ③× ④× ⑤×", False),
            (None, bad, True),
        ):
            with self.subTest(point=point, targets=targets):
                self.data["open_points"] = [point]
                judged = targets or {f"statement:{c}" for c in "ㄱㄴㄷㄹㅁ"}
                findings = list(v.review_findings(self.data, judged))
                if flagged:
                    self.assertIn("open_points[1]: RL006", findings[0])
                else:
                    self.assertEqual(findings, [])

    def test_review_quote_hash_remains_a_hard_draft_error(self):
        self.data["basis"][0]["quote"] += " "
        self.write()  # The ledger hash is current; the exact quote hash is not.
        _, errors = v.load_overlay(self.root, warnings=[])
        self.assertIn("basis[1]: quote_sha256 mismatch", errors[0])

    def test_blind_cli_uses_only_original_round_context_in_both_modes(self):
        self.overlay_tex.write_text(REVISED, encoding="utf-8")
        self.overlay_tex.with_name("00.tex").write_text(
            "not the original context", encoding="utf-8"
        )
        self.ledger.mkdir()  # Any attempt to read it as a file would fail.
        common = self.original.with_name("00.tex")
        premise = r"공통 조건: 10\% 적용."
        for present in (False, True):
            if present:
                common.write_text(
                    "%% hidden metadata\n" + premise + r"\reviewflag{secret} % note",
                    encoding="utf-8",
                )
            for mode, stem in (
                ("--original", "합성 문항?"),
                ("--revised", "새 합성 문항?"),
            ):
                with (
                    self.subTest(present=present, mode=mode),
                    patch.object(revised_blind, "ROOT", self.root),
                ):
                    with (
                        io.TextIOWrapper(io.BytesIO(), encoding="utf-8") as out,
                        redirect_stdout(out),
                    ):
                        self.assertEqual(revised_blind.main([QID, mode]), 0)
                        out.flush()
                        expected = (
                            (premise + "\n\n" if present else "")
                            + FRAGMENT.replace("합성 문항?", stem)
                            + "\n"
                        )
                        self.assertEqual(
                            out.buffer.getvalue().decode().splitlines(),
                            expected.splitlines(),
                        )

    def test_blind_rejects_symlink_in_original_context_path(self):
        relative = Path(QID).with_name("00.tex")
        for link in (relative, relative.parent):
            with (
                self.subTest(link=link),
                patch.object(revised_blind, "ROOT", self.root),
                patch.object(
                    Path,
                    "is_symlink",
                    autospec=True,
                    side_effect=lambda p: p == self.root / link,
                ),
            ):
                with self.assertRaisesRegex(ValueError, "symlink"):
                    revised_blind._read_fragment(relative, optional=True)

    def test_exam_dates_valid_repost_and_official(self):
        entry = exam_date_sample()
        self.write_registry(entry)
        self.assertEqual(v.load_overlay(self.root), ({}, []))
        entry.update(source_kind="official", notice={})
        for host in ("www.q-net.or.kr", "gwanbo.go.kr", "www.molit.go.kr"):
            with self.subTest(host=host):
                entry["sources"][0]["url"] = f"https://{host}/notice"
                self.write_registry(entry)
                self.assertEqual(v.load_overlay(self.root), ({}, []))

    def test_exam_dates_repost_allows_same_notice_law_rule_without_warning(self):
        entry = exam_date_sample()
        for rule in (None, "시험일 현재 시행 중인 법령을 적용한다."):
            with self.subTest(rule=rule):
                warnings = []
                self.write_registry(entry | {"applicable_law_rule": rule})
                self.assertEqual(v.load_overlay(self.root, warnings=warnings), ({}, []))
                self.assertEqual(warnings, [])

    def test_exam_dates_round_and_json_must_be_unique(self):
        entry = exam_date_sample()
        self.write_registry(entry, entry | {"note": "다른 항목."})
        self.registry_error("round 25: duplicate round")
        self.registry.write_bytes(b'{"rounds": [], "rounds": []}')
        self.registry_error("duplicate JSON key")
        self.registry.unlink()
        self.registry_error("expected a regular file")

    def test_exam_dates_hash_and_date_numbers(self):
        entry = exam_date_sample()
        source = entry["sources"][0]
        source["quote"] = "제1차 시험: 2001.7.15 (일)"
        self.write_registry(entry)
        self.registry_error("quote_sha256 mismatch")
        source["quote_sha256"] = v.digest(source["quote"].encode("utf-8"))
        self.write_registry(entry)
        self.registry_error("quote must contain the year, month and day")

    def test_exam_dates_quote_requires_month_day_expression(self):
        entry = exam_date_sample() | {"first_exam_date": "2009-07-05"}
        for quote, valid in (
            ("2009년도 공고 제7호. 제출 서류 5부.", False),
            ("2009년도 공고\n시험일 7.5(일)", True),
            ("2009년도 공고\n시험일 7월 5일", True),
            ("제1차 시험: 2009.7.5", True),
            ("제1차 시험: 2009-07-05", True),
            ("2009년도 공고\n시험일 7/5", True),
            ("2009년도 공고\n시험일 7. 5", True),
            ("2009년도 공고\n7월\n5일", True),
            ("2009년도 공고\n7월\n제출 서류\n5일", False),
            ("2009년도 공고\n접수는 17.5(일), 시험은 7.50로 표기", False),
            ("12009년 공고\n시험일 7.5", False),
        ):
            with self.subTest(quote=quote):
                entry["sources"][0].update(
                    quote=quote, quote_sha256=v.digest(quote.encode("utf-8"))
                )
                self.write_registry(entry)
                if valid:
                    self.assertEqual(v.load_overlay(self.root), ({}, []))
                else:
                    self.registry_error("month and day must form a date expression")

    def test_exam_dates_reject_score_and_notice_number_but_accept_date_notations(self):
        entry = exam_date_sample() | {"first_exam_date": "2009-07-05"}
        for text, valid in (
            ("점수 7.5점", False),
            ("점수 7.5 점", False),
            ("공고 제7-5호", False),
            ("공고 제 7-5 호", False),
            ("시험일 7. 5.(일)", True),
            ("시험일 7월5일", True),
            ("시험일 7.\n5.(일)", True),
            ("시험일 7월\n5일", True),
        ):
            with self.subTest(text=text):
                quote = "2009년도 공고\n" + text
                entry["sources"][0].update(
                    quote=quote, quote_sha256=v.digest(quote.encode("utf-8"))
                )
                self.write_registry(entry)
                if valid:
                    self.assertEqual(v.load_overlay(self.root), ({}, []))
                else:
                    self.registry_error("month and day must form a date expression")

    def test_quote_date_allowlist_boundaries_and_particles(self):
        exam = date(2009, 7, 5)
        allowed = (
            "7월5일",
            "07 월 05 일",
            "7월\n5일",
            "7.5",
            "7. 5",
            "7. 5.(일)",
            "7.\r\n5.",
            "7/5",
            "2009-07-05",
            "시험은 7/5부터 실시",
        )
        allowed += tuple(
            "7.5" + suffix for suffix in ("\n다음", "~", "∼", ",", ")", "(")
        )
        allowed += tuple(
            "7/5" + particle + " 실시"
            for particle in ("부터", "까지", "에", "은", "는", "이", "가", "로", "자")
        )
        rejected = (
            "07-05",
            "2009-7-5",
            "7 / 5",
            "7.\n\n5.",
            "7월\n\n5일",
            "7/5.",
            "공고 제7-5 호에서",
            "공고 제7.5(일)",
            "공고 제2009-07-05",
            "제7월5일",
            "7.5시험",
            "7/50까지",
            "점수 7.5 점입니다",
            "7.5\n점",
            "7.5 %",
        )
        for valid, cases in ((True, allowed), (False, rejected)):
            for text in cases:
                with self.subTest(text=text):
                    self.assertEqual(
                        v._quote_has_date("2009년도 공고\n" + text, exam), valid
                    )

    def test_quote_iso_date_accepts_punctuation_and_particles_without_separator(self):
        exam = date(2009, 7, 5)
        for quote in ("제1차 시험: 2009-07-05.", "제1차 시험: 2009-07-05에서 실시"):
            with self.subTest(quote=quote):
                self.assertTrue(v._quote_has_date(quote, exam))

    def test_exam_dates_accepts_iso_date_before_time_on_next_line(self):
        entry = exam_date_sample() | {"first_exam_date": "2009-07-05"}
        quote = "제1차 시험일: 2009-07-05\n시간: 09:30"
        entry["sources"][0].update(
            quote=quote, quote_sha256=v.digest(quote.encode("utf-8"))
        )
        self.write_registry(entry)
        self.assertEqual(v.load_overlay(self.root), ({}, []))

    def test_quote_iso_date_rejects_adjacent_digits(self):
        exam = date(2009, 7, 5)
        for token in ("12009-07-05", "2009-07-051"):
            with self.subTest(token=token):
                self.assertFalse(v._quote_has_date("2009년도 공고\n" + token, exam))

    def test_quote_iso_date_requires_the_matching_year_within_token(self):
        exam = date(2009, 7, 5)
        quote = "2009년도 공고\n2008-07-05"
        self.assertFalse(v._quote_has_date(quote, exam))
        self.assertTrue(v._quote_has_date(quote + "\n제1차 시험: 7월 5일", exam))

    def test_quote_date_rejects_unit_prefixes_even_after_line_break(self):
        exam = date(2009, 7, 5)
        for unit in (
            "점",
            "호",
            "%",
            "％",
            "부",
            "명",
            "개",
            "원",
            "배",
            "회",
            "차",
            "년",
            "학점",
            "시간",
            "분",
            "초",
        ):
            for token in ("7.5", "7월5일", "7. 5.", "7/5", "2009-07-05"):
                for space in ("", " ", "\n"):
                    with self.subTest(unit=unit, token=token, space=space):
                        self.assertEqual(
                            v._quote_has_date(
                                f"2009년 공고\n{token}{space}{unit}입니다", exam
                            ),
                            token == "2009-07-05",
                        )

    def test_exam_dates_reject_future_first_exam_date(self):
        entry = exam_date_sample() | {"first_exam_date": "9999-07-05"}
        quote = "제1차 시험: 9999.7.5"
        entry["sources"][0].update(
            quote=quote, quote_sha256=v.digest(quote.encode("utf-8"))
        )
        self.write_registry(entry)
        self.registry_error("first_exam_date is in the future")

    def test_exam_dates_calendar_and_order(self):
        for field, value, message in (
            ("first_exam_date", "2001-02-29", "calendar date"),
            ("date", "2001-07-06", "notice.date must be on or before"),
            ("retrieved_at", "2001-05-31", "retrieved_at precedes"),
            ("retrieved_at", "9999-01-01", "retrieved_at is in the future"),
        ):
            entry = exam_date_sample()
            target = {"date": entry["notice"], "retrieved_at": entry["sources"][0]}.get(
                field, entry
            )
            target[field] = value
            with self.subTest(field=field, value=value):
                self.write_registry(entry)
                self.registry_error(message)

    def test_exam_dates_official_host_rejected_and_basis_hosts_unchanged(self):
        entry = exam_date_sample() | {"source_kind": "official"}
        self.write_registry(entry)
        self.registry_error("allowed primary-source HTTPS host")
        entry["source_kind"] = "secondary-repost"
        self.write_registry(entry)
        for url in (entry["sources"][0]["url"], "https://www.q-net.or.kr/notice"):
            with self.subTest(url=url):
                self.data["basis"][0]["source_url"] = url
                self.error("allowed statute primary-source HTTPS host")
        # Q-Net is for the registry, not an expansion of ledger rule hosts.
        _, (_, hosts, _, _) = v.load_config(self.root)
        self.assertNotIn("www.q-net.or.kr", hosts["rule"])

    def test_exam_dates_repost_requires_all_notice_fields(self):
        for key in ("agency", "number", "date"):
            entry = exam_date_sample()
            del entry["notice"][key]
            self.write_registry(entry)
            with self.subTest(key=key):
                self.registry_error(r"notice: missing keys " + key)

    def test_exam_dates_repost_rejects_unsafe_url_forms(self):
        entry = exam_date_sample()
        for url in (
            "http://repost.example/notice",
            "https://user@repost.example/notice",
            "https://repost.example:443/notice",
            "https://127.0.0.1/notice",
            "https://[::1]/notice",
            "https://127.1/notice",
            "https://0x7f.0x1/notice",
        ):
            with self.subTest(url=url):
                entry["sources"][0]["url"] = url
                self.write_registry(entry)
                self.registry_error("explicit HTTPS hostname")

    def test_exam_dates_default_branch_requires_two_roster_ids(self):
        entry = exam_date_sample()
        self.write_registry(entry)
        self.assertEqual(v.load_overlay(self.root), ({}, []))
        missing_review = (
            "requires exactly one author and a different independent reviewer"
        )
        self.registry_error(missing_review, default_bound=True)
        with patch.object(ci_changes, "ROOT", self.root):
            with self.assertRaisesRegex(SystemExit, missing_review):
                ci_changes.review_policy(["revised/exam-dates.json"], None, True)
        author, independent = PEOPLE
        for second, message in (
            (author, "duplicate items"),
            (independent | {"id": author["id"]}, "different, unique identities"),
            (
                independent | {"id": "model:unknown"},
                "unknown or noncanonical reviewer ID",
            ),
        ):
            with self.subTest(second=second):
                self.write_registry(entry | {"verified_by": [author, second]})
                self.registry_error(message)
                self.registry_error(message, default_bound=True)
        self.write_registry(entry | {"verified_by": PEOPLE})
        self.assertEqual(v.load_overlay(self.root, default_bound=True), ({}, []))

    def test_exam_dates_verifier_roles_and_legacy_string_array(self):
        entry = exam_date_sample()
        self.write_registry(
            entry | {"verified_by": [person["id"] for person in PEOPLE]}
        )
        self.registry_error(r"verified_by\[1\]: expected object")
        self.write_registry(entry | {"verified_by": PEOPLE[1:]})
        self.registry_error("requires at least one author")
        authors = [PEOPLE[0], PEOPLE[1] | {"role": "author"}]
        self.write_registry(entry | {"verified_by": authors})
        self.assertEqual(v.load_overlay(self.root), ({}, []))
        independent = {"role": "independent", "id": "model:gpt-6.1-terra"}
        self.write_registry(entry | {"verified_by": authors + [independent]})
        self.registry_error("requires exactly one author", default_bound=True)

    def test_exam_dates_registry_text_requires_visible_characters(self):
        zero_width_space = chr(0x200B)
        for field, invisible in (
            ("notice.number", zero_width_space),
            ("notice.agency", "\x01" + chr(0x200D)),
            ("note", chr(0x3164) + chr(0xFEFF)),
            ("sources[1].quote", zero_width_space),
        ):
            with self.subTest(field=field):
                entry = exam_date_sample()
                if field.startswith("notice."):
                    entry["notice"][field.split(".")[1]] = invisible
                elif field == "note":
                    entry["note"] = invisible
                else:
                    entry["sources"][0].update(
                        quote=invisible,
                        quote_sha256=v.digest(invisible.encode("utf-8")),
                    )
                self.write_registry(entry)
                self.registry_error(re.escape(field) + ": requires a visible character")

    def test_exam_dates_source_quote_requires_visible_characters(self):
        entry = exam_date_sample()
        for quote in ("\u0000", chr(0x200B)):
            with self.subTest(quote=quote):
                entry["sources"][0].update(
                    quote=quote, quote_sha256=v.digest(quote.encode("utf-8"))
                )
                self.write_registry(entry)
                self.registry_error(
                    r"sources\[1\]\.quote: requires a visible character"
                )

    def test_exam_dates_registry_rejects_combining_marks_alone(self):
        for note in ("ः", "͏️", "́⃝"):
            with self.subTest(note=note):
                self.write_registry(exam_date_sample() | {"note": note})
                self.registry_error("note: requires a visible character")
        self.write_registry(
            exam_date_sample() | {"note": "अः"}
        )  # Letter + spacing mark (Mc)
        self.assertEqual(v.load_overlay(self.root), ({}, []))

    def test_registry_text_accepts_lnps_except_blank_glyphs(self):
        for value in ("한", "5", ".", "+"):
            with self.subTest(value=value):
                v._check_registry_text(value)
        for blank in "ᅟᅠ⠀ㅤﾠ":
            with (
                self.subTest(blank=blank),
                self.assertRaisesRegex(ValueError, "requires a visible character"),
            ):
                v._check_registry_text(blank)

    def test_exam_dates_warn_only_for_registered_round_open_points(self):
        self.data["open_points"] = ["독립 검토: 기준일 미확정, 두 판본을 비교함."]
        self.write()
        entry = exam_date_sample()
        for round_number in (24, 25):
            self.write_registry(entry | {"round": round_number})
            capture = io.StringIO()
            with (
                patch.object(v, "ROOT", self.root),
                patch.object(capture, "reconfigure", create=True),
                redirect_stdout(capture),
            ):
                self.assertEqual(v.main([]), 0)
            if round_number == 25:
                self.assertIn(f"WARN revised/{QID}:", capture.getvalue())
                self.assertIn("기준일 미확정", capture.getvalue())
                self.assertIn("errors: 0  warnings: 1", capture.getvalue())
            else:
                self.assertIn("errors: 0  warnings: 0", capture.getvalue())

    def test_exam_dates_open_point_warning_ignores_spacing_and_nfd(self):
        self.write_registry(exam_date_sample())
        for point in ("기준일  미확정", normalize("NFD", "기준일 미확정")):
            with self.subTest(point=point):
                self.data["open_points"] = [point]
                self.write()
                warnings = []
                self.assertEqual(
                    v.load_overlay(self.root, warnings=warnings), ({QID: self.data}, [])
                )
                self.assertEqual(len(warnings), 1)
                self.assertIn("기준일 미확정", warnings[0])

    def test_statuses_and_multi_answers(self):
        self.write()
        self.assertEqual(v.load_overlay(self.root), ({QID: self.data}, []))
        for status, target, answer in (
            ("revised", "stem", 1),
            ("obsolete", "question", None),
            ("valid", None, 1),
            ("unreviewed", None, None),
        ):
            with self.subTest(status=status):
                self.data = sample()
                self.data.update(status=status, answer=answer)
                if status == "revised":
                    self.overlay_tex.write_bytes(REVISED.encode())
                if target:
                    self.data["changes"][0]["target"] = target
                else:
                    self.data["changes"] = []
                    self.data["basis"][0]["supports"].remove(links("change:1")[0])
                if status == "valid":
                    self.data["review_state"] = "accepted"
                if status == "unreviewed":
                    self.data.update(
                        unreviewed_reason="미확인", basis=[], reviewers=PEOPLE[:1]
                    )
                self.write()
                if status == "obsolete":
                    self.assertEqual(
                        v.load_overlay(self.root, strict_obsolete=False),
                        ({QID: self.data}, []),
                    )
                else:
                    self.assertEqual(v.load_overlay(self.root), ({QID: self.data}, []))
                self.overlay_tex.unlink(missing_ok=True)

    def error(self, pattern):
        self.write()
        entries, errors = v.load_overlay(self.root)
        self.assertNotIn(QID, entries)
        self.assertRegex("\n".join(errors), pattern)

    def test_schema_and_answer_reject_wrong_types_and_unsorted_values(self):
        for answer in (True, 0, 6, None, "1", "3|2", "2|2", 1):
            self.data["answer"] = answer
            with self.subTest(answer=answer):
                self.error("answer")
        self.data = sample()
        self.data["as_of"] = "2026-02-30"
        self.error("calendar date")
        self.ledger.write_text(
            '{"status":"valid","status":"revised"}', encoding="utf-8"
        )
        self.assertIn("duplicate JSON key", v.load_overlay(self.root)[1][0])

    def test_original_hash_missing_original_orphan_and_english(self):
        self.original.write_bytes(b"changed")
        self.error("original_sha256.*재검토")
        self.original.unlink()
        self.error("original question does not exist")
        self.ledger.unlink()
        self.overlay_tex.write_bytes(REVISED.encode())
        (self.root / "revised/english").mkdir()
        (self.ledger.parent / "04.yml").touch()
        errors = "\n".join(v.load_overlay(self.root)[1])
        for message in ("orphan TeX", "unexpected overlay entry", "english excluded"):
            self.assertIn(message, errors)

    def test_revised_tex_iff_header_choices_and_fragment_only(self):
        self.overlay_tex.write_bytes(REVISED.encode())
        self.error("if and only if")
        self.data["status"] = "revised"
        self.data["changes"] = [
            {"kind": "law-amendment", "target": "stem", "summary": "수정"}
        ]
        self.data["answer"] = 1
        for edited, pattern in (
            (REVISED.replace("number=4", "number=5"), "identity"),
            (REVISED.replace("2026-11-20", "2026-11-19"), "revision:"),
            (REVISED.replace(r"\item 마", "마"), "five items"),
            (REVISED.replace("{question}{4}", "{question}{5}"), "printed number"),
            (REVISED.replace("새 합성", "합성"), "no content change"),
            (REVISED + "\\answer{2}", "answer macro"),
            ("\\usepackage{x}\n" + REVISED, "preamble"),
        ):
            with self.subTest(pattern=pattern):
                self.overlay_tex.write_bytes(edited.encode())
                self.error(pattern)
        self.overlay_tex.unlink()
        self.error("if and only if")

    def test_source_hosts_hash_dates_and_all_choice_references(self):
        for field, value, pattern in [
            ("source_url", "http://law.go.kr/", "primary-source"),
            ("source_url", "https://law.go.kr.evil.example/", "primary-source"),
            ("source_url", "https://law.go.kr@evil.example/", "primary-source"),
            ("source_url", "https://law.go.kr:443/", "primary-source"),
            ("quote", "변조된 발췌", "quote_sha256"),
            ("retrieved_at", "9999-01-01", "retrieved_at is in the future"),
            ("effective_on", "2026-11-21", "pending_amendments"),
            ("promulgated_on", "2026-11-21", "not promulgated"),
            ("supports", links("change:2"), "nonexistent change"),
            ("supports", links("change:1", "choice:1"), "basis supports missing"),
            ("supports", links(*sorted(v.CHOICES)), "basis supports missing: change:1"),
        ]:
            self.data = sample()
            self.data["basis"][0][field] = value
            with self.subTest(field=field, value=value):
                self.error(pattern)
        self.assertFalse(v.allowed_url("https://example.go.kr/", ["*.go.kr"]))
        self.assertFalse(v.allowed_url("https://xn--hello.go.kr/", ["xn--hello.go.kr"]))
        self.assertFalse(v.allowed_url("https://example.go.kr.evil/", ["*.go.kr"]))
        self.assertFalse(v.allowed_url("https://go.kr/", ["*.go.kr"]))

    def test_ledger_and_pending_quotes_require_visible_characters(self):
        basis = self.data["basis"][0]
        pending = basis | {"effective_on": "2027-04-01", "supports": []}
        self.data["pending_amendments"] = [pending]
        for field, item in (("basis", basis), ("pending_amendments", pending)):
            for quote in ("\u0000", chr(0x200B), chr(0x3164) + chr(0x2800)):
                with self.subTest(field=field, quote=quote):
                    item.update(
                        quote=quote, quote_sha256=v.digest(quote.encode("utf-8"))
                    )
                    self.error(rf"{field}\[1\]: quote: requires a visible character")
            quote = chr(0x200B) + "."
            item.update(quote=quote, quote_sha256=v.digest(quote.encode("utf-8")))
            self.write()
            self.assertEqual(v.load_overlay(self.root), ({QID: self.data}, []))

    def test_type_specific_evidence_and_ifrs_quote_limit(self):
        common = {
            key: value
            for key, value in self.data["basis"][0].items()
            if key
            in {"retrieved_at", "supports", "verified_by", "quote", "quote_sha256"}
        }
        examples = [
            {
                "type": "case",
                "court": "가상법원",
                "decision_on": "2025-01-01",
                "case_number": "2025가1",
                "en_banc": False,
                "overrules": True,
                "source_url": "https://glaw.scourt.go.kr/example",
            },
            {
                "type": "rule",
                "agency": "가상기관",
                "notice_number": "가상 제1호",
                "effective_on": "2026-06-01",
                "source_url": "https://www.molit.go.kr/guidance",
            },
            {
                "type": "standard",
                "standard_number": "1000",
                "paragraph": "1",
                "amendment_year": 2025,
                "effective_on": "2026-05-01",
                "source_url": "https://www.kasb.or.kr/example",
            },
        ]
        for evidence in examples:
            with self.subTest(kind=evidence["type"]):
                self.data["basis"] = [common | evidence]
                self.data["changes"][0]["kind"] = "terminology"
                self.write()
                self.assertEqual(v.load_overlay(self.root)[1], [])
                del self.data["basis"][0][next(k for k in evidence if k != "type")]
                self.error(r"basis\[1\]")
        self.data["basis"] = [
            common
            | examples[-1]
            | {"quote": "가" * 121, "quote_sha256": v.digest(("가" * 121).encode())}
        ]
        self.error(r"basis\[1\]")
        self.data = sample()
        self.data["basis"][0].update(
            quote="가" * 121, quote_sha256=v.digest(("가" * 121).encode())
        )
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])

    def use_standard_basis(self, number="CF"):
        item = {
            key: self.data["basis"][0][key]
            for key in ("retrieved_at", "quote", "quote_sha256", "verified_by")
        }
        item.update(
            type="standard",
            standard_number=number,
            paragraph="2.11",
            amendment_year=2025,
            effective_on="2026-05-01",
            source_url="https://www.kasb.or.kr/example",
            supports=links(*sorted(v.CHOICES)),
        )
        self.data.update(status="valid", changes=[], answer=1, basis=[item])
        return item

    def test_conceptual_framework_basis_is_accounting_only(self):
        item = self.use_standard_basis()
        self.validate_as("accounting")
        self.assertIn(
            "재무보고를 위한 개념체계: CF", revised_issue._evidence_lines(item)[2]
        )
        qid = "accounting/25/04"
        index = json.loads(
            revised_index.index_text({qid: self.data}, ["accounting"], v.STATUSES)
        )
        self.assertEqual(index["basis"]["standard"]["CF"]["2.11"], [qid])
        for subject in ("civil_law", "appraisal_law", "economics", "real_estate"):
            with (
                self.subTest(subject=subject),
                self.assertRaisesRegex(ValueError, r"basis\[1\]: .*only in accounting"),
            ):
                self.validate_as(subject)

    def test_conceptual_framework_restricts_paragraph_format_only_for_cf(self):
        item = self.use_standard_basis()
        for paragraph in (
            "2.11",
            "SP1.1",
            "QC12",
            "OB2",
            "BC3.27",
            "4.4",
            "4.26, 4.31",
            "QC12·OB2",
            "2.8–2.11",
        ):
            with self.subTest(paragraph=paragraph):
                item["paragraph"] = paragraph
                self.validate_as("accounting")
        for paragraph in ("문단 미확인", "2.11\n", "2.11,", "2.11 문단"):
            with self.subTest(paragraph=paragraph):
                item["paragraph"] = paragraph
                with self.assertRaisesRegex(ValueError, r"basis\[1\]"):
                    self.validate_as("accounting")
        item.update(standard_number="1000", paragraph="문단 미확인")
        self.validate_as("accounting")
        item["paragraph"] = " \t"
        with self.assertRaisesRegex(ValueError, r"basis\[1\]"):
            self.validate_as("accounting")

    def test_conceptual_framework_accepts_numeric_subparagraphs(self):
        item = self.use_standard_basis()
        for paragraph in ("4.4⑴", "4.4(1)", "2.11⑵", "4.4⑴–4.4(2), 2.11⑵"):
            with self.subTest(paragraph=paragraph):
                item["paragraph"] = paragraph
                self.validate_as("accounting")
        item["paragraph"] = "4.4(가)"
        with self.assertRaisesRegex(ValueError, r"basis\[1\]"):
            self.validate_as("accounting")

    def test_conceptual_framework_pending_amendment_is_accounting_only(self):
        item = self.use_standard_basis("1000")
        self.data["pending_amendments"] = [
            item
            | {
                "standard_number": "CF",
                "effective_on": "2027-04-01",
                "promulgated_on": "2026-09-01",
                "supports": [],
            }
        ]
        self.validate_as("accounting")
        with self.assertRaisesRegex(
            ValueError, r"pending_amendments\[1\]: .*only in accounting"
        ):
            self.validate_as("civil_law")

    def test_standard_number_accepts_only_four_digits_or_exact_cf(self):
        item = self.use_standard_basis("1000")
        for subject in ("accounting", "civil_law"):
            with self.subTest(subject=subject):
                self.validate_as(subject)
        self.assertIn("K-IFRS: 1000", revised_issue._evidence_lines(item)[2])
        for number in (
            "cf",
            "CF1",
            "개념체계",
            "CF\n",
            "100",
            "10000",
            "1000\n",
            1000,
            "",
        ):
            item["standard_number"] = number
            with (
                self.subTest(number=number),
                self.assertRaisesRegex(ValueError, r"basis\[1\]"),
            ):
                self.validate_as("accounting")
        del item["standard_number"]
        with self.assertRaisesRegex(ValueError, r"basis\[1\]"):
            self.validate_as("accounting")

    def test_conceptual_framework_uses_existing_standard_requirements(self):
        item = self.use_standard_basis()
        for field in ("paragraph", "amendment_year", "effective_on"):
            with self.subTest(field=field):
                original = item.pop(field)
                with self.assertRaisesRegex(ValueError, r"basis\[1\]"):
                    self.validate_as("accounting")
                item[field] = original
        item["source_url"] = "https://www.law.go.kr/example"
        with self.assertRaisesRegex(
            ValueError, "allowed standard primary-source HTTPS host"
        ):
            self.validate_as("accounting")
        item["source_url"] = "https://www.kasb.or.kr/example"
        item["effective_on"] = "2026-11-21"
        with self.assertRaisesRegex(ValueError, "effective_on later than as_of"):
            self.validate_as("accounting")
        item["effective_on"] = "2026-05-01"
        for length in (120, 121):
            item["quote"] = "가" * length
            item["quote_sha256"] = v.digest(item["quote"].encode())
            with self.subTest(length=length):
                if length == 120:
                    self.validate_as("accounting")
                else:
                    with self.assertRaisesRegex(ValueError, r"basis\[1\]"):
                        self.validate_as("accounting")

    def test_pending_and_memory_evidence(self):
        self.data["as_of"] = "2026-03-01"
        pending = self.data["basis"][0] | {"effective_on": "2027-04-01", "supports": []}
        self.data["pending_amendments"] = [pending]
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])
        pending["retrieved_at"] = "2025-12-31"
        self.error("pending_amendments.*retrieved_at precedes")
        pending["retrieved_at"] = "2026-10-01"
        pending["supports"].extend(links("change:1"))
        self.error("pending_amendments requires")
        del self.data["pending_amendments"]
        item = self.data["basis"][0]
        item.update(verified="memory")
        self.error(r"basis\[1\]")  # No fabricated quote in memory mode.
        for field in (
            "quote",
            "quote_sha256",
            "source_url",
            "retrieved_at",
            "verified_by",
        ):
            del item[field]
        self.error("allowed only in unreviewed")
        self.data.update(
            status="unreviewed",
            answer=None,
            unreviewed_reason="미확인",
            reviewers=PEOPLE[:1],
        )
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])

    def test_independent_review_required_and_legal_valid_exception(self):
        self.data["reviewers"][1]["id"] = "model:vendor/gpt-6.2-sol"
        self.error("noncanonical reviewer ID")
        self.data["reviewers"][1]["id"] = PEOPLE[0]["id"]
        self.error("different, unique identities")
        self.data = sample()
        self.data["basis"][0]["verified_by"][1]["id"] = "model:gpt-6-luna"
        self.error("same role and identities")
        self.data.update(
            status="valid", answer=1, changes=[], basis=[], review_state="accepted"
        )
        self.error("basis supports missing")
        self.data["no_external_dependency"] = True
        self.error("no_external_dependency_reason")
        self.data["no_external_dependency_reason"] = "법령과 무관함."
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])
        self.data["changes"] = [
            {"kind": "terminology", "target": "stem", "summary": "용어 수정"}
        ]
        self.error("changes")

    def test_review_state_shape_and_issue_uniqueness(self):
        self.data["review_state"] = "proposed"
        self.error("issue")
        self.data.update(review_state="rejected", issue=5)
        self.error("review_state")
        self.data.update(review_state="accepted", issue=5)
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])
        qid = QID[:-2] + "05"
        (self.root / f"{qid}.tex").write_bytes(ORIGINAL.encode())
        (self.root / f"revised/{qid}.yaml").write_bytes(self.ledger.read_bytes())
        self.assertIn("already belongs", v.load_overlay(self.root)[1][0])

    def test_default_bound_only_accepts_accepted(self):
        path = self.ledger.relative_to(self.root).as_posix()
        for state in ("draft", "proposed", "accepted"):
            self.data = sample()
            self.data["review_state"] = state
            if state != "draft":
                self.data["issue"] = 10
            self.write()
            with patch.object(ci_changes, "ROOT", self.root):
                ci_changes.review_policy(
                    [path], None, ci_changes.validate_bound_tree("work", "main")
                )
                if state in {"draft", "proposed"}:
                    with self.assertRaisesRegex(SystemExit, "default-bound tree"):
                        ci_changes.review_policy(
                            [path], None, ci_changes.validate_bound_tree("main", "main")
                        )
                else:
                    ci_changes.review_policy([path], None, True)

    def test_structural_targets_stem_box_choice_and_table_header(self):
        self.data.update(status="revised", answer=1)
        self.data["changes"][0]["target"] = "stem"
        self.overlay_tex.write_bytes(
            REVISED.replace("새 합성 문항?", "합성 문항?")
            .replace(r"\item 마", r"\item 바")
            .encode()
        )
        self.error(r"actual \['choice:5'\]; declared \['stem'\]")
        self.data["changes"][0]["target"] = "choice:5"
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])
        box = r"\begin{bogi}합성 표\begin{tabular}{c}가\end{tabular}\end{bogi}"
        original = ORIGINAL.replace(r"\begin{choices}", box + "\n" + r"\begin{choices}")
        revised = (
            original.replace("%% source: 합성", "%% revision: as_of=2026-11-20")
            .replace("합성 표", "새 표")
            .split(r"\answer")[0]
        )
        self.assertEqual(v._fragment(original, revised, "2026-11-20"), {"stem"})
        inline = "\n".join(
            (
                "합성 문항?",
                r"\begin{tabular}{cc}",
                r" & 제목 \\",
                *(f"{n} & 합성 {i} " + r"\\" for i, n in enumerate("①②③④⑤", 1)),
                r"\end{tabular}",
            )
        )
        original = ORIGINAL.replace(
            FRAGMENT, r"\begin{question}{4}" + "\n" + inline + "\n" + r"\end{question}"
        )
        revised = original.replace(
            "%% source: 합성", "%% revision: as_of=2026-11-20"
        ).split(r"\answer")[0]
        revised = revised.replace("제목", "새 제목").replace(
            "⑤ & 합성", "⑤ & 다른 합성"
        )
        self.assertEqual(
            v._fragment(original, revised, "2026-11-20"), {"stem", "choice:5"}
        )

    def test_universal_exemption_and_official_multiple_only(self):
        _, config = v.load_config(self.root)
        data = sample() | {
            "status": "valid",
            "review_state": "accepted",
            "changes": [],
            "basis": [],
            "answer": 1,
        }
        for subject in ("accounting", "appraisal_law", "civil_law", "real_estate"):
            with (
                self.subTest(subject=subject),
                self.assertRaisesRegex(ValueError, "choice:5"),
            ):
                v._validate(data, config, subject, self.original, None)
        data.update(
            no_external_dependency=True, no_external_dependency_reason="외부 전제 없음."
        )
        for macro, answer in ((r"\answer{2,5}", "2|5"), (r"\answerall", "1|2|3|4|5")):
            with self.subTest(answer=answer):
                self.data["answer"] = answer
                self.error("new multiple/all-correct")
                raw = ORIGINAL.replace(r"\answer{1}", macro).encode()
                self.original.write_bytes(raw)
                self.data = data | {"answer": answer, "original_sha256": v.digest(raw)}
                self.write()
                self.assertEqual(v.load_overlay(self.root)[1], [])
                self.original.write_bytes(ORIGINAL.encode())
                self.data = sample()

    def test_policy_matrix_and_reference_basis(self):
        _, config = v.load_config(self.root)
        for subject, forbidden in (
            ("accounting", "precedent"),
            ("civil_law", "ifrs"),
            ("appraisal_law", "institution"),
            ("real_estate", "ifrs"),
            ("economics", "terminology"),
        ):
            data = sample()
            data["changes"][0]["kind"] = forbidden
            with (
                self.subTest(subject=subject),
                self.assertRaisesRegex(ValueError, "not allowed"),
            ):
                v._validate(data, config, subject, self.original, None)
        item = self.data["basis"][0]
        for key in (
            "law_name",
            "article",
            "promulgation_number",
            "promulgated_on",
            "effective_on",
            "mst",
        ):
            del item[key]
        item.update(
            type="reference",
            agency="가상 기관",
            document_title="공식 예시",
            section="예시 용어",
            published_on="2026-01-01",
            source_url="https://www.bok.or.kr/example",
        )
        self.data.update(status="revised", answer=1)
        self.data["changes"][0].update(kind="terminology", target="stem")
        self.overlay_tex.write_bytes(REVISED.encode())
        self.write()
        v._validate(self.data, config, "economics", self.original, self.overlay_tex)
        index = json.loads(
            revised_index.index_text({QID: self.data}, ["civil_law"], v.STATUSES)
        )
        self.assertEqual(
            index["basis"]["reference"]["가상 기관"]["공식 예시"]["예시 용어"], [QID]
        )
        item["source_url"] = "https://unlisted.go.kr/example"
        self.error("allowed reference")

    def validate_as(self, subject):
        self.write()
        _, config = v.load_config(self.root)
        fragment = self.overlay_tex if self.overlay_tex.exists() else None
        v._validate(self.data, config, subject, self.original, fragment)

    def reject_theory_at_schema_and_validation(self, pattern):
        schema = v.read_json(self.root / "revised/ledger.schema.json")
        with self.assertRaisesRegex(ValueError, pattern):
            v._shape(self.data, schema, schema, "ledger")
        with self.assertRaisesRegex(ValueError, pattern):
            self.validate_as("real_estate")

    def test_theory_targets_subject_policy_and_mixed_choice_coverage(self):
        # Structure only: this is not a review of the cited question or sources.
        raw = (v.ROOT / "real_estate/27/02.tex").read_bytes()
        self.original.write_bytes(raw)
        self.data.update(
            status="valid", changes=[], answer=4, original_sha256=v.digest(raw)
        )
        self.data["basis"][0]["supports"] = links("choice:2", "choice:4", "choice:5")
        with self.assertRaisesRegex(
            ValueError, "basis supports missing: choice:1, choice:3"
        ):
            self.validate_as("real_estate")
        self.data["theory_targets"] = [
            {"target": target, "reason": "순수 이론을 적용하는 합성 예시."}
            for target in ("choice:1", "choice:3")
        ]
        for subject in ("real_estate", "accounting", "economics"):
            with self.subTest(subject=subject):
                self.validate_as(subject)
        for subject in ("civil_law", "appraisal_law"):
            with (
                self.subTest(subject=subject),
                self.assertRaisesRegex(ValueError, "theory_targets not allowed"),
            ):
                self.validate_as(subject)
        self.data["basis"][0]["supports"].remove(links("choice:4")[0])
        with self.assertRaisesRegex(ValueError, "basis supports missing: choice:4"):
            self.validate_as("real_estate")
        self.data.update(
            status="unreviewed", answer=None, unreviewed_reason="보기 ④의 근거 미확인."
        )
        self.validate_as("real_estate")

    def test_theory_targets_shape_duplicates_and_direct_overlap(self):
        self.data.update(status="valid", changes=[], answer=1)
        self.data["basis"][0]["supports"] = links(
            "choice:2", "choice:3", "choice:4", "choice:5"
        )
        entry = {"target": "choice:1", "reason": "외부 전제 없는 합성 예시."}
        for entries, error in (
            ([entry | {"reason": " \t"}], r"theory_targets.*reason"),
            ([entry | {"target": "answer"}], r"theory_targets.*target"),
            ([entry | {"target": "statement:ㄱ"}], "not a judgment target"),
            ([entry, entry | {"reason": "서로 다른 사유"}], "duplicate target"),
        ):
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                self.data["theory_targets"] = entries
                self.validate_as("real_estate")
        self.data["theory_targets"] = [entry]
        supports = self.data["basis"][0]["supports"]
        supports.extend(links("choice:1", role="historical"))
        self.validate_as("real_estate")
        supports.extend(links("choice:1"))
        with self.assertRaisesRegex(
            ValueError, "theory_targets conflicts with direct basis: choice:1"
        ):
            self.validate_as("real_estate")
        self.data.update(
            basis=[],
            no_external_dependency=True,
            no_external_dependency_reason="문항 전체 면제 예시.",
        )
        self.reject_theory_at_schema_and_validation("ledger: forbidden form")

    def test_theory_targets_reject_answer_changed_and_obsolete(self):
        for status, answer, target in (
            ("answer-changed", 2, "answer"),
            ("obsolete", None, "question"),
        ):
            # The previous version accepted these with only change:1 as direct evidence.
            self.data = sample() | {
                "status": status,
                "answer": answer,
                "review_state": "accepted",
                "issue": 10,
            }
            self.data["changes"][0]["target"] = target
            for waived in (sorted(v.CHOICES), ("choice:1", "choice:2"), ()):
                with self.subTest(status=status, waived=waived):
                    self.data["basis"][0]["supports"] = links(
                        "change:1", *sorted(v.CHOICES - set(waived))
                    )
                    self.data["theory_targets"] = [
                        {"target": t, "reason": "합성 면제 시도."} for t in waived
                    ]
                    self.reject_theory_at_schema_and_validation(
                        "ledger.status: expected one of"
                    )
            del self.data["theory_targets"]
            self.validate_as("real_estate")

    def test_theory_targets_reject_answer_change_in_revised(self):
        self.data.update(status="revised", answer=2, review_state="accepted", issue=10)
        self.data["changes"].append(
            {
                "kind": "law-amendment",
                "target": "choice:5",
                "summary": "합성 보기 변경.",
            }
        )
        fragment = revised_fragment(ORIGINAL).replace(r"\item 마", r"\item 바")
        self.overlay_tex.write_bytes(fragment.encode())
        for waived in (
            ("choice:1", "choice:2", "choice:3", "choice:4"),
            ("choice:3",),
            (),
        ):
            with self.subTest(waived=waived):
                self.data["basis"][0]["supports"] = links(
                    "change:1", "change:2", *sorted(v.CHOICES - set(waived))
                )
                self.data["theory_targets"] = [
                    {"target": target, "reason": "합성 면제 시도."} for target in waived
                ]
                self.reject_theory_at_schema_and_validation("ledger: forbidden form")
        theory = self.data.pop("theory_targets")
        self.validate_as(
            "real_estate"
        )  # The answer change itself passes with full direct evidence.
        self.data["changes"].pop(0)
        self.data["basis"][0]["supports"] = links("change:1", *sorted(v.CHOICES))
        self.data["theory_targets"] = (
            theory  # No declaration, but still an actual answer change.
        )
        schema = v.read_json(self.root / "revised/ledger.schema.json")
        v._shape(self.data, schema, schema, "ledger")
        with self.assertRaisesRegex(ValueError, "theory_targets.*answer differs"):
            self.validate_as("real_estate")

    def test_theory_targets_reject_answer_target_even_when_unreviewed(self):
        self.data.update(
            status="unreviewed",
            answer=None,
            basis=[],
            unreviewed_reason="미확인.",
            theory_targets=[],
        )
        self.reject_theory_at_schema_and_validation("ledger: forbidden form")

    def test_theory_targets_cannot_waive_changes_in_answer_preserving_revised(self):
        self.data.update(status="revised", answer=1)
        self.data["changes"][0]["target"] = "choice:5"
        fragment = revised_fragment(ORIGINAL).replace(r"\item 마", r"\item 바")
        self.overlay_tex.write_bytes(fragment.encode())
        others = links("choice:2", "choice:3", "choice:4", "choice:5")
        self.data["basis"][0]["supports"] = links("change:1") + others
        self.data["theory_targets"] = [
            {"target": "choice:1", "reason": "외부 전제 없음."}
        ]
        self.validate_as(
            "real_estate"
        )  # The unchanged correct choice can be pure theory.
        self.data["basis"][0]["supports"] = others
        with self.assertRaisesRegex(ValueError, "basis supports missing: change:1"):
            self.validate_as("real_estate")
        self.data["theory_targets"][0]["target"] = "choice:5"
        with self.assertRaisesRegex(
            ValueError, "changed target requires direct basis: choice:5"
        ):
            self.validate_as("real_estate")

    def test_theory_targets_cannot_waive_stem(self):
        self.data.update(
            status="valid",
            changes=[],
            answer=1,
            theory_targets=[{"target": "stem", "reason": "합성 문두."}],
        )
        self.data["basis"][0]["supports"] = links(*sorted(v.CHOICES))
        self.reject_theory_at_schema_and_validation(r"theory_targets.*target")

    def test_theory_targets_cannot_waive_all_judgment_targets(self):
        for source, answer, judged in (
            (None, 1, sorted(v.CHOICES)),
            (
                "accounting/19/18.tex",
                5,
                ("statement:ㄱ", "statement:ㄴ", "statement:ㄷ"),
            ),
        ):
            with self.subTest(source=source):
                raw = (v.ROOT / source).read_bytes() if source else ORIGINAL.encode()
                self.original.write_bytes(raw)
                self.data = sample() | {
                    "status": "valid",
                    "changes": [],
                    "answer": answer,
                    "basis": [],
                    "original_sha256": v.digest(raw),
                    "review_state": "accepted",
                }
                self.data["theory_targets"] = [
                    {"target": t, "reason": "합성 전부 면제."} for t in judged
                ]
                with self.assertRaisesRegex(
                    ValueError, "cannot waive every judgment target"
                ):
                    self.validate_as("real_estate")
                del self.data["theory_targets"]
                self.data.update(
                    no_external_dependency=True,
                    no_external_dependency_reason="문항 전체 면제 예시.",
                )
                self.validate_as("real_estate")

    def test_theory_targets_waive_combination_statements_not_combinations(self):
        raw = (v.ROOT / "accounting/19/18.tex").read_bytes()
        self.original.write_bytes(raw)
        self.data.update(
            status="valid", changes=[], answer=5, original_sha256=v.digest(raw)
        )
        self.data["basis"][0]["supports"] = links("statement:ㄴ", "statement:ㄷ")
        self.data["theory_targets"] = [{"target": "choice:5", "reason": "합성 예시."}]
        with self.assertRaisesRegex(ValueError, "not a judgment target: choice:5"):
            self.validate_as("accounting")
        self.data["theory_targets"][0]["target"] = "statement:ㄱ"
        self.validate_as("accounting")
        indexed = json.loads(
            revised_index.index_text(
                {"accounting/19/18": self.data}, ["accounting"], v.STATUSES
            )
        )
        self.assertEqual(
            indexed["basis"]["statute"]["가상법"]["제1조"], ["accounting/19/18"]
        )

    def test_molit_primary_reference_hosts(self):
        item = self.data["basis"][0]
        for key in (
            "law_name",
            "article",
            "promulgation_number",
            "promulgated_on",
            "effective_on",
            "mst",
        ):
            del item[key]
        item.update(
            type="reference",
            agency="국토교통부",
            document_title="합성 정책자료",
            section="분류",
            published_on="2026-01-01",
            supports=links(*sorted(v.CHOICES)),
        )
        self.data.update(status="valid", changes=[], answer=1)
        for host in ("www.molit.go.kr", "molit.go.kr"):
            with self.subTest(host=host):
                item["source_url"] = f"https://{host}/USR/policyData/example"
                self.validate_as("real_estate")
        for host in ("sub.molit.go.kr", "www.molit.go.kr.example", "unlisted.go.kr"):
            with (
                self.subTest(host=host),
                self.assertRaisesRegex(
                    ValueError, "allowed reference primary-source HTTPS host"
                ),
            ):
                item["source_url"] = f"https://{host}/USR/policyData/example"
                self.validate_as("real_estate")

    def test_theory_targets_hash_binds_reason_without_changing_legacy_hashes(self):
        # These two hashes were computed by the pre-theory validator.
        self.assertEqual(
            v.content_sha256(self.data),
            "687d16d3d3d0900607198b25dd2eb33b595de57156d45e60fdd6de0d86ebc0ac",
        )
        self.data.update(status="revised", answer=1)
        self.data["changes"][0]["target"] = "stem"
        tex = REVISED.encode()
        old = v.content_sha256(self.data, tex)
        self.assertEqual(
            old, "4f5309573ca1b2491198628e1d2bf19ebbaa8e85158f7f5df29888aaa28f01db"
        )
        entry = {"target": "choice:1", "reason": "합성 이론."}
        self.data["theory_targets"] = [entry]
        new = v.content_sha256(self.data, tex)
        self.assertNotEqual(old, new)
        entry["reason"] += " 사유 보강."
        self.assertNotEqual(new, v.content_sha256(self.data, tex))

    def test_hash_binds_ledger_and_exact_tex_not_issue_metadata(self):
        self.data.update(status="revised", answer=1, review_state="accepted", issue=10)
        self.data["changes"][0]["target"] = "stem"
        self.overlay_tex.write_bytes(REVISED.encode())
        self.write()
        old_hash = self.data["content_sha256"]
        self.assertEqual(
            old_hash, v.content_sha256(self.data | {"issue": 11}, REVISED.encode())
        )
        self.assertEqual(
            old_hash, v.content_sha256(self.data | {"revision": 2}, REVISED.encode())
        )
        self.overlay_tex.write_bytes(REVISED.replace("\n", "\r\n").encode())
        self.assertEqual(
            old_hash, v.content_sha256(self.data, self.overlay_tex.read_bytes())
        )
        self.assertIn("CR is forbidden", v.load_overlay(self.root)[1][0])
        self.overlay_tex.write_bytes(REVISED.encode())
        self.data["changes"][0]["summary"] += " 변동"
        self.ledger.write_bytes(v.canonical_json(self.data))
        self.assertIn("content_sha256 mismatch", v.load_overlay(self.root)[1][0])

    def test_strict_json_bounds_and_config_symlinks_in_all_modes(self):
        for raw, msg in (
            (b" " * (v.MAX_JSON_BYTES + 1), "bytes"),
            (b"[" * (v.MAX_JSON_DEPTH + 1) + b"0", "nesting depth"),
            (rb'{"x":"\ud800"}', "surrogates"),
            (b'{"x":1,"x":2}', "duplicate"),
        ):
            with self.subTest(msg=msg), self.assertRaisesRegex(ValueError, msg):
                v.parse_json(raw)
        self.assertEqual(v.parse_json(b'{"x":"[[[[["}'), {"x": "[[[[["})
        config = self.root / "revised/basis-hosts.json"
        data = config.read_bytes()
        for host in ("*.go.kr", "xn--ab.go.kr"):
            hosts = v.parse_json(data)
            hosts["rule"].append(host)
            config.write_bytes(v.canonical_json(hosts))
            self.assertIn("no wildcard/punycode", v.load_overlay(self.root)[1][0])
        config.write_bytes(data)
        with patch.object(
            Path, "is_symlink", autospec=True, side_effect=lambda p: p == config
        ):
            self.assertIn("not a symlink", v.load_overlay(self.root)[1][0])

    def test_draft_author_only_and_direct_requirement(self):
        self.data["reviewers"] = PEOPLE[:1]
        self.data["basis"][0]["verified_by"] = PEOPLE[:1]
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])
        self.data.update(review_state="proposed", issue=1)
        self.error("reviewers")
        self.data["reviewers"] = PEOPLE
        self.error("verified_by.*independent")
        self.data["basis"][0]["verified_by"] = PEOPLE
        self.data["basis"][0]["supports"] = links(
            "change:1", *sorted(v.CHOICES), role="auxiliary"
        )
        self.error("basis supports missing: change:1")
        self.data["basis"][0]["supports"] += links("change:1", *sorted(v.CHOICES))
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])

    def test_interpretation_normalizer_and_retrieval_dates(self):
        item = self.data["basis"][0]
        for name in (
            "law_name",
            "article",
            "promulgation_number",
            "promulgated_on",
            "effective_on",
            "mst",
        ):
            del item[name]
        raw_url = "https://www.law.go.kr/해석례/05-0100?f=%EA%B0%80#안건"
        url = v.normalize_url(raw_url)
        self.assertEqual(
            url,
            "https://www.law.go.kr/%ED%95%B4%EC%84%9D%EB%A1%80/05-0100?f=%EA%B0%80#%EC%95%88%EA%B1%B4",
        )
        self.assertEqual(v.normalize_url(url), url)
        item.update(
            type="interpretation",
            agency="가상 기관",
            case_number="05-0100",
            reply_on="2026-02-01",
            source_url=raw_url,
        )
        self.data["changes"][0]["kind"] = "terminology"
        self.error("allowed interpretation")
        item["source_url"] = url
        item["retrieved_at"] = "2026-01-31"
        self.error("retrieved_at precedes")
        item["retrieved_at"] = "2026-02-01"
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])
        hosts = v.load_config(self.root)[1][1]
        self.assertIn("lx.scourt.go.kr", hosts["case"])
        self.assertTrue(
            v.allowed_url(
                v.normalize_url("https://www.law.go.kr/판례/1"), hosts["case"]
            )
        )
        from datetime import datetime, timezone

        self.assertEqual(
            datetime(2026, 11, 19, 16, tzinfo=timezone.utc).astimezone(v.SEOUL).day, 20
        )

    def test_clarification_exemption_and_answer_unchanged(self):
        self.data.update(
            status="revised",
            answer=1,
            no_external_dependency=True,
            no_external_dependency_reason="외부 기준이 필요 없는 합성 표현 차이.",
            basis=[],
        )
        self.data["changes"] = [
            {"kind": "clarification", "target": "stem", "summary": "표현 수정"}
        ]
        self.overlay_tex.write_bytes(REVISED.encode())
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])
        issue = revised_issue.render(QID, self.data, ORIGINAL, REVISED, "민법")
        self.assertIn("문구명확화", issue)
        self.assertNotIn("법령개정", issue)
        self.data["answer"] = 2
        self.error("clarification must preserve")
        self.data["answer"] = 1
        self.overlay_tex.write_bytes(
            REVISED.replace(r"\item 마", r"\item  가").encode()
        )
        self.error("identical normalized text")

    def single_answer_draft(self, macro=r"\answer{2,5}", csv_answer="2|5"):
        original = ORIGINAL.replace(r"\answer{1}", macro)
        raw = original.encode()
        self.original.write_bytes(raw)
        self.overlay_tex.write_bytes(REVISED.encode())
        csv_path = self.root / "answers/answers.csv"
        csv_path.parent.mkdir(exist_ok=True)
        # The target is in the second block, with a different number in the CSV.
        rows = ["round,period,form,subject,number,answer,note,verification,source_file"]
        for offset, subject in ((0, "회계학"), (40, "민 법")):
            for seq in range(1, 41):
                answer = csv_answer if offset and seq == 4 else "1"
                rows.append(
                    f"25,1,A,{subject},{offset + seq},{answer},,2-reader,synthetic"
                )
        csv_path.write_text("\n".join(rows) + "\n", encoding="utf-8")
        self.data = sample() | {
            "status": "revised",
            "original_sha256": v.digest(raw),
            "open_points": [
                "공식 처리 사유 미확인",
                "단일 정답화 — 문제별 이슈에서 채택 결정",
            ],
        }
        self.data["changes"] = [
            {"kind": "clarification", "target": target, "summary": "합성 표현 수정."}
            for target in ("stem", "answer")
        ]
        self.data["basis"][0]["supports"].extend(links("change:2"))
        return original

    def test_single_answer_revision_accepts_official_multi_and_all(self):
        cases = (
            (r"\answer{2,5}", "2|5", "clarification"),
            (r"\answerall", "1|2|3|4|5", "law-amendment"),
        )
        for macro, csv_answer, kind in cases:
            with self.subTest(macro=macro):
                original = self.single_answer_draft(macro, csv_answer)
                self.data["changes"][1]["kind"] = kind
                self.write()
                self.assertEqual(v.load_overlay(self.root), ({QID: self.data}, []))
                issue = revised_issue.render(QID, self.data, original, REVISED, "민법")
                self.assertIn("- **단일 정답화(공식 처리 사유 미확인)**", issue)

    def test_single_answer_revision_requires_confirmation_in_both_original_sources(
        self,
    ):
        for macro, csv_answer, error in (
            (r"\answer{1}", "1", "clarification must preserve"),
            (r"\answerunknown", "2|5", "clarification must preserve"),
            (r"\answer{2,5}", "2", "matches answers/answers.csv"),
            (r"\answer{2,5}", "2|4", "matches answers/answers.csv"),
        ):
            with self.subTest(macro=macro, csv_answer=csv_answer):
                self.single_answer_draft(macro, csv_answer)
                self.error(error)
        self.single_answer_draft()
        (self.root / "answers/answers.csv").unlink()
        self.error("matches answers/answers.csv")

    def test_single_answer_revision_rejects_wrong_csv_row_identity(self):
        self.single_answer_draft()
        path = self.root / "answers/answers.csv"
        rows = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(rows[44].split(",")[4:6], ["44", "2|5"])
        for fault in (
            "reordered",
            "other-subject",
            "other-form",
            "untyped-row-in-typed-table",
        ):
            with self.subTest(fault=fault):
                bad = rows.copy()
                if fault == "reordered":
                    # Equal answer values must not conceal the swapped question identities.
                    bad[44], bad[45] = bad[45].replace(",45,1,", ",45,2|5,"), bad[44]
                elif fault == "other-subject":
                    bad[44] = bad[44].replace(",민 법,", ",회계학,")
                else:
                    form = "B" if fault == "other-form" else "-"
                    bad[44] = bad[44].replace(",A,", f",{form},")
                path.write_text("\n".join(bad) + "\n", encoding="utf-8")
                self.error("matches answers/answers.csv")

    def test_single_answer_revision_accepts_subject_local_csv_numbering(self):
        self.single_answer_draft()
        path = self.root / "answers/answers.csv"
        rows = path.read_text(encoding="utf-8").splitlines()
        for i in range(41, 81):
            rows[i] = rows[i].replace(f",민 법,{i},", f",민 법,{i - 40},")
        for form in ("A", "-"):
            with self.subTest(form=form):
                path.write_text(
                    "\n".join(rows).replace(",A,", f",{form},") + "\n", encoding="utf-8"
                )
                self.write()
                self.assertEqual(v.load_overlay(self.root), ({QID: self.data}, []))

    def test_official_answer_reads_only_top_level_tail_macro(self):
        original = self.single_answer_draft(
            "% \\answer{1}\n\\answer{2,5} % \\answerall\n\\answernote{복수 정답(정답표 원문: 2, 5)}"
        )
        original = original.replace(
            "합성 문항?", r"합성 문항?\answer{4}\answernote{\answer{3}}"
        )
        self.original.write_bytes(original.encode())
        self.data["original_sha256"] = v.digest(original.encode())
        # Neither body answers nor answers in comments count toward the tail.
        self.assertEqual(v.official_answer(original), "2|5")
        self.write()
        self.assertEqual(v.load_overlay(self.root), ({QID: self.data}, []))
        issue = revised_issue.render(QID, self.data, original, REVISED, "민법")
        self.assertIn("- 원래 정답: 2,5", issue)
        self.assertIn("- **단일 정답화(공식 처리 사유 미확인)**", issue)

    def test_official_answer_accepts_only_known_tail_forms(self):
        for tail, answer in (
            (r"\answer{1}", "1"),
            (r"\answer{2,5}", "2|5"),
            (r"\answer{2,5}\answernote{복수 정답}", "2|5"),
            (r"\answerall", "1|2|3|4|5"),
            ("\\answerall\n\\answernote{전원 정답}", "1|2|3|4|5"),
            (r"\answerunknown", "?"),
        ):
            with self.subTest(tail=tail):
                self.assertEqual(
                    v.official_answer(FRAGMENT + "\n\n" + tail + "\n% ignored\n"),
                    answer,
                )

    def test_official_answer_rejects_missing_wrapped_and_extra_tail_content(self):
        for tail in (
            "",
            r"% \answer{2,5}",
            r"\newcommand{\unused}[1][\answer{2,5}]{#1}",
            r"\verb|\answer{2,5}|",
            r"[\answer{2,5}]",
            r"\answerall[2,5]",
            r"\answer{2,5}\unknown",
            r"\answer{2,5}text",
            r"\answer{2,5}{",
            r"\answernote{앞에 있는 설명}\answer{2,5}",
            r"\answer{2,5}\answernote{\answer{3}}",
            r"\answer{2,5}\answernote{설명}\answernote{중복}",
            "\\answeral% comment\nl",
        ):
            with (
                self.subTest(tail=tail),
                self.assertRaisesRegex(ValueError, "원본 정답 불명확"),
            ):
                v.official_answer(
                    FRAGMENT.replace("합성 문항?", r"합성 문항?\answer{4}")
                    + "\n"
                    + tail
                )

    def test_official_answer_rejects_non_comment_prefix(self):
        text = ORIGINAL.replace(
            r"\begin{question}{4}", "% \\answer{1}\n\n" + r"\begin{question}{4}"
        )
        self.assertEqual(v.official_answer(text), "1")
        for prefix in (r"\answer{1}", "문항 밖 텍스트"):
            with (
                self.subTest(prefix=prefix),
                self.assertRaisesRegex(ValueError, "원본 정답 불명확"),
            ):
                v.official_answer(prefix + "\n" + text)

    def test_official_answer_rejects_duplicate_unsorted_and_out_of_range_options(self):
        for options in ("2,2", "5,2", "0", "2,6"):
            with (
                self.subTest(options=options),
                self.assertRaisesRegex(ValueError, "원본 정답 불명확"),
            ):
                v.official_answer(FRAGMENT + "\n" + rf"\answer{{{options}}}")

    def test_official_answer_rejects_unsafe_or_invisible_answer_notes(self):
        for note in (
            "$2+5$",
            "#1",
            " \t ",
            "",
            "\u200b",
            "설명% 숨은 내용\n",
            "a^b",
            "a_b",
            "a~b",
            "a&b",
        ):
            with (
                self.subTest(note=note),
                self.assertRaisesRegex(ValueError, "원본 정답 불명확"),
            ):
                v.official_answer(
                    FRAGMENT + "\n" + rf"\answer{{2,5}}\answernote{{{note}}}"
                )

    def test_official_answer_rejects_duplicate_top_level_macros(self):
        for tail in (r"\answer{2,5}", r"\answer{1}", r"\answerall", r"\answerunknown"):
            with self.subTest(tail=tail):
                self.single_answer_draft("\\answer{2,5}\n" + tail)
                self.error("원본 정답 불명확")

    def test_single_answer_revision_requires_answer_target_and_both_open_points(self):
        self.single_answer_draft()
        self.data["changes"].pop()
        self.data["basis"][0]["supports"].remove(links("change:2")[0])
        self.error("clarification must preserve")
        for missing in (0, 1):
            with self.subTest(missing=missing):
                self.single_answer_draft()
                self.data["open_points"].pop(missing)
                self.error("clarification must preserve")

    def test_single_answer_revision_rejects_negative_open_point_suffixes(self):
        original = self.single_answer_draft()
        required = self.data["open_points"].copy()
        for index, point in (
            (0, "공식 처리 사유 미확인란은 해당 없음"),
            (0, "점검: 공식 처리 사유 미확인"),
            (1, "단일 정답화하지 않음"),
            (1, "단일 정답화-채택 결정"),
        ):
            with self.subTest(point=point):
                self.data["open_points"] = required.copy()
                self.data["open_points"][index] = point
                self.error("clarification must preserve")
                issue = revised_issue.render(QID, self.data, original, REVISED, "민법")
                self.assertNotIn("- **단일 정답화(공식 처리 사유 미확인)**", issue)

    def test_single_answer_revision_rejects_punctuation_and_empty_explanations(self):
        original = self.single_answer_draft()
        required = self.data["open_points"].copy()
        for index, marker in enumerate(("공식 처리 사유 미확인", "단일 정답화")):
            for suffix in (
                ":",
                ".",
                ": 설명",
                ". 설명",
                " —",
                " —  ",
                " - \t",
                " – 설명",
            ):
                self.data["open_points"] = required.copy()
                point = marker + suffix
                self.data["open_points"][index] = point
                with self.subTest(point=point):
                    self.error("clarification must preserve")
                    issue = revised_issue.render(
                        QID, self.data, original, REVISED, "민법"
                    )
                    self.assertNotIn("- **단일 정답화(공식 처리 사유 미확인)**", issue)

    def test_single_answer_revision_rejects_invisible_explanations_in_ledger_and_issue(
        self,
    ):
        original = self.single_answer_draft()
        required = self.data["open_points"].copy()
        for index, marker in enumerate(("공식 처리 사유 미확인", "단일 정답화")):
            for separator in (" — ", " - "):
                for codepoint in (
                    0x200B,
                    0x0301,
                    0x115F,
                    0x1160,
                    0x3164,
                    0xFFA0,
                    0x2800,
                ):
                    self.data["open_points"] = required.copy()
                    self.data["open_points"][index] = (
                        marker + separator + chr(codepoint)
                    )
                    with self.subTest(
                        marker=marker, separator=separator, codepoint=hex(codepoint)
                    ):
                        self.error("clarification must preserve")
                        issue = revised_issue.render(
                            QID, self.data, original, REVISED, "민법"
                        )
                        self.assertNotIn(
                            "- **단일 정답화(공식 처리 사유 미확인)**", issue
                        )

    def test_single_answer_revision_normalizes_markers_and_allows_outside_option(self):
        original = self.single_answer_draft()
        self.data["answer"] = 3  # Not in the official answer set {2, 5}.
        for separator in (" — ", "\t-  "):
            with self.subTest(separator=separator):
                self.data["open_points"] = [
                    normalize("NFD", "  공 식\t처리 사유  미확인  "),
                    f"  단일   정답화{separator}문항별 이슈에서 결정  ",
                ]
                self.write()
                self.assertEqual(v.load_overlay(self.root), ({QID: self.data}, []))
                issue = revised_issue.render(QID, self.data, original, REVISED, "민법")
                self.assertIn("- **단일 정답화(공식 처리 사유 미확인)**", issue)

    def test_single_answer_revision_marker_requires_revised_status(self):
        original = self.single_answer_draft()
        tag = "- **단일 정답화(공식 처리 사유 미확인)**"
        self.write()
        self.assertEqual(v.load_overlay(self.root), ({QID: self.data}, []))
        self.assertIn(
            tag, revised_issue.render(QID, self.data, original, REVISED, "민법")
        )
        self.data["status"] = (
            "answer-changed"  # Change only status in the valid exception fixture.
        )
        self.assertFalse(
            v.is_single_answer_revision(
                self.data, "civil_law", v.official_answer(original)
            )
        )
        self.assertNotIn(
            tag, revised_issue.render(QID, self.data, original, REVISED, "민법")
        )

    def test_issue_does_not_mark_ordinary_law_amendment(self):
        original = self.single_answer_draft()
        for change in self.data["changes"]:
            change["kind"] = "law-amendment"
        self.write()
        self.assertEqual(v.load_overlay(self.root), ({QID: self.data}, []))
        issue = revised_issue.render(QID, self.data, original, REVISED, "민법")
        self.assertIn("법령개정", issue)
        self.assertNotIn("- **단일 정답화(공식 처리 사유 미확인)**", issue)

    def test_single_answer_revision_rejects_invalid_new_answer(self):
        self.single_answer_draft()
        for answer, error in (
            ("2|4", "new multiple/all-correct"),
            ("2|5", "if and only if"),
            ("2", "ledger.answer"),
            (6, "ledger.answer"),
            (True, "ledger.answer"),
        ):
            with self.subTest(answer=answer):
                self.data["answer"] = answer
                self.error(error)

    def test_single_answer_revision_excludes_economics_and_theory_targets(self):
        self.single_answer_draft()
        with self.assertRaisesRegex(
            ValueError, "economics: .*answer target is outside scope"
        ):
            self.validate_as("economics")
        for theory in ([], [{"target": "choice:1", "reason": "합성 면제 시도."}]):
            with self.subTest(theory=theory):
                self.data["theory_targets"] = theory
                self.reject_theory_at_schema_and_validation("ledger: forbidden form")

    def original_error_draft(self, *, revised=True):
        self.data["changes"][0]["kind"] = "original-error"
        self.data["open_points"] = [
            "원출제 오류 정정 — 출제 당시 기준 확인.",
            "출제 당시 근거 — 가상법 제1조",
        ]
        self.data["basis"][0].update(
            promulgated_on="2014-01-01", effective_on="2014-02-01"
        )
        if revised:
            self.data["status"] = "revised"
            self.overlay_tex.write_bytes(REVISED.encode())
            self.data["changes"].append(
                {"kind": "original-error", "target": "stem", "summary": "전제 추가."}
            )
            self.data["basis"][0]["supports"] += links("change:2")

    def test_original_error_allowed_in_both_statuses_for_every_subject(self):
        subjects, _ = v.load_config(self.root)
        for is_revised in (False, True):
            self.data = sample()
            self.original_error_draft(revised=is_revised)
            for subject in sorted(subjects):
                with self.subTest(subject=subject, status=self.data["status"]):
                    self.validate_as(subject)
        issue = revised_issue.render(QID, self.data, ORIGINAL, REVISED, "민법")
        self.assertIn("원출제 오류 정정 · **정답**", issue)
        self.assertIn("제안 라벨: 개정, 민법, 원출제 오류 정정, 정답변경", issue)

    def test_original_error_marker_accepts_only_documented_forms(self):
        self.original_error_draft()
        for point in (
            "원출제 오류 정정",
            "원출제 오류 정정 — 당시 기준",
            normalize("NFD", "원출제  오류 정정"),
        ):
            with self.subTest(point=point):
                self.data["open_points"] = [point, "출제 당시 근거 — 가상법 제1조"]
                self.write()
                self.assertEqual(v.load_overlay(self.root), ({QID: self.data}, []))
        for points in (
            None,
            [],
            ["공식 처리 사유 미확인", "단일 정답화"],
            ["원출제 오류 정정 아님"],
            ["원출제 오류 정정: 설명"],
            ["원출제 오류 정정 - 설명"],
            ["원출제 오류 정정 — "],
            ["원출제 오류 정정 — \u200b\u3164\u2800"],
        ):
            with self.subTest(points=points):
                if points is None:
                    del self.data["open_points"]
                else:
                    self.data["open_points"] = points
                self.error("original-error requires an open_points marker")

    def test_original_error_still_requires_target_and_direct_evidence(self):
        self.original_error_draft()
        answer_change = self.data["changes"].pop(0)
        self.error("declare an answer target if and only if")
        self.data["answer"] = 1
        self.data["basis"][0]["supports"].remove(
            {"target": "change:2", "role": "direct"}
        )
        self.validate_as("economics")
        self.data["basis"][0]["supports"] = links(*sorted(v.CHOICES)) + links(
            "change:1", role="historical"
        )
        self.error("original-error: requires direct basis")
        self.data["changes"] = [answer_change, *self.data["changes"]]
        self.error("declare an answer target if and only if")

    def test_original_error_rejects_later_law_relabelled_as_exam_time_error(self):
        self.original_error_draft(revised=False)
        basis = self.data["basis"][0]
        # 27/37 regression shape: official ④ → ①, only the 2026 law directly supports the change.
        raw = (
            ORIGINAL.replace("round=25 year=2014", "round=25 year=2016")
            .replace(r"\answer{1}", r"\answer{4}")
            .encode()
        )
        self.original.write_bytes(raw)
        self.data.update(original_sha256=v.digest(raw), answer=1)
        basis["effective_on"] = "2026-07-01"
        self.error("original-error: requires direct basis")
        basis["effective_on"] = "2016-07-01"
        self.write()
        self.assertEqual(
            v.load_overlay(self.root)[1], []
        )  # No registered date: fall back to exam year.
        _, config = v.load_config(self.root)
        with self.assertRaisesRegex(
            ValueError, "original-error: requires direct basis"
        ):
            v._validate(
                self.data,
                config,
                "civil_law",
                self.original,
                None,
                exam_date=date(2016, 6, 30),
            )
        v._validate(
            self.data,
            config,
            "civil_law",
            self.original,
            None,
            exam_date=date(2016, 7, 1),
        )
        self.data["open_points"] = ["원출제 오류 정정"]
        self.error("출제 당시 근거 —")
        self.data["open_points"].append("출제 당시 근거 — 가상법 제99조")
        self.error("출제 당시 근거 —")

    def test_answer_citations_require_matching_direct_basis_and_usable_fields(self):
        item = self.data["basis"][0]
        for key, value, err in (
            ("article", "\u200b", "citation: article"),
            ("source_url", "https://www.law.go.kr/a{b}", "citation: source_url"),
        ):
            with self.subTest(key=key):
                old = item[key]
                item[key] = value
                self.error(err)
                item[key] = old
        self.data["changes"][0]["kind"] = "precedent"
        self.error("basis supports missing: change:1")
        self.data["changes"][0]["kind"] = "law-amendment"
        for name in ("law_name", "article", "promulgation_number", "mst"):
            del item[name]
        item.update(
            type="rule",
            agency="합성 기관",
            notice_number="제1호",
            source_url="https://www.molit.go.kr/example",
        )
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])
        self.assertIn(
            "합성 기관 제1호 — 시행", list(v.answer_citations(self.data))[0][0]
        )

    def test_answer_wrapper_and_issue_share_direct_citations(self):
        self.data.update(review_state="accepted", issue=2)
        item = self.data["basis"][0]
        item.update(
            law_name=r"가상법 #1 & {시행} \%",
            source_url="https://www.law.go.kr/%EA?a=b&c=d#art_1",
        )
        self.data["basis"].append(copy.deepcopy(item))
        other = self.data["basis"][1]
        other.update(article="제77조", supports=links("change:1", role="auxiliary"))
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])
        args = (self.root, self.original.parent)
        result = revised_build.revised_wrapper(*args, False, "민법", {QID: self.data})
        noanswers = revised_build.revised_wrapper(*args, True, "민법", {QID: self.data})
        label, url = list(v.answer_citations(self.data))[0]
        issue = revised_issue.render(QID, self.data, ORIGINAL, None, "민법")
        self.assertIn(label, issue)
        self.assertIn(rf"\url{{{url}}}", result)
        self.assertIn(r"\usepackage{hyperref}", result)
        self.assertIn(r"가상법 \#1 \& \{시행\} \textbackslash{}\%", result)
        self.assertRegex(
            result, r"(?s)\\answer\{2\}.*\\ifkapashowanswers.*개정 근거.*\\url.*\\fi"
        )
        self.assertNotIn("제77조", result)
        self.assertNotIn("개정 근거", noanswers)
        self.assertNotIn(url, noanswers)

    def test_original_error_accepts_formatted_exam_era_citation(self):
        self.original_error_draft(revised=False)
        item = self.data["basis"][0]
        for key in (
            "law_name",
            "article",
            "promulgation_number",
            "promulgated_on",
            "mst",
        ):
            del item[key]
        item.update(
            type="standard",
            standard_number="2113",
            paragraph="6",
            amendment_year=2011,
            effective_on="2011-01-01",
            source_url="https://www.kasb.or.kr/example",
        )
        for points in (
            ["원출제 오류 정정 — 당시 K-IFRS 제2113호 문단 6만 적용"],
            ["원출제 오류 정정", "출제 당시 근거 — K-IFRS 제2113호 문단 6"],
        ):
            with self.subTest(points=points):
                self.data["open_points"] = points
                self.validate_as("accounting")
        for wrong in (
            "K-IFRS 제2113호 문단 7",
            "K-IFRS 제2113호 문단 61",
            "K-IFRS 제2113호 문단 6.1",
            "K-IFRS 제2113호 문단 6(a)",
            "K-IFRS 제2113호 문단 6(1)",
            "K-IFRS 제2113호 문단 6(가)",
            "2113 6",
        ):
            self.data["open_points"] = ["원출제 오류 정정 — " + wrong]
            with (
                self.subTest(wrong=wrong),
                self.assertRaisesRegex(
                    ValueError, "requires direct basis from the exam"
                ),
            ):
                self.validate_as("accounting")

    def test_original_error_citation_does_not_match_another_article(self):
        self.original_error_draft(revised=False)
        self.data["basis"][0]["article"] = "제11조"
        self.data["open_points"] = ["원출제 오류 정정 — 가상법 제11조를 적용"]
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])
        self.data["open_points"] = ["원출제 오류 정정 — 가상법 제11조의2를 적용"]
        self.error("requires direct basis from the exam")

    def test_case_form_precedence_and_inference_in_direct_evidence(self):
        self.data["changes"][0]["kind"] = "precedent"
        item = self.data["basis"][0]
        for key in (
            "law_name",
            "article",
            "promulgation_number",
            "promulgated_on",
            "effective_on",
            "mst",
        ):
            del item[key]
        item.update(
            type="case",
            court="대법원",
            decision_on="2020-07-09",
            case_number="2018다287522",
            en_banc=True,
            overrules=False,
        )
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])
        self.assertIn(
            "2018다287522 전원합의체 판결", list(v.answer_citations(self.data))[0][0]
        )
        item["case_number"] = "2018마1"
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])
        self.assertTrue(list(v.answer_citations(self.data))[0][0].endswith("결정"))
        item["case_form"] = "판결"
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])
        self.assertTrue(list(v.answer_citations(self.data))[0][0].endswith("판결"))
        del item["case_form"]
        for number in ("2020도1", "2020카공1", "2018가나다2"):
            with self.subTest(number=number):
                item["case_number"] = number
                self.error("citation: cannot infer case_form")
        item.update(case_number="2020도1", case_form="결정")
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])
        self.assertTrue(list(v.answer_citations(self.data))[0][0].endswith("결정"))
        del item["case_form"]
        item["case_number"] = "2018다287522, 2018마1"
        self.error("citation: conflicting case codes")

    def test_original_error_rejects_citation_of_different_case(self):
        self.original_error_draft(revised=False)
        item = self.data["basis"][0]
        for key in (
            "law_name",
            "article",
            "promulgation_number",
            "promulgated_on",
            "effective_on",
            "mst",
        ):
            del item[key]
        item.update(
            type="case",
            court="대법원",
            decision_on="2014-01-09",
            case_number="2013다2875",
            en_banc=False,
            overrules=False,
        )
        self.data["open_points"] = [
            "원출제 오류 정정 — 대법원 2014. 1. 9. 선고 2013다2875 판결"
        ]
        self.write()
        self.assertEqual(v.load_overlay(self.root)[1], [])
        for wrong in ("2013다28750", "2013다2876"):
            self.data["open_points"] = [
                "원출제 오류 정정",
                "출제 당시 근거 — 대법원 " + wrong,
            ]
            self.error("requires direct basis from the exam")

    def test_statute_effective_on_basis_label_and_schema(self):
        self.data.update(review_state="accepted", issue=2)
        item = self.data["basis"][0]
        args = (self.root, self.original.parent)
        for basis, suffix in (
            (None, "2026-02-01 시행 판본 기준"),
            ("version", "2026-02-01 시행 판본 기준"),
            ("provision", "시행 2026-02-01"),
        ):
            with self.subTest(basis=basis):
                if basis is not None:
                    item["effective_on_basis"] = basis
                self.write()
                self.assertEqual(v.load_overlay(self.root)[1], [])
                heading = "가상법 제1조 — " + suffix
                ledger = {QID: self.data}
                self.assertIn(
                    heading, revised_build.revised_wrapper(*args, False, "민법", ledger)
                )
                self.assertIn(
                    heading,
                    revised_issue.render(QID, self.data, ORIGINAL, None, "민법"),
                )
                noanswers = revised_build.revised_wrapper(*args, True, "민법", ledger)
                self.assertNotIn("개정 근거", noanswers)
                self.assertNotIn(item["source_url"], noanswers)
        item["effective_on_basis"] = "unknown"
        self.error(r"ledger.basis\[1\]: does not match any allowed form")

    def test_shared_citation_shapes(self):
        for item, expected in (
            (
                {
                    "type": "case",
                    "court": "대법원",
                    "case_number": "2018마1",
                    "decision_on": "2020-07-09",
                    "case_form": "결정",
                },
                "대법원 2020. 7. 9. 선고 2018마1 결정",
            ),
            (
                {
                    "type": "standard",
                    "standard_number": "1101",
                    "paragraph": "3",
                    "effective_on": "2020-07-09",
                },
                "K-IFRS 제1101호 문단 3",
            ),
            (
                {
                    "type": "standard",
                    "standard_number": "CF",
                    "paragraph": "2.11",
                    "effective_on": "2020-07-09",
                },
                "재무보고를 위한 개념체계 문단 2.11",
            ),
            (
                {
                    "type": "interpretation",
                    "agency": "법제처",
                    "case_number": "20-001",
                    "reply_on": "2020-07-09",
                },
                "법제처 20-001 — 회신 2020-07-09",
            ),
        ):
            with self.subTest(source=item["type"]):
                url = "https://www.law.go.kr/example"
                self.assertEqual(
                    v.evidence_citation(item | {"source_url": url}), (expected, url)
                )

    def test_original_error_does_not_waive_theory_even_with_unchanged_answer(self):
        self.original_error_draft()
        self.data["changes"].pop(0)
        self.data["basis"][0]["supports"].remove(
            {"target": "change:2", "role": "direct"}
        )
        self.data["answer"] = 1
        self.validate_as("accounting")
        for entries in ([], [{"target": "choice:1", "reason": "합성 면제."}]):
            with self.subTest(entries=entries):
                self.data["theory_targets"] = entries
                with self.assertRaisesRegex(
                    ValueError, "theory_targets is forbidden with original-error"
                ):
                    self.validate_as("accounting")

    def test_original_error_cannot_bypass_clarification_or_economics_answer_policy(
        self,
    ):
        self.original_error_draft()
        self.data["changes"][1]["kind"] = "clarification"
        self.error("clarification must preserve")
        self.data["changes"][1]["kind"] = "original-error"
        self.data["changes"][0]["kind"] = "terminology"
        with self.assertRaisesRegex(
            ValueError, "only original-error permits an answer target"
        ):
            self.validate_as("economics")

    def test_original_error_requires_single_answer_and_allowed_status(self):
        self.original_error_draft()
        raw = ORIGINAL.replace(r"\answer{1}", r"\answer{2,5}").encode()
        self.original.write_bytes(raw)
        self.data.update(original_sha256=v.digest(raw), answer="2|5")
        self.data["changes"].pop(0)
        self.error("original-error requires a single answer")
        self.overlay_tex.unlink()
        self.data.update(
            status="unreviewed", answer=None, unreviewed_reason="합성 사례"
        )
        self.error("change kind not allowed")

    def test_obsolete_errors_by_default_and_warns_only_by_request(self):
        self.data.update(status="obsolete", answer=None)
        self.data["changes"][0]["target"] = "question"
        self.write()
        msg = f"revised/{QID}: obsolete: 계약 보정 12 — 대체 문안으로 전환 필요"
        warnings = []
        self.assertEqual(
            v.load_overlay(self.root, strict_obsolete=False, warnings=warnings),
            ({QID: self.data}, []),
        )
        self.assertEqual(warnings, [msg])
        warnings.clear()
        self.assertEqual(v.load_overlay(self.root, warnings=warnings), ({}, [msg]))
        self.assertEqual(warnings, [])
        for args, exit_code, diagnostic in (
            ([], 1, "ERROR"),
            (["--strict-obsolete"], 1, "ERROR"),
            (["--no-strict-obsolete"], 0, "WARN"),
        ):
            with self.subTest(args=args):
                capture = io.StringIO()
                with (
                    patch.object(v, "ROOT", self.root),
                    patch.object(capture, "reconfigure", create=True),
                    redirect_stdout(capture),
                ):
                    self.assertEqual(v.main(args), exit_code)
                self.assertIn(f"{diagnostic} {msg}", capture.getvalue())
        self.assertEqual(revised_issue.queue({QID: self.data}), [])
        self.assertEqual(
            revised_issue.queue({QID: self.data}, include_blocked=True)[0][
                "blocked_by"
            ],
            "obsolete: 계약 보정 12 — 대체 문안으로 전환 필요",
        )
        issue = revised_issue.render(QID, self.data, ORIGINAL, None, "민법")
        self.assertIn("대체 문안에서 확정 예정", issue)
        self.assertNotIn("문항 생략", issue)

    def test_answer_changed_still_requires_answer_only_and_different_answer(self):
        self.write()
        self.assertEqual(v.load_overlay(self.root), ({QID: self.data}, []))
        self.data["answer"] = 1
        self.error("answer-changed answer must differ")
        self.data["answer"] = 2
        self.data["changes"][0]["target"] = "stem"
        self.error("answer-changed requires answer-only targets")

    def test_accepted_endpoint_cannot_delete_and_readd(self):
        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=self.root, text=True
            ).strip()

        def commit(message):
            git("-c", "core.autocrlf=false", "add", ".")
            git(
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture" + chr(64) + "example.invalid",
                "commit",
                "-qm",
                message,
            )

        git("init", "-q")
        self.data.update(review_state="accepted", issue=10)
        self.write()
        commit("base")
        base = git("rev-parse", "HEAD")
        path = self.ledger.relative_to(self.root).as_posix()
        draft = self.data | {
            "status": "valid",
            "issue_history": [10],
            "review_state": "draft",
        }
        with patch.object(revised_issue, "ROOT", self.root):
            prior = revised_issue.prior_editions({QID: draft}, base, v.__dict__)
        self.assertEqual(
            [row["id"] for row in revised_issue.queue({QID: draft}, prior)], [QID]
        )
        self.ledger.unlink()
        commit("delete ledger")
        with patch.object(ci_changes, "ROOT", self.root):
            with self.assertRaisesRegex(SystemExit, "cannot be deleted"):
                ci_changes.review_policy([path], base, True)
        self.data["answer"] = 3
        self.write()
        commit("re-add with changed answer")
        with (
            patch.object(ci_changes, "ROOT", self.root),
            self.assertRaisesRegex(SystemExit, "next revision"),
        ):
            ci_changes.review_policy([path], base, True)

    def test_economics_can_record_unchanged_withdrawal_and_unreviewed(self):
        _, config = v.load_config(self.root)
        data = sample() | {
            "status": "valid",
            "review_state": "accepted",
            "revision": 2,
            "issue": 2,
            "issue_history": [1],
            "answer": 1,
            "changes": [],
            "basis": [],
            "no_external_dependency": True,
            "no_external_dependency_reason": "외부 전제 없음.",
        }
        data["content_sha256"] = v.content_sha256(data)
        v._validate(data, config, "economics", self.original, None)
        data = sample() | {
            "status": "unreviewed",
            "answer": None,
            "changes": [],
            "basis": [],
            "unreviewed_reason": "미확인",
        }
        data["content_sha256"] = v.content_sha256(data)
        v._validate(data, config, "economics", self.original, None)

    def test_round_context_change_requires_new_review(self):
        common = self.original.with_name("00.tex")
        self.assertEqual(v.context_sha256(common.parent), v.digest(b""))
        common.write_bytes(b"common context\n")
        self.error("context_sha256 mismatch.*재검토")
        self.data["context_sha256"] = v.digest(common.read_bytes())
        self.write()
        previous = self.data["content_sha256"]
        self.assertEqual(v.load_overlay(self.root)[1], [])
        common.write_bytes(b"changing common context\n")
        self.error("context_sha256 mismatch")
        self.data["context_sha256"] = v.context_sha256(common.parent)
        self.write()
        self.assertNotEqual(previous, self.data["content_sha256"])

    def test_external_dependency_waiver_does_not_hide_legal_changes(self):
        original = (v.ROOT / f"{QID}.tex").read_bytes()
        self.original.write_bytes(original)
        self.data.update(
            original_sha256=v.digest(original),
            no_external_dependency=True,
            no_external_dependency_reason="합성 거부 사례",
        )
        self.error("no_external_dependency requires valid")
        self.data.update(status="revised", answer=3)
        self.data["changes"][0]["target"] = "stem"
        self.overlay_tex.write_bytes(stem_edit(original.decode()).encode())
        self.error("no_external_dependency requires valid")
        self.data.update(status="obsolete", answer=None)
        self.data["changes"][0]["target"] = "question"
        self.overlay_tex.unlink()
        self.error("no_external_dependency requires valid")

    def test_combo_needs_direct_statement_links_not_choice_links(self):
        for qid, answer, labels in (
            ("accounting/19/18", 5, "ㄱㄴㄷ"),
            ("civil_law/19/31", 2, "ㄱㄴㄷㄹㅁ"),
            ("civil_law/20/37", 1, "ㄱㄴㄷㄹ"),
        ):
            with self.subTest(qid=qid):
                source = v.ROOT / f"{qid}.tex"
                raw = source.read_bytes()
                self.original.write_bytes(raw)
                self.data = sample() | {
                    "status": "valid",
                    "changes": [],
                    "answer": answer,
                    "original_sha256": v.digest(raw),
                }
                item = self.data["basis"][0]
                item["supports"] = links(*sorted(v.CHOICES))
                self.error("basis supports missing: statement:")
                item["supports"] = links(*(f"statement:{label}" for label in labels))
                self.write()
                self.assertEqual(v.load_overlay(self.root)[1], [])
                index = json.loads(
                    revised_index.index_text(
                        {QID: self.data}, ["civil_law"], v.STATUSES
                    )
                )
                self.assertEqual(index["basis"]["statute"]["가상법"]["제1조"], [QID])
                self.data.update(status="revised")
                self.data["changes"] = [
                    {
                        "kind": "clarification",
                        "target": "statement:ㄱ",
                        "summary": "합성 점검",
                    }
                ]
                item["supports"] += links("change:1")
                edited = revised_fragment(raw.decode()).replace(
                    "ㄱ. ", "ㄱ. 합성 점검. ", 1
                )
                self.overlay_tex.write_bytes(edited.encode())
                self.write()
                self.assertEqual(v.load_overlay(self.root)[1], [])
                self.assertIn(
                    "**명제 ㄱ**",
                    revised_issue.render(QID, self.data, raw.decode(), edited, "민법"),
                )
                self.overlay_tex.unlink()

    def test_atomic_common_file_correction(self):
        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=self.root, text=True
            ).strip()

        def commit(message):
            git("-c", "core.autocrlf=false", "add", ".")
            git(
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture" + chr(64) + "example.invalid",
                "commit",
                "-qm",
                message,
            )

        git("init", "-q")
        common = self.original.with_name("00.tex")
        common.write_bytes(b"old common\n")
        self.data.update(
            review_state="accepted",
            issue=10,
            context_sha256=v.context_sha256(common.parent),
        )
        self.write()
        commit("accepted baseline")
        baseline = git("rev-parse", "HEAD")
        paths = [
            common.relative_to(self.root).as_posix(),
            self.ledger.relative_to(self.root).as_posix(),
        ]
        new = b"new common\n"
        with patch.object(ci_changes, "ROOT", self.root):
            common.write_bytes(new)
            with self.assertRaisesRegex(SystemExit, "context_sha256 mismatch"):
                ci_changes.review_policy(paths[:1], baseline, True)
            common.write_bytes(b"old common\n")
            self.data.update(
                revision=2,
                issue=11,
                issue_history=[10],
                context_sha256=v.digest(new),
                as_of="2026-11-19",
            )
            self.write()
            with self.assertRaisesRegex(SystemExit, "context_sha256 mismatch"):
                ci_changes.review_policy(paths[1:], baseline, True)
            common.write_bytes(new)
            self.data["answer"] = 3
            self.write()
            with self.assertRaisesRegex(SystemExit, "limited to context"):
                ci_changes.review_policy(paths, baseline, True)
            self.data["answer"] = 2
            self.write()
            commit("atomic common and ledger re-edition")
            ci_changes.review_policy(paths, baseline, True)
            with self.assertRaisesRegex(SystemExit, "same change set"):
                ci_changes.review_policy(
                    paths + ["answers/answers.csv"], baseline, True
                )

    def test_active_notice_and_standard_cannot_be_announced_late(self):
        _, (_, hosts, roster, _) = v.load_config(self.root)
        reviewers = v._reviewers(PEOPLE, "reviewers", roster)
        from datetime import date

        common = self.data["basis"][0] | {
            "retrieved_at": "2026-10-01",
            "effective_on": "2026-02-01",
        }
        for kind, url in (
            ("rule", "https://www.molit.go.kr/example"),
            ("standard", "https://www.kasb.or.kr/example"),
        ):
            with self.subTest(kind=kind):
                item = common | {
                    "type": kind,
                    "source_url": url,
                    "promulgated_on": "2026-02-02",
                }
                with self.assertRaisesRegex(ValueError, "promulgated_on.*effective_on"):
                    v._evidence(
                        item, hosts, "valid", reviewers, roster, date(2026, 11, 20)
                    )
                item["promulgated_on"] = "2026-01-15"
                self.assertTrue(
                    v._evidence(
                        item, hosts, "valid", reviewers, roster, date(2026, 11, 20)
                    )
                )
                item["retrieved_at"] = "2026-01-14"
                with self.assertRaisesRegex(ValueError, "retrieved_at precedes"):
                    v._evidence(
                        item, hosts, "valid", reviewers, roster, date(2026, 11, 20)
                    )

    def test_index_sort_dedup(self):
        self.data["basis"].append(copy.deepcopy(self.data["basis"][0]))
        counts = json.loads(
            revised_index.index_text(
                {QID: self.data}, ["civil_law", "english"], v.STATUSES
            )
        )
        self.assertEqual(counts["basis"]["statute"]["가상법"]["제1조"], [QID])
        self.assertEqual(set(counts["status_counts"]), {"civil_law"})
        self.assertEqual(counts["status_counts"]["civil_law"]["answer-changed"], 1)

    def test_index_generation_needs_no_saved_index(self):
        self.write()
        index = self.root / "revised/index.json"
        subjects = [
            s["folder"] for s in v.read_json(self.root / "subjects.json")["subjects"]
        ]
        expected = revised_index.index_text(
            {QID: self.data}, subjects, v.STATUSES
        ).encode("utf-8")
        self.assertEqual(revised_index.generate_index(self.root), expected)
        self.assertFalse(index.exists())
        with (
            patch.object(revised_index, "ROOT", self.root),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(revised_index.main(["--check"]), 0)
            self.assertFalse(index.exists())
            index.write_bytes(b"not even JSON")
            self.assertEqual(revised_index.main(["--check"]), 0)
            self.assertEqual(index.read_bytes(), b"not even JSON")
            self.assertEqual(revised_index.main([]), 0)
            self.assertEqual(index.read_bytes(), expected)

        self.data["original_sha256"] = "0" * 64
        self.write()
        capture = io.StringIO()
        with patch.object(revised_index, "ROOT", self.root), redirect_stderr(capture):
            self.assertEqual(revised_index.main(["--check"]), 1)
            self.assertEqual(revised_index.main([]), 1)
        self.assertIn("original_sha256 mismatch", capture.getvalue())
        self.assertEqual(index.read_bytes(), expected)

    def test_pr_selector_accepts_valid_batch_and_rejects_force_added_index(self):
        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=self.root, text=True
            ).strip()

        def commit(message):
            git(
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "commit",
                "-qm",
                message,
            )
            return git("rev-parse", "HEAD")

        git("init", "-q")
        tools = self.root / "tools"
        tools.mkdir()
        for name in ("ci_changes.py", "ci_base.sh", "validate_revised.py"):
            source = v.ROOT / "tools" / name
            if (
                not source.exists()
            ):  # kapa_exam: shared tools live in <repo>/shared/tools/
                source = v.ROOT.parent / "shared" / "tools" / name
            shutil.copyfile(source, tools / name)
        for name in (".gitignore", ".gitattributes"):
            source = v.ROOT / name
            if source.exists():
                shutil.copyfile(source, self.root / name)
            else:
                # kapa_exam: the exam's rules are in the repository root file, anchored at /first/.
                text = (v.ROOT.parent / name).read_text(encoding="utf-8")
                prefix = f"/{v.ROOT.name}/"
                lines = [
                    "/" + line[len(prefix) :] if line.startswith(prefix) else line
                    for line in text.split("\n")
                ]
                (self.root / name).write_text(
                    "\n".join(lines), encoding="utf-8", newline="\n"
                )
        other = ORIGINAL.replace("seq=4 number=4", "seq=5 number=5").replace(
            "{question}{4}", "{question}{5}"
        )
        self.original.with_name("05.tex").write_bytes(other.encode("utf-8"))
        git("add", ".")
        base = commit("base without a tracked index")

        self.data.update(
            status="valid",
            answer=1,
            changes=[],
            basis=[],
            review_state="accepted",
            no_external_dependency=True,
            no_external_dependency_reason="법령과 무관한 합성 문항.",
        )
        self.write()
        self.data["original_sha256"] = v.digest(other.encode("utf-8"))
        other_ledger = self.ledger.with_name("05.yaml")
        self.data["content_sha256"] = v.content_sha256(self.data)
        other_ledger.write_text(json.dumps(self.data), encoding="utf-8")
        fragment = self.root / "changes" / "civil-law-25.md"
        fragment.parent.mkdir()
        fragment.write_bytes(b"- Validate two questions in civil law round 25.\n")
        git("add", "revised", "changes")
        head = commit("valid ledger batch and fragment")

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output"
            summary = Path(directory) / "summary"

            env = os.environ.copy()
            # Git for Windows often exposes only Git/cmd on PATH. The selector
            # invokes bash for ci_base.sh. Keep this change local to the fixture.
            if sys.platform == "win32" and not shutil.which("bash"):
                git_dir = Path(shutil.which("git")).parent
                git_bin = git_dir.parent / "bin"
                if git_dir.name.lower() == "cmd" and (git_bin / "bash.exe").is_file():
                    env["PATH"] = str(git_bin) + os.pathsep + env["PATH"]

            def select(pr_head):
                return subprocess.run(
                    [sys.executable, "-I", "-B", str(tools / "ci_changes.py")],
                    cwd=self.root,
                    env=env
                    | {
                        "CI_EVENT": "pull_request",
                        "CI_BASE": base,
                        "CI_PR_HEAD": pr_head,
                        "CI_TARGET_BRANCH": "main",
                        "CI_DEFAULT_BRANCH": "main",
                        "GITHUB_OUTPUT": str(output),
                        "CI_LEDGER_ONLY": "true",
                        "GITHUB_STEP_SUMMARY": str(summary),
                    },
                    capture_output=True,
                    text=True,
                )

            result = select(head)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                dict(line.split("=") for line in output.read_text().splitlines()),
                {
                    "whitespace_base": base,
                    "validate": "true",
                    "answers": "false",
                    "tests": "false",
                    "build": "false",
                },
            )
            self.assertIn("- validate: selected", summary.read_text())

            index = self.root / "revised/index.json"
            index.write_bytes(revised_index.generate_index(self.root))
            self.assertEqual(
                git("check-ignore", "revised/index.json"), "revised/index.json"
            )
            self.assertEqual(
                select(head).returncode, 0
            )  # Untracked local output is fine.
            git("add", "-f", "revised/index.json")
            output.unlink()
            result = select(commit("force-add generated index"))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(
                "revised/index.json is generated locally and must not be tracked",
                result.stderr,
            )
            self.assertFalse(output.exists())

    def test_wrapper_resolves_all_overlay_paths_and_does_not_mutate_base(self):
        rd = self.original.parent
        for n in ("00", "05", "06", "07", "08", "09"):
            (rd / f"{n}.tex").write_bytes(ORIGINAL.encode())
        alt = sample()
        alt.update(status="revised", answer="1|2|3|4|5", review_state="accepted")
        alt["changes"].append({"target": "choice:3"})
        ledgers = {
            QID: self.data,
            QID[:-2] + "05": alt,
            QID[:-2] + "06": alt | {"status": "obsolete"},
            QID[:-2] + "07": alt | {"status": "valid", "answer": 1},
            QID[:-2] + "08": alt | {"review_state": "proposed"},
        }
        with (
            patch.object(build, "ROOT", self.root),
            patch.dict(build.SUBJECT_KO, {"civil_law": "민법"}),
        ):
            result = revised_build.revised_wrapper(self.root, rd, True, "민법", ledgers)
            preview = revised_build.revised_wrapper(
                self.root, rd, True, "민법", ledgers, preview=True
            )
            self.assertEqual(build.wrapper(rd, False), DEFAULT_WRAPPER)
        self.assertNotIn(r"\answer{2}", result)
        self.assertIn(r"\answer{2}", preview)
        self.assertIn("미승인 미리보기", preview)
        self.assertNotIn("미승인 미리보기", result)
        self.assertIn(r"\subimport{../civil_law/25/}{00.tex}", result)
        self.assertIn(r"\subimport{../revised/civil_law/25/}{05.tex}", result)
        self.assertIn(r"\subimport{../civil_law/25/}{08.tex}", result)
        self.assertIn(r"\subimport{../civil_law/25/}{09.tex}", result)
        self.assertIn(r"\subimport{../civil_law/25/}{06.tex}", result)
        self.assertIn(r"\subimport{../civil_law/25/}{06.tex}", preview)
        for text in (
            "대체 문안 전환 필요 — 기출 원문·원정답",
            "개정(기준일 2026-11-20)",
            "보기 3",
            "현행 기준 미검토",
            r"\answerall",
            r"\renewcommand{\answer}",
            r"\usepackage[noanswers]",
        ):
            self.assertIn(text, result)
        self.assertEqual(self.original.read_bytes(), ORIGINAL.encode())

    def test_wrapper_states_basis_dates(self):
        # Owner rule 2026-12-10: originals keep exam-time standards; revised questions follow
        # the latest standards as of their 기준일, shown per question in both answer modes.
        rd = self.original.parent
        for n in ("05", "06"):
            (rd / f"{n}.tex").write_bytes(ORIGINAL.encode())
        ledgers = {
            QID: self.data | {"review_state": "accepted"},
            QID[:-2] + "05": self.data
            | {
                "status": "valid",
                "answer": 1,
                "changes": [],
                "as_of": "2026-12-01",
                "review_state": "accepted",
            },
        }
        for noanswers in (False, True):
            with self.subTest(noanswers=noanswers):
                result = revised_build.revised_wrapper(
                    self.root, rd, noanswers, "민법", ledgers
                )
                preview = revised_build.revised_wrapper(
                    self.root, rd, noanswers, "민법", ledgers, preview=True
                )
                notice = result.index(revised_build.REVISED_NOTICE)
                self.assertLess(result.index(r"\section*{"), notice)
                self.assertLess(notice, result.index(r"\subimport"))
                self.assertNotIn(revised_build.PREVIEW_NOTICE, result)
                self.assertIn(
                    revised_build.REVISED_NOTICE + revised_build.PREVIEW_NOTICE, preview
                )
                self.assertIn("개정(기준일 2026-11-20)", result)
                self.assertIn(
                    "원문 유지(기준일 2026-12-01 현재 원문·원정답 유효)", result
                )
                self.assertIn("현행 기준 미검토 — 기출 원문·원정답", result)
                # Marks are plain paragraphs, not hidden by the noanswers toggle.
                mark = result.index("개정(기준일 2026-11-20)")
                self.assertNotIn(
                    r"\ifkapashowanswers", result[result.rindex("\n", 0, mark) : mark]
                )
        with (
            patch.object(build, "ROOT", self.root),
            patch.dict(build.SUBJECT_KO, {"civil_law": "민법"}),
        ):
            original = build.wrapper(rd, True)
        self.assertIn("원본 문항: 출제 당시의 문구와 공식 정답을 그대로 보존", original)
        self.assertNotIn(revised_build.REVISED_NOTICE, original)


class WorkflowTests(unittest.TestCase):
    def test_combination_labels_cover_original_corpus(self):
        label = re.compile(r"[ㄱ-ㅎ]|\([가나다라마바사아자차카타파하]\)")
        separators = re.compile(r"[\s,.()·ㆍ\-–>→$○×OX]*")
        combinations = set()
        for path in sorted(v.ROOT.glob("*/[0-9]*/[0-9][0-9].tex")):
            if path.stem == "00":
                continue
            parts = v._parts(v._without_comments(path.read_text(encoding="utf-8")))
            choices = [
                " ".join(parts[key]).replace(r"\bigcirc", "○").replace(r"\times", "×")
                for key in v.CHOICES
            ]
            if not all(
                label.search(choice) and separators.fullmatch(label.sub("", choice))
                for choice in choices
            ):
                continue
            used = {
                f"statement:{m.strip('()')}"
                for choice in choices
                for m in label.findall(choice)
            }
            qid = path.relative_to(v.ROOT).with_suffix("").as_posix()
            with self.subTest(qid=qid):
                actual = v._judged_targets(parts)
                self.assertTrue(used <= actual)
                self.assertTrue(all(any(parts[key]) for key in used))
            combinations.add(qid)
        self.assertTrue(
            {"appraisal_law/26/05", "accounting/36/30", "appraisal_law/25/31"}
            <= combinations
        )
        self.assertGreaterEqual(len(combinations), 334)
        malformed = {f"choice:{n}": ("ㄱ, ㄴ",) for n in range(1, 6)}
        with self.assertRaisesRegex(ValueError, "cannot parse label-only choices"):
            v._judged_targets(malformed | {"statement:ㄱ": ("합성",)})

    def test_statement_change_attribution_inside_table_and_paired_labels(self):
        for qid, before, after, target in (
            (
                "appraisal_law/26/05",
                "환경관리계획",
                "합성 환경관리계획",
                "statement:ㄴ",
            ),
            (
                "accounting/36/30",
                "현금으로 상환하는",
                "합성 현금으로 상환하는",
                "statement:ㄴ",
            ),
            ("appraisal_law/25/31", "위락시설", "합성 위락시설", "statement:ㄱ"),
        ):
            with self.subTest(qid=qid):
                old = (v.ROOT / f"{qid}.tex").read_text(encoding="utf-8")
                self.assertEqual(
                    v._fragment(
                        old,
                        revised_fragment(old).replace(before, after, 1),
                        "2026-11-20",
                    ),
                    {target},
                )

    def test_table_rows_detect_copy_but_preserve_original_duplicates(self):
        table = (v.ROOT / "accounting/28/10.tex").read_text(encoding="utf-8")
        edited = revised_fragment(table).replace(
            "② & ￦206,000 & ￦12,500(자산)", "② & ￦218,500 & ￦12,500(부채)"
        )
        with self.assertRaisesRegex(ValueError, "choice:1 and choice:2.*new duplicate"):
            v._fragment(table, edited, "2026-11-20")
        original = (v.ROOT / "appraisal_law/19/27.tex").read_text(encoding="utf-8")
        self.assertEqual(
            v._fragment(original, stem_edit(original), "2026-11-20"), {"stem"}
        )
        copied = revised_fragment(original).replace(
            r"\item 1천분의 50 이상", r"\item 1천분의 25 이상"
        )
        with self.assertRaisesRegex(ValueError, "new duplicate"):
            v._fragment(original, copied, "2026-11-20")

    def test_table_boundaries_preserve_column_positions(self):
        source = (v.ROOT / "accounting/28/10.tex").read_text(encoding="utf-8")
        removed = revised_fragment(source).replace(" & ②", " ②", 1)
        self.assertEqual(v._fragment(source, removed, "2026-11-20"), {"choice:1"})
        source = (v.ROOT / "accounting/20/24.tex").read_text(encoding="utf-8")
        revised = revised_fragment(source).replace(
            "① & ￦2,000 증가 & ￦4,300 증가", "① & ￦2,000 증가 & "
        )
        revised = revised.replace(
            "② & ￦4,300 증가 & ￦2,000 증가", "② &  & ￦2,000 증가"
        )
        self.assertEqual(
            v._fragment(source, revised, "2026-11-20"), {"choice:1", "choice:2"}
        )
        parts = v._parts(v._without_comments(revised))
        self.assertEqual(parts["choice:1"], ("￦2,000 증가", ""))
        self.assertEqual(parts["choice:2"], ("", "￦2,000 증가"))

    def test_hangul_scenario_labels_are_targets_not_choice_exemption(self):
        original = (v.ROOT / "civil_law/20/26.tex").read_text(encoding="utf-8")
        parts = v._parts(v._without_comments(original))
        self.assertEqual(v._statement_targets(parts), {"statement:가", "statement:나"})
        self.assertEqual(v._judged_targets(parts), v.CHOICES)
        edited = revised_fragment(original).replace("(나) ", "(나) 합성 점검. ", 1)
        self.assertEqual(v._fragment(original, edited, "2026-11-20"), {"statement:나"})
        self.assertIn(
            "(나) 합성 점검.", revised_blind.blind_text(edited, v._without_comments)
        )

    def test_withdrawal_queue_does_not_requeue_a_valid_refresh(self):
        draft = sample() | {"status": "valid", "issue_history": [55]}
        accepted = sample() | {
            "status": "revised",
            "review_state": "accepted",
            "issue": 55,
        }
        self.assertEqual(
            [row["id"] for row in revised_issue.queue({QID: draft}, {QID: accepted})],
            [QID],
        )
        self.assertEqual(
            revised_issue.queue({QID: draft}, {QID: accepted | {"status": "valid"}}), []
        )
        self.assertEqual(
            revised_issue.queue({QID: draft | {"issue_history": []}}, {QID: accepted}),
            [],
        )

    def test_real_git_index(self):
        ci_changes.protect_index()

    def test_edition_endpoint_policy_and_pr_units(self):
        valid = {
            "status": "valid",
            "revision": 1,
            "issue_history": [],
            "content_sha256": "a",
        }
        issued = valid | {"status": "revised", "issue": 10}
        refresh = valid | {"revision": 2, "content_sha256": "b"}
        withdrawal = refresh | {"issue": 11, "issue_history": [10]}
        ci_changes._check_new_edition(None, valid)
        ci_changes._check_new_edition(None, issued)
        ci_changes._check_new_edition(valid, refresh)
        ci_changes._check_new_edition(issued, withdrawal)
        ci_changes._check_new_edition(
            withdrawal,
            valid | {"revision": 3, "issue_history": [10, 11], "content_sha256": "c"},
        )
        for before, after, message in (
            (None, issued | {"revision": 5, "issue_history": [1, 2]}, "first edition"),
            (valid, valid | {"content_sha256": "b"}, "next revision"),
            (issued, refresh | {"issue_history": [10]}, "new issue"),
        ):
            with (
                self.subTest(message=message),
                self.assertRaisesRegex(ValueError, message),
            ):
                ci_changes._check_new_edition(before, after)
        qids = ("civil_law/25/04", "civil_law/25/05", "civil_law/26/05")
        paths = [f"revised/{qid}.yaml" for qid in qids]
        ci_changes._check_pr_unit(paths[:2], dict.fromkeys(qids, valid))
        with self.assertRaisesRegex(SystemExit, "one question"):
            ci_changes._check_pr_unit(paths[:2], dict.fromkeys(qids, issued))
        with self.assertRaisesRegex(SystemExit, "one subject/round"):
            ci_changes._check_pr_unit(paths[1:], dict.fromkeys(qids, valid))

    def test_original_formatting_corpus_and_tikz_panel(self):
        listed = (
            "accounting/29/32",
            "appraisal_law/20/04",
            "economics/23/07",
            "economics/23/17",
            "economics/28/13",
            "economics/28/32",
            "economics/34/11",
            "economics/34/24",
            "real_estate/34/12",
            "real_estate/36/16",
            "real_estate/36/36",
        )

        def revised(text):
            text = text.partition(r"\end{question}")[0] + "\\end{question}\n"
            return text.replace("\n", "\n%% revision: as_of=2026-11-20\n", 1)

        for qid in listed:
            with self.subTest(qid=qid):
                source = (v.ROOT / f"{qid}.tex").read_text(encoding="utf-8")
                updated = re.sub(
                    r"(\\begin\{question\}\{[0-9]+\}\n)",
                    r"\1합성 점검.\n",
                    revised(source),
                    count=1,
                )
                self.assertEqual(v._fragment(source, updated, "2026-11-20"), {"stem"})
        source = (v.ROOT / "economics/29/13.tex").read_text(encoding="utf-8")
        draft = revised(source)
        pos = draft.rfind(r"\begin{tikzpicture}", 0, draft.index("{②}"))
        updated = draft[:pos] + draft[pos:].replace("x=0.1mm", "x=0.2mm", 1)
        self.assertEqual(v._fragment(source, updated, "2026-11-20"), {"choice:2"})

    def test_blind_strips_nested_notes_comments_and_answers(self):
        source = ORIGINAL.replace(
            "합성 문항?",
            r"합성 문항?\answer{2}\reviewflag{ANSWER {nested}}\answernote{secret}",
        )
        for suffix in (
            r"\answerall",
            r"\answerunknown",
            r"\answer{2,5}\answernote{correct}",
        ):
            out = revised_blind.blind_text(source + suffix, v._without_comments)
            self.assertEqual(out, FRAGMENT + "\n")
        self.assertEqual(
            revised_blind.blind_text(REVISED, v._without_comments),
            FRAGMENT.replace("합성 문항?", "새 합성 문항?") + "\n",
        )

    def test_path_guard(self):
        overlay = f"revised/{QID}.yaml"
        for path in (
            f"{QID}.tex",
            "Answers/answers.csv",
            "civil_law/25/figures/04-1.png",
        ):
            with (
                self.subTest(path=path),
                self.assertRaisesRegex(SystemExit, "same change set"),
            ):
                ci_changes.review_policy([overlay, path], None, False)
        for path in (
            "revised/basis-hosts.json",
            "revised/ledger.schema.json",
            "revised/reviewers.json",
            "revised/subject-policy.json",
            "revised/exam-dates.json",
            "revised/exam-dates.schema.json",
            "Tools/validate_revised.py",
            ".github/workflows/ci.yml",
        ):
            with (
                self.subTest(path=path),
                self.assertRaisesRegex(SystemExit, "must not modify"),
            ):
                ci_changes.review_policy([overlay, path], None, False)
        self.assertEqual(
            ci_changes.classify([overlay]),
            dict(validate=True, answers=False, tests=True, build=False),
        )

    def test_squash_compatible_new_edition(self):
        before = sample() | {"review_state": "accepted", "issue": 10}
        before["content_sha256"] = v.content_sha256(before)
        after = before | {
            "answer": 3,
            "issue": 11,
            "revision": 2,
            "issue_history": [10],
        }
        after["content_sha256"] = v.content_sha256(after)
        ci_changes._check_new_edition(before, after)
        for override in ({"revision": 1}, {"issue_history": []}, {"issue": 10}):
            with (
                self.subTest(override=override),
                self.assertRaisesRegex(ValueError, "next revision|new issue"),
            ):
                ci_changes._check_new_edition(before, after | override)
        with self.assertRaisesRegex(ValueError, "identical approved content"):
            ci_changes._check_new_edition(before, before | {"issue": 11})

    def test_git_index_checks_modes_and_case_collisions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def git(*args, data=None):
                return (
                    subprocess.check_output(["git", *args], cwd=root, input=data)
                    .decode()
                    .strip()
                )

            git("init", "-q")
            blob = git("hash-object", "-w", "--stdin", data=b"fixture")
            with patch.object(ci_changes, "ROOT", root):
                for bad in ("Revised/Index.json", "revised/index.json/file"):
                    git("update-index", "--add", "--cacheinfo", "100644", blob, bad)
                    with self.assertRaisesRegex(SystemExit, "must not be tracked"):
                        ci_changes.protect_index()
                    git("update-index", "--force-remove", bad)
                for bad in (
                    "CIVIL_LAW/25/04.tex",
                    "Answers/answers.csv",
                    "docs/status.md",
                ):
                    git("update-index", "--add", "--cacheinfo", "100644", blob, bad)
                    with self.assertRaisesRegex(
                        SystemExit, "case-insensitive collision"
                    ):
                        ci_changes.protect_index()
                    git("update-index", "--force-remove", bad)
                for path in (
                    "civil_law/25/04.tex",
                    "answers/answers.csv",
                    "docs/STATUS.md",
                    "docs/status.json",
                ):
                    git("update-index", "--add", "--cacheinfo", "100755", blob, path)
                    with self.assertRaisesRegex(SystemExit, "100644"):
                        ci_changes.protect_index()
                    git("update-index", "--cacheinfo", "100644", blob, path)
                ci_changes.protect_index()

    def test_queue_cli_requires_same_independent_reviewer_and_closed_review_points(
        self,
    ):
        a = sample()
        other = {"role": "independent", "id": "model:gpt-6.1-terra"}
        unsigned = a["basis"][0] | {"verified_by": PEOPLE[:1]}
        split_review = a | {
            "reviewers": PEOPLE + [other],
            "basis": a["basis"] + [unsigned | {"verified_by": PEOPLE[:1] + [other]}],
        }
        entries = {
            QID: a
            | {
                "basis": a["basis"]
                + [unsigned | {"supports": links("change:1", role="auxiliary")}]
            },
            "civil_law/25/05": a | {"reviewers": PEOPLE[:1], "basis": [unsigned]},
            "civil_law/25/06": a | {"basis": [unsigned]},
            "civil_law/25/07": split_review,
            "civil_law/25/08": a | {"open_points": [" 독립 검토 필요: 보기 ②"]},
            "civil_law/25/09": a | {"status": "unreviewed"},
            "civil_law/25/10": a | {"status": "valid"},
            "civil_law/25/11": a | {"review_state": "accepted"},
        }

        def run(*args):
            output = io.StringIO()
            with (
                patch.object(output, "reconfigure", create=True),
                redirect_stdout(output),
                patch.object(
                    revised_issue.runpy,
                    "run_path",
                    return_value={"load_overlay": lambda _: (entries, [])},
                ),
            ):
                self.assertEqual(revised_issue.main(["--queue", *args]), 0)
            return json.loads(output.getvalue())

        self.assertEqual(
            run(), [{"id": QID, "status": "answer-changed", "answer_changed": True}]
        )
        rows = run("--all")
        self.assertEqual([row["id"] for row in rows], list(entries)[:-1])
        self.assertEqual(
            [(row["eligible"], row["blocked_by"]) for row in rows],
            [
                (True, None),
                (False, "no independent reviewer"),
                (False, "no common independent reviewer for direct basis"),
                (False, "no common independent reviewer for direct basis"),
                (False, "open_points: 독립 검토"),
                (False, "unreviewed"),
                (False, "valid: no issue needed"),
            ],
        )
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            revised_issue.main([QID, "--all"])
        self.assertEqual(error.exception.code, 2)

    def test_queue_and_injected_recheck(self):
        a = sample()
        b = a | {"status": "revised", "changes": []}
        entries = {
            "accounting/25/01": b,
            QID: a,
            "appraisal_law/19/08": b,
            "economics/19/01": a | {"review_state": "accepted"},
            "civil_law/19/01": a | {"status": "unreviewed"},
        }
        self.assertEqual(
            [row["id"] for row in revised_issue.queue(entries)],
            ["appraisal_law/19/08", QID, "accounting/25/01"],
        )
        seen = []

        def fetch(url, allowed):
            self.assertTrue(allowed(url))
            self.assertFalse(allowed("https://law.go.kr.example/"))
            seen.append(url)
            return "본문  가상\n원문. 하단"

        hosts = v.read_json(SOURCE / "basis-hosts.json")
        self.assertEqual(
            revised_recheck.check_quotes(entries, hosts, v.allowed_url, fetch=fetch), []
        )
        self.assertEqual(len(seen), 1)
        errors = revised_recheck.check_quotes(
            {QID: a}, hosts, v.allowed_url, fetch=lambda *args: "다른 원문"
        )
        self.assertIn("발췌 불일치", errors[0])
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            revised_recheck.main([])

    def test_recheck_fake_transport_redirect_and_deadline(self):
        url = "https://law.go.kr/example"

        def allowed(u):
            return v.allowed_url(u, ["law.go.kr", "www.law.go.kr"])

        class Text(io.BytesIO):
            headers = Message()
            headers["Content-Type"] = "text/plain; charset=utf-8"

            def geturl(self):
                return url

        def transport(request, redirect, timeout):
            with self.assertRaisesRegex(ValueError, "original HTTPS host"):
                redirect.redirect_request(
                    request, None, 302, "", {}, "https://www.law.go.kr/elsewhere"
                )
            self.assertEqual(
                redirect.redirect_request(request, None, 302, "", {}, "/new").full_url,
                "https://law.go.kr/new",
            )
            return Text(b"original text")

        self.assertEqual(
            revised_recheck.fetch_source(url, allowed, transport=transport),
            "original text",
        )
        gate = Event()

        def blocked(*_):
            gate.wait(1)
            return Text(b"unused")

        from time import monotonic

        try:
            with self.assertRaisesRegex(TimeoutError, "total source-check deadline"):
                revised_recheck.fetch_source(
                    url, allowed, deadline=monotonic() + 0.02, transport=blocked
                )
        finally:
            gate.set()
        self.assertIn(
            "총 조회 시간 초과",
            revised_recheck.check_quotes({QID: sample()}, {}, allowed, total_seconds=0)[
                0
            ],
        )

    def test_hostile_markdown_golden(self):
        hostile = "@someone #42\n# 제목\n```\n<link> [누름](https://example.invalid)"
        ledger = sample()
        ledger["changes"][0]["summary"] = hostile
        ledger["basis"][0]["law_name"] = hostile
        ledger["basis"][0]["quote"] = hostile
        ledger["reviewers"][0]["id"] = hostile
        ledger["open_points"] = [hostile]
        rendered = revised_issue.render(QID, ledger, ORIGINAL, None, "민법")
        literal = "````text\n@someone #42\n# 제목\n```\n<link> [누름](https://example.invalid)\n````"
        self.assertEqual(rendered.count(literal), 3)
        self.assertIn(
            "````text\n법령: @someone #42\n# 제목\n```\n<link> [누름](https://example.invalid)\n조문:",
            rendered,
        )
        self.assertIn(
            "````text\n작성: @someone #42\n# 제목\n```\n<link> [누름](https://example.invalid)\n독립 검토:",
            rendered,
        )
        active = re.sub(r"(?ms)^(`{3,})[^\n]*\n.*?^\1\s*$", "", rendered)
        for token in ("@someone", "#42", "# 제목", "<link>", "https://example.invalid"):
            self.assertNotIn(token, active)

    def test_issue_renders_theory_targets_and_literal_reasons(self):
        ledger = sample()
        ledger["theory_targets"] = [
            {"target": "choice:1", "reason": "교과 이론."},
            {"target": "statement:ㄱ", "reason": "@someone #42\n```\n# 제목"},
        ]
        rendered = revised_issue.render(QID, ledger, ORIGINAL, None, "부동산학원론")
        self.assertIn(
            "- 외부 근거가 필요 없는 이론 대상: `choice:1`, `statement:ㄱ`\n", rendered
        )
        self.assertIn(
            "````text\nchoice:1: 교과 이론.\nstatement:ㄱ: @someone #42\n```\n# 제목\n````",
            rendered,
        )
        active = re.sub(r"(?ms)^(`{3,})[^\n]*\n.*?^\1\s*$", "", rendered)
        self.assertNotIn("@someone", active)
        self.assertNotIn("#42", active)

    def test_issue_golden_and_revised_diff(self):
        ledger = sample()
        ledger["content_sha256"] = v.content_sha256(ledger)
        rendered = revised_issue.render(QID, ledger, ORIGINAL, None, "민법")
        self.assertEqual(rendered, GOLDEN)
        ledger = sample() | {"status": "revised"}
        revised = revised_issue.render(QID, ledger, ORIGINAL, REVISED, "민법")
        self.assertIn("```diff\n--- 원문\n+++ 개정안", revised)
        self.assertIn("-합성 문항?\n+새 합성 문항?", revised)

    def test_issue_form_critical_fields_required(self):
        # The repository deliberately does not depend on a YAML parser.
        form = v.ROOT / ".github/ISSUE_TEMPLATE/revision.yml"
        if (
            not form.exists()
        ):  # kapa_exam: repository-level template with an exam prefix
            form = (
                v.ROOT.parent / ".github/ISSUE_TEMPLATE" / f"{v.ROOT.name}-revision.yml"
            )
        form = form.read_text(encoding="utf-8")
        for field in (
            "question",
            "as_of",
            "original",
            "proposed",
            "answer",
            "primary_ids",
            "primary_source",
        ):
            item = re.split(r"(?m)^  - type:", form)
            self.assertTrue(
                any(
                    f"    id: {field}\n" in section and "required: true" in section
                    for section in item
                )
            )


DEFAULT_WRAPPER = r"""\documentclass[10pt,a4paper]{article}
\usepackage[margin=18mm]{geometry}
\usepackage{kapa-exam}
\begin{document}
\section*{제25회 감정평가사 시험 — 민법}
\noindent{\small 원본 문항: 출제 당시의 문구와 공식 정답을 그대로 보존하며, 현행 법령·판례·기준과 다를 수 있습니다.}\par\medskip
\subimport{../civil_law/25/}{00.tex}
\subimport{../civil_law/25/}{04.tex}
\subimport{../civil_law/25/}{05.tex}
\subimport{../civil_law/25/}{06.tex}
\subimport{../civil_law/25/}{07.tex}
\subimport{../civil_law/25/}{08.tex}
\subimport{../civil_law/25/}{09.tex}
\end{document}
"""


GOLDEN = r"""# [개정] 민법 제25회 4번

- 문항 ID: `civil_law/25/04`
- 출처: 한국산업인력공단 Q-Net, 제25회 민법 4번
- 기준일: 2026-11-20
- 기준 시점: 원문은 출제 당시의 문구·공식 정답을 그대로 보존합니다. 개정안은 기준일 2026-11-20 현재의 최신 법령·판례·기준에 따르며, 그 이후의 변경은 반영되지 않았을 수 있습니다.
- 검토 상태: `draft`
- 개정 번호: 1
- 내용 SHA-256: `687d16d3d3d0900607198b25dd2eb33b595de57156d45e60fdd6de0d86ebc0ac`
- 제안 라벨: 개정, 민법, 법령개정, 정답변경

## 원문

```text
합성 문항?
① 가
② 나
③ 다
④ 라
⑤ 마
```

```latex
\begin{question}{4}
합성 문항?
\begin{choices}
\item 가
\item 나
\item 다
\item 라
\item 마
\end{choices}
\end{question}
```

## 개정안과 변경 표시

문두와 보기는 원문 유지.

## 정답과 변경 종류

- 원래 정답: 1
- 개정 후 정답: 2
- 법령개정 · **정답**

```text
합성 기준 변경.
```


## 1차 출처와 원문 근거

### 근거 역할: `direct`

- 근거 1: `change:1`
- 근거 1: `choice:1`
- 근거 1: `choice:2`
- 근거 1: `choice:3`
- 근거 1: `choice:4`
- 근거 1: `choice:5`

### 근거 1

- statute

```text
법령: 가상법
조문: 제1조
공포번호: 가상 제1호
공포일: 2026-01-01
시행일: 2026-02-01
MST: 1
```

- 원문: <https://www.law.go.kr/example> (조회일 `2026-10-01`)

```text
원문 확인: model:gpt-6.2-sol, model:gpt-6.2-astra
```

```text
가상 원문.
```


### 개정 근거 (답안 표기)

```text
가상법 제1조 — 2026-02-01 시행 판본 기준
```

- 원문: <https://www.law.go.kr/example>


## 작성·독립 검토

```text
작성: model:gpt-6.2-sol
독립 검토: model:gpt-6.2-astra
```

## 확인할 쟁점

- 없음
"""


if __name__ == "__main__":
    unittest.main()
