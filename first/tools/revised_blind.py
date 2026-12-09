#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Print original round instructions (if present) and the question for blind solving."""
import argparse
from pathlib import Path
import re
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]

# Consume escaped symbols first; a literal LaTeX backslash is not a command.
MARK = re.compile(r'(?P<answer>\\(?:answer(?:all|unknown|note)?|kapaanswerbox|reviewflag)(?![A-Za-z@]))|\\(?:[A-Za-z@]+|[^\n])')
GROUP_TOKEN = re.compile(r'\\[^\n]|[{}]')


def _remove_marks(text):
    retained = []
    cursor = start = 0
    while match := MARK.search(text, cursor):
        cursor = match.end()
        if not match['answer']:
            continue
        retained.append(text[start:match.start()])
        arg = cursor
        while arg < len(text) and text[arg].isspace():
            arg += 1
        if arg < len(text) and text[arg] == '{':
            depth = 0
            for token in GROUP_TOKEN.finditer(text, arg):
                depth += (token[0] == '{') - (token[0] == '}')
                if depth == 0:
                    cursor = token.end()
                    break
            else:
                raise ValueError('unclosed answer indication')
        start = cursor
    return ''.join(retained) + text[start:]


def blind_text(text, strip_comments):
    body = strip_comments(text)
    body, end, _ = body.partition(r'\end{question}')
    if not end or r'\begin{question}' not in body:
        raise ValueError('expected a complete question fragment')
    return _remove_marks(body + end).strip() + '\n'


def _read_fragment(relative, *, optional=False):
    path = ROOT / relative
    if any((ROOT / part).is_symlink() for part in (relative, *relative.parents)):
        raise ValueError(f'{relative.as_posix()}: symlink not allowed')
    if optional and not path.exists():
        return ''
    if not path.is_file():
        raise ValueError(f'{relative.as_posix()}: expected a regular file')
    return path.read_text(encoding='utf-8')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('question', metavar='SUBJECT/ROUND/NN')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--original', action='store_true', help='print the original fragment (default)')
    mode.add_argument('--revised', action='store_true', help='print the revised fragment (including working drafts)')
    args = parser.parse_args(argv)
    if not re.fullmatch(r'[a-z_]+/[1-9][0-9]*/(?:0[1-9]|[1-3][0-9]|40)', args.question):
        parser.error('expected SUBJECT/ROUND/NN')
    api = runpy.run_path(str(Path(__file__).with_name('validate_revised.py')))
    relative = Path(f'{args.question}.tex')
    instructions = relative.with_name('00.tex')
    if args.revised:
        relative = Path('revised') / relative
    try:
        # Read only the original round context and chosen question, never the ledger.
        strip_comments = api['_without_comments']
        context = _remove_marks(strip_comments(_read_fragment(instructions, optional=True))).strip()
        output = blind_text(_read_fragment(relative), strip_comments)
        if context:
            output = context + '\n\n' + output
        sys.stdout.reconfigure(encoding='utf-8')
        print(output, end='')
    except (OSError, ValueError) as exc:
        print(f'{relative.as_posix()}: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
