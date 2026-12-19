# SPDX-License-Identifier: AGPL-3.0-only
"""Compare paired proposal and blind labels; regenerate derived JSON outputs.

Agreement rate counts both exact and primary-only agreements over all paired rows,
including gaps and invalid reviewers in the denominator. Invalid identities fail closed.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

VERSION = "0.1.0"
SHA = "2b46f1fe944c487c296225dfe45dcf201e60ed20b730e054766feea3dd79400b"
CLASSES = (
    "agree",
    "agree_primary_secondary_diff",
    "disagree",
    "gap",
    "invalid_reviewer",
)


def identity(value):
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value if value.startswith("model:") and value[6:].strip() else None


def index(doc, subject, round_):
    if (
        doc.get("taxonomy_version") not in (VERSION, "0.1.0-draft.7")
        or doc.get("taxonomy_sha256") != SHA
    ):
        raise ValueError("unexpected taxonomy version or sha256")
    if doc.get("subject") != subject or str(doc.get("round")) != round_:
        raise ValueError("subject or round does not match path")
    if (
        not isinstance(doc.get("source_commit"), str)
        or not doc["source_commit"].strip()
    ):
        raise ValueError("missing source commit")
    if not isinstance(doc.get("rows"), list):
        raise ValueError("rows must be a list")
    result = {}
    entries = [(row, False) for row in doc["rows"]]
    for key in ("gaps", "unresolved"):
        section = doc.get(key, [])
        if not isinstance(section, list):
            raise ValueError(key + " must be a list")
        entries.extend((row, True) for row in section)
    for row, is_gap in entries:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("id"), str)
            or not row["id"]
        ):
            raise ValueError("invalid row or id")
        if row["id"] in result:
            raise ValueError("duplicate question id: " + row["id"])
        secondary = row.get("secondary", [])
        if not isinstance(secondary, list) or any(
            not isinstance(x, str) or not x for x in secondary
        ):
            raise ValueError("invalid secondary for " + row["id"])
        if len(set(secondary)) != len(secondary):
            raise ValueError("duplicate secondary for " + row["id"])
        result[row["id"]] = (row, is_gap)
    return result


def compare_pair(proposed, blind, subject, round_):
    p = index(proposed, subject, round_)
    b = index(blind, subject, round_)
    if proposed["source_commit"] != blind["source_commit"]:
        raise ValueError("source commits differ")
    if p.keys() != b.keys():
        raise ValueError("question ID sets differ")
    comparison, decisions = [], []
    reviewer = identity(blind.get("labeler"))
    for qid in sorted(p):
        left, left_gap = p[qid]
        right, right_gap = b[qid]
        author = identity(left.get("proposer", proposed.get("labeler")))
        overlay_raw = left.get("overlay_proposer", proposed.get("overlay_proposer"))
        overlay = identity(overlay_raw) if overlay_raw is not None else None
        invalid = (
            not author
            or not reviewer
            or (overlay_raw is not None and not overlay)
            or reviewer in (author, overlay)
        )
        a, z = left.get("primary"), right.get("primary")
        ls, rs = set(left.get("secondary", [])), set(right.get("secondary", []))
        if invalid:
            classification = "invalid_reviewer"
        elif (
            left_gap
            or right_gap
            or left.get("state") == "gap"
            or right.get("state") == "gap"
            or not a
            or not z
            or a == "gap"
            or z == "gap"
        ):
            classification = "gap"
        elif a != z:
            classification = "disagree"
        elif ls != rs:
            classification = "agree_primary_secondary_diff"
        else:
            classification = "agree"
        comparison.append(
            {
                "id": qid,
                "classification": classification,
                "proposed": left,
                "blind": right,
            }
        )
        record = {
            "id": qid,
            "state": "accepted"
            if classification in ("agree", "agree_primary_secondary_diff")
            else "pending_adjudication",
            "classification": classification,
        }
        if classification in ("agree", "agree_primary_secondary_diff"):
            record.update(
                primary=a,
                secondary=sorted(ls & rs),
                secondary_pending=sorted(ls ^ rs),
                authors=[{"role": "author", "id": author}],
                reviewers=[{"role": "independent", "id": reviewer}],
            )
            if overlay and overlay != author:
                record["authors"].append({"role": "author", "id": overlay})
        decisions.append(record)
    meta = {
        "taxonomy_version": VERSION,
        "taxonomy_sha256": SHA,
        "source_commit": proposed["source_commit"],
        "subject": subject,
        "round": round_,
    }
    return dict(meta, rows=comparison), dict(meta, rows=decisions)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def run(root):
    labels = Path(root) / "labels"
    pairs = []
    errors = []
    for path in sorted((labels / "proposed").glob("*/*.json")):
        other = labels / "blind" / path.parent.name / path.name
        if not other.is_file():
            continue
        try:
            p = json.loads(path.read_text(encoding="utf-8"))
            b = json.loads(other.read_text(encoding="utf-8"))
            result = compare_pair(p, b, path.parent.name, path.stem)
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            errors.append(
                {"subject": path.parent.name, "round": path.stem, "error": str(exc)}
            )
            for category in ("compare", "accepted"):
                (labels / category / path.parent.name / path.name).unlink(
                    missing_ok=True
                )
            continue
        pairs.append((path.parent.name, path.name, *result))
    valid = {(subject, filename) for subject, filename, _, _ in pairs}
    for category in ("compare", "accepted"):
        for output in (labels / category).glob("*/*.json"):
            if (output.parent.name, output.name) not in valid:
                output.unlink()
    subjects = {}
    for subject, filename, comparison, accepted in pairs:
        data = subjects.setdefault(subject, {"counts": Counter(), "disagreements": []})
        for row in comparison["rows"]:
            cls = row["classification"]
            data["counts"][cls] += 1
            if cls != "agree":
                data["disagreements"].append({"id": row["id"], "classification": cls})
        write_json(labels / "compare" / subject / filename, comparison)
        write_json(labels / "accepted" / subject / filename, accepted)
    for data in subjects.values():
        counts = {key: data["counts"][key] for key in CLASSES}
        total = sum(counts.values())
        data["counts"] = counts
        data["total"] = total
        data["agreement_rate"] = (
            (counts["agree"] + counts["agree_primary_secondary_diff"]) / total
            if total
            else None
        )
    summary = {
        "taxonomy_version": VERSION,
        "taxonomy_sha256": SHA,
        "agreement_rate_definition": "(agree + agree_primary_secondary_diff) / all rows",
        "subjects": subjects,
        "errors": errors,
    }
    write_json(labels / "compare" / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from private_inputs import require_complete

    try:
        require_complete(args.root)
        result = run(args.root)
    except (OSError, ValueError) as exc:
        print(f"comparison failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
