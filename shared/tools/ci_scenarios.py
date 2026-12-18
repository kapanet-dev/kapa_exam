# SPDX-License-Identifier: AGPL-3.0-only
"""Shared Git scenarios. Each exam supplies its own script and assertions."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


def check_integrity(case: unittest.TestCase, script: Path):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)

        def git(*args, data=None):
            return (
                subprocess.check_output(["git", *args], cwd=root, input=data)
                .decode()
                .strip()
            )

        def check(ok):
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(script), "generated"],
                cwd=root,
                capture_output=True,
            )
            case.assertEqual(result.returncode == 0, ok, result.stderr)

        git("init", "-q")
        git("config", "user.email", "test@example.invalid")
        git("config", "user.name", "CI test")
        git("config", "core.autocrlf", "false")
        generated = root / "generated"
        generated.write_bytes(b"current\n")
        git("add", ".")
        git("commit", "-qm", "regular file")
        check(True)
        generated.write_bytes(b"stale\n")
        check(False)
        generated.write_bytes(b"current\n")
        (root / ".gitignore").write_bytes(b"ignored\n")
        git("add", ".gitignore")
        git("commit", "-qm", "ignore rule")
        (root / "ignored").write_bytes(b"residue\n")
        check(False)
        (root / "ignored").unlink()
        git("rm", "generated")
        (root / ".gitignore").write_bytes(b"generated\n")
        git("add", ".gitignore")
        git("commit", "-qm", "ignore deleted generated file")
        generated.write_bytes(b"current\n")
        check(False)
        generated.unlink()
        link = git("hash-object", "-w", "--stdin", data=b"target")
        git("update-index", "--add", "--cacheinfo", "120000", link, "generated")
        git("commit", "-qm", "symlink generated file")
        check(False)
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(script), "--symlinks-only"],
            cwd=root,
            capture_output=True,
        )
        case.assertNotEqual(result.returncode, 0)


def check_whitespace(case: unittest.TestCase, script: Path):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)

        def git(*args):
            return (
                subprocess.check_output(["git", *args], cwd=root, input=b"")
                .decode()
                .strip()
            )

        git("init", "-q")
        git("config", "user.email", "test@example.invalid")
        git("config", "user.name", "CI test")
        git("config", "core.autocrlf", "false")
        readme = root / "README.md"
        readme.write_text("clean\n", encoding="utf-8", newline="")
        git("add", ".")
        git("commit", "-qm", "clean fixture")
        empty = git("hash-object", "-t", "tree", "--stdin")

        def check(base):
            return subprocess.run(
                ["bash", str(script), base], cwd=root, capture_output=True, text=True
            )

        clean = check(empty)
        case.assertEqual(clean.returncode, 0, clean.stdout + clean.stderr)
        readme.write_text("bad  \n", encoding="utf-8", newline="")
        git("add", ".")
        git("commit", "-qm", "bad authored fixture")
        result = check(empty)
        case.assertNotEqual(result.returncode, 0)
        case.assertIn("README.md", result.stdout)
        skipped = check(git("rev-parse", "HEAD"))
        case.assertEqual(skipped.returncode, 0)
        case.assertIn("Whitespace check skipped", skipped.stdout)
