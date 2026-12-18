# SPDX-License-Identifier: AGPL-3.0-only
"""Narrow CI exemption for files the legacy migration preserved byte for byte.

The kapa_edu_1/kapa_edu_2 -> kapa_exam migration adds thousands of files whose bytes are
fixed by gate 1 (shared/provenance/legacy-map.json). Diff-based CI rules written for later
edits (original/overlay isolation, ``git diff --check``) must not judge those verbatim
copies as new edits. A changed path is exempt only if all of the following hold:

* it is the ``new_path`` of a legacy-map ``mapped`` row whose ``old_blob_oid`` equals its
  ``new_blob_oid`` and that has no ``intentional_change`` (every row for that path);
* its blob at the head of the checked diff equals that ``new_blob_oid``
  (``git cat-file --batch-check`` on ``<head>:<path>``, i.e. ``git rev-parse <head>:<path>``).

The map is read from the diff base when the base has one, otherwise from the head. After
the migration is merged, a later change set therefore cannot widen the exemption by
editing the map, and any edit to a mapped file changes its blob and loses the exemption.
New files, intentional-change files and edited files always get the full checks.

  python -I -B shared/tools/migration_exempt.py check-whitespace BASE [-- PATHSPEC...]
      ``git diff --check BASE HEAD`` over the non-exempt changed paths (PATHSPEC is
      relative to the current directory, as for git diff).
  python -I -B shared/tools/migration_exempt.py list BASE [HEAD]
      Print the exempt repository paths of BASE..HEAD.

Standard library only.
"""

import json
import re
import subprocess
import sys

MAP_PATH = "shared/provenance/legacy-map.json"
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
# Keep each git command line well below the Windows limit (32767 characters).
BATCH_CHARS = 20000


def git(cwd, *args, data=None, check=True):
    result = subprocess.run(
        ["git", "--no-replace-objects", *args],
        cwd=cwd,
        input=data,
        capture_output=True,
        check=False,
    )
    if check and result.returncode:
        raise RuntimeError(
            f"git {' '.join(args[:3])} failed: "
            + result.stderr.decode("utf-8", "replace").strip()
        )
    return result


def load_map(cwd, base, head):
    """Return the mapped rows of the legacy map at base if present, else at head (or [])."""
    for rev in (base, head):
        result = git(cwd, "cat-file", "blob", f"{rev}:{MAP_PATH}", check=False)
        if result.returncode == 0:
            data = json.loads(result.stdout.decode("utf-8"))
            rows = data.get("mapped") if isinstance(data, dict) else None
            if not isinstance(rows, list):
                raise ValueError(f"{rev}:{MAP_PATH}: mapped is not a list")
            return rows
    return []


def preserved_blobs(rows):
    """{new_path: blob} for paths whose every row is byte-identical with no intentional change."""
    blobs, rejected = {}, set()
    for row in rows:
        path = row.get("new_path") if isinstance(row, dict) else None
        if not isinstance(path, str):
            continue
        old, new = row.get("old_blob_oid"), row.get("new_blob_oid")
        if (
            "intentional_change" in row
            or not isinstance(new, str)
            or not HEX40.match(new)
            or old != new
            or blobs.setdefault(path, new) != new
        ):
            rejected.add(path)
    return {path: oid for path, oid in blobs.items() if path not in rejected}


def head_blobs(cwd, head, paths):
    """{path: blob OID} at head for paths that are blobs there."""
    paths = [p for p in paths if "\n" not in p and "\r" not in p]
    if not paths:
        return {}
    data = "".join(f"{head}:{p}\n" for p in paths).encode("utf-8")
    out = git(
        cwd, "cat-file", "--batch-check=%(objectname) %(objecttype)", data=data
    ).stdout
    lines = out.decode("utf-8").splitlines()
    if len(lines) != len(paths):
        raise RuntimeError(
            "git cat-file --batch-check returned an unexpected number of lines"
        )
    found = {}
    for path, line in zip(paths, lines):
        fields = line.split()
        if len(fields) == 2 and fields[1] == "blob" and HEX40.match(fields[0]):
            found[path] = fields[0]
    return found


def exempt_paths(cwd, base, head, paths):
    """Return the subset of repository-relative paths that are migration-preserved at head."""
    preserved = preserved_blobs(load_map(cwd, base, head))
    candidates = [p for p in dict.fromkeys(paths) if p in preserved]
    actual = head_blobs(cwd, head, candidates)
    return {p for p in candidates if actual.get(p) == preserved[p]}


def changed_paths(cwd, base, head, pathspecs=()):
    out = git(
        cwd,
        "diff",
        "--no-ext-diff",
        "--no-renames",
        "--name-only",
        "-z",
        base,
        head,
        "--",
        *pathspecs,
    ).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


def batches(paths):
    batch, size = [], 0
    for path in paths:
        if batch and size + len(path) > BATCH_CHARS:
            yield batch
            batch, size = [], 0
        batch.append(path)
        size += len(path) + 16
    if batch:
        yield batch


def check_whitespace(cwd, base, pathspecs=(), head="HEAD"):
    """Run git diff --check on non-exempt changed paths; return the exit status."""
    paths = changed_paths(cwd, base, head, pathspecs)
    exempt = exempt_paths(cwd, base, head, paths)
    checked = [p for p in paths if p not in exempt]
    print(
        f"Whitespace check: {len(checked)} changed paths checked, {len(exempt)} exempt as "
        f"migration-preserved ({MAP_PATH}, unchanged blobs).",
        flush=True,
    )
    status = 0
    for batch in batches(checked):
        specs = [f":(top,literal){p}" for p in batch]
        result = subprocess.run(
            [
                "git",
                "--no-replace-objects",
                "diff",
                "--no-ext-diff",
                "--check",
                base,
                head,
                "--",
                *specs,
            ],
            cwd=cwd,
            check=False,
        )
        status = status or result.returncode
    return 1 if status else 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) >= 2 and argv[0] == "check-whitespace":
        base, rest = argv[1], argv[2:]
        if rest and rest[0] == "--":
            rest = rest[1:]
        elif rest:
            raise SystemExit(
                "usage: migration_exempt.py check-whitespace BASE [-- PATHSPEC...]"
            )
        return check_whitespace(None, base, rest)
    if len(argv) in (2, 3) and argv[0] == "list":
        head = argv[2] if len(argv) == 3 else "HEAD"
        for path in sorted(
            exempt_paths(None, argv[1], head, changed_paths(None, argv[1], head))
        ):
            print(path)
        return 0
    raise SystemExit(__doc__.split("\n\n", 1)[1].split("Standard library")[0].rstrip())


if __name__ == "__main__":
    sys.exit(main())
