# SPDX-License-Identifier: AGPL-3.0-only
import hashlib
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
import build_stats as b
import csv
import json
import os
import subprocess
import sys

_BUILD = None


def setUpModule():
    """build_stats.py is hash-pinned, so its default --source (../hf-exam) is kept; when that
    holds no build (kapa_exam does not track output-1st/2nd), build one from this commit."""
    global _BUILD
    if (b.SOURCE / "output-1st").is_dir() and (b.SOURCE / "output-2nd").is_dir():
        return
    # The 2nd-exam statistics cover rounds 19-37, whose 19-24 labels are private inputs.
    private = os.environ.get("KAPA_EXAM_PRIVATE_LABELS")
    if not private:
        raise unittest.SkipTest(
            "needs the private 2nd-exam round 19-24 label inputs: set KAPA_EXAM_PRIVATE_LABELS"
        )
    _BUILD = tempfile.TemporaryDirectory()
    out = Path(_BUILD.name)
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            str(b.SOURCE / "build_exam.py"),
            "--release",
            "v2",
            "--private-labels",
            private,
            "--out-1st",
            str(out / "output-1st"),
            "--out-2nd",
            str(out / "output-2nd"),
        ],
        check=True,
        capture_output=True,
    )
    b.SOURCE = out


def tearDownModule():
    if _BUILD is not None:
        _BUILD.cleanup()


