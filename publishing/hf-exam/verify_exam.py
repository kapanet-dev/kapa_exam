# SPDX-License-Identifier: AGPL-3.0-only
"""Check local HF tables against approved labels and reviewed matrices."""

import argparse
from collections import Counter
import csv
import json
from hashlib import sha256
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory


def compare(config, expected, rows, keys, *, project=False):
    remaining = expected.copy()
    for row in rows:
        key = tuple(row[k] for k in keys)
        wanted = remaining.pop(key, None)
        if wanted is None:
            raise ValueError(f"{config}: duplicate or unexpected key")
        if not project and row.keys() != wanted.keys():
            raise ValueError(f"{config}: unexpected columns")
        for field, value in wanted.items():
            if type(row[field]) is not type(value) or row[field] != value:
                raise ValueError(f"{config}: mismatch in {field}")
    if remaining:
        raise ValueError(f"{config}: missing {len(remaining)} rows")


def matrix_stats(builder, exam, leaves):
    counts = Counter()
    totals = Counter()
    for subject in builder["SUBJECTS"][exam - 1]:
        path = builder["STATS_ROOT"] / "out" / f"{exam}-{subject}-topic-matrix.csv"
        if sha256(path.read_bytes()).hexdigest() != builder["STATS_SHA256"][path.name]:
            raise ValueError(f"Unreviewed matrix: {subject}")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for cell in csv.DictReader(stream):
                leaf = cell["minor_id"]
                area = cell["major_id"]
                topic = leaves[leaf]
                if (
                    cell["exam"] != str(exam)
                    or cell["subject"] != subject
                    or (topic["subject"], topic["area"]) != (subject, area)
                    or topic["path_ko"].split(" > ")[1:]
                    != [cell["major"], cell["minor"]]
                ):
                    raise ValueError(f"Matrix taxonomy mismatch: {subject}")
                number, count = int(cell["round"]), int(cell["count"])
                key = subject, number, area, leaf
                if key in counts or count < 0:
                    raise ValueError(f"Invalid matrix cell: {subject}")
                counts[key] = count
                counts[subject, number, area, None] += count
                totals[subject, number] += count
    rows = {}
    for (subject, number, area, leaf), count in counts.items():
        if count:
            rows[subject, number, area, leaf] = dict(
                subject=subject,
                round=number,
                area=area,
                leaf=leaf,
                count=count,
                share=count / totals[subject, number],
            )
    return rows


def references(local_only=False):
    builder = runpy.run_path(str(Path(__file__).with_name("build_exam.py")))
    leaves, labels = builder["load_reviewed_topics"](builder["TOPICS_ROOT"])
    taxonomy = {(k,): v for k, v in leaves.items()}
    for exam in (1, 2):
        questions = {
            key: dict(
                printed_question_no=labels[key]["printed"],
                **builder["topic_columns"](key, labels[key]["printed"], leaves, labels),
            )
            for key in builder["grid"](
                exam, range(19, 38) if exam == 1 and local_only else builder["ROUNDS"]
            )
        }
        stats = matrix_stats(builder, exam, leaves)
        public = {k: v for k, v in stats.items() if k[1] >= 25}
        yield {
            "taxonomy": taxonomy,
            "topic_stats_full": stats,
            "topic_stats": public,
            "original": questions,
            **({"revised": questions} if exam == 1 else {}),
        }


def verify_rows(config, expected, rows):
    if config in ("original", "revised"):
        compare(
            config, expected, rows, ("round", "subject", "question_no"), project=True
        )
    elif config == "evaluation_history":
        compare(config, expected, rows, ("id",))
    elif config == "taxonomy":
        compare(config, expected, rows, ("id",))
    else:
        compare(config, expected, rows, ("subject", "round", "area", "leaf"))


