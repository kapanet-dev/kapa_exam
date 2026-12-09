# SPDX-License-Identifier: AGPL-3.0-only
"""Upload one reviewed kapa-exam build as a single HF commit, pinned to the expected parent.

Usage (nothing is uploaded without --upload):
  <venv python> -I -B publishing/hf-exam/hf_exam_upload.py --repo kapanet-dev/kapa-exam-1st \
      --source BUILD/output-1st --parent <40-hex HF commit> --message "..." [--upload]

Uploads every file under --source (README, provenance, data/**, stats/**). Before upload it checks
every local file's SHA-256 against the build's provenance.json and that the dataset head is the
expected parent; after the commit it compares the remote LFS/Xet sha256 metadata (or the raw bytes
of small non-LFS files) with the local files.

Credentials stay outside this repository: pass --token-file PATH (read, never printed) or set
HF_TOKEN in the environment. No token, account name or secret path is stored in this file.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

HEX40 = re.compile(r'[0-9a-f]{40}\Z')


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def local_files(base):
    files = sorted(p for p in base.rglob('*') if p.is_file())
    local = {p.relative_to(base).as_posix(): sha(p) for p in files}
    recorded = json.loads((base / 'provenance.json').read_text(encoding='utf-8'))['file_sha256']
    unrecorded = sorted(set(local) - set(recorded) - {'provenance.json'})
    differ = sorted(k for k, h in recorded.items() if local.get(k) != h)
    if unrecorded or differ:
        raise SystemExit(f'{base}: files not in provenance {unrecorded}, missing/different {differ}; nothing uploaded')
    return local


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--repo', required=True, help='HF dataset repo id, e.g. kapanet-dev/kapa-exam-1st')
    parser.add_argument('--source', type=Path, required=True, help='built dataset directory (output-1st/2nd)')
    parser.add_argument('--parent', required=True, help='expected current HF head (full 40-hex commit)')
    parser.add_argument('--message', required=True, help='HF commit message')
    parser.add_argument('--token-file', type=Path, help='file holding an HF write token (default: HF_TOKEN)')
    parser.add_argument('--upload', action='store_true', help='actually create the commit (default: check only)')
    args = parser.parse_args()
    if not HEX40.match(args.parent):
        parser.error('--parent must be a full 40-hex commit')
    base = args.source.resolve()
    local = local_files(base)
    print(f'{args.repo}: {len(local)} local files match provenance.json')
    if not args.upload:
        print('check only; rerun with --upload to create the commit')
        return

    from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download

    token = args.token_file.read_text(encoding='utf-8').strip() if args.token_file else None
    api = HfApi(token=token)
    head = api.dataset_info(args.repo).sha
    if head != args.parent:
        raise SystemExit(f'{args.repo}: head {head} != expected parent {args.parent}; nothing uploaded')
    ops = [CommitOperationAdd(path_in_repo=k, path_or_fileobj=str(base / k)) for k in local]
    info = api.create_commit(repo_id=args.repo, repo_type='dataset', operations=ops,
                             commit_message=args.message, parent_commit=args.parent)
    new = info.oid
    remote = {f.rfilename: (f.lfs or {}).get('sha256') if isinstance(f.lfs, dict) else getattr(f.lfs, 'sha256', None)
              for f in api.dataset_info(args.repo, revision=new, files_metadata=True).siblings}
    bad = []
    for k, h in local.items():
        r = remote.get(k)
        if r is None:  # small non-LFS file: compare bytes via raw download
            r = sha(Path(hf_hub_download(args.repo, k, repo_type='dataset', revision=new, token=token)))
        if r != h:
            bad.append(k)
    print(f'{args.repo}: commit {new} files {len(local)} verify {"OK" if not bad else "MISMATCH " + str(bad)}')
    if bad:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
