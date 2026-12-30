# SPDX-License-Identifier: AGPL-3.0-only
"""Offline checks for the statistics copied into both exam datasets."""

from fnmatch import fnmatchcase
from importlib.metadata import version
import json
import re
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from install_stats_ci import ci_pins, stats_pins  # noqa: E402

# Reject a stale environment before importing any native reader or writer.
for pin in ci_pins():
    package, expected = pin.split("==")
    if version(package) != expected:
        raise RuntimeError(f"Statistics CI requires {pin}")

import pyarrow as pa  # noqa: E402
import yaml  # noqa: E402
import build_exam as builder  # noqa: E402


def check_pip_scope(updates):
    """Require explicit directories so globs cannot silently include frozen trees."""
    hf = "/publishing/hf-exam"
    seen_hf = False
    for update in updates:
        if update["package-ecosystem"] != "pip":
            continue
        if ("directory" in update) == ("directories" in update):
            raise ValueError("Expected one pip directory selector")
        paths = update.get("directories", [update.get("directory")])
        if not isinstance(paths, list) or not paths:
            raise ValueError("Empty pip directory list")
        for path in paths:
            if not isinstance(path, str) or not re.fullmatch(
                r"(?:/[A-Za-z0-9_-][A-Za-z0-9._-]*)+", path
            ):
                raise ValueError("Use explicit, canonical pip directories")
            path = path.lower()
            if (
                path == "/publishing"
                or "topic-stats" in path.split("/")
                or any(part.startswith("release-v") for part in path.split("/"))
            ):
                raise ValueError("Protected statistics or release directory")
            if path == hf:
                seen_hf = True
                allowed = update.get("allow")
                if not isinstance(allowed, list) or not allowed:
                    raise ValueError("HF requires an explicit allow list")
                for rule in allowed:
                    name = rule.get("dependency-name", "*")
                    if not re.fullmatch(r"[A-Za-z0-9.*_-]+", name) or fnmatchcase(
                        "pyarrow", name.lower()
                    ):
                        raise ValueError(
                            "HF writer must stay outside automatic version updates"
                        )
    if not seen_hf:
        raise ValueError("Missing HF pip policy")


class StatsPins(unittest.TestCase):
    def test_reviewed_inputs(self):
        for release in ("next", "v2", "v3"):
            with self.subTest(release=release):
                root, generator, outputs = builder.stats_pins(release)
                self.assertEqual(set(generator), {"build_stats.py", "requirements.txt"})
                self.assertEqual(len(outputs), 17 if release == "v2" else 25)
                if release != "next":
                    builder.published_release(release)
                    self.assertEqual(
                        generator["requirements.txt"],
                        "0f53f66c64af2a3eafd35c242e7ab9798f81025eaa1071b05fac61000c8edcb5",
                    )
                for exam in (1, 2):
                    builder.card_template(release, exam)
                    files = builder.load_stats(root, exam, release)
                    self.assertEqual(len(files), 11 if exam == 1 else 7)
                    self.assertIn("REPORT.md", files)
                with tempfile.TemporaryDirectory() as tmp:
                    altered = Path(tmp)
                    for name in generator:
                        (altered / name).write_bytes((root / name).read_bytes())
                    with (altered / "requirements.txt").open("ab") as stream:
                        stream.write(b"\n")
                    with self.assertRaisesRegex(
                        ValueError, "Stats generator SHA-256 mismatch: requirements"
                    ):
                        builder.load_stats(altered, 1, release)

    def test_written_provenance(self):
        for release in ("next", "v2", "v3"):
            root, generator, outputs = builder.stats_pins(release)
            for exam in (1, 2):
                with (
                    self.subTest(release=release, exam=exam),
                    tempfile.TemporaryDirectory() as tmp,
                ):
                    out = Path(tmp)
                    counts = dict(builder.QUESTION_COUNTS[exam - 1])
                    if release == "next" and exam == 1:
                        counts["evaluation_history"] = 2520
                    tables = {
                        name: pa.table({"synthetic": range(n)})
                        for name, n in counts.items()
                    }
                    builder.write_dataset(
                        out,
                        exam,
                        tables,
                        stats={"accepted": 0}
                        if exam == 1 and release == "next"
                        else None,
                        release=release,
                        commit="a" * 40,
                    )
                    record = json.loads((out / "provenance.json").read_bytes())
                    self.assertEqual(
                        record["topic_statistics"],
                        {
                            "generator_sha256": generator,
                            "reviewed_source_sha256": outputs,
                        },
                    )
                    for name, data in builder.load_stats(root, exam, release).items():
                        self.assertEqual((out / "stats" / name).read_bytes(), data)

    def test_dependency_scope(self):
        config = yaml.safe_load((ROOT / ".github/dependabot.yml").read_bytes())
        check_pip_scope(config["updates"])

    def test_pip_selectors(self):
        hf = {
            "package-ecosystem": "pip",
            "directory": "/publishing/hf-exam",
            "allow": [{"dependency-name": "another-package"}],
        }
        other = {"package-ecosystem": "pip", "directories": ["/tools"]}
        check_pip_scope([hf, other])
        for path in (
            "/",
            "/publishing",
            "/publishing/**",
            "/publishing/topic-stats",
            "/publishing/topic-stats/release-v2",
            "/publishing/hf-exam/release-v3",
        ):
            with self.subTest(path=path), self.assertRaises(ValueError):
                check_pip_scope([hf, {**other, "directories": ["/tools", path]}])
        for rule in (
            [],
            [{}],
            [{"dependency-name": "PyArrow"}],
            [{"dependency-name": "py*"}],
        ):
            with self.subTest(rule=rule), self.assertRaises(ValueError):
                check_pip_scope([hf, {**hf, "allow": rule}])

    def test_ci_pins(self):
        current = "# current reader\nPyArrow==26.0.1\n"
        hf = "PyYAML==1.2.3\nother==3.4\npyarrow==4.5.6\n"
        self.assertEqual(stats_pins(current, hf), ["pyarrow==26.0.1", "pyyaml==1.2.3"])
        for bad in (
            "",
            current + "pyarrow==27.0.0",
            current + "--extra-index-url x",
            current.replace("26.0.1", "26.*"),
            current.replace("26.0.1", "26.0.1; echo x"),
            current.replace("==", ">="),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                stats_pins(bad, hf)
        for bad in (
            "",
            "pyarrow==26.0.1",
            hf + "pyYAML==2.0",
            hf + "--no-index",
            hf.replace("==", ">="),
        ):
            with self.subTest(hf=bad), self.assertRaises(ValueError):
                stats_pins(current + "pyyaml==9.9.9", bad)

    def test_reader_floor(self):
        hf = "pyarrow==27.0.0\npyyaml==1.2.3"
        for release in ("24.0.0", "25.99.99", "26.0.0", "26.0", "26.0.1rc1"):
            with self.subTest(release=release), self.assertRaises(ValueError):
                stats_pins(f"pyarrow=={release}", hf)
        for release in ("26.0.1", "26.0.10", "26.1.0", "27.0.0"):
            pin = f"pyarrow=={release}"
            self.assertEqual(stats_pins(pin, hf)[0], pin)
