# SPDX-License-Identifier: AGPL-3.0-only
import csv
from collections import Counter
from decimal import Decimal
import unittest
from unittest.mock import patch

import build


class Statistics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = build.build()

    def test_theory_topic_areas(self):
        expected = {
            "가격공시제도·표준지 평가기준": "목적별",
            "가치발생·형성요인과 가격원칙": "가치이론",
            "가치추계이론과 감정평가 3방식": "감정평가방식",
            "감정평가 절차와 대상물건 확인": "감정평가절차·보고",
            "감정평가심사와 검토": "감정평가절차·보고",
            "광평수 토지 평가": "유형별",
            "기업가치 평가": "유형별",
            "기타 방식(개발법·잔여법 등)": "감정평가방식",
            "담보·보상·경매·정비·재무보고의 평가목적": "목적별",
            "대량평가·회귀분석과 자동산정": "응용",
            "부동산 권리와 가치의 배분": "가치이론",
            "부동산금융과 평가시장": "시장·지역·개별분석",
            "분양가상한제와 평가사의 역할": "목적별",
            "비교방식·공시지가기준법": "감정평가방식",
            "상담·자문 및 투자분석": "응용",
            "손해액 평가이론": "목적별",
            "수익방식과 환원율": "감정평가방식",
            "시산가액 조정·검증": "감정평가방식",
            "시장가치·시장가치 외 가치": "가치이론",
            "시장규제와 부동산시장의 반응": "시장·지역·개별분석",
            "시장변동·평가시차와 신뢰성": "시장·지역·개별분석",
            "시장분석·수급 및 시장성": "시장·지역·개별분석",
            "영업권·상가권리금 평가": "유형별",
            "원가방식과 감가이론": "감정평가방식",
            "자료수집·확인과 자료의 적격성": "감정평가절차·보고",
            "재무보고와 공정가치 평가": "목적별",
            "정비사업의 종전·종후자산 평가": "목적별",
            "주식·유가증권 평가이론": "유형별",
            "지식재산권 평가": "유형별",
            "지역분석·인근지역과 동일수급권": "시장·지역·개별분석",
            "직업윤리·독립성·전문가 판단": "감정평가의 기초·기능",
            "초과토지·잉여토지 평가": "유형별",
            "최유효이용과 용도전환": "가치이론",
            "택지 평가와 개발법": "유형별",
            "토지·건물·복합부동산 평가논리": "유형별",
            "토지·건물의 평가단위와 일단지": "유형별",
            "평가기준·국제기준과 평가조건": "감정평가의 기초·기능",
            "평가액 결정·보고서·심사": "감정평가절차·보고",
            "평가의 의의·기능과 제도": "감정평가의 기초·기능",
            "환경오염 부동산 평가": "유형별",
        }
        areas = {
            row[0]: row[col]
            for table, col in (("parents", 2), ("leaves", 1))
            for row in self.data[table][1]
            if row[0].startswith(build.T + "/")
        }
        seen = set()
        with (build.HERE.parent / "second-details/appraisal_theory.csv").open(
            encoding="utf8"
        ) as f:
            next(f)
            for row in csv.DictReader(f):
                self.assertEqual(
                    areas.pop(row["id"]), expected[row["topic"]], row["id"]
                )
                seen.add(row["topic"])
        self.assertFalse(areas)
        with (build.HERE.parent / "out/2-appraisal_theory-topic-matrix.csv").open(
            encoding="utf8"
        ) as f:
            for row in csv.DictReader(f):
                if int(row["round"]) < 25 and int(row["count"]):
                    code = row["minor_id"].split("-", 2)[2]
                    self.assertEqual(
                        build.historical_area(build.T, code, row["minor"]),
                        expected[row["minor"]],
                    )
                    seen.add(row["minor"])
        self.assertEqual(seen, set(expected))

    def test_unassigned_theory_topic(self):
        with self.assertRaisesRegex(ValueError, "신규 주제"):
            build.theory_code("신규 주제")

    def test_reproduce(self):
        for name, (header, rows) in self.data.items():
            with (build.HERE / (name + ".csv")).open(encoding="utf8") as f:
                self.assertEqual(
                    next(f).strip(), "# SPDX-License-Identifier: AGPL-3.0-only"
                )
                self.assertEqual(
                    list(csv.reader(f)),
                    [header]
                    + [[str(x) if x is not None else "" for x in row] for row in rows],
                )

    def test_units(self):
        for name, size in (("parents", 104), ("leaves", 230)):
            ids = [x[0] for x in self.data[name][1]]
            self.assertEqual(len(ids), size)
            self.assertEqual(len(set(ids)), size)
            self.assertTrue(all(25 <= int(k.split("/")[1]) <= 37 for k in ids))
        self.assertEqual(sum(x[-1] for x in self.data["aggregate_only"][1]), 53)
        self.assertEqual(
            sum(
                x[-1]
                for x in self.data["aggregate_only"][1]
                if tuple(x[:3]) == ("appraisal_practice", 22, "유형별")
            ),
            1,
        )

    def test_group_points(self):
        import json

        questions = json.loads((build.DATA / "subq/inventory.json").read_bytes())[
            "rows"
        ]

        def evidence(key):
            q = next(q for q in questions if q["question_id"] == key)
            text = (build.ROOT / "second" / (key + ".tex")).read_text("utf8")
            return build.GROUP["groups"](q, text)

        self.assertEqual(evidence("appraisal_practice/25/04"), [])
        self.assertEqual(evidence("appraisal_practice/26/03"), [])
        key = "appraisal_practice/33/02#q3"
        self.assertEqual(
            evidence("appraisal_practice/33/02"),
            [(key, {key + ".1", key + ".2"}, 10, 24)],
        )
        for second, expected in [
            (("A", "x"), ("topic", "A", "x")),
            (("A", "y"), ("area", "A", "")),
            (("B", "x"), ("unallocated", "", "")),
        ]:
            labels = {"1": ("A", "x"), "2": second}
            self.assertEqual(build.GROUP["allocation"](set(labels), labels), expected)

    def test_rounds(self):
        for subject in (build.P, build.T):
            for r in range(25, 38):
                prefix = f"{subject}/{r}/"
                rows = [x for x in self.data["rounds"][1] if x[:2] == [subject, r]]
                parents = Counter(
                    x[2] for x in self.data["parents"][1] if x[0].startswith(prefix)
                )
                leaves = Counter(
                    x[1] for x in self.data["leaves"][1] if x[0].startswith(prefix)
                )
                self.assertEqual(Counter({x[2]: x[3] for x in rows}), parents)
                self.assertEqual(Counter({x[2]: x[4] for x in rows}), leaves)
                self.assertEqual(sum(x[5] for x in rows), Decimal(100))
                self.assertEqual(rows[-1][-1], 0)

    def test_repurchase_right(self):
        parents = {r[0]: r[2] for r in self.data["parents"][1]}
        for key, count in (
            ("appraisal_practice/25/02", 4),
            ("appraisal_practice/36/03", 2),
        ):
            self.assertEqual(parents[key], "보상평가")
            self.assertEqual(
                {
                    r[0]: r[1]
                    for r in self.data["leaves"][1]
                    if r[0].startswith(key + "#")
                },
                {f"{key}#q{i}": "보상평가" for i in range(1, count + 1)},
            )

    def test_public_topics(self):
        areas = {r[0]: r[2] for r in self.data["parents"][1]}
        areas.update({r[0]: r[1] for r in self.data["leaves"][1]})
        expected = {
            "appraisal_practice/25/01": "정비사업평가",
            "appraisal_practice/34/02": "정비사업평가",
            "appraisal_practice/35/03": "환지와 청산금",
            "appraisal_practice/37/04": "환지와 청산금",
            "appraisal_theory/28/03": "정비사업의 종전·종후자산 평가",
            "appraisal_theory/31/03": "정비사업의 종전·종후자산 평가",
        }
        for subject in (build.P, build.T):
            path = build.HERE.parent / "second-details" / (subject + ".csv")
            with path.open(encoding="utf8") as stream:
                next(stream)
                rows = list(csv.DictReader(stream))
            self.assertCountEqual(
                [r["id"] for r in rows],
                [k for k in areas if k.startswith(subject + "/")],
            )
            assigned = {}
            for row in rows:
                key, topic = row["id"], row["topic"]
                parent = key.split("#")[0]
                self.assertEqual(
                    assigned.setdefault(topic, areas[key]), areas[key], key
                )
                if parent in expected or topic in expected.values():
                    self.assertEqual(topic, expected[parent], key)
                    self.assertEqual(areas[key], "목적별")
                if topic == "환지와 청산금":
                    stage = (
                        "환지확정처분조서"
                        if parent.endswith("/35/03")
                        else "환지예정지"
                    )
                    self.assertIn(stage, row["detail"])
                if "청산금" in row["detail"]:
                    self.assertIn(
                        parent, {"appraisal_practice/35/03", "appraisal_practice/37/04"}
                    )
                if key == "appraisal_practice/37/01":
                    self.assertEqual(topic, "소송평가")

    def test_decisions(self):
        parents = {x[0]: x[2] for x in self.data["parents"][1]}
        self.assertEqual(parents["appraisal_practice/35/01"], "보상평가")
        self.assertEqual(parents["appraisal_theory/26/01"], "유형별")
        self.assertEqual(parents["appraisal_theory/26/02"], "목적별")
        with patch.dict(
            build.REVIEW, {build.P: build.REVIEW[build.P].replace("PP:", "P:", 1)}
        ):
            with self.assertRaises(ValueError):
                build.build()
