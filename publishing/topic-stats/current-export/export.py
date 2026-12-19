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
SOURCE = "9329b639550ab4765ae6c458ee63e992a0e97abe"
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
        path = (
            BASE / "current-first" / old.name
            if old.name.startswith(("1-appraisal_law-", "1-civil_law-"))
            else old
        )
        for row in rows(path):
            first.append(
                [
                    row[k]
                    for k in (
                        "subject",
                        "major_id",
                        "major",
                        "minor_id",
                        "minor",
                        "round",
                        "count",
                    )
                ]
            )
    yield "first.csv", "subject major_id major minor_id minor round questions", first

    valuation = []
    for filename in ("aggregate_only.csv", "rounds.csv"):
        for row in rows(BASE / "current-valuation" / filename):
            value = row.get("known_or_unallocated_points", "")
            pending = row["major"] == "미배분"
            valuation.append(
                [
                    row["subject"],
                    row["major"],
                    row["round"],
                    row["parents"],
                    row.get("leaves", ""),
                    "" if pending else value,
                    value if pending else "",
                ]
            )
    yield (
        "valuation.csv",
        "subject major round questions subquestions known_points unallocated_points",
        valuation,
    )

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
        require(
            sum(int(row[str(r)]) for r in range(25, 38)) == int(row["total"]), label
        )
        for r in range(25, 38):
            key = label, r
            require(key not in points, key)
            points[key] = row[str(r)]

    records = []
    for (label, r), values in law.items():
        known = "" if r < 25 or label == "기타·대응 보류" else points.pop((label, r))
        records.append(["compensation_law", label, r, *values, known, ""])
    for r in range(25, 38):
        records.append(
            [
                "compensation_law",
                "혼합미배분",
                r,
                "",
                "",
                "",
                points.pop(("혼합미배분", r)),
            ]
        )
    require(not points, "unmatched law points")
    yield (
        "law.csv",
        "subject law round questions subquestions known_points unallocated_points",
        records,
    )


def group_rows(labels):
    rules = runpy.run_path(str(BASE / "group_points.py"))
    inventory = BASE.parent / "exam-topics/subq/inventory.json"
    for q in json.loads(inventory.read_bytes())["rows"]:
        if not any(n["kind"] == "group" for n in q["nodes"]):
            continue
        subject, year, _ = q["question_id"].split("/")
        if not 25 <= int(year) <= 37:
            continue
        path = "second/" + q["question_id"] + ".tex"
        raw = (BASE.parents[1] / path).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == q["source_sha256"], path)
        for key, children, score, line in rules["groups"](q, raw.decode()):
            allocation = rules["allocation"](children, labels)
            yield [
                subject,
                int(year),
                key,
                "|".join(sorted(children)),
                score,
                path,
                line,
                *allocation,
            ]


