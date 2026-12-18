# SPDX-License-Identifier: AGPL-3.0-only
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ROUNDS = range(19, 38)
LAWS = dict(토="토지보상법", 공="부동산 가격공시에 관한 법률",
            감="감정평가 및 감정평가사에 관한 법률", 기="행정기본법",
            절="행정절차법", 소="행정구제법(행정소송법)", 심="행정구제법(행정심판법)",
            배="국가배상법", 외="기타·대응 보류")


def render(rows):
    out = io.StringIO()
    out.write("# SPDX-License-Identifier: AGPL-3.0-only\n")
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue().encode()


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
        for i, entry in enumerate(entries, 1):
            key = f"compensation_law/{number}/{i:02}"
            if key in review:
                raise ValueError(key)
            review[key] = entry.split(":")
    counts = {unit: Counter() for unit in ("questions", "subquestions")}
    leaves = Counter()
    evidence = [["source", "question_law", "leaf_id", "leaf_law", "anchor", "lines", "question_issue"]]
    seen = set()
    for item in items:
        key = item["question_id"] or ""
        if not key.startswith("compensation_law/") or item["status"] == "instructions":
            continue
        if item["status"] != "segmented" or key not in review:
            raise ValueError(key)
        codes, anchors, issue = review.pop(key)
        number = int(key.split("/")[1])
        path = "second/" + item["source_path"]
        text = (ROOT / path).read_text("utf8")
        if path != f"second/{key}.tex" or hashlib.sha256(text.encode()).hexdigest() != item["source_sha256"]:
            raise ValueError(path)
        counts["questions"][number, codes[0]] += 1
        for node, code, anchor in zip(item["nodes"], codes[1:], anchors.split(","), strict=True):
            if node["kind"] != "leaf" or node["id"] in seen:
                raise ValueError(key)
            seen.add(node["id"])
            leaves[number] += 1
            lines = [str(text.count("\n", 0, i + text[i:j].index(anchor)) + 1)
                     for i, j in node["demand_spans"] if anchor and anchor in text[i:j]]
            if not lines:
                raise ValueError((key, anchor))
            counts["subquestions"][number, code] += 1
            evidence.append([path, LAWS[codes[0]], node["id"], LAWS[code], anchor, "|".join(lines), issue])
    if review or set(before) != set(leaves) or set(before) != set(ROUNDS):
        raise ValueError("coverage")
    result = {"evidence.csv": render(evidence)}
    for unit, baseline in (("questions", before), ("subquestions", leaves)):
        table = [["law", *ROUNDS, "total"]]
        for code, name in LAWS.items():
            values = [counts[unit][r, code] for r in ROUNDS]
            table.append([name, *values, sum(values)])
        totals = list(map(sum, zip(*(row[1:] for row in table[1:]))))
        if totals[:-1] != [baseline[r] for r in ROUNDS]:
            raise ValueError(unit)
        result[unit + ".csv"] = render(table + [["before", *[baseline[r] for r in ROUNDS], sum(baseline.values())], ["after", *totals]])
    return result


if __name__ == "__main__":
    for filename, data in build().items():
        (HERE / filename).write_bytes(data)
