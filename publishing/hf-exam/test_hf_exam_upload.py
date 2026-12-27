# SPDX-License-Identifier: AGPL-3.0-only
"""Offline resume tests for hf_exam_upload.py with a fake HfApi (no network, no HF calls).

A run can be stopped before the commit lands (rerun commits once) or after it lands but before
verification (rerun accepts the landed commit without a second commit and still verifies). Any
other head (foreign commit, other message/author/parent, mismatched tree) must stop the run."""

from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import sys
import types

import pytest

import hf_exam_upload

PARENT = "1" * 40
ME = "uploader"
MESSAGE = "Upload exam dataset"


def git_oid(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


@dataclass
class Commit:
    oid: str
    parent: str | None
    title: str
    authors: list
    tree: dict
    message: str = ""


@dataclass
class Hub:
    """Remote state shared by every fake HfApi instance (survives a simulated process kill)."""

    commits: list = field(default_factory=list)
    kill: str | None = None  # 'before_commit' | 'after_commit' | 'during_verify'
    commit_calls: int = 0
    verified: list = field(default_factory=list)
    downloads: list = field(default_factory=list)

    @property
    def head(self):
        return self.commits[-1]

    def get(self, oid):
        return next(c for c in self.commits if c.oid == oid)

    def add(self, parent, title, authors, tree):
        oid = hashlib.sha1(f"{len(self.commits)}{title}".encode()).hexdigest()
        self.commits.append(Commit(oid, parent, title, authors, tree))
        return oid


def sibling(path, data):
    lfs = (
        {
            "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "pointer_size": 130,
        }
        if path.startswith("data/")
        else None
    )
    return types.SimpleNamespace(
        rfilename=path, size=len(data), blob_id=git_oid(data), lfs=lfs
    )


def fake_module(hub, tmp_path):
    class HfApi:
        def __init__(self, token=None):
            self.token = token

        def dataset_info(self, repo, revision=None, files_metadata=False):
            c = hub.get(revision) if revision else hub.head
            if files_metadata:
                if (
                    hub.kill == "during_verify"
                    and c.oid != PARENT
                    and revision == c.oid
                    and hub.verified == []
                ):
                    hub.kill = None
                    hub.verified.append(None)
                    raise KeyboardInterrupt
                hub.verified.append(c.oid)
            return types.SimpleNamespace(
                sha=c.oid, siblings=[sibling(p, d) for p, d in sorted(c.tree.items())]
            )

        def list_repo_commits(self, repo, repo_type=None, revision=None):
            out, c = [], hub.get(revision)
            while c:
                out.append(
                    types.SimpleNamespace(
                        commit_id=c.oid,
                        title=c.title,
                        message=c.message,
                        authors=c.authors,
                    )
                )
                c = hub.get(c.parent) if c.parent else None
            return out

        def whoami(self):
            return {"name": ME}

        def create_commit(
            self, repo_id, repo_type, operations, commit_message, parent_commit
        ):
            hub.commit_calls += 1
            assert parent_commit == hub.head.oid, (
                "parent_commit must be the current head"
            )
            if hub.kill == "before_commit":
                hub.kill = None
                raise KeyboardInterrupt
            tree = dict(hub.head.tree)
            tree.update(
                {
                    op.path_in_repo: Path(op.path_or_fileobj).read_bytes()
                    for op in operations
                }
            )
            oid = hub.add(parent_commit, commit_message, [ME], tree)
            if hub.kill == "after_commit":
                hub.kill = None
                raise KeyboardInterrupt
            return types.SimpleNamespace(oid=oid)

    def CommitOperationAdd(path_in_repo, path_or_fileobj):
        return types.SimpleNamespace(
            path_in_repo=path_in_repo, path_or_fileobj=path_or_fileobj
        )

    def hf_hub_download(repo, path, repo_type=None, revision=None, token=None):
        hub.downloads.append((revision, path))
        out = tmp_path / "dl" / revision / path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(hub.get(revision).tree[path])
        return str(out)

    return types.SimpleNamespace(
        HfApi=HfApi,
        CommitOperationAdd=CommitOperationAdd,
        hf_hub_download=hf_hub_download,
    )


@pytest.fixture
def setup(tmp_path, monkeypatch):
    src = tmp_path / "src"
    files = {
        "README.md": b"# card v3\n",
        "data/train.parquet": b"PAR1" + b"x" * 64,
        "stats/a.svg": b"<svg/>",
    }
    for k, v in files.items():
        (src / k).parent.mkdir(parents=True, exist_ok=True)
        (src / k).write_bytes(v)
    prov = {"file_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}}
    (src / "provenance.json").write_text(json.dumps(prov), encoding="utf-8")
    hub = Hub()
    hub.commits.append(
        Commit(
            PARENT,
            None,
            "v2",
            [ME],
            {
                ".gitattributes": b"*.parquet lfs\n",
                "README.md": b"# card v2\n",
                "data/train.parquet": b"PAR1old",
            },
        )
    )
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake_module(hub, tmp_path))

    def run():
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "hf_exam_upload.py",
                "--repo",
                "org/ds",
                "--source",
                str(src),
                "--parent",
                PARENT,
                "--message",
                MESSAGE,
                "--upload",
            ],
        )
        hf_exam_upload.main()

    return hub, src, run


def own_tree(hub, src):
    tree = dict(hub.get(PARENT).tree)
    tree.update(
        {
            p.relative_to(src).as_posix(): p.read_bytes()
            for p in src.rglob("*")
            if p.is_file()
        }
    )
    return tree


