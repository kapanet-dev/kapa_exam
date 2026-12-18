# SPDX-License-Identifier: AGPL-3.0-only
import csv
import runpy
import hashlib
import io
import json
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
GROUP = runpy.run_path(str(HERE.parent / "group_points.py"))
ROOT = HERE.parents[2]
ROUNDS = range(19, 38)
LAWS = dict(
    토="토지보상법",
    도="도시 및 주거환경정비법",
    공="부동산 가격공시에 관한 법률",
    감="감정평가 및 감정평가사에 관한 법률",
    기="행정기본법",
    절="행정절차법",
    소="행정구제법(행정소송법)",
    심="행정구제법(행정심판법)",
    배="국가배상법",
    일="행정법 일반",
    외="기타·대응 보류",
)


def render(rows):
    out = io.StringIO()
    out.write("# SPDX-License-Identifier: AGPL-3.0-only\n")
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue().encode()


PUBLIC = range(25, 38)
MIXED = "혼합미배분"


def printed(text, span, expected):
    start, end = span
    matches = list(re.finditer(r"(\d+)\s*점", text[start:end]))
    if (
        not 0 <= start < end <= len(text)
        or len(matches) != 1
        or matches[0][1] != expected
    ):
        raise ValueError("printed points")
    return int(expected), text.count("\n", 0, start + matches[0].start()) + 1


def leaf_points(text, item, node):
    origin = node["points_origin"]
    if origin == "question_total" and len(item["nodes"]) == 1:
        span = item["question_points_evidence"]
    elif origin == "printed" and node["points_evidence"] in node["demand_spans"]:
        span = node["points_evidence"]
    else:
        raise ValueError("unsupported attribution")
    return printed(text, span, node["points"])


def points_table(scores, totals):
    rows = [["law", *PUBLIC, "total"]]
    for law in [v for k, v in LAWS.items() if k != "외"] + [MIXED]:
        values = [scores[r, law] for r in PUBLIC]
        rows.append([law, *values, sum(values)])
    after = list(map(sum, zip(*(row[1:] for row in rows[1:]))))
    before = [totals[r] for r in PUBLIC]
    if before != [100] * len(PUBLIC) or after != before + [sum(before)]:
        raise ValueError("round points")
    return render(rows + [["before", *before, sum(before)], ["after", *after]])


