# SPDX-License-Identifier: AGPL-3.0-only
"""Validate the cadastre statistics revision and emit appraisal-law counts as CSV."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
SUBJECT = "appraisal_law"
HISTORICAL = "appraisal-law-old-cadastre"
CADASTRE = "appraisal-law-cadastre"
UNMAPPED = "구법 전용·현행 소분류 미대응"
ROUNDS = range(19, 38)
FIELDS = ("subject", "round", "area", "leaf", "count", "share")


def read_json(path):
    return json.loads(path.read_bytes())


def load_inputs(repo):
    topics = repo / "publishing" / "exam-topics"
    registry = read_json(topics / "cadastre-statistics-revision.json")
    taxonomy = read_json(topics / "releases" / "taxonomy-0.1.1.json")
    subject = next(s for s in taxonomy["subjects"] if s["id"] == SUBJECT)
    areas = {
        leaf["id"]: area["id"] for area in subject["areas"] for leaf in area["topics"]
    }

    labels = {}
    for round_no in ROUNDS:
        path = topics / "labels" / "final" / SUBJECT / f"{round_no}.json"
        rows = read_json(path)["rows"]
        expected = {f"{SUBJECT}/{round_no}/{seq:02}" for seq in range(1, 41)}
        if len(rows) != len(expected) or {row["id"] for row in rows} != expected:
            raise ValueError(
                f"{path.name}: duplicate, missing or unexpected question IDs"
            )
        labels.update((row["id"], row) for row in rows)

    overlay = read_json(topics / "labels" / "final-0.1.1" / "overlay.json")
    if (
        overlay["state"] != "accepted"
        or overlay["taxonomy_version"] != registry["taxonomy_version"]
    ):
        raise ValueError("Expected an accepted taxonomy overlay")
    overlaid = set()
    for row in overlay["rows"]:
        key = row["id"]
        if not key.startswith(f"{SUBJECT}/"):
            continue
        if key not in labels or key in overlaid:
            raise ValueError(f"{key}: unknown or duplicate overlay label")
        prior_state = labels[key]["state"]
        expected = None if prior_state == "pending" else "0.1.0 final label"
        if prior_state not in {"accepted", "pending"} or row["supersedes"] != expected:
            raise ValueError(f"{key}: invalid overlay supersession")
        labels[key] = {**row, "state": "accepted"}
        overlaid.add(key)

    assignments = {}
    for key, row in labels.items():
        if row["state"] != "accepted" or row["primary"] not in areas:
            raise ValueError(f"{key}: expected an accepted appraisal-law primary")
        assignments[key] = row["primary"]
    return registry, areas, assignments


def validate_revision(repo, registry, areas, assignments):
    if (
        registry["kind"],
        registry["taxonomy_version"],
        registry["source_leaf"],
        registry["target_area"],
    ) != ("statistics_mapping", "0.1.1", HISTORICAL, CADASTRE):
        raise ValueError("Invalid cadastre statistics revision header")
    if type(registry["revision"]) is not int or registry["revision"] < 1:
        raise ValueError("Expected a positive statistics revision number")

    policy = registry["unmapped_policy"]
    if (policy["area"], policy["label"]) != (CADASTRE, UNMAPPED):
        raise ValueError(
            "Invalid display policy for historical questions without a current leaf"
        )

    mappings = {}
    for record in registry["rows"]:
        key = record["id"]
        if key in mappings:
            raise ValueError(f"{key}: duplicate statistics mapping")
        if assignments.get(key) != HISTORICAL:
            raise ValueError(f"{key}: expected an accepted historical cadastre primary")
        if set(record) != {
            "id",
            "source_law_name",
            "statistics_leaf",
            "related_articles",
            "reason",
            "original_sha256",
        }:
            raise ValueError(f"{key}: unexpected statistics mapping fields")
        target = record["statistics_leaf"]
        if target is not None and areas.get(target) != CADASTRE:
            raise ValueError(f"{key}: expected a spatial-information cadastre leaf")
        fields = ["source_law_name", "reason"]
        if target is not None:
            fields.append("related_articles")
        elif record["related_articles"] is not None:
            raise ValueError(
                f"{key}: an unmapped statistics record cannot cite corresponding articles"
            )
        if any(
            not isinstance(record[field], str) or not record[field].strip()
            for field in fields
        ):
            raise ValueError(f"{key}: missing statistics mapping evidence")
        source = (repo / "first" / f"{key}.tex").read_bytes().replace(b"\r\n", b"\n")
        if sha256(source).hexdigest() != record["original_sha256"]:
            raise ValueError(f"{key}: original TeX has changed since classification")
        mappings[key] = target
    missing = sorted(
        key
        for key, leaf in assignments.items()
        if leaf == HISTORICAL and key not in mappings
    )
    if missing:
        raise ValueError(f"Missing cadastre mapping decisions: {', '.join(missing)}")
    return mappings


def classifications(assignments, areas, mappings):
    for key, primary in assignments.items():
        round_no = int(key.split("/")[1])
        if key in mappings:
            area = CADASTRE
            leaf = mappings[key] or UNMAPPED
        else:
            area = areas[primary]
            leaf = primary
        yield key, round_no, primary, area, leaf


def audit_rows(registry, assignments, areas, mappings):
    evidence = {row["id"]: row for row in registry["rows"]}
    for key, rnd, primary, area, leaf in classifications(assignments, areas, mappings):
        record = evidence.get(key, {})
        yield (
            key,
            rnd,
            areas[primary],
            primary,
            area,
            leaf,
            registry["revision"] if record else None,
            record.get("source_law_name"),
            registry["topic_reference"]["law"] if record else None,
            record.get("original_sha256"),
        )


def statistics(assignments, areas, mappings):
    totals = Counter()
    counts = Counter()
    for _, round_no, _, area, leaf in classifications(assignments, areas, mappings):
        totals[round_no] += 1
        counts[round_no, area, ""] += 1
        counts[round_no, area, leaf] += 1
    for (round_no, area, leaf), count in sorted(counts.items()):
        yield SUBJECT, round_no, area, leaf, count, count / totals[round_no]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="validate inputs only")
    mode.add_argument(
        "--out", type=Path, help="write current-framework CSV to a new file"
    )
    mode.add_argument(
        "--audit",
        type=Path,
        help="write one original and counted classification per ID",
    )
    args = parser.parse_args(argv)

    try:
        registry, areas, assignments = load_inputs(REPO)
        mappings = validate_revision(REPO, registry, areas, assignments)
        rows = list(statistics(assignments, areas, mappings))
        cadastre_count = sum(
            count
            for _, _, area, leaf, count, _ in rows
            if area == CADASTRE and not leaf
        )
        if args.audit:
            with args.audit.open("x", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(
                    (
                        "id",
                        "round",
                        "original_area",
                        "original_leaf",
                        "counted_area",
                        "counted_leaf",
                        "mapping_revision",
                        "source_law_name",
                        "target_law",
                        "original_sha256",
                    )
                )
                writer.writerows(audit_rows(registry, assignments, areas, mappings))
        if args.out:
            with args.out.open("x", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(FIELDS)
                writer.writerows(rows)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(error, file=sys.stderr)
        return 1

    mapped = sum(leaf is not None for leaf in mappings.values())
    print(
        f"{len(assignments)} questions, {cadastre_count} in the cadastre area, "
        f"{mapped} historical mapped to current leaves, {len(mappings) - mapped} historical without a current leaf"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
