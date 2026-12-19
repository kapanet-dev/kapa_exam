#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""kapa_exam layout adapter: run byte-unchanged shared tools against one exam root.

The shared tools (``build.py``, ``optimize_figures.py``, ``ci_layout_check.py``,
``ci_tests_supervise.py``) were moved byte for byte from kapa_edu_1/kapa_edu_2 and
still derive their repository root from ``Path(__file__).parent.parent``. A thin shim
in ``first/tools/`` or ``second/tools/`` calls :func:`adopt`, which executes the
shared source inside the shim's own namespace. ``__file__`` stays the shim path, so the
tool's root is the exam directory exactly as in the old repository, and the tool's
functions see the shim's globals (``unittest.mock.patch.object(build, 'ROOT', ...)``
keeps working).

Only ``build.py`` needs more than that: its LaTeX style now lives in ``shared/latex/``
instead of ``<exam>/latex/``. :func:`adopt` wraps three functions without changing the
reviewed source:

- ``compile_tex`` prepends ``shared/latex`` to ``TEXINPUTS`` for the call, so the
  effective search path is ``.``, ``<exam>/latex`` (absent), ``shared/latex``, then the
  TeX default path, which resolves the same ``kapa-exam.sty`` the old layout did;
- ``preflight_files`` reads ``shared/latex/kapa-exam.sty`` when ``ROOT/latex`` has no
  style (a patched ROOT with its own ``latex/`` keeps the original behaviour);
- ``wrapper`` (exam shims only) adds a one-line notice under the round heading that
  the questions are originals at exam-time standards (``ORIGINAL_NOTICE``).

The ``build.py`` bytes are checked against ``shared/manifest.json`` (builder SHA-256)
before execution, the same digest kapa_mcp pins in ``_BUILD_HASHES``.

