# SPDX-License-Identifier: AGPL-3.0-only
"""Compare two builds byte-for-byte by digest, then smoke-test local HF loading."""

import argparse
from hashlib import sha256
from pathlib import Path

from datasets import load_dataset


def digests(root):
    return {path.relative_to(root).as_posix(): sha256(path.read_bytes()).hexdigest()
            for path in sorted(root.rglob("*")) if path.is_file()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("repeat", type=Path)
    args = parser.parse_args()
    output, repeat = args.output.resolve(), args.repeat.resolve()
    if output == repeat:
        parser.error("Use two distinct build directories")
    builds = {
        "output-1st": {"original": 2520, "revised": 2520, "taxonomy": 405,
                       "topic_stats": 2211, "topic_stats_full": 2935},
        "output-2nd": {"original": 156, "taxonomy": 405, "topic_stats": 271, "topic_stats_full": 392},
    }
    covered = 0
    for dataset, counts in builds.items():
        root = output / dataset
        expected = {"README.md", *(f"data/{c}/train.parquet" for c in counts)}
        if counts:
            exam = 1 if dataset == "output-1st" else 2
            subjects = (("civil_law", "economics", "real_estate", "appraisal_law", "accounting"),
                        ("appraisal_practice", "appraisal_theory", "compensation_law"))[exam - 1]
            expected.update({"provenance.json", "stats/REPORT.md"})
            expected.update(f"stats/{exam}-{subject}-{kind}.svg"
                            for subject in subjects for kind in ("areas", "heatmap"))
        before, after = digests(root), digests(repeat / dataset)
        different = sorted(path for path in before.keys() | after.keys() if before.get(path) != after.get(path))
        if before.keys() != expected or after.keys() != expected or different:
            parser.exit(1, f"{dataset}: unexpected files or different hashes (differing paths: {different})\n")
        for relpath, digest in sorted(before.items()):
            print(f"{digest}  {(root / relpath).stat().st_size:>8} bytes  {dataset}/{relpath}")
        covered += len(expected)
    print(f"Determinism: all {covered} files match")
    for dataset, counts in builds.items():
        root = output / dataset
        for config, expected_count in counts.items():
            path = root / "data" / config / "train.parquet"
            direct = load_dataset("parquet", data_files=str(path), split="train")
            card = load_dataset(str(root), name=config, split="train")
            print(f"{dataset}/{config}: parquet={len(direct)}, local card={len(card)}")
            if len(direct) != expected_count or len(card) != expected_count or direct.features != card.features:
                parser.exit(1, f"Count or feature mismatch in {dataset}/{config}\n")
            if config == "original":
                default = load_dataset(str(root), split="train")
                if len(default) != expected_count or default.config_name != "original":
                    parser.exit(1, f"Default config mismatch in {dataset}\n")


if __name__ == "__main__":
    main()
