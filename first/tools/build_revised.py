#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Build first-stage revised rounds using the shared XeLaTeX tooling."""
import argparse
import json
from pathlib import Path
import runpy
import shutil
import sys

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('targets', nargs='*')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--revised', action='store_true', help='승인된 개정판만 적용(기본값)')
    mode.add_argument('--preview', action='store_true', help='미승인 미리보기 포함')
    parser.add_argument('--noanswers', action='store_true')
    parser.add_argument('--skip-preflight', action='store_true')
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    shared = runpy.run_path(str(TOOLS / 'build.py'))
    overlay = runpy.run_path(str(TOOLS / 'revised_build.py'))
    ledgers, errors = overlay['load_for_build'](ROOT)
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    shared['load_subjects']()
    names = shared['SUBJECT_KO']
    targets = [rd for rd in shared['question_dirs'](args.targets)
               if rd.parent.name in names and rd.parent.name != 'english']
    if not targets or any(target not in {rd.parent.name for rd in targets}
                          | {rd.relative_to(ROOT).as_posix() for rd in targets} for target in args.targets):
        parser.error('대상은 영어 이외의 과목 또는 과목/회차여야 합니다')
    if shutil.which('xelatex') is None:
        print('xelatex not found on PATH', file=sys.stderr)
        return 2
    if not args.skip_preflight and not shared['preflight']():
        return 2
    dest = shared['BUILD']
    dest.mkdir(exist_ok=True)
    prefix = 'preview' if args.preview else 'revised'
    if args.noanswers:
        prefix += '_noanswers'
    report = []
    for rd in targets:
        subject = rd.parent.name
        tex = dest / f'{prefix}_{subject}_{rd.name}.tex'
        content = overlay['revised_wrapper'](ROOT, rd, args.noanswers, names[subject], ledgers, preview=args.preview)
        tex.write_text(content, encoding='utf-8', newline='\n')
        ok, errors, missing = shared['compile_tex'](tex, dest)
        doc = rd.relative_to(ROOT).as_posix()
        report.append({'doc': doc, 'ok': ok, 'errors': errors, 'missing_glyphs': missing})
        print('OK' if ok else 'FAIL', doc, ('missing glyphs: ' + ''.join(missing)) if missing else '', *errors[:3])
    (dest / f'{prefix}_build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    passed = sum(row['ok'] for row in report)
    print(f'{passed}/{len(report)} documents compiled')
    return int(passed != len(report))


if __name__ == '__main__':
    sys.exit(main())
