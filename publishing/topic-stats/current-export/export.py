# SPDX-License-Identifier: AGPL-3.0-only
"""Reproduce the public aggregate bundle without running a publication build."""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
SOURCE = "b806c36468d00591dcc95cd5af1535ec4afc2b19"
ROUNDS = range(19, 38)
HEADER = "# SPDX-License-Identifier: AGPL-3.0-only\n"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def encode(rows):
    stream = io.StringIO(newline="")
    stream.write(HEADER)
    csv.writer(stream, lineterminator="\n").writerows(rows)
    return stream.getvalue().encode()


def reproduce():
    for area in ("current-first", "current-valuation", "current-law"):
        folder = BASE / area
        for name, data in runpy.run_path(str(folder / "build.py"))["build"]().items():
            if area == "current-valuation":
                header, records = data
                data = encode([header, *records])
                name += ".csv"
            elif isinstance(data, str):
                data = data.encode()
            require((folder / name).read_bytes() == data, (area, name))


def rows(path):
    with path.open(encoding="utf8", newline="") as stream:
        yield from csv.DictReader(line for line in stream if not line.startswith("#"))


def tables():
    first = []
    for old in sorted((BASE / "out").glob("1-*-topic-matrix.csv")):
        path = BASE / "current-first" / old.name if old.name.startswith("1-appraisal_law-") else old
        for row in rows(path):
            first.append([row[k] for k in ("subject", "major_id", "major", "minor_id", "minor",
                                          "round", "count")])
    yield "first.csv", "subject major_id major minor_id minor round questions", first

    valuation = []
    for filename in ("aggregate_only.csv", "rounds.csv"):
        for row in rows(BASE / "current-valuation" / filename):
            value = row.get("known_or_unallocated_points", "")
            pending = row["major"] == "미배분"
            valuation.append([row["subject"], row["major"], row["round"], row["parents"],
                              row.get("leaves", ""), "" if pending else value,
                              value if pending else ""])
    yield "valuation.csv", "subject major round questions subquestions known_points unallocated_points", valuation

    law = {}
    for unit in ("questions", "subquestions"):
        for row in rows(BASE / "current-law" / (unit + ".csv")):
            if row["law"] in ("before", "after"):
                continue
            for r in ROUNDS:
                law.setdefault((row["law"], r), []).append(row[str(r)])
    points = {}
    for row in rows(BASE / "current-law" / "points.csv"):
        label = row["law"]
        if label in ("before", "after"):
            continue
        require(sum(int(row[str(r)]) for r in range(25, 38)) == int(row["total"]), label)
        for r in range(25, 38):
            key = label, r
            require(key not in points, key)
            points[key] = row[str(r)]

    records = []
    for (label, r), values in law.items():
        known = "" if r < 25 or label == "기타·대응 보류" else points.pop((label, r))
        records.append(["compensation_law", label, r, *values, known, ""])
    for r in range(25, 38):
        records.append(["compensation_law", "혼합미배분", r, "", "", "",
                        points.pop(("혼합미배분", r))])
    require(not points, "unmatched law points")
    yield "law.csv", "subject law round questions subquestions known_points unallocated_points", records


def bundle():
    reproduce()
    files = {}
    categories = Counter()
    totals = Counter()
    for name, header, records in tables():
        fields = header.split()
        start = fields.index("questions")
        seen = set()
        for record in records:
            require(len(record) == len(fields), name)
            key = tuple(record[:start])
            require(key not in seen and int(key[-1]) in ROUNDS, key)
            seen.add(key)
            for metric, value in zip(fields[start:], record[start:]):
                if value != "":
                    require(int(value) >= 0, key)
                    categories[key[0], key[1], metric] += int(value)
                    totals[key[0], int(key[-1]), metric] += int(value)
        files[name] = encode([fields, *records])
    for subject in ("accounting", "appraisal_law", "civil_law", "economics", "real_estate"):
        for r in (range(27, 38) if subject == "real_estate" else ROUNDS):
            require(totals[subject, r, "questions"] == 40, (subject, r))
    pending_by_subject = {
        "appraisal_practice": {33: 10},
        "appraisal_theory": {},
        "compensation_law": {},
    }
    for subject, amounts in pending_by_subject.items():
        for r in range(19, 25):
            for metric in ("known_points", "unallocated_points"):
                require((subject, r, metric) not in totals, (subject, r, metric))
        for r in range(25, 38):
            pending = amounts.get(r, 0)
            require(totals[subject, r, "known_points"] == 100 - pending
                    and totals[subject, r, "unallocated_points"] == pending, (subject, r))
    for metric, expected in (("known_points", 3890), ("unallocated_points", 10)):
        require(sum(v for (_, _, m), v in totals.items() if m == metric) == expected, metric)
    files["categories.csv"] = encode([["subject", "category", "metric", "total"],
                                      *[(*k, categories[k]) for k in sorted(categories)]])
    files["totals.csv"] = encode([["subject", "round", "metric", "total"],
                                  *[(*key, totals[key]) for key in sorted(totals)]])
    # Reference taxonomy only. Never add topic rows to frequency counters.
    topics = BASE / "current-law" / "admin_topics.csv"
    files["admin_topics.csv"] = topics.read_text(encoding="utf8").encode()
    manifest = {"schema": 2, "source_commit": SOURCE,
                "sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}}
    files["manifest.json"] = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    return files


def verify(folder, files):
    require(not folder.is_symlink() and {p.name for p in folder.iterdir()} == files.keys(), "file set")
    for name, data in files.items():
        path = folder / name
        require(not path.is_symlink() and path.is_file() and path.read_bytes() == data, name)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", type=Path)
    mode.add_argument("--verify", type=Path)
    args = parser.parse_args()
    files = bundle()
    require(files["manifest.json"] == (HERE / "expected.txt").read_bytes().removeprefix(HEADER.encode()), "source or totals drift")
    if args.build:
        args.build.mkdir()
        for name, data in files.items():
            (args.build / name).write_bytes(data)
    verify(args.build or args.verify, files)


if __name__ == "__main__":
    main()