def second_details(files):
    # Areas and points come from the same decisions used by the headline tables.
    valuation = BASE / "current-valuation"
    law = BASE / "current-law"
    subjects = ("appraisal_practice", "appraisal_theory", "compensation_law")
    source = {}

    def add(key, major, points=""):
        subject, year, _ = key.split("/")
        require(subject in subjects and 25 <= int(year) <= 37, key)
        require(key not in source and major.strip(), key)
        source[key] = major, points

    for record in rows(valuation / "parents.csv"):
        add(record["id"], record["major"])
    for record in rows(valuation / "leaves.csv"):
        add(record["id"], record["major"], record["points"])
    scores = {
        row["leaf_id"]: row["points"] for row in rows(law / "points-evidence.csv")
    }
    for record in rows(law / "evidence.csv"):
        leaf = record["leaf_id"]
        parent = leaf.split("#")[0]
        if parent not in source:
            add(parent, record["question_law"])
        require(source[parent][0] == record["question_law"], parent)
        add(leaf, record["leaf_law"], scores.pop(leaf))
    require(not scores, "orphan scores")

    items = [["subject", "round", "id", "unit", "major", "minor", "points", "detail"]]
    counts = {}
    for subject in subjects:
        for record in rows(BASE / "second-details" / (subject + ".csv")):
            key, topic = record["id"], record["topic"]
            require(key in source and key.startswith(subject + "/"), key)
            require(
                topic
                and topic == topic.strip()
                and topic[0] not in "=+-@"
                and not any(
                    x in topic for x in ("구법", "미분류", "대응 보류", "<", ">", "\n")
                ),
                topic,
            )
            detail = record.get("detail", "")
            require(
                detail
                and detail == detail.strip()
                and detail[0] not in "=+-@"
                and not any(x in detail for x in ("<", ">", "\n")),
                key,
            )
            major, points = source.pop(key)
            if topic == "행정입법":
                require(major == "행정법 일반", key)
            year = int(key.split("/")[1])
            unit = "subquestions" if "#" in key else "questions"
            items.append([subject, year, key, unit, major, topic, points, detail])
            cell = counts.setdefault((subject, major, topic, year), Counter())
            cell[unit] += 1
            cell["known_points"] += int(points or 0)
    require(not source, ("missing topics", list(source)[:3]))

    labels = {row[2]: (row[4], row[5]) for row in items[1:] if row[3] == "subquestions"}
    groups = list(group_rows(labels))
    files["group_points.csv"] = encode(
        [
            "subject round group_id child_ids points source source_line allocation major minor".split(),
            *groups,
        ]
    )
    area_only, mixed = Counter(), Counter()
    for subject, year, _, _, points, _, _, level, area, topic in groups:
        if level == "topic":
            counts[subject, area, topic, year]["known_points"] += points
        elif level == "area":
            area_only[subject, area, year, "known_points"] += points
        else:
            mixed[subject, year] += points

    # Only published round totals and topic matrices are used for earlier rounds.
    historical = runpy.run_path(str(valuation / "build.py"))["historical_area"]
    areas = {
        "taking": "토지보상법",
        "adjudication": "토지보상법",
        "appeal": "토지보상법",
        "livelihood": "토지보상법",
        "repurchase": "토지보상법",
        "old-price": "부동산 가격공시에 관한 법률",
        "damages": "국가배상법",
        "litigation": "행정구제법(행정소송법)",
        "acts": "행정구제법(행정소송법)",
        "procedure": "행정법 일반",
        "compulsory-enforcement": "행정법 일반",
        "sanctions": "감정평가 및 감정평가사에 관한 법률",
        "rulemaking": "감정평가 및 감정평가사에 관한 법률",
        "remedies": "감정평가 및 감정평가사에 관한 법률",
    }
    names = {
        "old-price": "공시가격 결정과 불복",
        "procedure": "행정계획",
        "compulsory-enforcement": "사실행위·대집행",
    }
    for subject in subjects:
        for record in rows(BASE / "out" / ("2-" + subject + "-topic-matrix.csv")):
            year, n = int(record["round"]), int(record["count"])
            if year >= 25 or not n:
                continue
            code = record["minor_id"].split("-", 2)[2]
            if subject == "compensation_law":
                major = areas[code]
                topic = names.get(code, record["minor"])
            else:
                major = historical(subject, code, record["minor"])
                topic = "오염물건" if code == "damage" else record["minor"]
                if subject == "appraisal_practice" and code in {"renewal", "auction"}:
                    # The archived titles span multiple purposes. Match only reviewed rounds.
                    topic = {
                        ("renewal", 21): "정비사업평가",
                        ("renewal", 22): "정비사업평가",
                        ("auction", 24): "경매평가",
                    }[code, year]
            counts.setdefault((subject, major, topic, year), Counter())[
                "questions"
            ] += n

    fields = ["questions", "subquestions", "known_points"]
    detail = [["subject", "major", "minor", "round", *fields]]
    actual, expected = Counter(), Counter()
    for key, values in sorted(counts.items()):
        subject, major, _, year = key
        detail.append(
            [
                *key,
                *(values[m] if year >= 25 or m == "questions" else "" for m in fields),
            ]
        )
        for m in fields:
            actual[subject, major, year, m] += values[m]
    for name in ("valuation.csv", "law.csv"):
        for row in csv.DictReader(files[name].decode().splitlines()[1:]):
            year = int(row["round"])
            for m in fields:
                if year >= 25 or m == "questions":
                    expected[
                        row["subject"], row.get("major") or row.get("law"), year, m
                    ] += int(row[m] or 0)
    actual.update(area_only)
    require(
        expected == actual, ("detail mismatch", expected - actual, actual - expected)
    )
    files["second_items.csv"] = encode(items)
    files["second_topics.csv"] = encode(detail)
    return mixed


