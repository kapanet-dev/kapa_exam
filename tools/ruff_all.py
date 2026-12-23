# SPDX-License-Identifier: AGPL-3.0-only
"""List tracked, maintained Python sources from the repository root."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

# Byte pins in shared/manifest.json, HF statistics and tools/test_current_stats.py.
PINS = {
    "shared/tools/build_exam.py",
    "publishing/private_inputs.py",
    "publishing/hf-exam/verify_exam.py",
    "publishing/topic-stats/build_stats.py",
    "publishing/topic-stats/group_points.py",
    "publishing/topic-stats/current-first/build.py",
    "publishing/topic-stats/current-law/build.py",
    "publishing/topic-stats/current-valuation/build.py",
    "publishing/topic-stats/current-export/export.py",
}


def originals():
    for name, key in (("legacy-map", "mapped"), ("publishing-origin", "files")):
        path = Path(f"shared/provenance/{name}.json")
        for row in json.loads(path.read_bytes())[key]:
            if "intentional_change" not in row:
                yield row["new_path"], row["new_blob_oid"]


def sources():
    preserved = dict(originals())
    listing = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "*.py", "*.pyi", "*.pyw"]
    )
    for raw in listing.split(b"\0"):
        if not raw:
            continue
        name = raw.decode("utf-8")
        path = Path(name)
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Not a regular source: {name!r}")
        if name in PINS or name.startswith(
            (
                "publishing/exam-topics/subq/",
                "publishing/topic-stats/out/",
                "publishing/topic-stats/release-v2/",
                "publishing/topic-stats/release-v3/",
            )
        ):
            continue
        if name in preserved:
            data = path.read_bytes()
            blob = hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False)
            if blob.hexdigest() == preserved[name]:
                continue
        yield name


if __name__ == "__main__":
    files = list(sources())
    if not files:
        sys.exit("No maintained Python files found")
    args = ["--isolated", "--target-version", "py312", "--no-cache", "--", *files]
    print(f"Checking {len(files)} tracked Python files", flush=True)
    lint = subprocess.call([sys.argv[1], "check", *args])
    formatting = subprocess.call([sys.argv[1], "format", "--check", *args])
    sys.exit(lint or formatting)
