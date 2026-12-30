# SPDX-License-Identifier: AGPL-3.0-only
"""Install only the two HF dependencies needed by the offline stats checks."""

from pathlib import Path
import re
import subprocess
import sys

PACKAGES = ("pyarrow", "pyyaml")


def stats_pins(text):
    pins = {}
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(
            r"([A-Za-z0-9][A-Za-z0-9._-]*)==([0-9]+(?:\.[0-9]+)+)", line
        )
        if not match:
            raise ValueError("Expected one exact numeric package pin per line")
        name, version = match.groups()
        name = name.lower()
        if name in PACKAGES:
            if name in pins:
                raise ValueError(f"Duplicate pin for {name}")
            pins[name] = f"{name}=={version}"
    if set(pins) != set(PACKAGES):
        raise ValueError("Missing PyArrow or PyYAML pin")
    return [pins[name] for name in PACKAGES]


if __name__ == "__main__":
    requirements = Path(__file__).with_name("requirements.txt")
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-m",
            "pip",
            "--isolated",
            "install",
            "--only-binary=:all:",
            "--no-deps",
            "--index-url",
            "https://pypi.org/simple",
            *stats_pins(requirements.read_text(encoding="utf-8")),
        ],
        check=True,
    )
