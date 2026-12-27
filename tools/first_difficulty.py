# SPDX-License-Identifier: AGPL-3.0-only
"""Build private composition metadata without changing printed marks."""

import argparse
import csv
import hashlib
import io
import re
import subprocess
import tomllib
import random
import runpy
from collections import Counter
from functools import cache
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
FIRST = ROOT / "first"
OUTPUT = ROOT / "difficulty" / "first.csv"


@cache
def _raters():
    return tuple(
        runpy.run_path(str(ROOT / "tools" / f"difficulty_rater{i}.py"))["score"]
        for i in (1, 2, 3)
    )


def original_scores(text: str) -> dict[str, int]:
    """Score original question TeX using its kapa header, without revision feedback."""
    header = text.partition("\n")[0]
    match = re.match(r"%% kapa:\s+.*?\bsubject=(\S+)", header)
    if not match:
        raise ValueError("Missing subject in kapa header")
    subject = match.group(1)
    ratings = [score(subject, text) for score in _raters()]
    if any(type(v) is not int or v not in range(1, 5) for v in ratings):
        raise ValueError(f"Invalid original ratings: {ratings}")
    return {
        "steps": ratings[0],
        "knowledge": ratings[1],
        "reading": ratings[2],
        "difficulty": median(ratings),
    }


def rows():
    ledgers, errors = runpy.run_path(str(FIRST / "tools/validate_revised.py"))[
        "load_overlay"
    ]()
    if errors:
        raise ValueError(errors[:3])
    raters = _raters()
    overrides = tomllib.loads(
        OUTPUT.with_name("feedback.toml").read_text(encoding="utf8")
    )
    result = []
    paths = (
        subprocess.check_output(["git", "ls-files", "-z", "--", "first"], cwd=ROOT)
        .decode()
        .split("\0")
    )
    keys = {
        path[6:-4]
        for path in paths
        if re.fullmatch(
            r"first/(accounting|appraisal_law|civil_law|economics|real_estate)/[0-9]+/(?!00)[0-9]{2}\.tex",
            path,
        )
    }
    for key in sorted(keys | ledgers.keys()):
        item = ledgers.get(key, {"status": "unreviewed", "review_state": "unreviewed"})

        state = item["status"]
        eligible = item["review_state"] == "accepted" and state in (
            "valid",
            "revised",
            "answer-changed",
        )
        base = FIRST / "revised" if state == "revised" else FIRST
        text = (base / (key + ".tex")).read_text(encoding="utf8")
        ratings = [fn(key.split("/")[0], text) for fn in raters]
        digest = item.get("content_sha256") or hashlib.sha256(text.encode()).hexdigest()
        override = overrides.pop(key, None)
        value = median(ratings)
        if override:
            if override["hash"] != digest or not override["reason"].strip():
                raise ValueError(key)
            value = override["difficulty"]
        if any(type(v) is not int or v not in range(1, 5) for v in [*ratings, value]):
            raise ValueError(key)
        result.append(
            dict(
                id=key,
                status=state,
                as_of=item.get("as_of"),
                revision=item.get("revision"),
                hash=digest,
                steps=ratings[0],
                knowledge=ratings[1],
                reading=ratings[2],
                difficulty=value,
                review_state=item["review_state"],
                eligible=int(eligible),
            )
        )
    if overrides or not result:
        raise ValueError("Check obsolete feedback or missing ledgers")
    return result


def sample(pool, count, seed):
    pool = [r for r in pool if r["eligible"] == 1]
    if not 0 < count <= len(pool):
        raise ValueError(f"Requested {count} of {len(pool)} eligible questions")
    rng = random.Random(seed)
    groups = {i: [] for i in range(1, 5)}
    for row in pool:
        groups[row["difficulty"]].append(row)
    for g in groups.values():
        rng.shuffle(g)
    selected = []
    counts = Counter()
    for _ in range(count):
        level = min(
            (i for i in (2, 3, 1, 4) if groups[i]),
            key=lambda i: (counts[i] + 1) / (2 if i in (2, 3) else 1),
        )
        selected.append(groups[level].pop())
        counts[level] += 1
    rng.shuffle(selected)
    return selected


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--sample", metavar="SUBJECT")
    parser.add_argument("--count", type=int, default=40)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    result = rows()
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(result[0]), lineterminator="\n")
    out.write("# SPDX-License-Identifier: AGPL-3.0-only\n")
    writer.writeheader()
    writer.writerows(result)
    if args.write:
        OUTPUT.write_bytes(out.getvalue().encode())
    elif OUTPUT.read_text(encoding="utf8") != out.getvalue():
        raise SystemExit("Refresh difficulty/first.csv with --write")
    if args.sample:
        for row in sample(
            [r for r in result if r["id"].split("/")[0] == args.sample],
            args.count,
            args.seed,
        ):
            print(row["id"])
    else:
        print(len(result), Counter(r["difficulty"] for r in result))


if __name__ == "__main__":
    main()