CLI (from anywhere):
  python -I -B shared/tools/exam_layout.py --exam first --check-fragments
      validate ``first/changes/*.md`` with the root ``tools/changelog_fragments.py``.
"""

import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
import threading

SHARED = Path(__file__).resolve().parents[1]
REPO = SHARED.parent
SHARED_TOOLS = SHARED / "tools"
SHARED_LATEX = SHARED / "latex"
MANIFEST = SHARED / "manifest.json"
EXAMS = ("first", "second")
# Owner rule (2026-12-10): every original-build PDF states that its questions are the
# originals at exam-time standards. Canonical wording: first/revised/README.md
# "원본과 개정 문항의 기준 시점". Revised builds carry their own notice (first/tools/revised_build.py).
ORIGINAL_NOTICE = {
    "first": "원본 문항: 출제 당시의 문구와 공식 정답을 그대로 보존하며, 현행 법령·판례·기준과 다를 수 있습니다.",
    "second": "원본 문제: 출제 당시의 문구를 그대로 보존하며, 현행 법령·판례·기준과 다를 수 있습니다.",
}
ADOPTABLE = (
    "build.py",
    "optimize_figures.py",
    "ci_layout_check.py",
    "ci_tests_supervise.py",
)
_TEXINPUTS_LOCK = threading.Lock()


def exam_root(exam):
    if exam not in EXAMS:
        raise ValueError(f"exam must be one of {EXAMS}, got {exam!r}")
    return REPO / exam


def builder_sha256():
    """Return the approved build.py digest recorded in shared/manifest.json."""
    return json.loads(MANIFEST.read_text(encoding="utf-8"))["builder"]["sha256"]


def shared_source(name):
    if name not in ADOPTABLE:
        raise ValueError(f"not an adoptable shared tool: {name}")
    path = SHARED_TOOLS / name
    data = path.read_bytes()
    if name == "build.py" and hashlib.sha256(data).hexdigest() != builder_sha256():
        raise RuntimeError(
            "shared/tools/build.py differs from the builder digest in shared/manifest.json"
        )
    return path, data


def adopt(namespace, name):
    """Execute shared/tools/<name> in ``namespace`` (a shim's globals) without running main."""
    path, data = shared_source(name)
    code = compile(data, str(path), "exec")
    run_name = namespace.get("__name__")
    # The shared source ends with ``if __name__ == '__main__': ...``; the shim decides.
    namespace["__name__"] = f"kapa_exam_shared.{Path(name).stem}"
    try:
        exec(code, namespace)
    finally:
        namespace["__name__"] = run_name
    if name == "build.py":
        _adapt_build(namespace)
    return namespace


def notice_line(text):
    """One small paragraph under the round heading (plain text without TeX specials)."""
    return r"\noindent{\small " + text + r"}\par\medskip"


def with_notice(document, text):
    """Insert ``notice_line(text)`` right after the first ``\\section*{...}`` line."""
    start = document.index("\\section*{")
    end = document.index("\n", start) + 1
    return document[:end] + notice_line(text) + "\n" + document[end:]


def exam_of(namespace):
    """The exam a shim belongs to (``<exam>/tools/<shim>.py``), or None."""
    shim = namespace.get("__file__")
    exam = Path(shim).resolve().parents[1].name if shim else None
    return exam if exam in EXAMS else None


@contextlib.contextmanager
def shared_texinputs():
    """Temporarily put shared/latex in front of the inherited TEXINPUTS."""
    separator = ";" if sys.platform.startswith("win") else ":"
    with _TEXINPUTS_LOCK:
        saved = os.environ.get("TEXINPUTS")
        os.environ["TEXINPUTS"] = separator.join([str(SHARED_LATEX), saved or ""])
        try:
            yield
        finally:
            if saved is None:
                os.environ.pop("TEXINPUTS", None)
            else:
                os.environ["TEXINPUTS"] = saved


def _adapt_build(ns):
    compile_tex = ns["compile_tex"]
    preflight_files = ns["preflight_files"]

    def adapted_compile_tex(tex, cwd):
        with shared_texinputs():
            return compile_tex(tex, cwd)

    def adapted_preflight_files():
        root = ns["ROOT"]
        if (root / "latex" / "kapa-exam.sty").is_file():
            return preflight_files()
        # Same parser on the shared style: build.py reads ROOT/'latex'/'kapa-exam.sty'.
        ns["ROOT"] = SHARED
        try:
            return preflight_files()
        finally:
            ns["ROOT"] = root

    adapted_compile_tex.__wrapped__ = compile_tex
    adapted_preflight_files.__wrapped__ = preflight_files
    ns["compile_tex"] = adapted_compile_tex
    ns["preflight_files"] = adapted_preflight_files
    exam = exam_of(ns)
    if exam is not None:
        wrapper = ns["wrapper"]

        def adapted_wrapper(rd, noanswers):
            # Original builds (and --single) state that the questions are exam-time originals.
            return with_notice(wrapper(rd, noanswers), ORIGINAL_NOTICE[exam])

        adapted_wrapper.__wrapped__ = wrapper
        ns["wrapper"] = adapted_wrapper
    ns["SHARED_LATEX"] = SHARED_LATEX


def check_fragments(exam):
    """Validate an exam's changes/ fragments with the root changelog tool."""
    tool = runpy.run_path(str(REPO / "tools" / "changelog_fragments.py"))
    fragments, errors = tool["read_fragments"](exam_root(exam) / "changes")
    for error in errors:
        print(error, file=sys.stderr)
    print(f"{exam}/changes: {len(fragments)} fragment(s), {len(errors)} error(s)")
    return int(bool(errors))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--exam", required=True, choices=EXAMS)
    parser.add_argument(
        "--check-fragments",
        action="store_true",
        required=True,
        help="validate <exam>/changes/*.md fragments",
    )
    args = parser.parse_args(argv)
    return check_fragments(args.exam)


if __name__ == "__main__":
    sys.exit(main())
