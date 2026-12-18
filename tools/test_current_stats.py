# SPDX-License-Identifier: AGPL-3.0-only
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
        self.assertEqual(stats.digest(lock.read_bytes().split(b"\n", 1)[1]), stats.MANIFEST)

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

    @unittest.skipUnless(os.getenv("EXAM_V3") and os.getenv("EXAM_CURRENT"), "external release inputs")
    def test_pair(self):
        from datasets import load_dataset

        base, current = Path(os.environ["EXAM_V3"]), Path(os.environ["EXAM_CURRENT"])
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "pair"
            for mode in ("--build", "--verify"):
                subprocess.run([sys.executable, "-I", "-B", SCRIPT, base, current, mode, root],
                               check=True)
            for exam in stats.BASES:
                folder = root / ("output-" + exam)
                old = base / folder.name
                card = (folder / "README.md").read_bytes()
                self.assertEqual(card.split(b"\n---\n")[0],
                                 (old / "README.md").read_bytes().split(b"\n---\n")[0])
                self.assertLess(card.index("최신 분류".encode()), card.index("대상과 용도".encode()))
                self.assertEqual(card.count("## 기존 v3".encode()), 2)
                for item in current.iterdir():
                    self.assertIn(f"kapa-exam-{exam}/resolve/main/stats/current/{item.name}".encode(), card)
                    self.assertEqual((folder / "stats/current" / item.name).read_bytes(), item.read_bytes())
                meta = json.loads((folder / "provenance.json").read_bytes())
                for name, count in meta["counts"].items():
                    data = load_dataset(str(folder), name=name, split="train")
                    self.assertEqual(len(data), count)
                self.assertEqual(load_dataset(str(folder), split="train").config_name, "original")
            files = stats.assemble(base, current)
            for rel in ("README.md", "stats/current/manifest.json", "stats/current/law.csv",
                        "provenance.json", "data/original/train.parquet"):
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
