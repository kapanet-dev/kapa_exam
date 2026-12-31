# SPDX-License-Identifier: AGPL-3.0-only
import csv
import io
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "publishing/hf-exam/current_stats.py"
spec = importlib.util.spec_from_file_location("current_stats", SCRIPT)
stats = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stats)


class CurrentStats(unittest.TestCase):
    def test_lock(self):
        lock = ROOT / "publishing/topic-stats/current-export/expected.txt"
        self.assertEqual(
            stats.digest(lock.read_bytes().split(b"\n", 1)[1]), stats.MANIFEST
        )

    def test_readme_inventory(self):
        lock = ROOT / "publishing/topic-stats/current-export/expected.txt"
        files = json.loads(lock.read_bytes().split(b"\n", 1)[1])["sha256"]
        doc = (ROOT / "README.md").read_text(encoding="utf8")
        self.assertIn(f"CSV {len(files)}개와 `manifest.json`", doc)
        for name in (
            "first.csv",
            "second_items.csv",
            "second_topics.csv",
            "group_points.csv",
        ):
            self.assertIn(name, files)
            self.assertIn(f"`{name}`", doc)

    def test_pinned_revisions(self):
        export = "publishing/topic-stats/current-export"
        lock = (ROOT / export / "expected.txt").read_bytes().split(b"\n", 1)[1]
        source = json.loads(lock)["source_commit"]
        inputs = [
            f"publishing/topic-stats/{area}/*.csv"
            for area in (
                "current-first",
                "current-law",
                "current-valuation",
                "second-details",
                "out",
            )
        ]
        inputs.extend(
            [
                f"{export}/toc.csv",
                "publishing/topic-stats/group_points.py",
                "publishing/exam-topics/subq/inventory.json",
            ]
        )
        inputs.extend(
            f"publishing/topic-stats/{area}/build.py"
            for area in ("current-first", "current-law", "current-valuation")
        )
        for role, sha in (("source", source), ("generator", stats.GENERATOR)):
            with self.subTest(role=role):
                self.assertRegex(sha, r"^[0-9a-f]{40}\Z")
                # Squashed PR commits may be absent even in a full checkout.
                if os.getenv("GITHUB_ACTIONS") == "true":
                    subprocess.run(
                        [
                            "git",
                            "fetch",
                            "--no-tags",
                            "https://github.com/kapanet-dev/kapa_exam.git",
                            sha,
                        ],
                        cwd=ROOT,
                        check=True,
                    )
                paths = inputs.copy()
                if role == "generator":
                    paths.extend([f"{export}/export.py", f"{export}/expected.txt"])
                subprocess.run(
                    ["git", "diff", "--exit-code", "--name-only", sha, "--", *paths],
                    cwd=ROOT,
                    check=True,
                )

    def test_cards(self):
        export = ROOT / "publishing/topic-stats/current-export/export.py"
        with TemporaryDirectory() as tmp:
            current = Path(tmp) / "current"
            subprocess.run(
                [sys.executable, "-I", "-B", export, "--build", current], check=True
            )
            common = stats.pinned(current, "manifest.json", stats.MANIFEST)
        for number, exam in enumerate(stats.BASES, 1):
            original = (
                SCRIPT.parent / f"release-v3/dataset_card_{number}.md"
            ).read_bytes()
            text = stats.card(original, exam, "source", common).decode()
            counts = {"original": 1234, "taxonomy": 2, "topic_stats": 3}
            if number == 1:
                counts.update(revised=1234, evaluation_history=1234)
            guided = stats.table_guide(original.decode(), exam, counts)
            merged = stats.card(guided.encode(), exam, "source", common).decode()
            self.assertEqual(merged.count("train 행 수"), 1)
            for key, count in counts.items():
                self.assertEqual(merged.count(f"| {key} | {count:,} |"), 1)
            self.assertNotIn("| topic_stats_full |", merged)
            if number == 2:
                self.assertNotIn("| evaluation_history |", merged)
            self.assertIn("@<HF_COMMIT_SHA>/data/original/", merged)
            self.assertIn(f"/resolve/{stats.EXAMPLE_REVISIONS[exam]}/", merged)
            for name, data in common.items():
                if name.endswith(".csv"):
                    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
                    self.assertEqual(merged.count(f"| {name} | {len(rows) - 2:,} |"), 1)
            with self.assertRaises(ValueError):
                stats.table_guide(original.decode(), exam, {"unknown": 1})
            for line_no, line in enumerate(text.splitlines(), 1):
                self.assertNotIn("~", line, f"{exam}:{line_no} {line}")
            for span in (
                "제19회부터 제37회까지",
                "제25회부터 제37회까지",
                "제19회부터 제24회까지",
                "제27회부터 제37회까지",
            ):
                self.assertIn(span, text)
            for stale in (
                "구법",
                ".svg",
                "stats/REPORT",
                "주제 분류와 회차별 통계",
                "Topic statistics",
                "0.1.1",
            ):
                self.assertNotIn(stale, text)
            self.assertIn(
                f"/tree/{stats.GENERATOR}/publishing/topic-stats/current-export", text
            )
            self.assertIn("## 불러오기", text)
            self.assertIn("v3/README.md", text)
            self.assertNotIn("## HF에서 표 선택하기".encode(), original)
            self.assertEqual(text.count("## HF에서 표 선택하기"), 1)
            self.assertIn(stats.HF_SUBSET_GUIDE + "\n\n## 불러오기", text)
            for phrase in (
                "subset(config)",
                "단일 split",
                "같은 커밋",
                "출제 예측값이 아닙니다",
            ):
                self.assertIn(phrase, text)
            self.assertEqual(text.count("| 영역 |"), 5 if number == 1 else 3)
            if number == 1:
                self.assertIn("| 국토의 계획 및 이용에 관한 법률 | 251 |", text)
                self.assertNotIn("혼합미배분", text)
            else:
                self.assertIn("| 기초 | 17 | 32 | 289 |  |", text)
                self.assertNotIn("| 혼합미배분 |", text)
                self.assertNotIn("| 미배분 |", text)
                self.assertIn("확인 3,900점, 미배분 0점", text)
                self.assertIn("| 행정법 일반 | 5 | 9 | 75 |  |", text)
                self.assertNotIn("재무회계", text)

    def test_empty_area_rows(self):
        categories = ["# SPDX", "subject,category,metric,total"]
        for name in stats.SUBJECTS["2nd"]:
            categories.extend(
                [
                    f"{name},empty,questions,",
                    f"{name},zero,questions,0",
                    f"{name},keep,questions,0",
                    f"{name},keep,unallocated_points,5",
                ]
            )
        text = stats.area_tables(
            {
                "categories.csv": "\n".join(categories).encode(),
                "first.csv": b"# SPDX\nsubject,major_id,major",
            },
            "2nd",
        )
        self.assertNotIn("| empty |", text)
        self.assertNotIn("| zero |", text)
        self.assertEqual(text.count("| keep | 0 |  |  | 5 |"), 3)

    def test_closed_tree(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {"manifest.json": b"{}"}
            path = root / "manifest.json"
            path.write_bytes(b"{}")
            stats.verify(root, files)
            with self.assertRaises(ValueError):
                stats.pinned(root, path.name, stats.MANIFEST)
            (root / ".extra").mkdir()
            with self.assertRaises(ValueError):
                stats.verify(root, files)

    @unittest.skipUnless(
        os.getenv("EXAM_V3") and os.getenv("EXAM_CURRENT"), "external release inputs"
    )
    def test_pair(self):
        from datasets import load_dataset

        base, current = Path(os.environ["EXAM_V3"]), Path(os.environ["EXAM_CURRENT"])
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "pair"
            for mode in ("--build", "--verify"):
                subprocess.run(
                    [sys.executable, "-I", "-B", SCRIPT, base, current, mode, root],
                    check=True,
                )
            for exam in stats.BASES:
                folder = root / ("output-" + exam)
                old = base / folder.name
                card = (folder / "README.md").read_bytes()
                self.assertEqual(
                    card.split(b"\n---\n")[0],
                    (old / "README.md").read_bytes().split(b"\n---\n")[0],
                )
                self.assertLess(
                    card.index("최신 분류".encode()), card.index("대상과 용도".encode())
                )
                self.assertNotIn(b".svg", card)
                self.assertEqual(
                    (folder / "v3/README.md").read_bytes(),
                    (old / "README.md").read_bytes(),
                )
                for item in current.iterdir():
                    self.assertIn(
                        f"kapa-exam-{exam}/resolve/main/stats/current/{item.name}".encode(),
                        card,
                    )
                    self.assertEqual(
                        (folder / "stats/current" / item.name).read_bytes(),
                        item.read_bytes(),
                    )
                meta = json.loads((folder / "provenance.json").read_bytes())
                for name, count in meta["counts"].items():
                    data = load_dataset(str(folder), name=name, split="train")
                    self.assertEqual(len(data), count)
                self.assertEqual(
                    load_dataset(str(folder), split="train").config_name, "original"
                )
            files = stats.assemble(base, current)
            for rel in (
                "README.md",
                "stats/current/manifest.json",
                "stats/current/law.csv",
                "stats/current/admin_topics.csv",
                "provenance.json",
                "data/original/train.parquet",
            ):
                path = folder / rel
                raw = path.read_bytes()
                path.write_bytes(raw + b" ")
                with self.assertRaises(ValueError):
                    stats.verify(root, files)
                path.write_bytes(raw)
            path.unlink()
            with self.assertRaises(ValueError):
                stats.verify(root, files)


if __name__ == "__main__":
    unittest.main()
