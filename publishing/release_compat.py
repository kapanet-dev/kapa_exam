# SPDX-License-Identifier: AGPL-3.0-only
"""Release-compatibility view: read the HF-release exam pins from the kapa_exam layout.

Published HF provenance and the approved label shards cite the OLD source commits
(kapa_edu_1 b82ed98 / 21b6e8fe, kapa_edu_2 1cdd53d). kapa_exam does not contain those
commits; it contains their bytes under ``first/`` and ``second/``. This module serves a
release pin's view (paths relative to the old repository root, blob OIDs) from one
kapa_exam commit and proves, before any byte is read, that the view is the old one:

1. Subtree proof. For every root a producer lists, the Git object at
   ``<kapa_exam commit>:<prefix><root>`` must equal the object recorded below for
   ``<release pin>:<root>``. Git tree/blob OIDs are content hashes over names, modes and
   bytes, so equal OIDs mean the whole subtree is identical. Roots whose subtree differs
   only in files producers never read (``revised/`` at b82ed98, whose ledgers changed by
   21b6e8fe, and ``first/revised/README.md``) are ``listed`` roots: only their sorted path
   list is proven (SHA-256 below), and no blob under them may be read unless it also lies
   under a proven root.
   HF next alone also accepts the exact #35 tree below (ten unused PNGs,
   see second/changes/lossless-figures.md). Its receipt records both OIDs.
   This does not authorize reading any changed blob.
   HF next also accepts the exact #89 civil law subtree after proving its
   single ledger replacement. The receipt records the old and new objects.
2. legacy-map cross-check. Every blob that is read must have a row in
   ``shared/provenance/legacy-map.json`` of the same kapa_exam commit with
   ``old_repo``/``old_path`` = the release view path, ``new_path`` = prefix + path,
   ``old_commit`` = the map's source commit for that repository (the bridge below),
   no ``intentional_change``, and ``old_blob_oid == new_blob_oid ==`` the blob read.
   For the #89 ledger only, the row must prove the old blob, and the
   replacement proof must establish the new blob's identity.
3. Bridge. The recorded OIDs hold at both the release pin and the legacy-map source
   commit. This was verified once from the old repositories at migration gate 3
   (shared/provenance/GATE3.md); the recorded constants below are the result, so the proof
   above runs offline from kapa_exam alone. The old GitHub repositories kapa_edu_1 and
   kapa_edu_2 have been removed and nothing here fetches them. ``--old kapa_edu_1=PATH --old
   kapa_edu_2=PATH`` is an optional offline audit that re-derives the constants from a local
   full-history backup that still contains those commits (read-only); CI never needs it.

Producers record ``receipt()`` (kapa_exam commit, roots, OIDs, legacy-map hash) outside
the HF output, so the published files stay byte-identical (release-compatibility mode).
"""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys

