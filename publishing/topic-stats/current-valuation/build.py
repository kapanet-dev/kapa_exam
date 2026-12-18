# SPDX-License-Identifier: AGPL-3.0-only
"""Reviewed parent and leaf decisions, in frozen inventory order."""
from collections import Counter
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "exam-topics"
ROOT = DATA.parents[1]
P = "appraisal_practice"
T = "appraisal_theory"
NAMES = dict(B="기초", P="목적별", A="유형별", C="보상평가", X="응용",
             F="감정평가의 기초·기능", V="가치이론", M="시장·지역·개별분석",
             D="감정평가방식", R="감정평가절차·보고")
# Each entry: independent parent decision followed by one decision per demand.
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
CCCCC:수용토지와지장물 BBBB:평가액적정성과수익법 PPP:환지청산 AAA:영업권초과수익
AAAP:공사중단부동산과투자지표 AAA:기업과영업권 CCC:환매권손해 PPP:분묘소재토지경매
PPPBB:정비사업법원감정과방식비교 PPPB:오염피해액과성실의무 AAA:과수원과과수 PPP:환지예정지
""",
    T: """
FFFF:평가조건과처리 DDD:시산조정 RR:평가검토 AA:상가권리금
AAAPF:토지건물과경매및조건 PPP:목적별평가기준 VV:권리가치 MM:시장규제
AAAA:기업가치배분 DPDD:재무보고기준가치와수익비교방식 AAA:오염부동산 MM:부동산금융
VVVD:최유효이용과방식 DDDD:시산조정 PPP:정비사업 AA:영업권권리금
VVVD:가격원리와방식 MMM:지역분석 VVV:가치개념 FF:윤리
AAAA:조성택지 VVVD:가치비교 VV:시장가치 PP:가격공시
FFF:평가필요성 PPP:보상액산정질의 PPP:재개발보상 FF:평가조건
MMMM:시장영향 FRF:절차와윤리 AAA:광평수토지 RR:검토
AAAA:지식재산권 DDD:환원과조정 PPP:손해액 AA:초과토지와잉여토지
DDDD:현금흐름 PPR:택지비기준가치와심사 PFR:담보평가독립성과심사 RR:자료조사
DDDD:감가 AAAA:개별일괄평가 XXX:자문 VV:가치형성
AAVM:일단지와최유효이용및지가 PPP:재개발보상 MMM:금융위험 MM:시장규제
MMP:지역분석과표준지공시 MMV:시차와시장가치 VVV:가치결정 RR:자료처리
"""
}


def check(ok, key):
    if not ok:
        raise ValueError(key)


def historical_area(subject, topic):
    groups = {
        P: {"B": "comparison income investigation reconcile mass review",
            "A": "buildings factory forest damage", "C": "comp-land",
            "P": "auction development-charge disclosure investment renewal security"},
        T: {"X": "advisory statistics", "A": "asset securities",
            "D": "comparison income", "R": "data", "V": "formation highest types",
            "M": "market-analysis market-finance",
            "P": "disclosure presale-price-cap purpose-app"},
    }
    lookup = {topic: code for code, topics in groups[subject].items() for topic in topics.split()}
    return NAMES[lookup[topic]]


def historical(subject, matrix):
    totals = [5, 4, 5, 6, 4, 4] if subject == P else [5, 5, 3, 4, 4, 4]
    for r, expected in enumerate(totals, 19):
        counts = Counter()
        for x in matrix:
            if int(x["round"]) == r and int(x["count"]):
                topic = x["minor_id"].split("-", 2)[2]
                counts[historical_area(subject, topic)] += int(x["count"])
        check(counts.total() == expected, (subject, r))
        for code in ("BPAC" if subject == P else "FVMDRPAX"):
            yield [subject, r, NAMES[code], counts[NAMES[code]]]


def build():
    early = []
    questions = {q["question_id"]: q for q in
                 json.loads((DATA / "subq/inventory.json").read_bytes())["rows"]}
    parents, leaves, rounds = [], [], []
    for subject, decisions in REVIEW.items():
        items = decisions.split()
        check(len(items) == 52, subject)
        with (HERE.parent / "out" / f"2-{subject}-topic-matrix.csv").open(encoding="utf-8-sig") as f:
            matrix = list(csv.DictReader(f))
        early.extend(historical(subject, matrix))
        for r in range(25, 38):
            expected = Counter({x["minor_id"]: int(x["count"]) for x in matrix if int(x["round"]) == r})
            rows = json.loads((DATA / f"labels/final/{subject}/{r}.json").read_bytes())["rows"]
            check(Counter(x["primary"] for x in rows) == expected, (subject, r, "matrix"))
            main, sub, points = Counter(), Counter(), Counter()
            total = missing = 0
            for i, row in enumerate(rows, 1):
                key = row["id"]
                check(key == f"{subject}/{r}/{i:02}", key)
                q = questions[key]
                source = (ROOT / "second" / (key + ".tex")).read_bytes()
                check(hashlib.sha256(source).hexdigest() == q["source_sha256"], key)
                codes, reason = items[(r-25)*4+i-1].split(":")
                nodes = [n for n in q["nodes"] if n["kind"] == "leaf"]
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
                    else:
                        missing += 1
                    leaves.append([n["id"], NAMES[code], n["points"], n["points_origin"],
                                   reason, json.dumps(n["demand_spans"])])
                check(known == value or (key == "appraisal_practice/33/02" and value-known == 10), key)
            check(total == 100 and main.total() == expected.total() == 4, r)
            for code in ("BPAC" if subject == P else "FVMDRPAX"):
                rounds.append([subject, r, NAMES[code], main[code], sub[code], points[code]])
            rounds.append([subject, r, "미배분", 0, 0, total-points.total()])
            check(missing == (2 if subject == P and r == 33 else 0), r)
    return {
        "aggregate_only": (["subject","round","major","parents"], early),
        "parents": (["id","previous_primary","major","points","basis"], parents),
        "leaves": (["id","major","points","origin","context","demand_spans"], leaves),
        "rounds": (["subject","round","major","parents","leaves","known_or_unallocated_points"], rounds),
    }


if __name__ == "__main__":
    for name, (header, records) in build().items():
        with (HERE / (name + ".csv")).open("w", encoding="utf8", newline="") as f:
            f.write("# SPDX-License-Identifier: AGPL-3.0-only\n")
            csv.writer(f, lineterminator="\n").writerows([header, *records])
