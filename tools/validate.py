# SPDX-License-Identifier: AGPL-3.0-only
"""Check SPDX headers on the Git-tracked own files."""

import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SPDX = b"SPDX-License-Identifier: AGPL-3.0-only"
# The verbatim license has no header; changelog fragments must start with a bullet
# (tools/changelog_fragments.py, shared/tools/exam_layout.py --check-fragments), so only the
# changes/README.md files carry a header; this covers changes/, first/changes/ and second/changes/.
HEADER_EXEMPT = {"LICENSE"}
BINARY = {".png", ".jpg", ".pdf"}
# Standard JSON has no comment syntax (see CONTRIBUTING.md). Only these new JSON files
# are exempt; legacy-mapped JSON is exempt through LEGACY below. Any other new JSON
# file must be added here explicitly.
NO_COMMENT = {
    "shared/manifest.json",
    "publishing/hf-exam/legacy-revisions.jsonl",  # hash-pinned JSON records
    "shared/provenance/legacy-map.json",
    "shared/provenance/gate1-full.json",
    "shared/provenance/publishing-origin.json",
    "shared/provenance/gate3.json",
    "shared/provenance/release-v2.json",
    "shared/provenance/release-v3.json",
    "publishing/exam-topics/cadastre-statistics-revision.json",
}
# Frozen byte copies of the published HF dataset card templates (v3, v2) (SHA-256 pinned in
# publishing/hf-exam/build_exam.py); a header would change the reproduced release bytes.
# Generated, hash-pinned statistics (SVG/CSV/report cannot carry a header) and the frozen v2/v3 copies.
GENERATED_PREFIXES = (
    "publishing/topic-stats/out/",
    "publishing/topic-stats/release-v2/",
    "publishing/topic-stats/release-v3/",
)
FROZEN_RELEASE = {
    "publishing/hf-exam/release-v2/dataset_card_1.md",
    "publishing/hf-exam/release-v2/dataset_card_2.md",
    "publishing/hf-exam/release-v3/dataset_card_1.md",
    "publishing/hf-exam/release-v3/dataset_card_2.md",
}
# Files moved byte-for-byte from kapa_edu_1/2 keep their original bytes and header policy.
LEGACY_MAP = ROOT / "shared" / "provenance" / "legacy-map.json"


def legacy_paths() -> set[str]:
    try:
        data = json.loads(LEGACY_MAP.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return set()
    return {row["new_path"] for row in data["mapped"]}


LEGACY = legacy_paths()
# Producer files moved byte-for-byte from _orchestrator into publishing/ likewise keep their bytes;
# a row with intentional_change was edited here and must carry a header.
PUBLISHING_ORIGIN = ROOT / "shared" / "provenance" / "publishing-origin.json"


def moved_publishing_paths() -> set[str]:
    try:
        data = json.loads(PUBLISHING_ORIGIN.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return set()
    return {row["new_path"] for row in data["files"] if "intentional_change" not in row}


MOVED = moved_publishing_paths()


def exempt(relative: Path) -> bool:
    if (
        relative.as_posix() in HEADER_EXEMPT
        or relative.suffix.lower() in BINARY
        or relative.as_posix() in NO_COMMENT
    ):
        return True
    if relative.as_posix().startswith(GENERATED_PREFIXES):
        return True
    if (
        relative.as_posix() in LEGACY
        or relative.as_posix() in MOVED
        or relative.as_posix() in FROZEN_RELEASE
    ):
        return True
    # Changelog fragments (root changes/ and the per-exam first/changes, second/changes).
    parts = relative.parts
    if relative.name == "README.md" or relative.suffix != ".md":
        return False
    return (len(parts) == 2 and parts[0] == "changes") or (
        len(parts) == 3 and parts[0] in ("first", "second") and parts[1] == "changes"
    )


def main() -> int:
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    headers = 0
    errors = []
    for entry in filter(None, paths.split(b"\0")):
        relative = Path(os.fsdecode(entry))
        path = ROOT / relative
        try:
            if path.is_symlink() or not path.is_file():
                raise ValueError("expected a regular file")
            if exempt(relative):
                continue
            suffix = relative.suffix.lower()
            if suffix == ".md":
                header = b"<!-- " + SPDX + b" -->"
            elif suffix in {".tex", ".sty"}:
                header = b"% " + SPDX
            else:
                header = b"# " + SPDX
            with path.open("rb") as stream:
                first = stream.readline()
                if first.startswith(b"#!"):
                    first = stream.readline()
                elif suffix == ".md" and first.rstrip(b"\r\n") == b"---":
                    # YAML front matter (e.g. SKILL.md) must stay first; header is a YAML comment.
                    first, header = stream.readline(), b"# " + SPDX
            if first.rstrip(b"\r\n") != header:
                raise ValueError("missing or incorrect SPDX header")
            headers += 1
        except (OSError, ValueError) as error:
            errors.append(f"{relative.as_posix()}: {error}")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"SPDX: {headers} headers passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
