#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Select offline CI checks from native git diffs; unknown inputs fail open."""

import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
GROUPS = ("validate", "answers", "tests", "build")


CONFIG_PATHS = {
    "revised/basis-hosts.json",
    "revised/ledger.schema.json",
    "revised/reviewers.json",
    "revised/subject-policy.json",
    "revised/exam-dates.json",
    "revised/exam-dates.schema.json",
    "subjects.json",
    ".gitattributes",
    "latex/kapa-exam.sty",
}
GENERATED = {"docs/status.md": "docs/STATUS.md", "docs/status.json": "docs/status.json"}
LOCAL_REVISED_INDEX = "revised/index.json"
CANONICAL_PATHS = GENERATED | {"revised/readme.md": "revised/README.md"}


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


def migration_exempt_script():
    sibling = Path(__file__).with_name("migration_exempt.py")
    return (
        sibling
        if sibling.exists()
        else Path(__file__).resolve().parents[2]
        / "shared"
        / "tools"
        / "migration_exempt.py"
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


def overlay_path(path):
    path = path.casefold()
    return path == "revised" or path.startswith("revised/")


def ledger_path(path):
    path = path.casefold()
    return re.fullmatch(r"revised/[^/]+/[^/]+/.+", path) is not None


def original_path(path):
    # Includes common instructions and figures used by the original fragments.
    path = path.casefold()
    return path == "answers/answers.csv" or (
        re.fullmatch(r"[^/]+/[0-9]+/.+", path) is not None and not overlay_path(path)
    )


def changed_paths(revision, *, migration=False):
    """Exam-relative changed paths of BASE..HEAD.

    With migration=True, repository paths that the legacy migration preserved byte for byte
    are left out first (shared/tools/migration_exempt.py; absent in a standalone checkout).
    """
    result = subprocess.check_output(
        ["git", "diff", "--no-renames", "--name-only", "-z", revision], cwd=ROOT
    )
    paths = result.decode("utf-8").rstrip("\0").split("\0") if result else []
    script = migration_exempt_script()
    if migration and paths and script.exists():
        base, head = revision.split("..", 1)
        exempt = runpy.run_path(str(script))["exempt_paths"](ROOT, base, head, paths)
        paths = [path for path in paths if path not in exempt]
    return exam_paths(paths, exam_prefix())


def protect_index():
    """Check Git modes and spelling, regardless of the host filesystem's case behavior."""
    entries = subprocess.check_output(
        ["git", "ls-files", "--stage", "-z"], cwd=ROOT
    ).split(b"\0")
    seen = set()
    for entry in filter(None, entries):
        metadata, filename = entry.split(b"	", 1)
        path = filename.decode("utf-8")
        key = path.casefold()
        if key == LOCAL_REVISED_INDEX or key.startswith(LOCAL_REVISED_INDEX + "/"):
            raise SystemExit(
                f"{path}: revised/index.json is generated locally and must not be tracked"
            )
        if not (original_path(path) or key in GENERATED or overlay_path(path)):
            continue
        if path != CANONICAL_PATHS.get(key, key) or key in seen:
            raise SystemExit(
                f"{path}: protected path has a case-insensitive collision or noncanonical spelling"
            )
        if not metadata.startswith(b"100644 ") or metadata.rsplit(b" ", 1)[-1] != b"0":
            raise SystemExit(
                f"{path}: protected path must be a regular 100644 Git blob"
            )
        seen.add(key)


def validate_bound_tree(target, default):
    return bool(target and default and target == default)


def _baseline_ledger(revision, path, api, *, root=None):
    root = root or ROOT
    ref = f"{revision}:./{path}"  # relative to root (the exam directory in kapa_exam)
    probe = subprocess.run(
        ["git", "cat-file", "-s", ref], cwd=root, capture_output=True
    )
    if probe.returncode:
        return None
    if int(probe.stdout) > api["MAX_JSON_BYTES"]:
        raise ValueError("baseline ledger exceeds JSON size limit")
    data = api["parse_json"](
        subprocess.check_output(["git", "cat-file", "blob", ref], cwd=root)
    )
    if not isinstance(data, dict):
        raise ValueError("baseline ledger is not an object")
    return data


def _check_new_edition(before, after):
    """Enforce edition invariants between default-branch endpoint snapshots."""
    if before is None:
        if after is None:
            return
        if after["revision"] != 1 or after["issue_history"]:
            raise ValueError(
                "first edition must be revision 1 with empty issue_history"
            )
        if (after.get("issue") is not None) != (after["status"] != "valid"):
            raise ValueError(
                "first valid edition has no issue; other first editions require an issue"
            )
        return
    if after is None:
        raise ValueError(
            "an accepted ledger cannot be deleted; withdraw it with a valid edition"
        )
    history = before["issue_history"]
    issue = before.get("issue")
    if before["content_sha256"] == after["content_sha256"]:
        if (
            after.get("issue") != issue
            or after["issue_history"] != history
            or after["revision"] != before["revision"]
        ):
            raise ValueError(
                "edition metadata cannot change for identical approved content"
            )
        return
    previous = [*history, *([issue] if issue is not None else [])]
    if (
        after["revision"] != before["revision"] + 1
        or after["issue_history"] != previous
    ):
        raise ValueError(
            "new content needs the next revision and the previous issue in issue_history, if any"
        )
    new_issue = after.get("issue")
    needs_issue = "valid" != before["status"] or "valid" != after["status"]
    if (new_issue is not None) != needs_issue or (
        new_issue is not None and new_issue in previous
    ):
        raise ValueError(
            "this edition requires a new issue unless both editions are valid"
        )


def _check_pr_unit(paths, entries):
    changed = {p for p in paths if ledger_path(p)}
    qids = {p.removeprefix("revised/").rsplit(".", 1)[0] for p in changed}
    if len(qids) <= 1:
        return
    if (
        len({qid.rsplit("/", 1)[0] for qid in qids}) != 1
        or any(not p.endswith(".yaml") for p in changed)
        or any(entries.get(qid, {}).get("status") != "valid" for qid in qids)
    ):
        raise SystemExit(
            "Ledger changes must be one question or a valid-only batch in one subject/round"
        )


CONTEXT_REFRESH_FIELDS = {
    "context_sha256",
    "content_sha256",
    "revision",
    "as_of",
    "issue",
    "issue_history",
}


def _context_refresh_round(paths):
    common = [p for p in paths if re.fullmatch(r"[a-z_]+/[1-9][0-9]*/00\.tex", p)]
    if len(common) != 1 or len(paths) < 2:
        return None
    rnd = common[0].rsplit("/", 1)[0]
    ledger = re.compile(rf"revised/{rnd}/(?:0[1-9]|[1-3][0-9]|40)\.yaml")
    return rnd if all(p == common[0] or ledger.fullmatch(p) for p in paths) else None


def _check_context_refresh(before, after):
    if (
        not before
        or not after
        or before.get("review_state") != "accepted"
        or after.get("review_state") != "accepted"
    ):
        raise ValueError("common-file correction requires an existing accepted ledger")
    if (
        before["context_sha256"] == after["context_sha256"]
        or after["revision"] != before["revision"] + 1
    ):
        raise ValueError(
            "common-file correction must change context_sha256 and advance revision by one"
        )
    if {k: v for k, v in before.items() if k not in CONTEXT_REFRESH_FIELDS} != {
        k: v for k, v in after.items() if k not in CONTEXT_REFRESH_FIELDS
    }:
        raise ValueError(
            "common-file correction is limited to context, date, and edition/issue fields"
        )


def review_policy(paths, baseline, default_bound, *, enforce_pr_unit=True):
    lower = {p.casefold() for p in paths}
    common_round = _context_refresh_round(lower) if default_bound and baseline else None
    if (
        any(map(overlay_path, paths))
        and any(map(original_path, paths))
        and not common_round
    ):
        raise SystemExit(
            "Do not change revised/ and original questions or answers/answers.csv in the same change set"
        )
    if any(map(ledger_path, paths)) and any(
        path in CONFIG_PATHS or path.startswith(("tools/", ".github/workflows/"))
        for path in lower
    ):
        raise SystemExit(
            "Ledger change sets must not modify overlay policy, tools, or CI workflows"
        )
    if not default_bound and not (enforce_pr_unit and any(map(ledger_path, lower))):
        return
    api = runpy.run_path(str(Path(__file__).with_name("validate_revised.py")))
    warnings = []
    entries, errors = api["load_overlay"](
        ROOT,
        default_bound=default_bound,
        warnings=warnings,
        review_paths=paths if baseline else (),
    )
    if warnings:
        print(
            f"Revised ledger warnings: {len(warnings)} (see validate_revised.py for details)"
        )
    if errors:
        raise SystemExit("\n".join(errors))
    if enforce_pr_unit and not common_round:
        _check_pr_unit(lower, entries)
    if not default_bound:
        return
    endpoint_paths = lower | (
        {p.casefold() for p in changed_paths(f"{baseline}..HEAD", migration=True)}
        if baseline
        else set()
    )
    if common_round and _context_refresh_round(endpoint_paths) != common_round:
        raise SystemExit(
            "Common-file correction may only touch 00.tex and accepted ledgers of the same round"
        )
    ledgers = {
        path.rsplit(".", 1)[0] + ".yaml"
        for path in endpoint_paths
        if ledger_path(path) and path.endswith((".tex", ".yaml"))
    }
    for path in sorted(ledgers):
        current = entries.get(path[len("revised/") : -len(".yaml")])
        try:
            before = _baseline_ledger(baseline, path, api) if baseline else None
            if common_round:
                _check_context_refresh(before, current)
            _check_new_edition(before, current)
        except (ValueError, KeyError, TypeError) as exc:
            raise SystemExit(f"{path}: {exc}") from exc


def ledger_only(paths):
    return any(ledger_path(path) and path.endswith(".yaml") for path in paths) and all(
        re.fullmatch(r"revised/[^/]+/[^/]+/[^/]+\.yaml|changes/[^/]+\.md", path)
        for path in paths
    )


def classify(paths, all_checks=False, *, ledger_only_pr=False):
    if ledger_only_pr and not all_checks and ledger_only(paths):
        # Unit tests use synthetic ledgers and committed policy/TeX fixtures.
        # The required workflow still validates the actual ledger and its history.
        return dict(validate=True, answers=False, tests=False, build=False)
    flags = dict.fromkeys(GROUPS, all_checks)
    for path in paths:
        if path.startswith((".github/workflows/", "tools/")):
            return dict.fromkeys(GROUPS, True)
        if path.startswith("latex/"):
            flags["tests"] = flags["build"] = True
        if overlay_path(path):
            flags["validate"] = flags["tests"] = True
        elif path.endswith(".md"):
            # validate.py combines structure and prose checks in one entry point.
            flags["validate"] = True
        elif path.startswith("latex/"):
            flags["build"] = True
        elif path.startswith("answers/") or path == "subjects.json":
            flags["validate"] = flags["answers"] = True
        elif len(path.split("/")) >= 3 and path.split("/")[1].isdigit():
            # Validators walk every subject/round, including unlisted subjects.
            flags["validate"] = flags["answers"] = True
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
    revision = None
    pull_request = event == "pull_request"
    head = (os.environ.get("CI_PR_HEAD") if pull_request else None) or "HEAD"
    if not start and pull_request and os.environ.get("CI_TARGET_BRANCH"):
        raise SystemExit(
            "Cannot enforce original/overlay isolation without the PR merge base"
        )
    if start:
        try:
            if pull_request:
                start = subprocess.check_output(
                    ["git", "merge-base", start, head], cwd=ROOT, text=True
                ).strip()
            revision = f"{start}..{head}"
            paths = changed_paths(revision)
        except (OSError, subprocess.CalledProcessError, UnicodeError) as exc:
            raise SystemExit(
                f"Cannot enforce original/overlay isolation: {exc}"
            ) from exc
    elif event == "push" and os.environ.get("CI_TARGET_BRANCH"):
        before = os.environ.get("CI_BEFORE", "")
        if not before or set(before) != {"0"}:
            raise SystemExit(
                "Cannot enforce original/overlay isolation without the push base"
            )
        revision = f"{resolved['whitespace_base']}..HEAD"
        paths = changed_paths(revision)
    if event == "push" and start and all_checks:
        # For force-pushes, compare what was actually replaced, not just the fork point.
        start = os.environ["CI_BEFORE"]
        revision = f"{start}..HEAD"
        paths = changed_paths(revision)
    # A manual validation run checks merged state, but does not represent a PR diff.
    target = os.environ.get("CI_TARGET_BRANCH")
    default = os.environ.get("CI_DEFAULT_BRANCH")
    if target and not default:
        raise SystemExit("CI_DEFAULT_BRANCH is required with CI_TARGET_BRANCH")
    protect_index()
    baseline = os.environ.get("CI_BASE") if pull_request and start else start
    # Files the legacy migration preserved byte for byte are not edits to review; every
    # other path (new, intentionally changed or edited later) keeps the full policy.
    try:
        policy_paths = changed_paths(revision, migration=True) if revision else paths
    except (
        OSError,
        subprocess.CalledProcessError,
        UnicodeError,
        ValueError,
        RuntimeError,
    ) as exc:
        raise SystemExit(f"Cannot enforce original/overlay isolation: {exc}") from exc
    review_policy(
        policy_paths,
        baseline,
        validate_bound_tree(target, default),
        enforce_pr_unit=pull_request,
    )
    flags = classify(
        paths,
        all_checks,
        ledger_only_pr=(pull_request and os.environ.get("CI_LEDGER_ONLY") == "true"),
    )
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


def pr_diff(env, root):
    """Return raw diff records for the exact tested PR merge, or None if uncertain."""
    if env.get("CI_EVENT") != "pull_request":
        return None
    base, head = (env.get(key, "") for key in ("CI_BASE", "CI_PR_HEAD"))
    if not all(re.fullmatch("[0-9a-f]{40}", sha) for sha in (base, head)):
        return None

    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root)

    try:
        parents = (
            git("rev-list", "--parents", "-n", "1", "HEAD").decode("ascii").split()
        )
        if parents[1:] != [base, head]:
            return None
        raw = git(
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--no-renames",
            "--raw",
            "-z",
            base,
            "HEAD",
            "--",
        ).decode("utf-8")
        if not raw:
            return []
        if not raw.endswith("\0"):
            return None
        fields = raw[:-1].split("\0")
        entries = list(zip(fields[::2], fields[1::2], strict=True))
        prefix = (
            subprocess.check_output(["git", "rev-parse", "--show-prefix"], cwd=root)
            .decode("utf-8")
            .strip()
        )
        if not prefix:
            return entries
        # Records outside this exam are dropped; shared/ records get their old names.
        return [
            (meta, name)
            for meta, path in entries
            for name in exam_paths([path], prefix)
        ]
    except (OSError, subprocess.CalledProcessError, UnicodeError, ValueError):
        return None


def pr_impact():
    entries = pr_diff(os.environ, ROOT)
    value = str(
        entries is not None and ledger_only([path for _, path in entries])
    ).lower()
    print(f"PR impact: ledger_only={value}")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print(f"ledger_only={value}", file=output)


if __name__ == "__main__":
    pr_impact() if sys.argv[1:] == ["--pr-impact"] else main()
