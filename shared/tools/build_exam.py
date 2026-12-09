#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Layout-aware entry point: build one exam of kapa_exam with the byte-unchanged builder.

  python shared/tools/build_exam.py --exam first civil_law/37
  python shared/tools/build_exam.py --exam second --noanswers appraisal_practice/36
  python shared/tools/build_exam.py --exam first --single civil_law/37/01.tex
  python shared/tools/build_exam.py --exam first --tool build_revised --revised civil_law/25
  python shared/tools/build_exam.py --exam second --tool optimize_figures --check

Arguments after the options are passed unchanged to the selected tool. The working
directory becomes the exam root (``first/`` or ``second/``), matching the old repository
instructions "run from the repository root"; ROOT, ``build/`` and ``subjects.json`` resolve
there, and ``shared/latex`` is put on TEXINPUTS by shared/tools/exam_layout.py. The tool
itself runs through the exam shim (``<exam>/tools/<tool>.py``).
"""
import argparse
import os
from pathlib import Path
import runpy
import sys

REPO = Path(__file__).resolve().parents[2]
TOOLS = {'build': ('first', 'second'), 'build_revised': ('first',), 'optimize_figures': ('first', 'second')}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0], add_help=True)
    parser.add_argument('--exam', required=True, choices=('first', 'second'))
    parser.add_argument('--tool', default='build', choices=sorted(TOOLS))
    args, rest = parser.parse_known_args(argv)
    if args.exam not in TOOLS[args.tool]:
        parser.error(f'{args.tool} is not available for {args.exam}')
    root = REPO / args.exam
    script = root / 'tools' / f'{args.tool}.py'
    os.chdir(root)
    sys.argv = [str(script), *rest]
    try:
        runpy.run_path(str(script), run_name='__main__')
    except SystemExit as exc:
        return exc.code
    return 0


if __name__ == '__main__':
    sys.exit(main())
