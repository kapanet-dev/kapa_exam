# SPDX-License-Identifier: AGPL-3.0-only
"""Check draft.5 dry-run assignments against pinned, read-only local Git objects."""

import hashlib
import json
import re
import sys
from pathlib import Path

from replay import check_reviews, require

HERE = Path(__file__).resolve().parent
PINS = {
    1: "b82ed982e5dc6f01a3bd65553846e4bd5516e329",
    2: "1cdd53d0fc4b5f3c7b8c156c1c54dcaf895ce5cd",
}


def originals(subject, exam, rounds):
    paths = [
        f"{subject}/{r}/{n:02d}"
        for r in rounds
        for n in range(1, 41 if exam == 1 else 5)
    ]
    # Release pins are served from kapa_exam first/ second/ (publishing/release_compat.py).
    sys.path.insert(0, str(HERE.parent))
    from release_compat import ReleaseView

    blobs = (
        ReleaseView().snapshot(PINS[exam], (subject,)).read(f"{p}.tex" for p in paths)
    )
    for p in paths:
        blob = blobs[f"{p}.tex"]
        meta = dict(re.findall(r"(\w+)=([^\s]+)", blob.splitlines()[0].decode()))
        require(
            p == f"{meta['subject']}/{meta['round']}/{int(meta['seq']):02d}"
            and int(meta["exam"]) == exam,
            p,
        )
        yield f"edu/{exam}/{p}", int(meta["number"]), blob


def check():
    sample = json.loads((HERE / "sample-draft5-assignments.json").read_bytes())
    pilot = json.loads((HERE / "pilot-economics-37.json").read_bytes())
    # These are immutable draft.5 samples, not the latest proposal.
    raw = (HERE / "history/taxonomy.0.1.0-draft.5.json").read_bytes()
    taxonomy = json.loads(raw)
    require(
        sample["source_revisions"] == {str(k): v for k, v in PINS.items()},
        "sample source pins",
    )
    require(pilot["source_revision"] == PINS[1], "pilot source pin")
    for doc in (taxonomy, sample, pilot):
        check_reviews(doc)
        require(
            doc["independent_reviewer"] is None,
            "dry run cannot attest independent review",
        )
    require(
        taxonomy["review_state"] == sample["review_state"] == "proposed",
        "dry-run state",
    )
    for doc in (sample, pilot):
        require(
            doc["taxonomy_sha256"] == hashlib.sha256(raw).hexdigest(),
            "candidate digest",
        )
        require(
            doc["taxonomy_version"] == taxonomy["taxonomy_version"], "candidate version"
        )
    for subject in taxonomy["subjects"]:
        s, e = subject["id"], subject["exam"]
        leaves = {n["id"] for a in subject["areas"] for n in a["topics"]} - set(
            taxonomy["retired_ids"]
        )
        for doc, rows, rounds in [
            (
                sample,
                sample["assignments"],
                [27, 29, 31, 33] if e == 1 else [30, 31, 34, 35],
            )
        ] + ([(pilot, pilot["questions"], [37])] if s == "economics" else []):
            expected = {
                q: (n, hashlib.sha256(b).hexdigest())
                for q, n, b in originals(s, e, rounds)
            }
            seen = set()
            for row in rows:
                q = row["question_id"]
                if q.split("/")[2] != s:
                    continue
                require(
                    q not in seen
                    and expected.get(q)
                    == (row["printed_number"], row["original_sha256"]),
                    q,
                )
                seen.add(q)
                if doc is sample:
                    ids = [row["leaf_id"], *row["secondary"]]
                    require(
                        bool(row["reason"].strip())
                        and len(row["reason"].splitlines()) == 1,
                        q,
                    )
                else:
                    require(
                        row["labels"]
                        and all(x["review_state"] == "proposed" for x in row["labels"]),
                        q,
                    )
                    ids = [label["topic_id"] for label in row["labels"]]
                    require(
                        [x["role"] for x in row["labels"]]
                        == ["primary"] + ["secondary"] * (len(ids) - 1),
                        q,
                    )
                require(len(set(ids)) == len(ids) and set(ids) <= leaves, q)
            require(seen == set(expected), s)
    require(
        len(sample["assignments"]) == 848 and len(pilot["questions"]) == 40,
        "unexpected row count",
    )
    print(
        "800/800 first exam; 48/48 second exam; 40/40 pilot: source IDs, printed numbers, byte hashes and same-subject active leaves match"
    )


if __name__ == "__main__":
    check()
