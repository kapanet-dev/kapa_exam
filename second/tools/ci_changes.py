#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Select offline CI checks from native git diffs; unknown inputs fail open."""

import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent.parent
GROUPS = ("validate", "tests", "build")


# kapa_exam layout: this exam lives in <repo>/<exam>/ and shared tools in <repo>/shared/.
# git diff reports repository-relative paths; map them to the exam-relative names the
# rules below were written for. In a standalone checkout (no prefix) nothing changes.
EXAMS = ("first", "second")
SHARED_PREFIXES = {"shared/tools/": "tools/", "shared/latex/": "latex/"}


def ci_base_script():
    sibling = Path(__file__).with_name("ci_base.sh")
    return (
        sibling
        if sibling.exists()
        else Path(__file__).resolve().parents[2] / "shared" / "tools" / "ci_base.sh"
    )


def exam_prefix(root=None):
    return subprocess.check_output(
        ["git", "rev-parse", "--show-prefix"], cwd=root or ROOT, text=True
    ).strip()


def exam_paths(paths, prefix):
    """Repository paths -> exam-relative paths; another exam's or publishing/ paths are dropped.

    shared/tools and shared/latex map to the old tools/ and latex/ (a shared change selects
    the same checks in both exams); other repository paths keep their name and fail open.
    """
    if not prefix:
        return list(paths)
    mapped = []
    for path in paths:
        if path.startswith(prefix):
            mapped.append(path[len(prefix) :])
            continue
        top = path.split("/", 1)[0]
        if top in EXAMS or top == "publishing":
            continue
        for old, new in SHARED_PREFIXES.items():
            if path.startswith(old):
                mapped.append(new + path[len(old) :])
                break
        else:
            mapped.append(path)
    return mapped


def classify(paths, all_checks=False):
    flags = dict.fromkeys(GROUPS, all_checks)
    for path in paths:
        if path.startswith((".github/workflows/", "tools/")):
            return dict.fromkeys(GROUPS, True)
        if path.startswith("latex/"):
            flags["tests"] = flags["build"] = True
        if path.endswith(".md"):
            # validate.py combines structure and prose checks in one entry point.
            flags["validate"] = True
        elif path.startswith("latex/"):
            flags["build"] = True
        elif path == "subjects.json":
            flags["validate"] = True
        elif len(path.split("/")) >= 3 and path.split("/")[1].isdigit():
            # Validators walk every subject/round, including unlisted subjects.
            flags["validate"] = True
        elif path in ("docs/status.json",):
            flags["validate"] = True
        else:
            return dict.fromkeys(GROUPS, True)
    return flags


def main():
    event = os.environ.get("CI_EVENT", "")
    resolved = dict(
        line.split("=", 1)
        for line in subprocess.check_output(
            ["bash", str(ci_base_script())], cwd=ROOT, text=True
        ).splitlines()
    )
    start = resolved["base"]
    all_checks = resolved["all"] == "true"
    paths = []
    if not all_checks:
        separator = "..." if event == "pull_request" else ".."
        try:
            result = subprocess.run(
                [
                    "git",
                    "diff",
                    "--no-renames",
                    "--name-only",
                    "-z",
                    f"{start}{separator}HEAD",
                ],
                cwd=ROOT,
                check=True,
                capture_output=True,
            )
            paths = (
                result.stdout.decode("utf-8").rstrip("\0").split("\0")
                if result.stdout
                else []
            )
            paths = exam_paths(paths, exam_prefix())
        except (OSError, subprocess.CalledProcessError, UnicodeError):
            all_checks = True
    flags = classify(paths, all_checks)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        output.write(f"whitespace_base={resolved['whitespace_base']}\n")
        for group, enabled in flags.items():
            output.write(f"{group}={str(enabled).lower()}\n")
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        summary.write("## CI check selection\n\n")
        for group, enabled in flags.items():
            summary.write(f"- {group}: {'selected' if enabled else 'skipped'}\n")
        summary.write(
            "- whitespace: selected unless no new commits (see resolver note)\n"
        )
    print(flags)


if __name__ == "__main__":
    main()
