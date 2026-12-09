#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Generate or check the offline revised basis reverse index."""
import argparse
import json
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def index_text(ledgers, subjects, statuses):
    counts = {subject: dict.fromkeys(statuses, 0) for subject in subjects if subject != 'english'}
    keys = {'statute': ('law_name', 'article'), 'case': ('case_number',),
            'rule': ('agency', 'notice_number'), 'standard': ('standard_number', 'paragraph'),
            'reference': ('agency', 'document_title', 'section'), 'interpretation': ('agency', 'case_number')}
    by_role = {role: {kind: {} for kind in keys} for role in ('direct', 'change-reason', 'auxiliary', 'historical')}
    for qid, ledger in sorted(ledgers.items()):
        counts[qid.split('/')[0]][ledger['status']] += 1
        for item in ledger['basis']:
            if item.get('verified') == 'memory':
                continue
            kind = item['type']
            fields = keys[kind]
            for role in {link['role'] for link in item['supports']}:
                leaf = by_role[role][kind]
                for field in fields[:-1]:
                    leaf = leaf.setdefault(item[field], {})
                ids = leaf.setdefault(item[fields[-1]], [])
                if not ids or ids[-1] != qid:
                    ids.append(qid)
    return json.dumps({'basis': by_role['direct'], 'basis_by_role': by_role, 'status_counts': counts},
                      ensure_ascii=False, sort_keys=True, indent=2) + chr(10)


def generate_index(root):
    """Validate the overlay and return index bytes without reading or writing an index file."""
    api = runpy.run_path(str(Path(__file__).with_name('validate_revised.py')))
    ledgers, errors = api['load_overlay'](root)
    if errors:
        raise ValueError('\n'.join(errors))
    subjects = [s['folder'] for s in api['read_json'](root / 'subjects.json')['subjects']]
    return index_text(ledgers, subjects, api['STATUSES']).encode('utf-8')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true',
                        help='validate the overlay and generate the index in memory only')
    args = parser.parse_args(argv)
    try:
        data = generate_index(ROOT)
        if not args.check:
            (ROOT / 'revised' / 'index.json').write_bytes(data)
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        print(f'revised/index.json: {exc}', file=sys.stderr)
        return 1
    print('revised/index.json: validated in memory' if args.check else 'revised/index.json: generated')
    return 0


if __name__ == '__main__':
    sys.exit(main())
