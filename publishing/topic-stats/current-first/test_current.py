# SPDX-License-Identifier: AGPL-3.0-only
import runpy
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
stats = runpy.run_path(str(HERE / "build.py"))


class CurrentFirst(unittest.TestCase):
    def test_replay(self):
        for name, data in stats["build"]().items():
            self.assertEqual(data.encode(), (HERE / name).read_bytes())
            if name == "law-evidence.csv":
                # original 열은 출제 당시 분류를 보존한다.
                data = "\n".join(row["current"] for row in stats["read"](HERE / name))
            for token in ("구법", "historical", "appraisal-law-old-"):
                self.assertNotIn(token, data)

    def test_rounds(self):
        rows = stats["read"](HERE / "1-appraisal_law-topic-matrix.csv")
        for i, r in enumerate(range(19, 38)):
            counts = [0] * 13
            for row in rows:
                if int(row["round"]) == r:
                    counts[int(row["major_order"])] += int(row["count"])
            self.assertEqual(sum(counts), 40)
            self.assertEqual(counts[7], {22: 4, 26: 5}.get(r, 3))
            self.assertEqual(counts[8], 5 if r < 26 and r != 22 else 3)
            self.assertEqual(counts[10], ([2, 4, 3, 2, 3, 1, 1, 2, 2] + [0] * 10)[i])
            if r <= 26:
                self.assertEqual(counts[3], 4)

    def test_boundaries(self):
        issues = {q["seq"]: q["topic"] for q in stats["read"](HERE / "issues.csv")}
        self.assertEqual(issues["19/17"], "individual-land")
        self.assertEqual(issues["19/39"], "registration-types")
        self.assertEqual(issues["22/19"], "compensation-litigation")
        self.assertEqual(issues["26/21"], "method")
        self.assertEqual(issues["28/40"], "street-renewal")

    def test_law_evidence(self):
        from collections import Counter

        rows = stats["read"](HERE / "law-evidence.csv")
        ids = {row["id"]: row for row in rows}
        self.assertEqual(len(rows), len(ids))
        self.assertEqual(
            Counter(row["law"] for row in rows if row["law"]),
            {
                "부동산 실권리자명의 등기에 관한 법률": 13,
                "집합건물의 소유 및 관리에 관한 법률": 6,
                "가등기담보 등에 관한 법률": 5,
                "빈집 및 소규모주택 정비에 관한 특례법": 2,
                "도시 및 주거환경정비법": 42,
            },
        )
        for seq in ("21/35", "30/33"):
            self.assertEqual(
                ids["civil_law/" + seq]["current"], "civil-law-title-trust"
            )
        for seq in ("25/27", "31/31", "36/09", "34/21"):
            self.assertEqual(ids["civil_law/" + seq]["law"], "")
        for seq in ("19/38", "24/40", "27/37"):
            self.assertNotIn("civil_law/" + seq, ids)

    def test_reject_changed_sources(self):
        from unittest.mock import patch

        with patch.dict(stats["AUDIT"], civil_law="invalid"):
            with self.assertRaisesRegex(ValueError, "review changed sources"):
                stats["build"]()

    def test_current_names(self):
        rows = stats["read"](HERE / "1-civil_law-topic-matrix.csv")
        self.assertEqual(
            {r["minor"] for r in rows if r["major"] == "민사특별법"},
            {
                "부동산실명법상 명의신탁",
                "집합건물법상 구분소유",
                "가등기담보법상 담보권과 실행",
            },
        )
        rows = stats["read"](HERE / "1-appraisal_law-topic-matrix.csv")
        self.assertEqual(
            sum(
                int(r["count"])
                for r in rows
                if r["major"] == "도시정비법/소규모주택정비법"
            ),
            44,
        )