class StatsTests(unittest.TestCase):
    def test_slope_and_standard_error(self):
        slope, se = b.slope_se([1, 2, 3, 4], [1, 2, 3, 4])
        self.assertAlmostEqual(slope, 1)
        self.assertAlmostEqual(se, 0)
        slope, se = b.slope_se([1, 2, 3], [1, 2, 2])
        self.assertAlmostEqual(slope, 0.5)
        self.assertAlmostEqual(se, 1 / (12**0.5))
        with self.assertRaises(ValueError):
            b.slope_se([1, 2], [1, 2])

    def test_real_data_and_zero_filling(self):
        rows, tax, _ = b.load(b.SOURCE, 1)
        rr, areas, area, leaf = b.subject_data(rows, tax, "real_estate")
        self.assertEqual(rr, list(range(27, 38)))
        self.assertTrue(any((a, r) not in area for a in areas for r in rr))
        self.assertTrue(
            all(
                sum(area.get((a, r), {}).get("count", 0) for a in areas) == 40
                for r in rr
            )
        )
        rows, tax, _ = b.load(b.SOURCE, 2)
        for subject in b.EXPECTED[2]:
            self.assertEqual(b.subject_data(rows, tax, subject)[0], list(range(19, 38)))

    def test_invalid_missing_round_and_corrupt_total(self):
        rows, tax, _ = b.load(b.SOURCE, 1)
        with self.assertRaises(ValueError):
            b.subject_data(
                [
                    r
                    for r in rows
                    if not (r["subject"] == "economics" and r["round"] == 19)
                ],
                tax,
                "economics",
            )
        rows = [dict(r) for r in rows]
        next(r for r in rows if r["subject"] == "economics" and r["leaf"] is None)[
            "count"
        ] += 1
        with self.assertRaises(ValueError):
            b.subject_data(rows, tax, "economics")

    def test_repeat_and_accessibility_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            x = Path(tmp) / "a"
            y = Path(tmp) / "b"
            b.build(b.SOURCE, x)
            b.build(b.SOURCE, y)
            one = {p.name: hashlib.sha256(p.read_bytes()).digest() for p in x.iterdir()}
            two = {p.name: hashlib.sha256(p.read_bytes()).digest() for p in y.iterdir()}
            self.assertEqual(one, two)
            self.assertEqual(len(one), 25)  # 16 SVG + REPORT.md + 8 topic-matrix CSV
            for p in x.glob("*.svg"):
                root = ET.parse(p).getroot()
                ns = "{http://www.w3.org/2000/svg}"
                self.assertEqual(root.attrib["role"], "img")
                self.assertIsNotNone(root.find(ns + "title"))
                self.assertIsNotNone(root.find(ns + "desc"))
            ns = "{http://www.w3.org/2000/svg}"
            cells = 0
            for p in x.glob("*-heatmap.svg"):
                children = list(ET.parse(p).getroot().find(ns + "g"))
                for idx, rect in enumerate(children):
                    if rect.tag != ns + "rect":
                        continue
                    value = children[idx + 1]
                    self.assertEqual(value.tag, ns + "text")
                    alpha = float(rect.attrib["fill-opacity"])
                    rgb = [(alpha * c + (1 - alpha) * 255) / 255 for c in (0, 114, 178)]
                    lin = [
                        v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
                        for v in rgb
                    ]
                    lum = sum(a * v for a, v in zip((0.2126, 0.7152, 0.0722), lin))
                    ratio = (
                        (lum + 0.05) / 0.05
                        if value.attrib["fill"] == "#000000"
                        else 1.05 / (lum + 0.05)
                    )
                    self.assertGreaterEqual(
                        ratio, 4.5, (p.name, rect.attrib, value.text)
                    )
                    cells += 1
            self.assertGreater(cells, 1000)
            for p in x.glob("*-areas.svg"):
                children = list(ET.parse(p).getroot().find(ns + "g"))
                for idx, line in enumerate(children):
                    if line.tag != ns + "line":
                        continue
                    label = children[idx - 1]
                    self.assertEqual(label.tag, ns + "text")
                    # Allow 16px per glyph for conservative 12px-font label width.
                    self.assertGreaterEqual(
                        float(line.attrib["x1"])
                        - (float(label.attrib["x"]) + 16 * len(label.text)),
                        45,
                        (p.name, label.text),
                    )
            report = (x / "REPORT.md").read_text(encoding="utf-8")
            self.assertIn("AGPL-3.0-only", report)
            self.assertIn("does not predict", report)

    def test_matrix_rows_grouped_by_major_in_taxonomy_order(self):
        rows, tax, _ = b.load(b.SOURCE, 1)
        area_rank, leaf_rank = b.load_order(tax)
        rr, areas, area, leaf = b.subject_data(rows, tax, "economics")
        mrows = b.matrix_rows(rr, leaf, tax, leaf_rank, area_rank)
        keys = [leaf_rank[leaf_id] for _, _, leaf_id, _, _ in mrows]
        self.assertEqual(
            keys, sorted(keys)
        )  # (대분류 order, 소분류 order) strictly ascending
        self.assertEqual(len(set(keys)), len(keys))
        majors = [ar for ar, *_ in mrows]
        self.assertEqual(
            [m for i, m in enumerate(majors) if i == 0 or m != majors[i - 1]],
            list(dict.fromkeys(majors)),
        )  # each major contiguous
        self.assertEqual(len(set(majors)), len(set(a for a, _ in area)))
        table = b.matrix_table(rr, mrows).split("\n")[2:]
        shown = [line.split(" | ")[0].lstrip("| ").strip() for line in table]
        self.assertEqual(
            sum(1 for x in shown if x), len(set(majors))
        )  # 대분류 shown once per group
        self.assertTrue(shown[0])
        order = json.loads(b.TAXONOMY.read_bytes())["subjects"]
        expect = [
            t["id"]
            for s in order
            if s["id"] == "economics"
            for a in s["areas"]
            for t in a["topics"]
            if t["id"] in {leaf_id for leaf_id, _ in leaf}
        ]
        self.assertEqual(
            [leaf_id for _, _, leaf_id, _, _ in mrows], expect
        )  # equals the versioned taxonomy's own order
        total = {leaf_id: sum(c) for _, _, leaf_id, _, c in mrows}
        self.assertEqual(
            total,
            {
                leaf_id: sum(v["count"] for (ll, _), v in leaf.items() if ll == leaf_id)
                for leaf_id, _ in leaf
            },
        )

    def test_order_fails_closed_on_wrong_release_or_config(self):
        rows, tax, _ = b.load(b.SOURCE, 1)
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "t.json"
            bad.write_bytes(b.TAXONOMY.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                b.load_order(tax, bad)
        broken = {k: dict(v) for k, v in tax.items()}
        next(iter(broken.values()))["label_ko"] += "x"
        with self.assertRaises(ValueError):
            b.load_order(broken)

    def test_published_surfaces_carry_major_column_and_group_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            x = Path(tmp) / "o"
            b.build(b.SOURCE, x)
            for p in x.glob("*-topic-matrix.csv"):
                with p.open(encoding="utf-8", newline="") as f:
                    data = list(csv.DictReader(f))
                self.assertTrue(
                    data
                    and all(
                        r["major"] and r["minor"] and r["major_id"] and r["minor_id"]
                        for r in data
                    )
                )
                keys = [(int(r["major_order"]), int(r["minor_order"])) for r in data]
                self.assertEqual(keys, sorted(keys))
            ns = "{http://www.w3.org/2000/svg}"
            for p in x.glob("*-heatmap.svg"):
                bold = [
                    t.text
                    for t in ET.parse(p).getroot().iter(ns + "text")
                    if t.attrib.get("font-weight") == "bold"
                ]
                self.assertTrue(
                    bold and len(bold) == len(set(bold)), p.name
                )  # one 대분류 header per group
            report = (x / "REPORT.md").read_text(encoding="utf-8")
            self.assertEqual(report.count("#### 대분류·소분류별 회차 문항 수"), 8)


if __name__ == "__main__":
    unittest.main()
