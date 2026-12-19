# SPDX-License-Identifier: AGPL-3.0-only
"""Migration exemption: only byte-preserved legacy-map files skip diff policy and whitespace checks."""

import contextlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

from tools import migration_exempt

REPO = Path(__file__).resolve().parents[2]
LEDGER = "first/revised/civil_law/1/01.yaml"
ORIGINAL = "first/civil_law/1/01.tex"
OVERLAY_DOC = "first/revised/README.md"
TOOL = "first/tools/tool.py"
MAP = "shared/provenance/legacy-map.json"


class Fixture:
    """A throwaway repository: a base commit, then a migration-shaped commit."""

    def __init__(self, root):
        self.root = root
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "CI test")
        self.git("config", "core.autocrlf", "false")
        self.write("README.md", "base\n")
        self.commit("base")
        self.base = self.git("rev-parse", "HEAD")

    def git(self, *args):
        return (
            subprocess.check_output(["git", *args], cwd=self.root, input=b"")
            .decode()
            .strip()
        )

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode("utf-8"))

    def blob(self, path):
        return self.git("hash-object", path)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)

    def row(self, path, old_blob=None, change=None):
        new = self.blob(path)
        row = {
            "old_repo": "kapa_edu_1",
            "old_path": path.split("/", 1)[1],
            "old_blob_oid": old_blob or new,
            "new_path": path,
            "new_blob_oid": new,
        }
        if change:
            row["intentional_change"] = change
        return row

    def migrate(self, *, extra_rows=()):
        # Verbatim copies, including bytes that fail `git diff --check` (trailing spaces).
        self.write(LEDGER, "status: valid\n")
        self.write(ORIGINAL, "question text  \n")
        self.write(OVERLAY_DOC, "overlay guide, changed for the new layout\n")
        self.write(TOOL, 'print("adapted")  \n')
        rows = [
            self.row(LEDGER),
            self.row(ORIGINAL),
            self.row(OVERLAY_DOC, old_blob="1" * 40, change="layout"),
            self.row(TOOL, old_blob="2" * 40, change="layout"),
            *extra_rows,
        ]
        self.write(MAP, json.dumps({"mapped": rows}, indent=1) + "\n")
        self.commit("migration")
        return self.git("rev-parse", "HEAD")


class MigrationExemptTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.fx = Fixture(Path(tmp.name))
        self.ci = runpy.run_path(str(REPO / "first" / "tools" / "ci_changes.py"))
        # run_path returns a copy; the functions read their own module globals.
        self.ci["changed_paths"].__globals__["ROOT"] = self.fx.root / "first"

    def exempt(self, head="HEAD"):
        fx = self.fx
        paths = migration_exempt.changed_paths(fx.root, fx.base, head)
        return migration_exempt.exempt_paths(fx.root, fx.base, head, paths)

    def policy(self):
        paths = self.ci["changed_paths"](f"{self.fx.base}..HEAD", migration=True)
        self.ci["review_policy"](paths, None, False, enforce_pr_unit=False)
        return paths

    def whitespace(self, *pathspecs):
        with contextlib.redirect_stdout(io.StringIO()):
            return migration_exempt.check_whitespace(
                self.fx.root, self.fx.base, pathspecs
            )

    def test_migration_shaped_diff_passes(self):
        self.fx.migrate()
        self.assertEqual(self.exempt(), {LEDGER, ORIGINAL})
        # Without the exemption the same diff breaks original/overlay isolation.
        with self.assertRaisesRegex(SystemExit, "same change set"):
            self.ci["review_policy"](
                self.ci["changed_paths"](f"{self.fx.base}..HEAD"),
                None,
                False,
                enforce_pr_unit=False,
            )
        self.assertEqual(
            sorted(self.policy()), ["revised/README.md", MAP, "tools/tool.py"]
        )

    def test_edited_mapped_file_loses_exemption_and_fails_policy(self):
        self.fx.migrate()
        self.fx.write(ORIGINAL, "question text, edited  \n")
        self.fx.commit("edit a mapped original")
        self.assertEqual(self.exempt(), {LEDGER})
        with self.assertRaisesRegex(SystemExit, "same change set"):
            self.policy()

    def test_whitespace_checks_only_non_exempt_paths(self):
        self.fx.migrate()
        # The trailing spaces of the intentional-change tool are still reported.
        self.assertEqual(self.whitespace(), 1)
        self.assertEqual(self.whitespace(".", f":(exclude){TOOL}"), 0)

    def test_new_file_with_trailing_whitespace_fails(self):
        self.fx.migrate()
        self.fx.write("first/new.md", "new  \n")
        self.fx.commit("new file")
        self.assertEqual(self.whitespace(".", f":(exclude){TOOL}"), 1)
        self.assertNotIn("first/new.md", self.exempt())

    def test_intentional_change_rows_are_never_exempt(self):
        # Even a byte-identical row carrying intentional_change is not exempt, and every row of a
        # path must qualify.
        self.fx.write("first/odd.md", "odd  \n")
        self.fx.write("first/twice.md", "twice  \n")
        rows = [
            self.fx.row("first/odd.md", change="marked"),
            self.fx.row("first/twice.md"),
            self.fx.row("first/twice.md", change="second row"),
        ]
        self.fx.migrate(extra_rows=rows)
        exempt = self.exempt()
        self.assertTrue(
            {TOOL, OVERLAY_DOC, "first/odd.md", "first/twice.md"}.isdisjoint(exempt)
        )
        self.assertEqual(self.whitespace("first/odd.md"), 1)

    def test_map_at_base_cannot_be_widened_later(self):
        self.fx.migrate()
        self.fx.base = self.fx.git("rev-parse", "HEAD")
        self.fx.write("first/civil_law/1/02.tex", "late  \n")
        rows = json.loads((self.fx.root / MAP).read_text(encoding="utf-8"))["mapped"]
        rows.append(self.fx.row("first/civil_law/1/02.tex"))
        self.fx.write(MAP, json.dumps({"mapped": rows}, indent=1) + "\n")
        self.fx.commit("try to exempt a new file by editing the map")
        self.assertEqual(self.exempt(), set())
        self.assertEqual(self.whitespace("first/civil_law"), 1)

    def test_no_map_means_no_exemption(self):
        self.fx.write(ORIGINAL, "text  \n")
        self.fx.commit("no legacy map")
        self.assertEqual(self.exempt(), set())
        self.assertEqual(self.whitespace(), 1)


if __name__ == "__main__":
    unittest.main()