TOC_FIELDS = "authority part chapter section source_url basis".split()
TOC_KEY = ["subject", "major", "topic"]


def crosswalk(path):
    result = {}
    with path.open(encoding="utf8", newline="") as stream:
        require(stream.readline() == HEADER, path)
        reader = csv.reader(stream)
        require(next(reader) == TOC_KEY + TOC_FIELDS, path)
        for row in reader:
            key = tuple(row[:3])
            require(len(row) == 9 and all(key) and row[-1], key)
            require(key not in result, ("duplicate topic", key))
            result[key] = row[3:]
    return result


def append_crosswalk(files, lookup):
    unused = set(lookup)
    for name in ("first.csv", "second_topics.csv"):
        reader = csv.reader(io.StringIO(files[name].decode().removeprefix(HEADER)))
        fields = next(reader)
        indices = [fields.index(k) for k in ("subject", "major", "minor")]
        output = [fields + TOC_FIELDS]
        for row in reader:
            key = tuple(row[i] for i in indices)
            unused.discard(key)
            output.append(row + lookup.get(key, [""] * len(TOC_FIELDS)))
        files[name] = encode(output)
    require(not unused, ("unmatched topic", sorted(unused)))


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
    for subject in (
        "accounting",
        "appraisal_law",
        "civil_law",
        "economics",
        "real_estate",
    ):
        for r in range(27, 38) if subject == "real_estate" else ROUNDS:
            require(totals[subject, r, "questions"] == 40, (subject, r))
    mixed = second_details(files)
    for subject in ("appraisal_practice", "appraisal_theory", "compensation_law"):
        for r in range(19, 25):
            for metric in ("known_points", "unallocated_points"):
                require((subject, r, metric) not in totals, (subject, r, metric))
        for r in range(25, 38):
            pending = mixed[subject, r]
            require(
                totals[subject, r, "known_points"] == 100 - pending
                and totals[subject, r, "unallocated_points"] == pending,
                (subject, r),
            )
    for metric, expected in (
        ("known_points", 3900 - mixed.total()),
        ("unallocated_points", mixed.total()),
    ):
        require(
            sum(v for (_, _, m), v in totals.items() if m == metric) == expected, metric
        )
    files["categories.csv"] = encode(
        [
            ["subject", "category", "metric", "total"],
            *[(*k, categories[k]) for k in sorted(categories)],
        ]
    )
    files["totals.csv"] = encode(
        [
            ["subject", "round", "metric", "total"],
            *[(*key, totals[key]) for key in sorted(totals)],
        ]
    )
    # Reference taxonomy only. Never add topic rows to frequency counters.
    topics = BASE / "current-law" / "admin_topics.csv"
    files["admin_topics.csv"] = topics.read_text(encoding="utf8").encode()
    append_crosswalk(files, crosswalk(HERE / "toc.csv"))
    manifest = {
        "schema": 4,
        "source_commit": SOURCE,
        "sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
    }
    files["manifest.json"] = (
        json.dumps(manifest, sort_keys=True, indent=2) + "\n"
    ).encode()
    return files


def verify(folder, files):
    require(
        not folder.is_symlink() and {p.name for p in folder.iterdir()} == files.keys(),
        "file set",
    )
    for name, data in files.items():
        path = folder / name
        require(
            not path.is_symlink() and path.is_file() and path.read_bytes() == data, name
        )


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", type=Path)
    mode.add_argument("--verify", type=Path)
    args = parser.parse_args()
    files = bundle()
    require(
        files["manifest.json"]
        == (HERE / "expected.txt").read_bytes().removeprefix(HEADER.encode()),
        "source or totals drift",
    )
    if args.build:
        args.build.mkdir()
        for name, data in files.items():
            (args.build / name).write_bytes(data)
    verify(args.build or args.verify, files)


if __name__ == "__main__":
    main()
