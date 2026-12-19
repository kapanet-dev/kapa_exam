# SPDX-License-Identifier: AGPL-3.0-only
"""Reviewed parent and leaf decisions, in frozen inventory order."""

from collections import Counter
import csv
import runpy
from decimal import Decimal
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
GROUP = runpy.run_path(str(HERE.parent / "group_points.py"))
DATA = HERE.parents[1] / "exam-topics"
ROOT = DATA.parents[1]
P = "appraisal_practice"
T = "appraisal_theory"
NAMES = dict(
    B="기초",
    P="목적별",
    A="유형별",
    C="보상평가",
    X="응용",
    F="감정평가의 기초·기능",
    V="가치이론",
    M="시장·지역·개별분석",
    D="감정평가방식",
    R="감정평가절차·보고",
)
THEORY = {
    "가격공시제도·표준지 평가기준": "P",
    "담보·보상·경매·정비·재무보고의 평가목적": "P",
    "분양가상한제와 평가사의 역할": "P",
    "손해액 평가이론": "P",
    "재무보고와 공정가치 평가": "P",
    "정비사업의 종전·종후자산 평가": "P",
    "광평수 토지 평가": "A",
    "기업가치 평가": "A",
    "영업권·상가권리금 평가": "A",
    "주식·유가증권 평가이론": "A",
    "지식재산권 평가": "A",
    "초과토지·잉여토지 평가": "A",
    "택지 평가와 개발법": "A",
    "토지·건물·복합부동산 평가논리": "A",
    "토지·건물의 평가단위와 일단지": "A",
    "환경오염 부동산 평가": "A",
    "대량평가·회귀분석과 자동산정": "X",
    "상담·자문 및 투자분석": "X",
    "직업윤리·독립성·전문가 판단": "F",
    "평가기준·국제기준과 평가조건": "F",
    "평가의 의의·기능과 제도": "F",
    "가치발생·형성요인과 가격원칙": "V",
    "부동산 권리와 가치의 배분": "V",
    "시장가치·시장가치 외 가치": "V",
    "최유효이용과 용도전환": "V",
    "부동산금융과 평가시장": "M",
    "시장규제와 부동산시장의 반응": "M",
    "시장변동·평가시차와 신뢰성": "M",
    "시장분석·수급 및 시장성": "M",
    "지역분석·인근지역과 동일수급권": "M",
    "가치추계이론과 감정평가 3방식": "D",
    "기타 방식(개발법·잔여법 등)": "D",
    "비교방식·공시지가기준법": "D",
    "수익방식과 환원율": "D",
    "시산가액 조정·검증": "D",
    "원가방식과 감가이론": "D",
    "감정평가 절차와 대상물건 확인": "R",
    "감정평가심사와 검토": "R",
    "자료수집·확인과 자료의 적격성": "R",
    "평가액 결정·보고서·심사": "R",
}


def theory_code(topic):
    if topic not in THEORY:
        raise ValueError(f"Unassigned theory topic: {topic}")
    return THEORY[topic]


# Practice retains independent decisions. Theory stores only context.
REVIEW = {
    P: """
PP:재개발구역공유지 CCCCC:환매권상실손해 AAA:합병토지와설비 ABAA:수익률통계와임차권
BAB:층별효용과시산조정 CCC:보상목적구분지상권 CCCC:토지와농업손실 PP:경매
PBP:투자정보와가격산정 PPBA:투자수익과임대권 AAA:생산라인 CC:영업손실
CCCC:미지급용지와도로 AAAA:오염토지 PPP:소송임료 BB:비교법
CBCCC:지역판정과지하사용보상 AAA:건물임대료 PAP:폐선해체와매각자문 BBB:가치검토
AAAA:기업특허영업권 CC:수용재결 PP:개발타당성 BBB:매매사례비교
AAA:인수합병영업권 PPP:담보제공 CCC:수용보상소송 CC:영업손실
BBBBB:방식별시산과조정 PPPPB:소송임료와적산법 CC:토지보상 CC:지장물
CCCCCC:토지지장물양봉보상 BBBBB:사례보정 AAAAB:장기임차권과복수평가 PP:명도소송권리금
BBBBBBB:방식조정과최유효이용 PPPP:가로주택정비 PPP:개발시기 CC:도로개설보상
CCCCC:수용토지와지장물 BBBB:평가액적정성과수익법 PPP:환지확정청산금정산여부 AAA:영업권초과수익
AAAP:공사중단부동산과투자지표 AAA:기업과영업권 CCC:환매권손해 PPP:분묘소재토지경매
PPPBB:정비사업법원감정과방식비교 PPPB:오염피해액과성실의무 AAA:과수원과과수 PPP:환지예정지지정전후
""",
    T: """
평가조건과처리 시산조정 평가검토 상가권리금
토지건물과경매및조건 목적별평가기준 권리가치 시장규제
기업가치배분 재무보고기준가치와수익비교방식 오염부동산 부동산금융
최유효이용과방식 시산조정 정비사업 영업권권리금
가격원리와방식 지역분석 가치개념 윤리
조성택지 가치비교 시장가치 가격공시
평가필요성 보상액산정질의 재개발종전자산과현금청산 평가조건
시장영향 절차와윤리 광평수토지 검토
지식재산권 환원과조정 손해액 초과토지와잉여토지
현금흐름 택지비기준가치와심사 담보평가독립성과심사 자료조사
감가 개별일괄평가 자문 가치형성
일단지와최유효이용및지가 평가목적별경제적가치판정 금융위험 시장규제
지역분석과표준지공시 시차와시장가치 가치결정 자료처리
""",
}


