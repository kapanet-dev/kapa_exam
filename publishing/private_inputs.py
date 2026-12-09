# SPDX-License-Identifier: AGPL-3.0-only
"""Private exam-topic inputs: per-question labels for 2nd-exam rounds 19-24.

Policy: kapa_exam becomes public, and for the 2nd exam rounds 19-24 only aggregate statistics
may be published. Every label-pipeline file that carries per-question IDs or labels for those
rounds is therefore NOT in this repository. The files stay at their origin (the private
``_orchestrator/exam-topics`` directory, same relative layout) and are pinned here by SHA-256
in ``shared/manifest.json`` ``publishing.private_inputs``.

Producers take them only through an explicit directory (``--private-labels DIR`` or, for tests,
the ``KAPA_EXAM_PRIVATE_LABELS`` environment variable). A missing file or a hash mismatch fails
closed with a message naming the file; nothing private is ever copied into the repository.
"""
import atexit
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tempfile

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "shared/manifest.json"
TOPICS = "publishing/exam-topics"
ENV = "KAPA_EXAM_PRIVATE_LABELS"
SKIP_REASON = (f"needs the private 2nd-exam round 19-24 label inputs: set {ENV} to the private "
               "exam-topics directory (pinned in shared/manifest.json publishing.private_inputs)")


class PrivateInputError(ValueError):
    pass


def pins(manifest_bytes=None):
    """{path relative to the exam-topics root: sha256} from the manifest."""
    raw = manifest_bytes if manifest_bytes is not None else (REPO_ROOT / MANIFEST).read_bytes()
    entries = json.loads(raw)["publishing"]["private_inputs"]["files"]
    return {e["path"]: e["sha256"] for e in entries}


def load(private_dir, paths=None, manifest_bytes=None):
    """Read and verify private files (all pinned files, or the given subset); fail closed."""
    if private_dir is None:
        raise PrivateInputError("private inputs not supplied. " + SKIP_REASON)
    root = Path(private_dir).resolve()
    if (REPO_ROOT == root or REPO_ROOT in root.parents):
        raise PrivateInputError(f"private inputs must not live inside the repository: {root}")
    expected = pins(manifest_bytes)
    wanted = sorted(expected if paths is None else paths)
    unknown = [p for p in wanted if p not in expected]
    if unknown:
        raise PrivateInputError(f"not pinned in {MANIFEST} publishing.private_inputs: {unknown[:5]}")
    result, missing, changed = {}, [], []
    for rel in wanted:
        path = root / PurePosixPath(rel)
        if not path.is_file():
            missing.append(rel)
            continue
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected[rel]:
            changed.append(rel)
        result[rel] = data
    if missing or changed:
        raise PrivateInputError(f"private inputs under {root} do not match the pins in {MANIFEST}: "
                                f"missing {len(missing)} {missing[:5]}, SHA-256 mismatch {len(changed)} {changed[:5]}")
    return result


def merged_root(private_dir, dest):
    """Public tracked exam-topics files plus the verified private files, for pipeline tools/tests."""
    private = load(private_dir)
    names = subprocess.check_output(["git", "-C", str(REPO_ROOT), "ls-files", "-z", "--", TOPICS])
    dest = Path(dest)
    for name in filter(None, names.decode("utf-8").split("\0")):
        target = dest / PurePosixPath(name).relative_to(TOPICS)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO_ROOT / name, target)
    for rel, data in private.items():
        target = dest / PurePosixPath(rel)
        if target.exists():
            raise PrivateInputError(f"private input {rel} is also tracked in {TOPICS}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return dest


_TEST_ROOT = []


def test_root():
    """Merged root for tests when KAPA_EXAM_PRIVATE_LABELS is set, else None (tests skip)."""
    if not os.environ.get(ENV):
        return None
    if not _TEST_ROOT:
        tmp = tempfile.mkdtemp(prefix="kapa-private-")
        atexit.register(shutil.rmtree, tmp, True)
        _TEST_ROOT.append(merged_root(os.environ[ENV], Path(tmp) / "exam-topics"))
    return _TEST_ROOT[0]


def require_complete(root):
    """Pipeline tools that rewrite label stages for every round must run on a complete root
    (the private origin, or ``merged_root``), never on the public tree alone."""
    root = Path(root).resolve()
    missing = [rel for rel in pins() if not (root / PurePosixPath(rel)).is_file()]
    if missing:
        raise PrivateInputError(
            f"{root} lacks {len(missing)} private 2nd-exam round 19-24 label files (e.g. {missing[0]}); "
            "run on the private exam-topics directory or a merged root (private_inputs.merged_root)")
