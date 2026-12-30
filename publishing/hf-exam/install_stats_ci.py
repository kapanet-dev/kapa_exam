# SPDX-License-Identifier: AGPL-3.0-only
"""Install only the current statistics reader and HF YAML parser needed by the offline stats checks."""

from pathlib import Path
import re
import subprocess
import sys

HF = Path(__file__).resolve().parent
MIN_PYARROW = (26, 0, 1)


def exact_pins(text):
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
        if name in ("pyarrow", "pyyaml"):
            if name in pins:
                raise ValueError(f"Duplicate pin for {name}")
            pins[name] = version
    return pins


def stats_pins(current, hf):
    reader = exact_pins(current).get("pyarrow")
    parser = exact_pins(hf).get("pyyaml")
    if not reader or not parser:
        raise ValueError("Require current topic-stats PyArrow and HF PyYAML pins")
    if (
        not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", reader)
        or tuple(map(int, reader.split("."))) < MIN_PYARROW
    ):
        raise ValueError("PyArrow below the security floor or invalid release version")
    return [f"pyarrow=={reader}", f"pyyaml=={parser}"]


def ci_pins():
    return stats_pins(
        (HF.parent / "topic-stats" / "requirements.txt").read_text(encoding="utf-8"),
        (HF / "requirements.txt").read_text(encoding="utf-8"),
    )


if __name__ == "__main__":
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
            *ci_pins(),
        ],
        check=True,
    )