LEGACY_MAP = "shared/provenance/legacy-map.json"
FIRST_TREES = {
    "accounting": "8cdb07e48ceccfbba251b110a23ce056908b70b0",
    "appraisal_law": "af36e61680884f8ca1cd56d8ee59e29642a11ef7",
    "civil_law": "e4cc89adcfcd0984a6ba0030cb8a97d774789d45",
    "economics": "d19ae71f85a640c16435e7be97baae5938cde3ca",
    "real_estate": "673fd1feabe3a59469c5e55a2bd8816cfe2f15fc",
    "english": "4db57e8c08fb81fd04747f37811a8a38671081a3",
    "subjects.json": "c6ad8a963055814aee1075240e40b9139ff5207a",
    "answers": "bbf7e7441c6784a97a03263036dc0aeffdfc5be0",
}
# Sorted path list of revised/ (939 files), identical at b82ed98, 21b6e8fe and first/revised.
REVISED_LISTING = "4d25adcb695d2fa21d93e9d5ea2d0066f295070c735d81444f7d605dc1b8136b"
RELEASES = {
    "b82ed982e5dc6f01a3bd65553846e4bd5516e329": dict(
        exam=1,
        prefix="first/",
        legacy_repo="kapa_edu_1",
        bridge="21b6e8fe310c6e997053eafcb4530469edaa7d62",
        trees=FIRST_TREES,
        listed={"revised": REVISED_LISTING},
    ),
    "21b6e8fe310c6e997053eafcb4530469edaa7d62": dict(
        exam=1,
        prefix="first/",
        legacy_repo="kapa_edu_1",
        bridge="21b6e8fe310c6e997053eafcb4530469edaa7d62",
        trees={
            **FIRST_TREES,
            "revised/accounting": "adc42769beee81ca7845753a682a9d6509e193af",
            "revised/appraisal_law": "511b99268d6b31e0f7f4591d29ff5cd78b345c0e",
            "revised/civil_law": "bcfbc2d89b473903c1029dc3edf57265672f2e98",
            "revised/economics": "ab0f84812e97102381d7eda4f8f33b6b4819abf8",
            "revised/real_estate": "65b035dd90daff6a5aa8866ed19487cd4d5cde00",
            "revised/basis-hosts.json": "0e900c7b4ba41cafbb0192c0f2e9f5eba726f15e",
            "revised/exam-dates.json": "ebe36f17dc3bf126481760f4158536aebf62d006",
            "revised/exam-dates.schema.json": "fb9b376a39d9608c95210ada57dc42df4af2aa10",
            "revised/ledger.schema.json": "7273f8c161e7c3a0042afd05a200a1a573fd61ea",
            "revised/reviewers.json": "792d884e35292c3e5aaa5d8bdaad1bbe60e1384e",
            "revised/subject-policy.json": "6bd4b791bc0ca2be0f1f4be951f3ede211dfaac8",
        },
        listed={"revised": REVISED_LISTING},
    ),
    "1cdd53d0fc4b5f3c7b8c156c1c54dcaf895ce5cd": dict(
        exam=2,
        prefix="second/",
        legacy_repo="kapa_edu_2",
        bridge="994132808b383aa49bf025999a6955918c108722",
        trees={
            "appraisal_practice": "c5e0bd49195dcf8d501c0d9c9fad7dc0234005e4",
            "appraisal_theory": "c559e9a628ebad35976be906ec76e3667af5276d",
            "compensation_law": "d1a20ccca6bc130258d2c6d9ce3268c8c79866e6",
            "subjects.json": "5917efaa490c9c036937f14ec557507645e2e1e4",
        },
        listed={},
    ),
}
REPO_ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(repo, *args, data=None):
    return subprocess.run(
        ["git", "--no-replace-objects", "-C", str(repo), *args],
        input=data,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_OPTIONAL_LOCKS": "0"},
    ).stdout


def listing_sha256(paths):
    return hashlib.sha256(("\n".join(sorted(paths)) + "\n").encode("utf-8")).hexdigest()


def under(path, root):
    return path == root or path.startswith(root + "/")


# PR #35 (5a9b3ed3809b7a97a46f8c0501e16140a77794d4) recompressed ten PNGs.
# Only HF next may use this exact replacement tree. Reads still require legacy blob equality.
_NEXT_PNG_TREE = (
    "1cdd53d0fc4b5f3c7b8c156c1c54dcaf895ce5cd",
    "second/appraisal_practice",
    "c5e0bd49195dcf8d501c0d9c9fad7dc0234005e4",
    "07b352ab89c5548f12ae09c8badf088c72fd1a22",
)

# PR #89 (b6906e5) corrected a citation in a round 20 ledger outside the public rows.
_NEXT_CIVIL_TREE = (
    "21b6e8fe310c6e997053eafcb4530469edaa7d62",
    "first/revised/civil_law",
    "bcfbc2d89b473903c1029dc3edf57265672f2e98",
    "9e168887aa8549dab238005f35ee7981ac67c56d",
)
_CIVIL_LEDGER = "revised/civil_law/20/26.yaml"
_CIVIL_OLD_BLOB = "12d1bcf3f508c685a1c545bc930115e34027fae4"
_CIVIL_NEW_BLOB = "59898e7907bfbc8254d06c57d8ec822304c632b6"


def legacy_blob_matches(row, spec, path, oid):
    return (
        row["new_path"] == spec["prefix"] + path
        and row["old_commit"] == spec["bridge"]
        and "intentional_change" not in row
        and row["old_blob_oid"] == row["new_blob_oid"] == oid
    )