def build():
    matrix = HERE.parent / "out/2-compensation_law-topic-matrix.csv"
    before = Counter()
    with matrix.open(encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            before[int(row["round"])] += int(row["count"])
    inventory = ROOT / "publishing/exam-topics/subq/inventory.json"
    items = json.loads(inventory.read_bytes())["rows"]
    review = {}
    for line in (HERE / "review.txt").read_text("utf-8-sig").splitlines():
        if line.startswith("#"):
            continue
        number, *entries = line.split()
        if int(number) not in range(25, 38):
            raise ValueError("nonpublic review")
        for i, entry in enumerate(entries, 1):
            key = f"compensation_law/{number}/{i:02}"
            if key in review:
                raise ValueError(key)
            review[key] = entry.split(":")
    counts = {unit: Counter() for unit in ("questions", "subquestions")}
    with (HERE / "aggregates.csv").open(encoding="utf8") as stream:
        next(stream)
        rows = csv.reader(stream)
        if next(rows) != ["unit", "law", *map(str, range(19, 25))]:
            raise ValueError("aggregate header")
        expected = [(unit, code) for unit in counts for code in LAWS]
        for (unit, code), row in zip(expected, rows, strict=True):
            if row[:2] != [unit, LAWS[code]] or not all(v.isdecimal() for v in row[2:]):
                raise ValueError("aggregate row")
            for number, value in zip(range(19, 25), row[2:], strict=True):
                counts[unit][number, code] = int(value)
    leaves = Counter()
    evidence = [
        [
            "source",
            "question_law",
            "leaf_id",
            "leaf_law",
            "anchor",
            "lines",
            "question_issue",
        ]
    ]
    scores, totals = Counter(), Counter()
    audit = [
        [
            "leaf_id",
            "source",
            "question_line",
            "question_points",
            "points_line",
            "origin",
            "points",
            "bucket",
        ]
    ]
    seen = set()
    for item in items:
        key = item["question_id"] or ""
        if not key.startswith("compensation_law/") or item["status"] == "instructions":
            continue
        number = int(key.split("/")[1])
        if number in range(19, 25):
            leaves[number] += sum(n["kind"] == "leaf" for n in item["nodes"])
            continue
        if item["status"] != "segmented" or key not in review:
            raise ValueError(key)
        codes, anchors, issue = review.pop(key)
        path = "second/" + item["source_path"]
        text = (ROOT / path).read_text("utf8")
        if (
            path != f"second/{key}.tex"
            or hashlib.sha256(text.encode()).hexdigest() != item["source_sha256"]
        ):
            raise ValueError(path)
        total, line = printed(
            text, item["question_points_evidence"], item["question_points"]
        )
        totals[number] += total
        subtotal = 0
        counts["questions"][number, codes[0]] += 1
        nodes = [n for n in item["nodes"] if n["kind"] == "leaf"]
        buckets = {}
        for node, code, anchor in zip(
            nodes, codes[1:], anchors.split(","), strict=True
        ):
            if not node["id"].startswith(key + "#"):
                raise ValueError("leaf outside question")
            if node["kind"] != "leaf" or node["id"] in seen:
                raise ValueError(key)
            seen.add(node["id"])
            leaves[number] += 1
            lines = [
                str(text.count("\n", 0, i + text[i:j].index(anchor)) + 1)
                for i, j in node["demand_spans"]
                if anchor and anchor in text[i:j]
            ]
            if not lines:
                raise ValueError((key, anchor))
            counts["subquestions"][number, code] += 1
            evidence.append(
                [
                    path,
                    LAWS[codes[0]],
                    node["id"],
                    LAWS[code],
                    anchor,
                    "|".join(lines),
                    issue,
                ]
            )
            bucket = MIXED if code == "외" else LAWS[code]
            buckets[node["id"]] = bucket
            if node["points"] is None:
                audit.append(
                    [
                        node["id"],
                        path,
                        line,
                        total,
                        "",
                        node["points_origin"],
                        "",
                        bucket,
                    ]
                )
                continue
            points, point_line = leaf_points(text, item, node)
            scores[number, bucket] += points
            subtotal += points
            audit.append(
                [
                    node["id"],
                    path,
                    line,
                    total,
                    point_line,
                    node["points_origin"],
                    points,
                    bucket,
                ]
            )
        for _, children, points, _ in GROUP["groups"](item, text):
            scores[number, GROUP["common"](children, buckets) or MIXED] += points
            subtotal += points
        if subtotal != total:
            raise ValueError(key + " points")
    if review or set(before) != set(leaves) or set(before) != set(ROUNDS):
        raise ValueError("coverage")
    result = {"evidence.csv": render(evidence)}
    result["points.csv"] = points_table(scores, totals)
    result["points-evidence.csv"] = render(audit)
    for unit, baseline in (("questions", before), ("subquestions", leaves)):
        table = [["law", *ROUNDS, "total"]]
        for code, name in LAWS.items():
            values = [counts[unit][r, code] for r in ROUNDS]
            table.append([name, *values, sum(values)])
        totals = list(map(sum, zip(*(row[1:] for row in table[1:]))))
        if totals[:-1] != [baseline[r] for r in ROUNDS]:
            raise ValueError(unit)
        result[unit + ".csv"] = render(
            table
            + [
                ["before", *[baseline[r] for r in ROUNDS], sum(baseline.values())],
                ["after", *totals],
            ]
        )
    return result


if __name__ == "__main__":
    for filename, data in build().items():
        (HERE / filename).write_bytes(data)
