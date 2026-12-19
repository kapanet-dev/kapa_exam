# SPDX-License-Identifier: AGPL-3.0-only
"""List validated unreviewed overlay IDs by recorded reason, without changing decisions."""

import json
import sys
from pathlib import Path

if __package__:
    from .validate_revised import load_overlay
else:
    from validate_revised import load_overlay


def group_reasons(ledgers):
    groups = {}
    for qid, ledger in sorted(ledgers.items()):
        if ledger["status"] == "unreviewed":
            reason = ledger["unreviewed_reason"].strip()
            groups.setdefault(reason, []).append(qid)
    return groups


def main():
    ledgers, errors = load_overlay(Path(__file__).resolve().parents[1])
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(
        json.dumps(group_reasons(ledgers), ensure_ascii=False, sort_keys=True, indent=2)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