class ReleaseView:
    """Serve release-pin views from one kapa_exam commit (see module docstring)."""

    def __init__(self, repo=REPO_ROOT, commit="HEAD", *, hf_next=False):
        self.hf_next = hf_next
        self.repo = Path(repo).resolve()
        self.commit = (
            git(self.repo, "rev-parse", "--verify", f"{commit}^{{commit}}")
            .decode()
            .strip()
        )
        raw = git(self.repo, "cat-file", "blob", f"{self.commit}:{LEGACY_MAP}")
        self.legacy_map_sha256 = hashlib.sha256(raw).hexdigest()
        legacy = json.loads(raw)
        self.sources = {s["repo"]: s["commit"] for s in legacy["sources"]}
        self.rows = {(r["old_repo"], r["old_path"]): r for r in legacy["mapped"]}
        self.proofs = {}
        self.checked_blobs = 0

    def spec(self, pin):
        require(pin in RELEASES, f"No release-compat record for pin {pin}")
        spec = RELEASES[pin]
        require(
            self.sources.get(spec["legacy_repo"]) == spec["bridge"],
            f"legacy-map source for {spec['legacy_repo']} is not the bridge commit {spec['bridge']}",
        )
        return spec

    def prove(self, pin, root):
        """Prove one listed root; return True if its bytes (not only its paths) are proven."""
        spec = self.spec(pin)
        key = next((t for t in spec["trees"] if under(root, t)), None)
        if key is not None:
            target = f"{spec['prefix']}{key}"
            actual = (
                git(self.repo, "rev-parse", "--verify", f"{self.commit}:{target}")
                .decode()
                .strip()
            )
            expected = spec["trees"][key]
            if self.hf_next and (pin, target, expected, actual) == _NEXT_PNG_TREE:
                self.proofs[f"{pin}:{key}"] = dict(
                    new_path=target,
                    oid=actual,
                    kind="hf-next-pr35",
                    legacy_oid=expected,
                )
                return True
            if self.hf_next and (pin, target, expected, actual) == _NEXT_CIVIL_TREE:
                delta = git(
                    self.repo,
                    "diff-tree",
                    "-r",
                    "--raw",
                    "-z",
                    "--no-abbrev",
                    "--no-renames",
                    expected,
                    actual,
                )
                require(
                    delta
                    == (
                        f":100644 100644 {_CIVIL_OLD_BLOB} {_CIVIL_NEW_BLOB} M\0"
                        f"{_CIVIL_LEDGER.removeprefix(key + '/')}\0"
                    ).encode("ascii"),
                    f"Unexpected #89 tree changes in {target}",
                )
                row = self.rows.get((spec["legacy_repo"], _CIVIL_LEDGER))
                require(
                    row is not None
                    and legacy_blob_matches(row, spec, _CIVIL_LEDGER, _CIVIL_OLD_BLOB),
                    f"legacy-map row does not prove the #89 base ledger: {_CIVIL_LEDGER}",
                )
                self.proofs[f"{pin}:{key}"] = dict(
                    new_path=target,
                    oid=actual,
                    kind="hf-next-pr89",
                    legacy_oid=expected,
                    replacement=dict(
                        new_path=spec["prefix"] + _CIVIL_LEDGER,
                        legacy_blob_oid=_CIVIL_OLD_BLOB,
                        blob_oid=_CIVIL_NEW_BLOB,
                    ),
                )
                return True
            require(
                actual == expected,
                f"{self.commit}:{target} is {actual}, release pin {pin}:{key} is {spec['trees'][key]}",
            )
            self.proofs[f"{pin}:{key}"] = dict(
                new_path=target, oid=actual, kind="object"
            )
            return True
        require(
            root in spec["listed"],
            f"Root {root!r} at {pin} is not covered by the release-compat record",
        )
        names = self._ls(spec["prefix"], root)
        actual = listing_sha256(names)
        require(
            actual == spec["listed"][root],
            f"{self.commit}:{spec['prefix']}{root} path list differs from {pin}",
        )
        self.proofs[f"{pin}:{root}"] = dict(
            new_path=f"{spec['prefix']}{root}",
            paths_sha256=actual,
            paths=len(names),
            kind="listing",
        )
        return False

    def _ls(self, prefix, root, modes=False):
        out = git(self.repo, "ls-tree", "-rz", self.commit, "--", f"{prefix}{root}")
        result = {}
        for line in out.split(b"\0")[:-1]:
            header, path = line.split(b"\t", 1)
            mode, kind, oid = header.split()
            path = path.decode("utf-8")
            require(
                path.startswith(prefix), f"Unexpected path outside {prefix}: {path}"
            )
            if kind == b"blob" and mode in (b"100644", b"100755"):
                result[path[len(prefix) :]] = oid
        return result

    def snapshot(self, pin, roots):
        return ViewSnapshot(self, pin, roots)

    def check_blob(self, pin, path, oid):
        spec = self.spec(pin)
        key = next((t for t in spec["trees"] if under(path, t)), None)
        require(key is not None, f"{pin}:{path} lies under no proven root")
        if (
            f"{pin}:{key}" not in self.proofs
        ):  # e.g. revised/<subject> below a listing-only root
            self.prove(pin, key)
        proof = self.proofs[f"{pin}:{key}"]
        if self.hf_next and proof["kind"] == "hf-next-pr89" and path == _CIVIL_LEDGER:
            require(
                oid == _CIVIL_NEW_BLOB.encode("ascii"),
                f"Blob does not match the proven #89 replacement: {path} ({oid!r})",
            )
            return
        row = self.rows.get((spec["legacy_repo"], path))
        require(
            row is not None, f"legacy-map has no row for {spec['legacy_repo']}:{path}"
        )
        require(
            legacy_blob_matches(row, spec, path, oid.decode("ascii")),
            f"legacy-map row does not prove {spec['legacy_repo']}:{path} == {spec['prefix']}{path} ({oid!r})",
        )
        self.checked_blobs += 1

    def receipt(self):
        return dict(
            mode="release-compatibility",
            kapa_exam_commit=self.commit,
            legacy_map=dict(
                path=LEGACY_MAP, sha256=self.legacy_map_sha256, sources=self.sources
            ),
            release_pins={
                pin: dict(
                    prefix=s["prefix"],
                    legacy_repo=s["legacy_repo"],
                    legacy_map_commit=s["bridge"],
                )
                for pin, s in RELEASES.items()
            },
            proofs=dict(sorted(self.proofs.items())),
            legacy_map_checked_blobs=self.checked_blobs,
        )


