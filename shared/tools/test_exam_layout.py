# SPDX-License-Identifier: AGPL-3.0-only
"""kapa_exam layout adapters: exam shims, shared LaTeX resolution and CI path mapping (no TeX)."""

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import types
import unittest
from unittest import mock

from tools import build, build_exam, exam_layout

SHARED = Path(__file__).resolve().parents[1]
REPO = SHARED.parent


def shim(exam, name):
    return runpy.run_path(str(REPO / exam / "tools" / name))


class BuildShimTests(unittest.TestCase):
    def test_builder_bytes_match_manifest(self):
        manifest = json.loads((SHARED / "manifest.json").read_text(encoding="utf-8"))
        digest = hashlib.sha256(
            (SHARED / "tools" / "build.py").read_bytes()
        ).hexdigest()
        self.assertEqual(digest, manifest["builder"]["sha256"])
        self.assertEqual(exam_layout.builder_sha256(), digest)

    def test_changed_builder_is_rejected(self):
        with mock.patch.object(exam_layout, "builder_sha256", return_value="0" * 64):
            with self.assertRaisesRegex(RuntimeError, "builder digest"):
                exam_layout.adopt(
                    {"__name__": "x", "__file__": str(REPO / "first/tools/build.py")},
                    "build.py",
                )

    def test_root_build_and_wrapper_match_old_layout(self):
        for exam, subject in (("first", "civil_law"), ("second", "appraisal_practice")):
            with self.subTest(exam=exam):
                ns = shim(exam, "build.py")
                root = REPO / exam
                self.assertEqual(ns["ROOT"], root)
                self.assertEqual(ns["BUILD"], root / "build")
                rd = root / subject / "36"
                # The unchanged builder with ROOT at the exam root produces the same wrapper,
                # plus the exam's original-question notice right under the heading.
                with mock.patch.object(build, "ROOT", root):
                    old = build.wrapper(rd, False)
                    self.assertEqual(
                        ns["wrapper"](rd, False),
                        exam_layout.with_notice(old, exam_layout.ORIGINAL_NOTICE[exam]),
                    )
                    self.assertEqual(ns["wrapper"].__wrapped__(rd, False), old)
                new = ns["wrapper"](rd, True)
                heading = new.index("\\section*{")
                notice = new.index(exam_layout.ORIGINAL_NOTICE[exam])
                self.assertLess(heading, notice)
                self.assertLess(notice, new.index("\\subimport"))
                self.assertIn("출제 당시", exam_layout.ORIGINAL_NOTICE[exam])
                self.assertIn(
                    f"\\subimport{{../{subject}/36/}}{{01.tex}}",
                    ns["wrapper"](rd, True),
                )
                ns["load_subjects"]()
                self.assertIn(subject, ns["SUBJECT_KO"])
                self.assertTrue(
                    any(d == rd for d in ns["question_dirs"]([f"{subject}/36"]))
                )

    def test_notice_only_for_exam_shims(self):
        self.assertIsNone(
            exam_layout.exam_of({"__file__": str(SHARED / "tools" / "build.py")})
        )
        self.assertIsNone(exam_layout.exam_of({}))
        ns = exam_layout.adopt(
            {"__name__": "x", "__file__": str(SHARED / "tools" / "build.py")},
            "build.py",
        )
        self.assertFalse(hasattr(ns["wrapper"], "__wrapped__"))
        self.assertEqual(
            exam_layout.exam_of({"__file__": str(REPO / "second/tools/build.py")}),
            "second",
        )
        # --single keeps the notice after commenting out the heading.
        ns = shim("first", "build.py")
        rd = REPO / "first" / "civil_law" / "36"
        single = (
            ns["wrapper"](rd, False).split("\\subimport")[0].replace("\\section*", "%")
        )
        self.assertIn(exam_layout.ORIGINAL_NOTICE["first"], single)

    def test_preflight_reads_shared_style(self):
        for exam in exam_layout.EXAMS:
            with self.subTest(exam=exam):
                ns = shim(exam, "build.py")
                self.assertFalse((ns["ROOT"] / "latex").exists())
                self.assertEqual(ns["preflight_files"](), build.preflight_files())
                self.assertEqual(ns["ROOT"], REPO / exam)  # restored after the call

    def test_compile_puts_shared_latex_on_texinputs(self):
        ns = shim("first", "build.py")
        seen = {}

        def run(cmd, **kwargs):
            seen.update(kwargs["env"])
            return subprocess.CompletedProcess(cmd, 0, "", "")

        separator = ";" if os.name == "nt" else ":"
        with (
            mock.patch.dict(os.environ, {"TEXINPUTS": "user"}),
            mock.patch.object(ns["subprocess"], "run", side_effect=run),
        ):
            ns["compile_tex"](Path("missing.tex"), REPO / "first" / "build")
            self.assertEqual(os.environ["TEXINPUTS"], "user")
        parts = seen["TEXINPUTS"].split(separator)
        self.assertEqual(
            parts[:4],
            [".", str(REPO / "first" / "latex"), str(SHARED / "latex"), "user"],
        )
        with mock.patch.dict(os.environ, clear=False):
            os.environ.pop("TEXINPUTS", None)
            with mock.patch.object(ns["subprocess"], "run", side_effect=run):
                ns["compile_tex"](Path("missing.tex"), REPO / "first" / "build")
            self.assertNotIn("TEXINPUTS", os.environ)
        # Trailing separator keeps the TeX default search path.
        self.assertTrue(seen["TEXINPUTS"].endswith(separator))

    def test_other_shims_use_exam_root(self):
        # Layout only: optimize_figures.py imports Pillow at module level, which CI does not
        # install (nor did the old repositories' CI). A stub PIL keeps this test offline.
        pil = types.ModuleType("PIL")
        pil.Image = types.ModuleType("PIL.Image")
        for exam in exam_layout.EXAMS:
            with self.subTest(exam=exam):
                with mock.patch.dict(sys.modules, {"PIL": pil, "PIL.Image": pil.Image}):
                    self.assertEqual(
                        shim(exam, "optimize_figures.py")["ROOT"], REPO / exam
                    )
                for name in ("ci_layout_check.py", "ci_tests_supervise.py"):
                    self.assertEqual(
                        Path(shim(exam, name)["__file__"]).resolve().parents[1],
                        REPO / exam,
                    )

    def test_build_help_exposes_documented_options(self):
        for exam in exam_layout.EXAMS:
            with self.subTest(exam=exam):
                result = subprocess.run(
                    [sys.executable, "-I", "-B", "tools/build.py", "--help"],
                    cwd=REPO / exam,
                    check=True,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=10,
                )
                for option in ("--noanswers", "--single", "--skip-preflight"):
                    self.assertIn(option, result.stdout)

    def test_past_exam_skill_links_to_shared_pipeline(self):
        skill = REPO / "skills" / "kapa-past-exam" / "SKILL.md"
        text = skill.read_text(encoding="utf-8")
        for tool in ("qnet_fetch.py", "rhwp_pages.py", "text_crosscheck.py"):
            with self.subTest(tool=tool):
                target = f"../../shared/tools/pipeline/{tool}"
                self.assertIn(f"]({target})", text)
                self.assertTrue((skill.parent / target).is_file())

    def test_build_exam_rejects_unavailable_tool(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            build_exam.main(["--exam", "second", "--tool", "build_revised"])


class ChangePathTests(unittest.TestCase):
    def test_exam_paths(self):
        paths = [
            "first/civil_law/37/01.tex",
            "second/appraisal_practice/36/02.tex",
            "shared/tools/build.py",
            "shared/latex/kapa-exam.sty",
            "shared/manifest.json",
            "publishing/README.md",
            ".github/workflows/ci.yml",
            "changes/x.md",
        ]
        for exam, own in (
            ("first", "civil_law/37/01.tex"),
            ("second", "appraisal_practice/36/02.tex"),
        ):
            with self.subTest(exam=exam):
                tool = runpy.run_path(str(REPO / exam / "tools" / "ci_changes.py"))
                self.assertEqual(
                    tool["exam_paths"](paths, f"{exam}/"),
                    [
                        own,
                        "tools/build.py",
                        "latex/kapa-exam.sty",
                        "shared/manifest.json",
                        ".github/workflows/ci.yml",
                        "changes/x.md",
                    ],
                )
                self.assertEqual(tool["exam_paths"](paths, ""), paths)
                self.assertEqual(
                    tool["ci_base_script"](), SHARED / "tools" / "ci_base.sh"
                )
                # A shared change selects every check group in both exams.
                self.assertTrue(
                    all(
                        tool["classify"](
                            tool["exam_paths"](["shared/tools/x.py"], f"{exam}/")
                        ).values()
                    )
                )
                self.assertEqual(
                    tool["classify"](
                        tool["exam_paths"](["publishing/x.py"], f"{exam}/")
                    ),
                    dict.fromkeys(tool["GROUPS"], False),
                )

    def test_exam_prefix_from_git(self):
        for exam in exam_layout.EXAMS:
            tool = runpy.run_path(str(REPO / exam / "tools" / "ci_changes.py"))
            self.assertEqual(tool["exam_prefix"](), f"{exam}/")


if __name__ == "__main__":
    unittest.main()
