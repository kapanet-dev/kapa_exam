# SPDX-License-Identifier: AGPL-3.0-only
"""Check SPDX headers on the Git-tracked own files."""

import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SPDX = b"SPDX-License-Identifier: AGPL-3.0-only"
# The verbatim license has no header; changelog fragments must start with a bullet
# (tools/changelog_fragments.py), so only changes/README.md carries a header.
HEADER_EXEMPT = {"LICENSE"}
BINARY = {".png", ".jpg", ".pdf"}


def exempt(relative: Path) -> bool:
    if relative.as_posix() in HEADER_EXEMPT or relative.suffix.lower() in BINARY:
        return True
    return relative.parts[0] == "changes" and relative.name != "README.md"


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