class ViewSnapshot:
    """Same interface as build_exam.Snapshot (pin, blobs, read) over a ReleaseView."""

    def __init__(self, view, pin, roots):
        self.view, self.pin, self.root = view, pin, view.repo
        spec = view.spec(pin)
        self.blobs = {}
        for root in roots:
            view.prove(pin, root)
            self.blobs.update(view._ls(spec["prefix"], root))

    def read(self, paths):
        paths = sorted(set(paths))
        oids = [self.blobs[path] for path in paths]
        for path, oid in zip(paths, oids, strict=True):
            self.view.check_blob(self.pin, path, oid)
        stream = io.BytesIO(
            git(self.root, "cat-file", "--batch", data=b"\n".join(oids) + b"\n")
        )
        result = {}
        for path, oid in zip(paths, oids, strict=True):
            header = stream.readline().split()
            require(
                len(header) == 3 and header[:2] == [oid, b"blob"],
                f"Invalid Git blob: {path}",
            )
            size = int(header[2])
            result[path] = stream.read(size)
            require(
                len(result[path]) == size and stream.read(1) == b"\n",
                f"Truncated Git blob: {path}",
            )
        require(not stream.read(1), "Unexpected data after Git blobs")
        return result


def check_old(olds):
    """Re-derive the recorded OIDs/listings from old clones at the pin and the bridge commit."""
    report = {}
    for pin, spec in RELEASES.items():
        repo = olds[spec["legacy_repo"]]
        for commit in (pin, spec["bridge"]):
            for root, expected in spec["trees"].items():
                actual = (
                    git(repo, "rev-parse", "--verify", f"{commit}:{root}")
                    .decode()
                    .strip()
                )
                require(
                    actual == expected,
                    f"{spec['legacy_repo']} {commit}:{root} is {actual}, recorded {expected}",
                )
            for root, expected in spec["listed"].items():
                names = (
                    git(repo, "ls-tree", "-r", "--name-only", commit, "--", root)
                    .decode("utf-8")
                    .splitlines()
                )
                require(
                    listing_sha256(names) == expected,
                    f"{spec['legacy_repo']} {commit}:{root} listing differs",
                )
        report[pin] = dict(
            legacy_repo=spec["legacy_repo"],
            bridge=spec["bridge"],
            trees=len(spec["trees"]),
            listed=sorted(spec["listed"]),
        )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--repo", type=Path, default=REPO_ROOT, help="kapa_exam checkout"
    )
    parser.add_argument("--commit", default="HEAD", help="kapa_exam commit to prove")
    parser.add_argument(
        "--old",
        action="append",
        default=[],
        metavar="NAME=PATH",
        help="optional offline audit: local full-history backup of a removed legacy "
        "repository (kapa_edu_1=PATH, kapa_edu_2=PATH) to re-derive the record",
    )
    args = parser.parse_args()
    olds = {}
    for item in args.old:
        name, sep, path = item.partition("=")
        if not sep:
            parser.error(f"--old expects NAME=PATH, got {item!r}")
        olds[name] = Path(path).resolve()
    try:
        view = ReleaseView(args.repo, args.commit)
        for pin, spec in RELEASES.items():
            for root in (*spec["trees"], *spec["listed"]):
                view.prove(pin, root)
        result = dict(view.receipt())
        if olds:
            result["old_clones"] = check_old(olds)
    except (ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"release-compat FAILED: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