def check(ok, key):
    if not ok:
        raise ValueError(key)


def historical_area(subject, topic, minor):
    if subject == T:
        return NAMES[theory_code(minor)]
    groups = {
        P: {
            "B": "comparison income investigation reconcile mass review",
            "A": "buildings factory forest damage",
            "C": "comp-land",
            "P": "auction development-charge disclosure investment renewal security",
        },
    }
    lookup = {
        topic: code
        for code, topics in groups[subject].items()
        for topic in topics.split()
    }
    return NAMES[lookup[topic]]


def historical(subject, matrix):
    totals = [5, 4, 5, 6, 4, 4] if subject == P else [5, 5, 3, 4, 4, 4]
    for r, expected in enumerate(totals, 19):
        counts = Counter()
        for x in matrix:
            if int(x["round"]) == r and int(x["count"]):
                topic = x["minor_id"].split("-", 2)[2]
                counts[historical_area(subject, topic, x["minor"])] += int(x["count"])
        check(counts.total() == expected, (subject, r))
        for code in "BPAC" if subject == P else "FVMDRPAX":
            yield [subject, r, NAMES[code], counts[NAMES[code]]]


def build():
    theory = {}
    with (HERE.parent / "second-details/appraisal_theory.csv").open(
        encoding="utf8"
    ) as f:
        next(f)
        for row in csv.DictReader(f):
            check(row["id"] not in theory, row["id"])
            theory[row["id"]] = theory_code(row["topic"])
    early = []
    questions = {
        q["question_id"]: q
        for q in json.loads((DATA / "subq/inventory.json").read_bytes())["rows"]
    }
    parents, leaves, rounds = [], [], []
    for subject, decisions in REVIEW.items():
        items = decisions.split()
        check(len(items) == 52, subject)
        with (HERE.parent / "out" / f"2-{subject}-topic-matrix.csv").open(
            encoding="utf-8-sig"
        ) as f:
            matrix = list(csv.DictReader(f))
        early.extend(historical(subject, matrix))
        for r in range(25, 38):
            expected = Counter(
                {x["minor_id"]: int(x["count"]) for x in matrix if int(x["round"]) == r}
            )
            rows = json.loads((DATA / f"labels/final/{subject}/{r}.json").read_bytes())[
                "rows"
            ]
            check(
                Counter(x["primary"] for x in rows) == expected, (subject, r, "matrix")
            )
            main, sub, points = Counter(), Counter(), Counter()
            total = 0
            for i, row in enumerate(rows, 1):
                key = row["id"]
                check(key == f"{subject}/{r}/{i:02}", key)
                q = questions[key]
                source = (ROOT / "second" / (key + ".tex")).read_bytes()
                check(hashlib.sha256(source).hexdigest() == q["source_sha256"], key)
                nodes = [n for n in q["nodes"] if n["kind"] == "leaf"]
                item = items[(r - 25) * 4 + i - 1]
                if subject == T:
                    reason = item
                    codes = theory.pop(key) + "".join(
                        theory.pop(n["id"]) for n in nodes
                    )
                else:
                    codes, reason = item.split(":")
                check(set(codes) <= set("BPAC" if subject == P else "PAXFVMDR"), key)
                value = Decimal(q["question_points"])
                total += value
                main[codes[0]] += 1
                parents.append([key, row["primary"], NAMES[codes[0]], value, reason])
                known = 0
                for n, code in zip(nodes, codes[1:], strict=True):
                    sub[code] += 1
                    if n["points"] is not None:
                        score = Decimal(n["points"])
                        points[code] += score
                        known += score
                    leaves.append(
                        [
                            n["id"],
                            NAMES[code],
                            n["points"],
                            n["points_origin"],
                            reason,
                            json.dumps(n["demand_spans"]),
                        ]
                    )
                areas = {
                    n["id"]: code for n, code in zip(nodes, codes[1:], strict=True)
                }
                for _, children, score, _ in GROUP["groups"](q, source.decode()):
                    area = GROUP["common"](children, areas)
                    if area is not None:
                        points[area] += score
                    known += score
                check(known == value, key)
            check(total == 100 and main.total() == expected.total() == 4, r)
            for code in "BPAC" if subject == P else "FVMDRPAX":
                rounds.append(
                    [subject, r, NAMES[code], main[code], sub[code], points[code]]
                )
            rounds.append([subject, r, "미배분", 0, 0, total - points.total()])
    check(not theory, "unused theory decisions")
    return {
        "aggregate_only": (["subject", "round", "major", "parents"], early),
        "parents": (["id", "previous_primary", "major", "points", "basis"], parents),
        "leaves": (
            ["id", "major", "points", "origin", "context", "demand_spans"],
            leaves,
        ),
        "rounds": (
            [
                "subject",
                "round",
                "major",
                "parents",
                "leaves",
                "known_or_unallocated_points",
            ],
            rounds,
        ),
    }


if __name__ == "__main__":
    for name, (header, records) in build().items():
        with (HERE / (name + ".csv")).open("w", encoding="utf8", newline="") as f:
            f.write("# SPDX-License-Identifier: AGPL-3.0-only\n")
            csv.writer(f, lineterminator="\n").writerows([header, *records])
