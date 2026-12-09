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
instead of ``<exam>/latex/``. :func:`adopt` wraps two functions without changing the
reviewed source:

- ``compile_tex`` prepends ``shared/latex`` to ``TEXINPUTS`` for the call, so the
  effective search path is ``.``, ``<exam>/latex`` (absent), ``shared/latex``, then the
  TeX default path, which resolves the same ``kapa-exam.sty`` the old layout did;
- ``preflight_files`` reads ``shared/latex/kapa-exam.sty`` when ``ROOT/latex`` has no
  style (a patched ROOT with its own ``latex/`` keeps the original behaviour).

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
SHARED_TOOLS = SHARED / 'tools'
SHARED_LATEX = SHARED / 'latex'
MANIFEST = SHARED / 'manifest.json'
EXAMS = ('first', 'second')
ADOPTABLE = ('build.py', 'optimize_figures.py', 'ci_layout_check.py', 'ci_tests_supervise.py')
_TEXINPUTS_LOCK = threading.Lock()


def exam_root(exam):
    if exam not in EXAMS:
        raise ValueError(f'exam must be one of {EXAMS}, got {exam!r}')
    return REPO / exam


def builder_sha256():
    """Return the approved build.py digest recorded in shared/manifest.json."""
    return json.loads(MANIFEST.read_text(encoding='utf-8'))['builder']['sha256']


def shared_source(name):
    if name not in ADOPTABLE:
        raise ValueError(f'not an adoptable shared tool: {name}')
    path = SHARED_TOOLS / name
    data = path.read_bytes()
    if name == 'build.py' and hashlib.sha256(data).hexdigest() != builder_sha256():
        raise RuntimeError('shared/tools/build.py differs from the builder digest in shared/manifest.json')
    return path, data


def adopt(namespace, name):
    """Execute shared/tools/<name> in ``namespace`` (a shim's globals) without running main."""
    path, data = shared_source(name)
    code = compile(data, str(path), 'exec')
    run_name = namespace.get('__name__')
    # The shared source ends with ``if __name__ == '__main__': ...``; the shim decides.
    namespace['__name__'] = f'kapa_exam_shared.{Path(name).stem}'
    try:
        exec(code, namespace)
    finally:
        namespace['__name__'] = run_name
    if name == 'build.py':
        _adapt_build(namespace)
    return namespace


@contextlib.contextmanager
def shared_texinputs():
    """Temporarily put shared/latex in front of the inherited TEXINPUTS."""
    separator = ';' if sys.platform.startswith('win') else ':'
    with _TEXINPUTS_LOCK:
        saved = os.environ.get('TEXINPUTS')
        os.environ['TEXINPUTS'] = separator.join([str(SHARED_LATEX), saved or ''])
        try:
            yield
        finally:
            if saved is None:
                os.environ.pop('TEXINPUTS', None)
            else:
                os.environ['TEXINPUTS'] = saved


def _adapt_build(ns):
    compile_tex = ns['compile_tex']
    preflight_files = ns['preflight_files']

    def adapted_compile_tex(tex, cwd):
        with shared_texinputs():
            return compile_tex(tex, cwd)

    def adapted_preflight_files():
        root = ns['ROOT']
        if (root / 'latex' / 'kapa-exam.sty').is_file():
            return preflight_files()
        # Same parser on the shared style: build.py reads ROOT/'latex'/'kapa-exam.sty'.
        ns['ROOT'] = SHARED
        try:
            return preflight_files()
        finally:
            ns['ROOT'] = root

    adapted_compile_tex.__wrapped__ = compile_tex
    adapted_preflight_files.__wrapped__ = preflight_files
    ns['compile_tex'] = adapted_compile_tex
    ns['preflight_files'] = adapted_preflight_files
    ns['SHARED_LATEX'] = SHARED_LATEX


def check_fragments(exam):
    """Validate an exam's changes/ fragments with the root changelog tool."""
    tool = runpy.run_path(str(REPO / 'tools' / 'changelog_fragments.py'))
    fragments, errors = tool['read_fragments'](exam_root(exam) / 'changes')
    for error in errors:
        print(error, file=sys.stderr)
    print(f'{exam}/changes: {len(fragments)} fragment(s), {len(errors)} error(s)')
    return int(bool(errors))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--exam', required=True, choices=EXAMS)
    parser.add_argument('--check-fragments', action='store_true', required=True,
                        help="validate <exam>/changes/*.md fragments")
    args = parser.parse_args(argv)
    return check_fragments(args.exam)


if __name__ == '__main__':
    sys.exit(main())
