# SPDX-License-Identifier: AGPL-3.0-only
"""Upload one reviewed kapa-exam build as a single HF commit, pinned to the expected parent.

Usage (nothing is uploaded without --upload):
  <venv python> -I -B publishing/hf-exam/hf_exam_upload.py --repo kapanet-dev/kapa-exam-1st \
      --source BUILD/output-1st --parent <40-hex HF commit> --message "..." [--upload]

Uploads every file under --source (README, provenance, data/**, stats/**). Before upload it checks
every local file's SHA-256 against the build's provenance.json and that the dataset head is the
expected parent; after the commit it compares the remote LFS/Xet sha256 metadata (or the raw bytes
of small non-LFS files) with the local files.

Resumable: the upload is one commit, so a run stopped before the commit lands leaves the dataset
unchanged and the same command simply uploads again. If a run stopped after the commit landed but
before verification finished, the rerun finds the head moved and accepts it as "already landed"
only when the head is exactly this upload: its only parent is --parent, its title is --message
with an empty description, its author is the token's account, and its file list is the parent's
plus the planned files, every planned file matching the local size and SHA-256 (LFS/Xet metadata)
or Git blob OID (non-LFS) and every other file unchanged from the parent. It then runs the normal
verification against that head without committing again. Any other head stops the run.

Credentials stay outside this repository: pass --token-file PATH (read, never printed) or set
HF_TOKEN in the environment. No token, account name or secret path is stored in this file.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re

HEX40 = re.compile(r"[0-9a-f]{40}\Z")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def blob_oid(p):
    data = p.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def local_files(base):
    files = sorted(p for p in base.rglob("*") if p.is_file())
    local = {p.relative_to(base).as_posix(): sha(p) for p in files}
    manifest = json.loads((base / "provenance.json").read_text(encoding="utf-8"))
    if manifest.get("local_only") or manifest.get("counts", {}).get("original") == 3480:
        raise SystemExit("Local-only first exam material cannot be uploaded")
    recorded = manifest["file_sha256"]
    unrecorded = sorted(set(local) - set(recorded) - {"provenance.json"})
    differ = sorted(k for k, h in recorded.items() if local.get(k) != h)
    if unrecorded or differ:
        raise SystemExit(
            f"{base}: files not in provenance {unrecorded}, missing/different {differ}; nothing uploaded"
        )
    return local


def lfs_field(lfs, name):
    if lfs is None:
        return None
    return lfs.get(name) if isinstance(lfs, dict) else getattr(lfs, name, None)


def remote_tree(api, repo, revision):
    """{path: (size, blob_id, lfs sha256, lfs size)} from file metadata only (no downloads)."""
    return {
        f.rfilename: (
            f.size,
            f.blob_id,
            lfs_field(f.lfs, "sha256"),
            lfs_field(f.lfs, "size"),
        )
        for f in api.dataset_info(repo, revision=revision, files_metadata=True).siblings
    }


def matches_local(entry, path, local_sha):
    size, oid, lfs_sha, lfs_size = entry
    if size != path.stat().st_size:
        return False
    if lfs_sha is not None:
        return lfs_sha == local_sha and lfs_size == size
    return oid == blob_oid(path)


def landed_problems(api, repo, head, parent, message, base, local):
    """Why ``head`` is not exactly this tool's commit of ``local`` on ``parent`` ([] when it is)."""
    commits = api.list_repo_commits(repo, repo_type="dataset", revision=head)
    if (
        len(commits) < 2
        or commits[0].commit_id != head
        or commits[1].commit_id != parent
    ):
        return [f"head parent is not {parent}"]
    problems = []
    top = commits[0]
    if top.title != message or (top.message or "").strip():
        problems.append(f"commit message {top.title!r} != {message!r}")
    me = api.whoami().get("name")
    if not me or list(top.authors or []) != [me]:
        problems.append(f"commit authors {top.authors} != [token account]")
    after, before = remote_tree(api, repo, head), remote_tree(api, repo, parent)
    expected = set(before) | set(local)
    if set(after) != expected:
        problems.append(
            f"paths differ: extra {sorted(set(after) - expected)} missing {sorted(expected - set(after))}"
        )
    problems += [
        f"{k}: remote differs from local"
        for k in sorted(local)
        if k in after and not matches_local(after[k], base / k, local[k])
    ]
    problems += [
        f"{k}: changed outside the planned files"
        for k in sorted(set(before) - set(local))
        if k in after and after[k] != before[k]
    ]
    return problems


def verify(api, repo, revision, base, local, token, hf_hub_download):
    remote = {k: v[2] for k, v in remote_tree(api, repo, revision).items()}
    bad = []
    for k, h in local.items():
        r = remote.get(k)
        if r is None:  # small non-LFS file: compare bytes via raw download
            r = sha(
                Path(
                    hf_hub_download(
                        repo, k, repo_type="dataset", revision=revision, token=token
                    )
                )
            )
        if r != h:
            bad.append(k)
    return bad


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--repo",
        required=True,
        help="HF dataset repo id, e.g. kapanet-dev/kapa-exam-1st",
    )
    parser.add_argument(
        "--source",
        type=Path,
        required=True,
        help="built dataset directory (output-1st/2nd)",
    )
    parser.add_argument(
        "--parent", required=True, help="expected current HF head (full 40-hex commit)"
    )
    parser.add_argument("--message", required=True, help="HF commit message")
    parser.add_argument(
        "--token-file",
        type=Path,
        help="file holding an HF write token (default: HF_TOKEN)",
    )
    parser.add_argument(
        "--upload",
        action="store_true",
        help="actually create the commit (default: check only)",
    )
    args = parser.parse_args()
    if not HEX40.match(args.parent):
        parser.error("--parent must be a full 40-hex commit")
    base = args.source.resolve()
    local = local_files(base)
    print(f"{args.repo}: {len(local)} local files match provenance.json")
    if not args.upload:
        print("check only; rerun with --upload to create the commit")
        return

    from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download

    token = (
        args.token_file.read_text(encoding="utf-8").strip() if args.token_file else None
    )
    api = HfApi(token=token)
    head = api.dataset_info(args.repo).sha
    if head == args.parent:
        ops = [
            CommitOperationAdd(path_in_repo=k, path_or_fileobj=str(base / k))
            for k in local
        ]
        info = api.create_commit(
            repo_id=args.repo,
            repo_type="dataset",
            operations=ops,
            commit_message=args.message,
            parent_commit=args.parent,
        )
        new, state = info.oid, "commit"
    else:
        problems = landed_problems(
            api, args.repo, head, args.parent, args.message, base, local
        )
        if problems:
            raise SystemExit(
                f"{args.repo}: head {head} != expected parent {args.parent} and is not this "
                f"upload ({'; '.join(problems)}); nothing uploaded"
            )
        new, state = head, "already landed: commit"
    bad = verify(api, args.repo, new, base, local, token, hf_hub_download)
    if not bad:
        current = api.dataset_info(args.repo).sha
        if current != new:
            raise SystemExit(
                f"{args.repo}: head changed during verification: expected {new}, got {current}"
            )
    print(
        f"{args.repo}: {state} {new} files {len(local)} verify {'OK' if not bad else 'MISMATCH ' + str(bad)}"
    )
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