def test_kill_before_commit_then_rerun_commits_once(setup, capsys):
    hub, src, run = setup
    hub.kill = "before_commit"
    with pytest.raises(KeyboardInterrupt):
        run()
    assert [c.oid for c in hub.commits] == [PARENT]
    run()
    assert hub.commit_calls == 2 and len(hub.commits) == 2
    assert hub.head.tree == own_tree(hub, src)
    out = capsys.readouterr().out
    assert (
        f"commit {hub.head.oid} files 4 verify OK" in out
        and "already landed" not in out
    )


def test_kill_after_commit_rerun_detects_landed_and_verifies(setup, capsys):
    hub, src, run = setup
    hub.kill = "after_commit"
    with pytest.raises(KeyboardInterrupt):
        run()
    assert len(hub.commits) == 2 and hub.verified == []
    landed = hub.head.oid
    run()
    assert hub.commit_calls == 1 and len(hub.commits) == 2 and hub.head.oid == landed
    assert hub.verified.count(landed) >= 2  # landed-tree check + normal verification
    assert (landed, "README.md") in hub.downloads and (
        landed,
        "provenance.json",
    ) in hub.downloads
    assert (
        f"already landed: commit {landed} files 4 verify OK" in capsys.readouterr().out
    )
    run()  # idempotent: a third run still finds it landed and commits nothing
    assert hub.commit_calls == 1 and len(hub.commits) == 2


def test_kill_during_verify_rerun_detects_landed(setup, capsys):
    hub, src, run = setup
    hub.kill = "during_verify"
    with pytest.raises(KeyboardInterrupt):
        run()
    run()
    assert hub.commit_calls == 1 and len(hub.commits) == 2
    assert "already landed" in capsys.readouterr().out


def land(hub, src, title=MESSAGE, authors=(ME,), parent=PARENT, edit=None):
    tree = own_tree(hub, src)
    if edit:
        edit(tree)
    return hub.add(parent, title, list(authors), tree)


@pytest.mark.parametrize(
    "case",
    [
        "foreign_author",
        "other_message",
        "description",
        "not_child_of_parent",
        "lfs_mismatch",
        "small_file_mismatch",
        "extra_path",
        "missing_path",
        "unplanned_change",
        "empty_commit",
    ],
)
def test_divergent_head_stops(setup, case):
    hub, src, run = setup
    if case == "foreign_author":
        land(hub, src, authors=("someone-else",))
    elif case == "other_message":
        land(hub, src, title="other upload")
    elif case == "description":
        land(hub, src)
        hub.head.message = "extra description"
    elif case == "not_child_of_parent":
        mid = hub.add(PARENT, "intermediate", [ME], dict(hub.get(PARENT).tree))
        land(hub, src, parent=mid)
    elif case == "lfs_mismatch":
        land(
            hub,
            src,
            edit=lambda t: t.update({"data/train.parquet": b"PAR1" + b"y" * 64}),
        )
    elif case == "small_file_mismatch":
        land(hub, src, edit=lambda t: t.update({"stats/a.svg": b"<svg >"}))
    elif case == "extra_path":
        land(hub, src, edit=lambda t: t.update({"stray.txt": b"x"}))
    elif case == "missing_path":
        land(hub, src, edit=lambda t: t.pop("stats/a.svg"))
    elif case == "unplanned_change":
        land(hub, src, edit=lambda t: t.update({".gitattributes": b"* lfs\n"}))
    elif case == "empty_commit":
        hub.add(PARENT, MESSAGE, [ME], dict(hub.get(PARENT).tree))
    before = len(hub.commits)
    with pytest.raises(SystemExit) as exc:
        run()
    assert "nothing uploaded" in str(exc.value)
    assert hub.commit_calls == 0 and len(hub.commits) == before and hub.downloads == []


def test_matching_head_from_fresh_state_is_accepted(setup, capsys):
    hub, src, run = setup
    landed = land(hub, src)
    run()
    assert (
        hub.commit_calls == 0
        and f"already landed: commit {landed}" in capsys.readouterr().out
    )


@pytest.mark.parametrize("stage", ["1st", "2nd"])
@pytest.mark.parametrize("advance", [False, True])
def test_response_loss(setup, monkeypatch, capsys, stage, advance):
    hub, src, _ = setup
    mod = sys.modules["huggingface_hub"]
    repo = "kapanet-dev/kapa-exam-" + stage
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "upload",
            "--repo",
            repo,
            "--source",
            str(src),
            "--parent",
            PARENT,
            "--message",
            MESSAGE,
            "--upload",
        ],
    )
    original = mod.HfApi.create_commit

    def lost(self, **kwargs):
        assert kwargs["repo_id"] == repo
        original(self, **kwargs)
        raise TimeoutError("response lost")

    monkeypatch.setattr(mod.HfApi, "create_commit", lost)
    with pytest.raises(TimeoutError):
        hf_exam_upload.main()
    landed = hub.head.oid
    if advance:
        download = mod.hf_hub_download

        def race(*args, **kwargs):
            if hub.head.oid == landed:
                hub.add(landed, "other", ["someone"], dict(hub.head.tree))
            return download(*args, **kwargs)

        monkeypatch.setattr(mod, "hf_hub_download", race)
        with pytest.raises(SystemExit, match="head changed"):
            hf_exam_upload.main()
        assert "verify OK" not in capsys.readouterr().out
    else:
        hf_exam_upload.main()
        assert "already landed: commit " + landed in capsys.readouterr().out
    assert hub.commit_calls == 1
    assert hub.downloads and all(rev == landed for rev, _ in hub.downloads)


def test_local_only_rejected_before_upload(tmp_path):
    (tmp_path / "provenance.json").write_text(
        json.dumps({"local_only": True, "file_sha256": {}})
    )
    with pytest.raises(SystemExit, match="Local-only"):
        hf_exam_upload.local_files(tmp_path)
