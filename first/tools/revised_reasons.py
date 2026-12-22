# SPDX-License-Identifier: AGPL-3.0-only
"""List validated unreviewed overlay IDs by recorded reason, without changing decisions."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

if __package__:
    from .validate_revised import load_overlay, read_json
else:
    from validate_revised import load_overlay, read_json


def group_reasons(ledgers):
    groups = {}
    for qid, ledger in sorted(ledgers.items()):
        if ledger["status"] == "unreviewed":
            reason = ledger["unreviewed_reason"].strip()
            groups.setdefault(reason, []).append(qid)
    return groups


def reconcile(ledgers, groups):
    """Compare each occurrence, independently of report order and totals."""
    expected = {
        qid: entry["unreviewed_reason"].strip()
        for qid, entry in ledgers.items()
        if entry["status"] == "unreviewed"
    }
    if not isinstance(groups, dict):
        raise TypeError("expected a reason-to-ID object")
    counts = Counter()
    misplaced = set()
    for reason, ids in groups.items():
        if (
            not isinstance(ids, list)
            or not ids
            or not all(isinstance(q, str) for q in ids)
        ):
            raise ValueError("expected nonempty arrays of question IDs")
        counts.update(ids)
        misplaced.update(q for q in ids if q in expected and expected[q] != reason)
    return {
        "unreviewed": len(expected),
        "listed": sum(counts.values()),
        "duplicates": sorted(q for q, n in counts.items() if n > 1),
        "missing": sorted(expected.keys() - counts.keys()),
        "unexpected": sorted(counts.keys() - expected.keys()),
        "wrong_reason": sorted(misplaced),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        nargs="?",
        const=True,
        type=Path,
        metavar="REPORT",
        help="audit the generated list or a saved UTF-8 JSON report",
    )
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    ledgers, errors = load_overlay(root)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    if args.check is None:
        print(
            json.dumps(
                group_reasons(ledgers), ensure_ascii=False, sort_keys=True, indent=2
            )
        )
        return 0
    try:
        groups = group_reasons(ledgers) if args.check is True else read_json(args.check)
        result = reconcile(ledgers, groups)
        subjects = read_json(root / "subjects.json")["subjects"]
        result["without_ledger"] = sum(
            path.relative_to(root).with_suffix("").as_posix() not in ledgers
            for subject in subjects
            if subject["folder"] != "english"
            for path in (root / subject["folder"]).glob("[0-9][0-9]/[0-9][0-9].tex")
            if path.stem != "00"
        )
    except (OSError, TypeError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(
        any(result[k] for k in ("duplicates", "missing", "unexpected", "wrong_reason"))
    )


if __name__ == "__main__":
    sys.exit(main())
