# SPDX-License-Identifier: AGPL-3.0-only
import tempfile
import unittest
from pathlib import Path

import export


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = export.bundle()

    def test_crosswalk_and_legacy_bytes(self):
        import csv
        import hashlib

        legacy = {
            "group_points.csv": "51ec39556f6f9eb09e0423bc542a07b07bd493eb1937cb9d8e50523d870051e1",
            "admin_topics.csv": "1ca7eecd72ecb919157ba3b06d074ae7df96f2258c0e0f8907784005e508938b",
            "categories.csv": "e328fce6d123e379f58bb6e4ebd2aedd70059e73563a29c48065367fdbac12f1",
            "first.csv": "52d2fc2e1b971b7dde77e2a6993a0f460072afb5a4e522179a9c133ed3841a90",
            "law.csv": "ce09f49d8672e70ddeca6cb7f79992a465bef4ff02801414e254b29d4739a153",
            "second_items.csv": "d58e2a41656398ab0b9532921c3f5df7f80be7d69ecca4b050b04bd746f9cb2b",
            "second_topics.csv": "60f580feddf1ace4db42f7518372e63047a2dacb48066972fba46e9bcbdd0784",
            "totals.csv": "f4625cf82596a8b6a1033c9c5f6e1f6a2030eb0b747b8aaac0bdd161a6b6ec4a",
            "valuation.csv": "62654a76819e33f09bb5bc410ca4e141553dcce51e32d30ef7963133bb7a153c",
        }
        lookup = export.crosswalk(export.HERE / "toc.csv")
        self.assertEqual(
            export.Counter(k[0] for k in lookup),
            {
                "accounting": 23,
                "civil_law": 46,
                "appraisal_practice": 50,
                "appraisal_law": 71,
                "compensation_law": 49,
            },
        )
        self.assertEqual(set(self.files), set(legacy) | {"manifest.json"})
        keys = set()
        for name, digest in legacy.items():
            data = self.files[name]
            if name in ("first.csv", "second_topics.csv"):
                header, *rows = csv.reader(data.decode().splitlines()[1:])
                self.assertEqual(header[-6:], export.TOC_FIELDS)
                for row in rows:
                    key = tuple(
                        row[header.index(k)] for k in ("subject", "major", "minor")
                    )
                    keys.add(key)
                    self.assertEqual(row[-6:], lookup.get(key, [""] * 6))
                data = export.encode([header[:-6], *(row[:-6] for row in rows)])
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, name)
        self.assertEqual(len(keys), 431)
        self.assertFalse(lookup.keys() - keys)

    def test_topic_level_basis_and_sections(self):
        lookup = export.crosswalk(export.HERE / "toc.csv")
        expected = {
            "필지·지목·경계·면적": "제1절 토지의 등록",
            "지적공부의 작성·관리": "제2절 지적공부",
            "축척변경·청산": "제3절 토지의 이동 신청 및 지적정리 등",
            "토지이동과 등록사항 정정": "제3절 토지의 이동 신청 및 지적정리 등",
            "기반시설 부담·개발밀도 관리": "제2절 개발행위에 따른 기반시설의 설치",
        }
        for (subject, major, topic), fields in lookup.items():
            self.assertNotRegex(fields[-1], r"[0-9]+회")
            if subject == "appraisal_law" and topic in expected:
                self.assertEqual(fields[3], expected.pop(topic))
        self.assertFalse(expected)

    def test_invalid_crosswalk(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "duplicate.csv"
            row = ["a"] * 9
            path.write_bytes(
                export.encode([export.TOC_KEY + export.TOC_FIELDS, row, row])
            )
            with self.assertRaisesRegex(ValueError, "duplicate topic"):
                export.crosswalk(path)
        with self.assertRaisesRegex(ValueError, "unmatched topic"):
            export.append_crosswalk(self.files.copy(), {("x", "x", "x"): [""] * 6})

    def test_second_details(self):
        import csv

        def read(name):
            return list(csv.DictReader(self.files[name].decode().splitlines()[1:]))

        items = read("second_items.csv")
        topics_by_id = {r["id"]: r["minor"] for r in items}
        self.assertIn("증감소송", topics_by_id["compensation_law/26/01#q2"])
        self.assertIn("행정심판", topics_by_id["compensation_law/33/02#q2"])
        self.assertEqual(len({r["id"] for r in items}), len(items))
        self.assertTrue(
            all(
                25 <= int(r["round"]) <= 37 and r["minor"] and r["detail"]
                for r in items
            )
        )
        self.assertEqual(
            export.Counter(r["unit"] for r in items),
            {"questions": 156, "subquestions": 323},
        )
        self.assertEqual(sum(int(r["points"] or 0) for r in items), 3890)
        self.assertTrue(all(not r["points"] for r in items if r["unit"] == "questions"))
        topics = read("second_topics.csv")
        (group,) = read("group_points.csv")
        self.assertEqual(
            (
                group["group_id"],
                group["source_line"],
                group["allocation"],
                group["points"],
            ),
            ("appraisal_practice/33/02#q3", "24", "topic", "10"),
        )
        children = group["child_ids"].split("|")
        self.assertEqual([r["points"] for r in items if r["id"] in children], ["", ""])
        (row,) = [
            r
            for r in topics
            if all(r[k] == group[k] for k in ("subject", "round", "major", "minor"))
        ]
        self.assertEqual((row["subquestions"], row["known_points"]), ("3", "20"))
        self.assertTrue(
            all(int(r["questions"]) or int(r["subquestions"] or 0) for r in topics)
        )
        self.assertEqual(sum(int(r["questions"]) for r in topics), 229)
        self.assertEqual(sum(int(r["subquestions"] or 0) for r in topics), 323)
        self.assertTrue(
            all(
                not r["subquestions"] and not r["known_points"]
                for r in topics
                if int(r["round"]) < 25
            )
        )
        self.assertEqual(sum(int(r["known_points"] or 0) for r in topics), 3900)

    def test_lock(self):
        self.assertEqual(
            self.files["manifest.json"],
            (export.HERE / "expected.txt")
            .read_bytes()
            .removeprefix(export.HEADER.encode()),
        )

    def test_scope_and_totals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, data in self.files.items():
                (root / name).write_bytes(data)
            export.verify(root, self.files)
            for name in ("categories.csv", "totals.csv"):
                counts = export.Counter()
                for row in export.rows(root / name):
                    counts[row["subject"], row["metric"]] += int(row["total"])
                self.assertEqual(counts["compensation_law", "questions"], 72)
                self.assertEqual(counts["compensation_law", "subquestions"], 127)
                self.assertEqual(counts["appraisal_law", "questions"], 760)
                self.assertEqual(counts["appraisal_practice", "unallocated_points"], 0)
                self.assertEqual(counts["compensation_law", "known_points"], 1300)
                self.assertEqual(counts["compensation_law", "unallocated_points"], 0)
                self.assertEqual(
                    sum(n for (_, m), n in counts.items() if m == "known_points"), 3900
                )
            for row in export.rows(root / "valuation.csv"):
                if int(row["round"]) < 25:
                    self.assertFalse(
                        row["subquestions"]
                        or row["known_points"]
                        or row["unallocated_points"]
                    )
            extra = root / "evidence.csv"
            extra.touch()
            with self.assertRaises(ValueError):
                export.verify(root, self.files)
            extra.unlink()
            for name, data in self.files.items():
                (root / name).write_bytes(data + b"x")
                with self.assertRaises(ValueError):
                    export.verify(root, self.files)
                (root / name).write_bytes(data)

    def test_law_points(self):
        import csv
        import io

        table = csv.DictReader(
            io.StringIO(self.files["law.csv"].decode().split("\n", 1)[1])
        )
        known = export.Counter()
        pending = {}
        for row in table:
            r = int(row["round"])
            if r < 25 or row["law"] == "기타·대응 보류":
                self.assertFalse(row["known_points"] or row["unallocated_points"])
            elif row["law"] == "혼합미배분":
                self.assertFalse(
                    row["known_points"] or row["questions"] or row["subquestions"]
                )
                pending[r] = int(row["unallocated_points"])
            else:
                self.assertFalse(row["unallocated_points"])
                known[r] += int(row["known_points"])
        self.assertEqual(pending, {r: 0 for r in range(25, 38)})
        self.assertEqual(known, {r: 100 - n for r, n in pending.items()})


class AdminTopics(unittest.TestCase):
    def test_reference_and_counts(self):
        import csv

        files = export.bundle()

        def read(name):
            return list(csv.DictReader(files[name].decode().splitlines()[1:]))

        topics = read("admin_topics.csv")
        self.assertEqual(list(topics[0]), ["law", "category", "topic", "criterion"])
        self.assertEqual(len(topics), 18)
        self.assertEqual(
            {r["topic"] for r in topics if r["law"] == "행정기본법"},
            set(
                "신뢰보호/평등의 원칙/권한남용금지 원칙/법치행정/비례/성실의무/부당결부금지".split(
                    "/"
                )
            ),
        )
        for label, q, s in [
            ("행정법 일반", "000101", "002201"),
            ("기타·대응 보류", "000000", "000000"),
        ]:
            rows = [
                r
                for r in read("law.csv")
                if r["law"] == label and int(r["round"]) <= 24
            ]
            self.assertEqual("".join(r["questions"] for r in rows), q)
            self.assertEqual("".join(r["subquestions"] for r in rows), s)
