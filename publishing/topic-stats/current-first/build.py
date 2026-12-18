# SPDX-License-Identifier: AGPL-3.0-only
from pathlib import Path
import csv
import hashlib
import io
import json
from collections import Counter

HERE = Path(__file__).resolve().parent
LABELS = HERE.parents[1] / "exam-topics/labels"
ROUNDS = range(19, 38)
PREFIX = "appraisal-law-"
EXTRA = {
    "cadastre-penalties": (3, 6, "지적 관련 벌칙"),
    "renewal-types": (5, 8, "정비사업 유형"),
    "registration-types": (6, 8, "등기의 종류·폐지 제도"),
    "transaction-permit": (10, 1, "토지거래허가·선매·이행강제금"),
    "street-renewal": (11, 1, "가로주택정비사업"),
    "compensation-litigation": (12, 1, "보상금 증감소송과 감정결과의 증명력"),
}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def read(path):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    return list(csv.DictReader(line for line in lines if not line.startswith("# ")))


def labels(path):
    return json.loads(path.read_text(encoding="utf8"))["rows"]


def build():
    matrices = sorted((HERE.parent / "out").glob("1-*-topic-matrix.csv"))
    require(len(matrices) == 5, "subject coverage")
    source = {}
    topics = {}
    majors = {}
    for path in matrices:
        for row in read(path):
            old = row["major_id"] == PREFIX + "historical"
            require(old == ("구법" in row["major"]), row)
            if row["subject"] != "appraisal_law":
                require(not old, row)
                continue
            key = row["minor_id"], int(row["round"])
            require(key not in source, key)
            source[key] = int(row["count"])
            if not old:
                a = int(row["major_order"])
                majors[a] = row["major_id"], row["major"]
                topics[key[0]] = a, int(row["minor_order"]), row["minor"]
    majors.update({
        10: (PREFIX + "transaction", "부동산 거래신고 등에 관한 법률"),
        11: (PREFIX + "small-renewal", "빈집 및 소규모주택 정비에 관한 특례법"),
        12: (PREFIX + "compensation", "공익사업을 위한 토지 등의 취득 및 보상에 관한 법률"),
    })
    topics.update({PREFIX + k: v for k, v in EXTRA.items()})
    primary = {}
    for r in ROUNDS:
        for q in labels(LABELS / f"final/appraisal_law/{r}.json"):
            primary[q["id"]] = q["primary"]
    for q in labels(LABELS / "final-0.1.1/overlay.json"):
        if q["id"] in primary:
            primary[q["id"]] = q["primary"]
    issues = read(HERE / "issues.csv")
    targets = {q["seq"]: q for q in issues}
    require(len(targets) == len(issues) == 132, "issue coverage")
    original, current = Counter(), Counter()
    for r in ROUNDS:
        for n in range(1, 41):
            seq = f"{r}/{n:02}"
            ident = "appraisal_law/" + seq
            topic = primary[ident]
            original[topic, r] += 1
            if topic.startswith(PREFIX + "old-"):
                item = targets.pop(seq)
                tex = HERE.parents[2] / f"first/{ident}.tex"
                digest = hashlib.sha256(tex.read_bytes().replace(b"\r\n", b"\n"))
                require(digest.hexdigest() == item["sha256"], ident)
                topic = PREFIX + item["topic"]
            require(topic in topics, ident)
            current[topic, r] += 1
    require(not targets and original == Counter(source), "baseline mismatch")
    buf = io.StringIO()
    buf.write("# SPDX-License-Identifier: AGPL-3.0-only\n")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow("exam subject major_id major major_order minor_id minor minor_order round count".split())
    totals = Counter()
    for key, (a, b, name) in sorted(topics.items(), key=lambda x: x[1]):
        for r in ROUNDS:
            count = current[key, r]
            writer.writerow([1, "appraisal_law", *majors[a], a, key, name, b, r, count])
            totals[a, r] += count
    report = ["<!-- SPDX-License-Identifier: AGPL-3.0-only -->", "# 1차 부동산관계법규 · 대표 쟁점별 문항 수", "",
              "| 법률 | " + " | ".join(map(str, ROUNDS)) + " | 계 |",
              "|---|" + "---:|" * 20]
    for a, (_, name) in [*majors.items(), (0, ("", "합계"))]:
        values = [totals[a, r] if a else sum(totals[i, r] for i in majors) for r in ROUNDS]
        if not a:
            require(values == [40] * 19, values)
        report.append(f"| {name} | " + " | ".join(map(str, values + [sum(values)])) + " |")
    return {"1-appraisal_law-topic-matrix.csv": buf.getvalue(), "REPORT.md": "\n".join(report) + "\n"}


if __name__ == "__main__":
    for filename, data in build().items():
        (HERE / filename).write_bytes(data.encode())