def digests(root):
    return {
        path.relative_to(root).as_posix(): sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def main():
    # HF may reuse a different directory with the same dataset/config names.
    with TemporaryDirectory(prefix="exam-verify-") as cache:
        verify_builds(cache)


def verify_builds(cache):
    from datasets import load_dataset

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("repeat", type=Path)
    parser.add_argument("--release", choices=("v2", "v3", "next"), default="v3")
    parser.add_argument("--public-only", action="store_true")
    parser.add_argument("--local-only", action="store_true")
    args = parser.parse_args()
    if args.local_only and args.release != "next":
        parser.error("--local-only requires next")
    output, repeat = args.output.resolve(), args.repeat.resolve()
    if output == repeat:
        parser.error("Use two distinct build directories")
    builds = {
        "output-1st": {
            "original": 2520,
            "revised": 2520,
            "taxonomy": 405,
            "topic_stats": 2211,
            "topic_stats_full": 2935,
        },
        "output-2nd": {
            "original": 156,
            "taxonomy": 405,
            "topic_stats": 271,
            "topic_stats_full": 392,
        },
    }
    next_release = args.release == "next"
    if next_release:
        n = 3480 if args.local_only else 2520
        builds["output-1st"].update(original=n, revised=n, evaluation_history=n)
    if args.public_only:
        del builds["output-2nd"]["topic_stats_full"]
    covered = 0
    for dataset, counts in builds.items():
        root = output / dataset
        expected = {"README.md", *(f"data/{c}/train.parquet" for c in counts)}
        if not (args.public_only and dataset == "output-2nd"):
            exam = 1 if dataset == "output-1st" else 2
            subjects = (
                (
                    "civil_law",
                    "economics",
                    "real_estate",
                    "appraisal_law",
                    "accounting",
                ),
                ("appraisal_practice", "appraisal_theory", "compensation_law"),
            )[exam - 1]
            expected.update({"provenance.json", "stats/REPORT.md"})
            expected.update(
                f"stats/{exam}-{subject}-{kind}.svg"
                for subject in subjects
                for kind in ("areas", "heatmap")
            )
        before, after = digests(root), digests(repeat / dataset)
        different = sorted(
            path
            for path in before.keys() | after.keys()
            if before.get(path) != after.get(path)
        )
        if before.keys() != expected or after.keys() != expected or different:
            parser.exit(
                1,
                f"{dataset}: unexpected files or different hashes (differing paths: {different})\n",
            )
        for relpath, digest in sorted(before.items()):
            print(
                f"{digest}  {(root / relpath).stat().st_size:>8} bytes  {dataset}/{relpath}"
            )
        covered += len(expected)
    print(f"Determinism: all {covered} files match")
    for (dataset, counts), reference in zip(
        builds.items(), references(args.local_only), strict=True
    ):
        root = output / dataset
        if dataset == "output-1st" and next_release:
            builder = runpy.run_path(str(Path(__file__).with_name("build_exam.py")))
            commit = json.loads((root / "provenance.json").read_bytes())["source_shas"][
                "kapa_exam"
            ]
            view = builder["ReleaseView"](builder["REPO_ROOT"], commit, hf_next=True)
            leaves, labels = builder["load_reviewed_topics"](builder["TOPICS_ROOT"])
            first, revised = builder["collect"](
                1, view, leaves, labels, local_only=args.local_only
            )
            history = builder["evaluation_history"](view, first, revised)
            reference["evaluation_history"] = {
                (r["id"],): r for r in history.to_pylist()
            }
            for name, questions in (("original", first), ("revised", revised)):
                for row in questions:
                    key = row["round"], row["subject"], row["question_no"]
                    reference[name][key]["difficulty"] = row["difficulty"]
        for config, expected_count in counts.items():
            path = root / "data" / config / "train.parquet"
            direct = load_dataset(
                "parquet", data_files=str(path), split="train", cache_dir=cache
            )
            card = load_dataset(str(root), name=config, split="train", cache_dir=cache)
            print(f"{dataset}/{config}: parquet={len(direct)}, local card={len(card)}")
            if (
                len(direct) != expected_count
                or len(card) != expected_count
                or direct.features != card.features
            ):
                parser.exit(1, f"Count or feature mismatch in {dataset}/{config}\n")
            for table in (direct, card):
                verify_rows(config, reference[config], table)
            if config == "original":
                default = load_dataset(str(root), split="train", cache_dir=cache)
                if len(default) != expected_count or default.config_name != "original":
                    parser.exit(1, f"Default config mismatch in {dataset}\n")


if __name__ == "__main__":
    main()
