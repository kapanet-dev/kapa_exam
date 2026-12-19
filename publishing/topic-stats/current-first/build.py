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
    "street-renewal": (5, 9, "가로주택정비사업"),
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
    majors.update(
        {
            10: (PREFIX + "transaction", "부동산 거래신고 등에 관한 법률"),
            5: (majors[5][0], "도시정비법/소규모주택정비법"),
            12: (
                PREFIX + "compensation",
                "공익사업을 위한 토지 등의 취득 및 보상에 관한 법률",
            ),
        }
    )
    topics.update({PREFIX + k: v for k, v in EXTRA.items()})
    evidence = io.StringIO()
    evidence.write("# SPDX-License-Identifier: AGPL-3.0-only\n")
    writer = csv.writer(evidence, lineterminator="\n")
    writer.writerow(["id", "original", "current", "law", "sha256"])
    appraisal = classify(writer, "appraisal_law", source, topics, majors)
    civil = {}
    subjects = {}
    areas = {3: ("civil-law-special", "민사특별법")}
    for row in read(HERE.parent / "out/1-civil_law-topic-matrix.csv"):
        key = row["minor_id"], int(row["round"])
        require(key not in civil, key)
        civil[key] = int(row["count"])
        order = int(row["major_order"])
        areas[order] = row["major_id"], row["major"]
        subjects[key[0]] = order, int(row["minor_order"]), row["minor"]
    subjects.update(
        {
            "civil-law-title-trust": (3, 1, "부동산실명법상 명의신탁"),
            "civil-law-sectional-ownership": (3, 2, "집합건물법상 구분소유"),
            "civil-law-security-registration": (3, 3, "가등기담보법상 담보권과 실행"),
            "civil-law-atypical": (2, 21, "비전형담보·양도담보"),
            "civil-law-right-object": (2, 25, "물권의 객체"),
        }
    )
    matrix, report = classify(writer, "civil_law", civil, subjects, areas)
    return {
        "1-appraisal_law-topic-matrix.csv": appraisal[0],
        "1-civil_law-topic-matrix.csv": matrix,
        "law-evidence.csv": evidence.getvalue(),
        "REPORT.md": appraisal[1] + "\n" + report,
    }


AUDIT = {
    "civil_law": "3ac22f51a7fce6d4fbd5c8c29f15b79f00b4e4257af74554ef7d82552698195c",
    "appraisal_law": "c7c0d85cbde867bde04b70e6e48fb4c1e7b9affe9092079224c933362d3c7f02",
}
CIVIL = {
    **dict.fromkeys("19/40 21/38 23/37 25/40 28/39".split(), "security-registration"),
    "21/35": "title-trust",
    "30/33": "title-trust",
    "25/27": "ownership",
    "31/31": "coownership",
    "36/09": "objects",
    "34/21": "right-object",
    "37/21": "right-object",
}


def classify(writer, subject, source, topics, majors):
    primary = {}
    for r in ROUNDS:
        for q in labels(LABELS / f"final/{subject}/{r}.json"):
            require(q["id"] not in primary, q["id"])
            primary[q["id"]] = q["primary"]
    for q in labels(LABELS / "final-0.1.1/overlay.json"):
        if q["id"] in primary:
            primary[q["id"]] = q["primary"]
    issues = read(HERE / "issues.csv") if subject == "appraisal_law" else []
    targets = {q["seq"]: q for q in issues}
    require(
        len(targets) == len(issues) == (132 if subject == "appraisal_law" else 0),
        "issue coverage",
    )
    original, current = Counter(), Counter()
    audit = hashlib.sha256()
    for r in ROUNDS:
        for n in range(1, 41):
            seq = f"{r}/{n:02}"
            ident = subject + "/" + seq
            topic = primary.pop(ident)
            baseline = topic
            original[topic, r] += 1
            tex = HERE.parents[2] / f"first/{ident}.tex"
            digest = hashlib.sha256(
                tex.read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest()
            audit.update(f"{ident} {digest}\n".encode())
            if topic.startswith(PREFIX + "old-"):
                item = targets.pop(seq)
                require(digest == item["sha256"], ident)
                topic = PREFIX + item["topic"]
            elif subject == "civil_law" and seq in CIVIL:
                topic = "civil-law-" + CIVIL[seq]
            require(topic in topics, ident)
            law = ""
            if subject == "civil_law" and topics[topic][0] == 3:
                law = {
                    "civil-law-title-trust": "부동산 실권리자명의 등기에 관한 법률",
                    "civil-law-sectional-ownership": "집합건물의 소유 및 관리에 관한 법률",
                    "civil-law-security-registration": "가등기담보 등에 관한 법률",
                }[topic]
            elif subject == "appraisal_law" and topics[topic][0] == 5:
                law = (
                    "빈집 및 소규모주택 정비에 관한 특례법"
                    if topic == PREFIX + "street-renewal"
                    else "도시 및 주거환경정비법"
                )
            if law or baseline != topic:
                writer.writerow([ident, baseline, topic, law, digest])
            current[topic, r] += 1
    require(audit.hexdigest() == AUDIT[subject], f"review changed sources: {subject}")
    require(
        not primary and not targets and original == Counter(source), "baseline mismatch"
    )
    buf = io.StringIO()
    buf.write("# SPDX-License-Identifier: AGPL-3.0-only\n")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        "exam subject major_id major major_order minor_id minor minor_order round count".split()
    )
    totals = Counter()
    for key, (a, b, name) in sorted(topics.items(), key=lambda x: x[1]):
        for r in ROUNDS:
            count = current[key, r]
            writer.writerow([1, subject, *majors[a], a, key, name, b, r, count])
            totals[a, r] += count
    report = [
        "<!-- SPDX-License-Identifier: AGPL-3.0-only -->",
        "# 1차 감정평가관계법규" if subject == "appraisal_law" else "## 1차 민법",
        "",
        "| 영역 | " + " | ".join(map(str, ROUNDS)) + " | 계 |",
        "|---|" + "---:|" * 20,
    ]
    for a, (_, name) in [*sorted(majors.items()), (0, ("", "합계"))]:
        values = [
            totals[a, r] if a else sum(totals[i, r] for i in majors) for r in ROUNDS
        ]
        if not a:
            require(values == [40] * 19, values)
        report.append(
            f"| {name} | " + " | ".join(map(str, values + [sum(values)])) + " |"
        )
    return buf.getvalue(), "\n".join(report) + "\n"


if __name__ == "__main__":
    for filename, data in build().items():
        (HERE / filename).write_bytes(data.encode())
