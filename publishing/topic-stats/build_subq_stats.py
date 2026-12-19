# SPDX-License-Identifier: AGPL-3.0-only
"""Build independent second-exam coverage or approved primary-topic statistics."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "exam-topics"
SUBJECTS = ("appraisal_practice", "appraisal_theory", "compensation_law")
ROUNDS = range(25, 38)


def require(condition, key):
    if not condition:
        raise ValueError(key)


def inventory():
    data = json.loads((DATA / "subq/inventory.json").read_bytes())
    require(not data["quarantine"], "quarantine")
    questions = {}
    for row in data["rows"]:
        if row["status"] == "instructions":
            continue
        key = row["question_id"]
        subject, number, _ = key.split("/")
        if int(number) in ROUNDS:
            require(
                key not in questions
                and row["status"] in ("segmented", "partial_unknown"),
                key,
            )
            questions[key] = row
    require(
        set(questions)
        == {f"{s}/{r}/{i:02}" for s in SUBJECTS for r in ROUNDS for i in range(1, 5)},
        "question coverage",
    )
    return questions


def approved(rows, questions):
    raw = (DATA / "releases/taxonomy-0.1.1.json").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    taxonomy = json.loads(raw)
    active = {
        s["id"]: {t["id"] for a in s["areas"] for t in a["topics"]}
        for s in taxonomy["subjects"]
    }
    expected = {
        n["id"] for q in questions.values() for n in q["nodes"] if n["kind"] == "leaf"
    }
    labels = {}
    for row in rows:
        key = row["subquestion_id"]
        qid = key.split("#")[0]
        require(
            key in expected and key not in labels and row["question_id"] == qid, key
        )
        require(row["state"] in ("accepted", "adjudicated", "approved"), key)
        require(
            row["taxonomy_version"] == taxonomy["taxonomy_version"]
            and row["taxonomy_sha256"] == digest,
            key,
        )
        for field in ("source_sha256", "segmentation_sha256"):
            require(row[field] == questions[qid][field], key)
        require(isinstance(row["secondary"], list), key)
        topics = [row["primary"], *row["secondary"]]
        require(
            len(set(topics)) == len(topics)
            and set(topics) <= active[qid.split("/")[0]],
            key,
        )
        require(row["points_attribution"] in ("single_topic", "mixed_unallocated"), key)
        labels[key] = row
    require(labels.keys() == expected, "incomplete labels")
    return labels


def ledger(question, labels):
    total = Decimal(question["question_points"])
    counts = Counter(total=total)
    seen = set()
    for node in question["nodes"]:
        if node["kind"] == "group":
            continue
        key = node["id"]
        require(
            node["kind"] == "leaf"
            and key not in seen
            and key.startswith(question["question_id"] + "#"),
            key,
        )
        seen.add(key)
        counts["leaves"] += 1
        origin = node["points_origin"]
        value = node["points"]
        require(
            origin in ("printed", "question_total", "not_stated")
            and (value is None) == (origin == "not_stated"),
            key,
        )
        if labels is not None:
            label = labels[key]
            primary = label["primary"]
            counts[primary, "frequency"] += 1
            attribution = label["points_attribution"]
            require(node["points_attribution_hint"] in (None, attribution), key)
        if value is None:
            counts["missing"] += 1
            continue
        points = Decimal(value)
        require(points > 0 and (origin != "question_total" or points == total), key)
        counts[origin] += points
        counts["known"] += points
        if labels is not None:
            if attribution == "mixed_unallocated":
                counts["mixed"] += points
            else:
                counts["assigned"] += points
                counts[primary, "points"] += points
    unknown = total - counts["known"]
    require(
        seen and unknown >= 0 and (counts["missing"] or unknown == 0),
        question["question_id"],
    )
    counts["unknown"] = unknown
    if labels is not None:
        require(
            total == counts["assigned"] + counts["mixed"] + unknown,
            "point reconciliation",
        )
    return counts


def percent(n, d):
    return f"{Decimal(n) * 100 / d:.4f}"


def summary(c, classified):
    result = {
        k: str(c[k]) for k in ("total", "printed", "question_total", "known", "unknown")
    }
    result.update(
        leaves=c["leaves"],
        missing=c["missing"],
        missing_leaf_pct=percent(c["missing"], c["leaves"]),
        missing_point_pct=percent(c["unknown"], c["total"]),
    )
    if classified:
        result.update(
            assigned=str(c["assigned"]),
            mixed=str(c["mixed"]),
            assigned_pct=percent(c["assigned"], c["total"]),
        )
        result["topics"] = {
            t: dict(
                count=c[t, "frequency"],
                points=str(c[t, "points"]),
                frequency_pct=percent(c[t, "frequency"], c["leaves"]),
                points_pct=percent(c[t, "points"], c["total"]),
            )
            for t in sorted(
                k[0] for k in c if isinstance(k, tuple) and k[1] == "frequency"
            )
        }
    return result


def build(rows=None):
    questions = inventory()
    labels = None if rows is None else approved(rows, questions)
    buckets = defaultdict(Counter)
    for key, question in questions.items():
        subject, number, _ = key.split("/")
        item = ledger(question, labels)
        buckets[subject, number].update(item)
        buckets[subject, "all"].update(item)
    for subject in SUBJECTS:
        require(all(buckets[subject, str(r)]["total"] == 100 for r in ROUNDS), subject)
    return {
        f"{s}/{r}": summary(c, labels is not None)
        for (s, r), c in sorted(buckets.items())
    }


def render(rows=None):
    return (json.dumps(build(rows), indent=2, ensure_ascii=False) + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--labels", type=Path, help="JSON array of final subquestion labels"
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.labels:
        if not args.output:
            parser.error("--labels requires --output")
        args.output.write_bytes(render(json.loads(args.labels.read_bytes())))
    else:
        (args.output or HERE / "out/subq-coverage.json").write_bytes(render())
