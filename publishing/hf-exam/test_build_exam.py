# SPDX-License-Identifier: AGPL-3.0-only
"""Integration tests against the release pins served from kapa_exam first/ second/, plus fail-closed unit tests.

``--release v3`` (last published) and ``--release v2`` (previous) must reproduce their published releases
byte for byte from their pinned kapa_exam commits (checked offline against
shared/provenance/release-v<N>.json); ``--release next`` must cite
kapanet-dev/kapa_exam and never a link to the removed kapa_edu_1/kapa_edu_2 repositories.

The exam sources are read from one kapa_exam commit (KAPA_EXAM_COMMIT, default HEAD) under the
release-pin prefixes; the independent checks below resolve ``<commit>:<prefix><path>`` directly
with Git, not through the builder's release_compat view."""

from collections import Counter, defaultdict
import csv
from hashlib import sha256
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import runpy
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import yaml

from build_exam import (
    accepted_ledger,
    figure_info,
    load_reviewed_topics,
    revised_row,
    taxonomy_leaves,
    topic_columns,
    validate_topic_assignment,
    verify_topic_source,
    grid,
)
import release_compat
from release_compat import ReleaseView
import private_inputs
from build_exam import PRIVATE_LABELS
import build_exam

PINS = (
    "b82ed982e5dc6f01a3bd65553846e4bd5516e329",
    "1cdd53d0fc4b5f3c7b8c156c1c54dcaf895ce5cd",
)
REVISED_PIN = "21b6e8fe310c6e997053eafcb4530469edaa7d62"
CONFIGS = ("first_exam", "second_exam", "revised")
SUBJECTS = (
    ("civil_law", "economics", "real_estate", "appraisal_law", "accounting"),
    ("appraisal_practice", "appraisal_theory", "compensation_law"),
)
HERE = Path(__file__).resolve().parent
EXAM_REPO = HERE.parents[1]
# Private input: 2nd-exam round 19-24 per-question labels, outside the repository.
PRIVATE_DIR = os.getenv(private_inputs.ENV)
needs_private = pytest.mark.skipif(not PRIVATE_DIR, reason=private_inputs.SKIP_REASON)
PREFIX = {PINS[0]: "first/", REVISED_PIN: "first/", PINS[1]: "second/"}
TOPICS = HERE.parent / "exam-topics"
CONFIG_COUNTS = (
    {
        "original": 2520,
        "revised": 2520,
        "evaluation_history": 2520,
        "taxonomy": 405,
        "topic_stats": 2211,
        "topic_stats_full": 2935,
    },
    {"original": 156, "taxonomy": 405, "topic_stats": 271, "topic_stats_full": 392},
)
GATE3 = (
    EXAM_REPO / "shared" / "provenance" / "gate3.json"
)  # superseded release v1 (frozen record)
RELEASE_V2 = EXAM_REPO / "shared" / "provenance" / "release-v2.json"
RELEASE_V3 = EXAM_REPO / "shared" / "provenance" / "release-v3.json"
RELEASE_RECORDS = {"v2": RELEASE_V2, "v3": RELEASE_V3}
NICKNAMES = {1: "1st", 2: "2nd"}
TOPIC_COLUMNS = (
    "topic_primary_id",
    "topic_primary_path_ko",
    "topic_secondary_ids",
    "taxonomy_version",
)


def git(repo, *args, data=None):
    return subprocess.run(
        ["git", "--no-replace-objects", "-C", str(repo), *args],
        input=data,
        capture_output=True,
        check=True,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_OPTIONAL_LOCKS": "0"},
    ).stdout


def ls_names(repo, pin, roots):
    prefix = PREFIX[pin]
    names = (
        git(
            repo.root,
            "ls-tree",
            "-rz",
            "--name-only",
            repo.commit,
            "--",
            *(prefix + r for r in roots),
        )
        .decode("utf-8")
        .split("\0")
    )
    return {name[len(prefix) :] for name in names if name}


def source_blobs(repo, pin, paths):
    # Independently resolve each path through the kapa_exam commit (not the builder's view).
    paths = sorted(set(paths))
    if not paths:
        return {}
    queries = "".join(f"{repo.commit}:{PREFIX[pin]}{path}\n" for path in paths).encode(
        "utf-8"
    )
    stream = io.BytesIO(git(repo.root, "cat-file", "--batch", data=queries))
    blobs = {}
    for path in paths:
        _, kind, size = stream.readline().split()
        assert kind == b"blob", path
        blobs[path] = stream.read(int(size))
        assert stream.read(1) == b"\n", path
    assert stream.read() == b""
    return blobs


class ExamCommit:
    def __init__(self, root, rev):
        self.root = root
        self.commit = (
            git(root, "rev-parse", "--verify", f"{rev}^{{commit}}").decode().strip()
        )


@pytest.fixture(scope="session")
def exam_repo():
    return ExamCommit(EXAM_REPO, os.getenv("KAPA_EXAM_COMMIT", "HEAD"))


@pytest.fixture(scope="session")
def repos(exam_repo):
    return exam_repo, exam_repo


def run_build(exam_repo, out, *extra, release="next", commit=None):
    """``next`` builds KAPA_EXAM_COMMIT; a frozen release builds its pinned commit unless ``commit`` is given."""
    release_args = () if release is None else ("--release", release)
    commit = commit or (
        build_exam.frozen(release)["commit"]
        if release in build_exam.FROZEN_RELEASES
        else exam_repo.commit
    )
    return subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            str(HERE / "build_exam.py"),
            "--exam-repo",
            str(exam_repo.root),
            "--exam-commit",
            commit,
            *release_args,
            *map(str, extra),
            "--out-1st",
            str(out / "output-1st"),
            "--out-2nd",
            str(out / "output-2nd"),
        ],
        capture_output=True,
        text=True,
    )


@pytest.fixture(scope="session")
def output(exam_repo, tmp_path_factory):
    if not PRIVATE_DIR:
        pytest.skip(private_inputs.SKIP_REASON)
    out = tmp_path_factory.mktemp("exam") / "output"
    receipt = out.parent / "receipt.json"
    run = run_build(
        exam_repo, out, "--receipt", receipt, "--private-labels", PRIVATE_DIR
    )
    assert run.returncode == 0, run.stderr
    proof = json.loads(receipt.read_bytes())
    assert (
        proof["kapa_exam_commit"] == exam_repo.commit
        and proof["mode"] == "release-compatibility"
    )
    assert proof["release"] == "next"
    assert proof["revised_source_sha"] == exam_repo.commit
    assert proof["legacy_revised_source_sha"] == REVISED_PIN
    assert proof["legacy_map_checked_blobs"] > 0 and proof["release_source_shas"] == {
        "kapa_edu_1": PINS[0],
        "kapa_edu_2": PINS[1],
    }
    assert json.loads(run.stdout) == {
        "release": "next",
        "first_exam": CONFIG_COUNTS[0],
        "second_exam": CONFIG_COUNTS[1],
        "revision_counts": {"accepted": 779, "revised_tex": 0},
    }
    return out


def parquet(output, config):
    exam = "output-2nd" if config == "second_exam" else "output-1st"
    name = "revised" if config == "revised" else "original"
    return output / exam / "data" / name / "train.parquet"


@pytest.fixture(scope="session")
def rows(output):
    return {name: pq.read_table(parquet(output, name)).to_pylist() for name in CONFIGS}


def row_key(row):
    return row["round"], row["subject"], row["question_no"]


@pytest.mark.parametrize("exam", (1, 2))
def test_question_grid_and_order(rows, exam):
    data = rows[CONFIGS[exam - 1]]
    expected = {
        (r, s): 40 if exam == 1 else 4
        for r in range(25, 38)
        for s in SUBJECTS[exam - 1]
        if s != "real_estate" or r >= 27
    }
    assert Counter((row["round"], row["subject"]) for row in data) == expected
    assert [row_key(row) for row in data] == [
        (*pair, n) for pair, count in expected.items() for n in range(1, count + 1)
    ]
    assert all(row["year"] == row["round"] + 1989 for row in data)


@pytest.mark.parametrize("exam", (1, 2))
def test_latex_git_byte_roundtrip_and_figures(repos, rows, exam):
    repo, pin = repos[exam - 1], PINS[exam - 1]
    tree = ls_names(repo, pin, SUBJECTS[exam - 1])
    data = rows[CONFIGS[exam - 1]]
    paths = {row["source_path"] for row in data}
    paths |= {str(PurePosixPath(p).with_name("00.tex")) for p in paths} & tree
    originals = source_blobs(repo, pin, paths)
    for row in data:
        r, s, n = row_key(row)
        path = f"{s}/{r:02}/{n:02}.tex"
        assert row["source_path"] == path
        assert row["question_latex"].encode("utf-8") == originals[path], path
        common = row["common_instructions_latex"]
        assert (None if common is None else common.encode("utf-8")) == originals.get(
            f"{s}/{r:02}/00.tex"
        )
        tex = originals[path] + b"\n" + originals.get(f"{s}/{r:02}/00.tex", b"")
        pngs = {
            f"{s}/{r:02}/{ref.decode('utf-8')}"
            for ref in re.findall(rb"\{(figures/[^{}]+\.png)\}", tex)
        }
        assert pngs <= tree
        assert row["figure_paths"] == sorted(pngs)
        assert row["has_figure"] == bool(
            pngs or b"\\begin{tikzpicture}" in tex or b"\\begin{picture}" in tex
        )
        assert row["figures_included"] is False


def test_official_answers_match_csv(repos, rows):
    paths = ["answers/answers.csv", "subjects.json"]
    files = source_blobs(repos[0], PINS[0], paths)
    subjects = {
        alias: entry["folder"]
        for entry in json.loads(files[paths[1]])["subjects"]
        for alias in entry["aliases"]
    }
    ordinals = defaultdict(int)
    expected = {}
    for row in csv.DictReader(io.StringIO(files[paths[0]].decode("utf-8"))):
        r = int(row["round"])
        if 25 <= r <= 37 and subjects[row["subject"]] != "english":
            pair = r, subjects[row["subject"]]
            ordinals[pair] += 1
            expected[(*pair, ordinals[pair])] = row
    assert len(expected) == len(rows["first_exam"])
    specials = Counter()
    for row in rows["first_exam"]:
        source = expected[row_key(row)]
        assert row["official_answer"] == source["answer"] != ""
        assert row["official_answer_set"] == list(map(int, source["answer"].split("|")))
        assert row["official_answer_note"] == (source["note"] or None)
        assert row["period"] == int(source["period"])
        if len(row["official_answer_set"]) > 1:
            specials["all" if len(row["official_answer_set"]) == 5 else "multiple"] += 1
            assert (
                "전원 정답" if len(row["official_answer_set"]) == 5 else "복수 정답"
            ) in row["official_answer_note"]
    assert sum(specials.values()) == 19 and set(specials) == {"all", "multiple"}
    assert all(
        row[field] is None
        for row in rows["second_exam"]
        for field in ("official_answer", "official_answer_set", "official_answer_note")
    )


def test_topic_source_identity_and_fail_closed(exam_repo):
    roots = SUBJECTS[0]
    view = ReleaseView(exam_repo.root, exam_repo.commit)
    old = view.snapshot(PINS[0], roots)
    new = view.snapshot(REVISED_PIN, roots)
    keys = list(grid(1))
    verify_topic_source(old, new, keys)
    path = "civil_law/25/01.tex"
    new.blobs[path] = b"different"
    with pytest.raises(ValueError, match=path):
        verify_topic_source(old, new, keys)
    del new.blobs[path]
    with pytest.raises(ValueError, match=path):
        verify_topic_source(old, new, keys)


@pytest.fixture(scope="session")
def upstream(repos, tmp_path_factory, rows):
    root = tmp_path_factory.mktemp("upstream")
    repo, pin = repos[0], REVISED_PIN
    tree = ls_names(repo, pin, ("revised",))
    paths = {
        p
        for p in tree
        if re.fullmatch(r"revised/(?:[^/]+/)?(?:2[5-9]|3[0-7])/\d{2}\.(?:tex|yaml)", p)
        or re.fullmatch(r"revised/[^/]+\.json", p)
    }
    # Upstream tools come from kapa_exam first/tools (validate_revised.py differs from 21b6e8fe
    # only by the recorded `git diff --relative` change, which ledger loading does not use).
    paths.update(
        (
            "subjects.json",
            "answers/answers.csv",
            "tools/revised_build.py",
            "tools/validate_revised.py",
            "tools/validate.py",
        )
    )
    for row in rows["first_exam"]:
        paths.add(row["source_path"])
        if row["common_instructions_latex"] is not None:
            paths.add(str(PurePosixPath(row["source_path"]).with_name("00.tex")))
    for path, blob in source_blobs(repo, pin, paths).items():
        dest = root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(blob)
    api = runpy.run_path(str(root / "tools/revised_build.py"))
    ledgers, errors = api["load_for_build"](root)
    assert not errors, errors[:10]
    return root, api, ledgers


def test_revised_join_and_upstream_selection(rows, upstream):
    root, api, ledgers = upstream
    originals, revised = rows["first_exam"], rows["revised"]
    keys = [row_key(row) for row in originals]
    assert keys == [row_key(row) for row in revised] and len(set(keys)) == 2520
    expected = {}
    dirs = sorted({(root / row["source_path"]).parent for row in originals})
    for rd in dirs:
        wrapper = api["revised_wrapper"](root, rd, True, "test", ledgers)
        # Read actual imports, including the common instruction, out of the upstream wrapper.
        imports = re.findall(r"\\subimport\{\.\./([^}]+)\}\{([^}]+)\}", wrapper)
        for folder, filename in imports:
            if filename == "00.tex":
                assert not folder.startswith("revised/")
                continue
            path = folder + filename
            expected[path.removeprefix("revised/")] = (root / path).read_bytes()
    assert len(expected) == 2520
    for original, row in zip(originals, revised, strict=True):
        path = original["source_path"]
        assert row["revised_latex"].encode("utf-8") == expected[path]
        assert row["common_instructions_latex"] == original["common_instructions_latex"]
        qid = path.removesuffix(".tex")
        entry = ledgers.get(qid)
        accepted = entry is not None and entry["review_state"] == "accepted"
        assert row["has_accepted_revision"] is accepted
        if not accepted:
            assert row["revised_answer"] == original["official_answer"]
            assert row["revised_note"]
            assert all(
                row[k] is None
                for k in (
                    "ledger_path",
                    "ledger_status",
                    "ledger_revision",
                    "as_of",
                    "content_sha256",
                )
            )
            assert row["changes"] == row["basis"] == row["pending_amendments"] == []
            continue
        assert row["ledger_path"] == f"revised/{qid}.yaml"
        for dest, field in (
            ("ledger_status", "status"),
            ("ledger_revision", "revision"),
            ("as_of", "as_of"),
            ("content_sha256", "content_sha256"),
            ("changes", "changes"),
        ):
            assert row[dest] == entry[field]
        assert row["revised_answer"] == (
            original["official_answer"]
            if entry["status"] == "unreviewed"
            else str(entry["answer"])
        )
        for name in ("basis", "pending_amendments"):
            want = []
            for evidence in entry.get(name, []):
                who, locator = {
                    "statute": ("law_name", "article"),
                    "case": ("court", "case_number"),
                    "rule": ("agency", "notice_number"),
                    "standard": ("standard_number", "paragraph"),
                }[evidence["type"]]
                for role in list(
                    dict.fromkeys(x["role"] for x in evidence["supports"])
                ) or [None]:
                    want.append(
                        dict(
                            law=evidence[who],
                            article=evidence.get(locator),
                            effective_on=evidence.get("effective_on"),
                            effective_on_basis=evidence.get("effective_on_basis"),
                            role=role,
                            source_url=evidence["source_url"],
                        )
                    )
            assert row[name] == want


@pytest.mark.parametrize(
    "state,status,applies,uses_overlay",
    [
        ("accepted", "revised", True, True),
        ("accepted", "answer-changed", True, False),
        ("accepted", "valid", True, False),
        ("accepted", "unreviewed", True, False),
        ("draft", "revised", False, False),
        ("proposed", "revised", False, False),
    ],
)
def test_overlay_branches_against_upstream(
    state, status, applies, uses_overlay, upstream, rows
):
    root, api, _ = upstream
    original = rows["first_exam"][0]
    path = original["source_path"]
    qid = path.removesuffix(".tex")
    raw = original["question_latex"].encode()
    common = (original["common_instructions_latex"] or "").encode()
    entry = dict(
        review_state=state,
        status=status,
        answer=5,
        as_of="2026-12-08",
        changes=[],
        basis=[],
        revision=2,
        content_sha256="a" * 64,
        original_sha256=sha256(raw).hexdigest(),
        context_sha256=sha256(common).hexdigest(),
    )
    if applies and status == "revised":
        entry["changes"] = [
            {"kind": "clarification", "target": "stem", "summary": "synthetic"}
        ]
    ledger = accepted_ledger(json.dumps(entry).encode(), row_key(original), raw, common)
    selected = revised_row(
        original,
        f"revised/{qid}.yaml",
        ledger,
        b"revised TeX" if uses_overlay else None,
        {},
    )
    wrapper = api["revised_wrapper"](
        root, (root / path).parent, True, "test", {qid: entry}
    )
    rd = str(PurePosixPath(path).parent)
    assert (rf"\subimport{{../revised/{rd}/}}{{01.tex}}" in wrapper) is uses_overlay
    assert (rf"\subimport{{../{rd}/}}{{01.tex}}" in wrapper) is not uses_overlay
    assert selected["has_accepted_revision"] is applies
    assert selected["revised_latex"] == (
        "revised TeX" if uses_overlay else original["question_latex"]
    )
    assert selected["revised_answer"] == (
        "5" if applies and status != "unreviewed" else original["official_answer"]
    )
    if not applies:
        assert selected["ledger_status"] is None and "ledger_path" not in selected
    if uses_overlay:
        with pytest.raises(ValueError, match="required iff"):
            revised_row(original, f"revised/{qid}.yaml", ledger, None, {})


def test_ledger_gate_rejects_wrong_original_hash():
    blob = b'{"review_state":"accepted","original_sha256":"definitely-wrong"}'
    with pytest.raises(ValueError, match="Ledger source mismatch"):
        accepted_ledger(blob, (25, "civil_law", 1), b"pinned source", b"")


def test_inline_picture_without_png():
    assert figure_info("civil_law/25/01.tex", "", r"\begin{picture}(1,1)", {}) == (
        True,
        [],
    )


def test_schema_rights_and_compression(output, rows):
    s, i, b = pa.string(), pa.int32(), pa.bool_()
    rights = {
        "license": "AGPL-3.0-only",
        "source_license": "KOGL Type 1 (공공누리 제1유형)",
        "attribution": "출처: 한국산업인력공단(Q-Net)",
    }
    question_fields = [
        ("round", i),
        ("year", i),
        ("subject", s),
        ("subject_ko", s),
        ("period", i),
        ("question_no", i),
        ("printed_question_no", i),
        ("source_path", s),
        ("question_latex", s),
        ("common_instructions_latex", s),
        ("has_figure", b),
        ("figure_paths", pa.list_(s)),
        ("figures_included", b),
        ("official_answer", s),
        ("official_answer_set", pa.list_(i)),
        ("official_answer_note", s),
        ("revised_answer", s),
        ("revised_status", s),
        ("ledger_path", s),
        ("ledger_revision", i),
        ("revised_note", s),
    ]
    revised_fields = [
        (name, dtype)
        for name, dtype in question_fields[:13]
        if name != "question_latex"
    ]
    basis = pa.list_(
        pa.struct(
            [
                (k, s)
                for k in (
                    "law",
                    "article",
                    "effective_on",
                    "effective_on_basis",
                    "role",
                    "source_url",
                )
            ]
        )
    )
    revised_fields += [
        ("revised_latex", s),
        ("revised_answer", s),
        ("has_accepted_revision", b),
        ("ledger_status", s),
        (
            "changes",
            pa.list_(pa.struct([(k, s) for k in ("kind", "target", "summary")])),
        ),
        ("basis", basis),
        ("pending_amendments", basis),
        ("as_of", s),
        ("ledger_revision", i),
        ("content_sha256", s),
        ("ledger_path", s),
        ("revised_note", s),
    ]
    for config in CONFIGS:
        if config == "revised":
            nullable = {
                "common_instructions_latex",
                "ledger_status",
                "as_of",
                "ledger_revision",
                "content_sha256",
                "ledger_path",
                "revised_note",
            }
            fields = revised_fields
        else:
            nullable = {
                "common_instructions_latex",
                "official_answer",
                "official_answer_set",
                "official_answer_note",
                "revised_answer",
                "revised_status",
                "ledger_path",
                "ledger_revision",
                "revised_note",
            }
            fields = (
                question_fields if config == "second_exam" else question_fields[:16]
            )
        topics = list(zip(TOPIC_COLUMNS, (s, s, pa.list_(s), s), strict=True))
        expected = pa.schema(
            [
                pa.field(
                    name, dtype, nullable=name in nullable or name in TOPIC_COLUMNS
                )
                for name, dtype in fields + topics + [(k, s) for k in rights]
            ]
        )
        if config != "second_exam":
            expected = expected.append(pa.field("difficulty", pa.int32()))
        pf = pq.ParquetFile(parquet(output, config))
        assert pf.schema_arrow.equals(expected) and pf.schema_arrow.metadata is None
        for group in range(pf.num_row_groups):
            assert {
                pf.metadata.row_group(group).column(c).compression
                for c in range(pf.metadata.num_columns)
            } == {"ZSTD"}
        assert all(
            row[k]
            == (
                "Redistribution unconfirmed (local review only)"
                if row["round"] < 25 and k == "source_license"
                else v
            )
            for row in rows[config]
            for k, v in rights.items()
        )


@pytest.mark.parametrize("exam,nickname", ((1, "1st"), (2, "2nd")))
def test_provenance_and_config_card(exam_repo, output, exam, nickname):
    root = output / f"output-{nickname}"
    counts = CONFIG_COUNTS[exam - 1]
    card = (root / "README.md").read_text(encoding="utf-8")
    front = yaml.safe_load(card.split("---", maxsplit=2)[1])
    assert front["license"] == "agpl-3.0" and front["language"] == ["ko"]
    assert front["configs"] == [
        dict(
            config_name=c,
            data_files=[dict(split="train", path=f"data/{c}/train.parquet")],
            **({"default": True} if c == "original" else {}),
        )
        for c in counts
    ]
    assert f"kapanet-dev/kapa_exam@{exam_repo.commit}" in card
    manifest = json.loads((root / "provenance.json").read_bytes())
    assert (
        manifest["source_shas"] == {"kapa_exam": exam_repo.commit}
        and manifest["counts"] == counts
    )
    if exam == 1:
        assert manifest["revised_source_sha"] == exam_repo.commit
    else:
        assert "revised_source_sha" not in manifest
    payloads = {
        c.relative_to(root).as_posix(): sha256(c.read_bytes()).hexdigest()
        for c in root.rglob("*")
        if c.is_file() and c.name != "provenance.json"
    }
    from build_exam import STATS_SHA256

    expected_stats = {
        f"stats/{name}"
        for name in STATS_SHA256
        if name.startswith(f"{exam}-") and name.endswith((".svg", ".md"))
    }
    assert set(payloads) == {
        "README.md",
        "stats/REPORT.md",
        *expected_stats,
        *(f"data/{c}/train.parquet" for c in counts),
    }
    assert manifest["file_sha256"] == payloads


@pytest.fixture(scope="session")
def accepted_topics():
    topics = private_inputs.test_root()  # public + private shards (all reviewed rounds)
    if topics is None:
        pytest.skip(private_inputs.SKIP_REASON)
    rows = {}
    for path in (topics / "labels/final").glob("*/*.json"):
        for row in json.loads(path.read_bytes())["rows"]:
            rows[row["id"]] = row if row["state"] == "accepted" else None
    for row in json.loads((TOPICS / "labels/final-0.1.1/overlay.json").read_bytes())[
        "rows"
    ]:
        assert row["id"] in rows
        rows[row["id"]] = row
    assert len(rows) == 3709 and all(rows.values())
    return rows


@pytest.fixture(scope="session")
def leaves_from_release():
    expected = {}
    taxonomy = json.loads((TOPICS / "releases/taxonomy-0.1.1.json").read_bytes())
    for subject in taxonomy["subjects"]:
        for area in subject["areas"]:
            for leaf in area["topics"]:
                scope = leaf.get("scope_kind", area["scope_kind"])
                assert leaf["id"] not in taxonomy["retired_ids"]
                expected[leaf["id"]] = dict(
                    id=leaf["id"],
                    subject=subject["id"],
                    area=area["id"],
                    label_ko=leaf["name_ko"],
                    path_ko=f"{subject['name_ko']} > {area['name_ko']} > {leaf['name_ko']}",
                    scope_kind=scope,
                    historical=scope == "historical",
                )
    assert len(expected) == 405
    return expected


def read_config(output, exam, config):
    return pq.read_table(
        output
        / f"output-{('1st', '2nd')[exam - 1]}"
        / "data"
        / config
        / "train.parquet"
    )


@pytest.mark.parametrize("exam", [1, 2])
def test_taxonomy_config(output, exam, leaves_from_release):
    table = read_config(output, exam, "taxonomy")
    schema = pa.schema(
        [
            pa.field(
                k, pa.bool_() if k == "historical" else pa.string(), nullable=False
            )
            for k in (
                "id",
                "subject",
                "area",
                "label_ko",
                "path_ko",
                "scope_kind",
                "historical",
            )
        ]
    )
    assert table.schema.equals(schema)
    assert table.to_pylist() == [
        leaves_from_release[k] for k in sorted(leaves_from_release)
    ]
    assert (
        leaves_from_release["economics-indifference"]["path_ko"]
        == "경제학원론 > 미시경제학 > 무차별곡선"
    )
    assert leaves_from_release["appraisal-law-old-aesthetic-districts"]["historical"]


def test_all_question_topics_match_base_plus_overlay(
    rows, accepted_topics, leaves_from_release
):
    for config, data in rows.items():
        for question in data:
            key = question["source_path"].removesuffix(".tex")
            label = accepted_topics[key]
            assert question["topic_primary_id"] == label["primary"]
            assert question["topic_secondary_ids"] == label["secondary"]
            assert question["taxonomy_version"] == "0.1.1"
            assert (
                question["topic_primary_path_ko"]
                == leaves_from_release[label["primary"]]["path_ko"]
            )
            assert all(
                leaves_from_release[v]["subject"] == question["subject"]
                for v in (label["primary"], *label["secondary"])
            )
    assert (
        accepted_topics["appraisal_law/29/32"]["primary"]
        == "appraisal-law-trust-registration"
    )


@pytest.mark.parametrize("exam", [1, 2])
@pytest.mark.parametrize("config", ["topic_stats", "topic_stats_full"])
def test_stats_counts_areas_and_shares(
    output, rows, exam, config, accepted_topics, leaves_from_release
):
    table = read_config(output, exam, config)
    schema = pa.schema(
        [
            pa.field(k, t, nullable=k == "leaf")
            for k, t in (
                ("subject", pa.string()),
                ("round", pa.int32()),
                ("area", pa.string()),
                ("leaf", pa.string()),
                ("count", pa.int32()),
                ("share", pa.float64()),
            )
        ]
    )
    assert table.schema.equals(schema)
    if config == "topic_stats":
        entries = [
            (r["subject"], r["round"], r["topic_primary_id"])
            for r in rows[CONFIGS[exam - 1]]
            if r["round"] >= 25
        ]
    else:
        entries = [
            (part[0], int(part[1]), label["primary"])
            for key, label in accepted_topics.items()
            if (part := key.split("/"))[0] in SUBJECTS[exam - 1]
        ]
        assert len(entries) == (3480 if exam == 1 else 229)
    blocks = Counter((subject, rnd) for subject, rnd, _ in entries)
    per_leaf = Counter(
        (subject, rnd, leaves_from_release[leaf]["area"], leaf)
        for subject, rnd, leaf in entries
    )
    per_area = Counter(
        (subject, rnd, leaves_from_release[leaf]["area"], None)
        for subject, rnd, leaf in entries
    )
    stats = table.to_pylist()
    actual = {
        (r["subject"], r["round"], r["area"], r["leaf"]): r["count"] for r in stats
    }
    assert len(actual) == len(stats) and actual == per_leaf | per_area
    assert min(r["round"] for r in stats) == (25 if config == "topic_stats" else 19)
    assert max(r["round"] for r in stats) == 37
    assert all(
        r["share"] == pytest.approx(r["count"] / blocks[r["subject"], r["round"]])
        for r in stats
    )


@pytest.mark.parametrize(
    "filename,action,pattern",
    [
        ("releases/taxonomy-0.1.1.json", "modify", "SHA-256 mismatch"),
        ("releases/taxonomy-0.1.1.accepted.json", "modify", "SHA-256 mismatch"),
        ("labels/final-0.1.1/overlay.json", "modify", "SHA-256 mismatch"),
        (
            "labels/final/civil_law/25.json",
            "modify",
            "Final-label manifest SHA-256 mismatch",
        ),
        (
            "labels/final/civil_law/25.json",
            "delete",
            "Final-label manifest SHA-256 mismatch",
        ),
    ],
)
def test_modified_topic_inputs_fail_closed(tmp_path, filename, action, pattern):
    shutil.copytree(TOPICS / "releases", tmp_path / "releases")
    for folder in ("final", "final-0.1.1"):
        shutil.copytree(TOPICS / "labels" / folder, tmp_path / "labels" / folder)
    path = tmp_path / filename
    if action == "modify":
        path.write_bytes(
            path.read_bytes() + b"\n"
        )  # Semantically identical JSON still fails the byte pin.
    else:
        path.unlink()
    with pytest.raises(ValueError, match=pattern):
        load_reviewed_topics(tmp_path)


@pytest.mark.parametrize(
    "primary,secondary,pattern",
    [
        (None, [], "Missing accepted primary"),
        ("economics-micro", [], "Not an active same-subject leaf"),  # Area, not leaf.
        ("accounting-decision-uncertainty", [], "Not an active same-subject leaf"),
        ("economics-indifference", ["retired"], "Not an active same-subject leaf"),
        (
            "economics-indifference",
            ["appraisal-law-trust-registration"],
            "Not an active same-subject leaf",
        ),
        ("economics-indifference", ["economics-indifference"], "Duplicate topics"),
    ],
)
def test_invalid_topic_assignments_fail_closed(
    primary, secondary, pattern, leaves_from_release
):
    with pytest.raises(ValueError, match=pattern):
        validate_topic_assignment(
            dict(primary=primary, secondary=secondary),
            (25, "economics", 1),
            leaves_from_release,
            accepted=True,
        )


def test_retired_taxonomy_id_cannot_be_a_leaf():
    taxonomy = dict(
        retired_ids=["retired"],
        subjects=[dict(areas=[dict(topics=[dict(id="retired")])])],
    )
    with pytest.raises(ValueError, match="retired taxonomy leaf"):
        taxonomy_leaves(taxonomy)


def test_missing_topic_and_wrong_printed_source_fail_closed_but_english_is_null(
    leaves_from_release,
):
    assert topic_columns((25, "english", 1), 1, {}, {}) == dict.fromkeys(TOPIC_COLUMNS)
    key = (25, "economics", 1)
    with pytest.raises(ValueError, match="Missing accepted primary"):
        topic_columns(key, 41, leaves_from_release, {})
    labels = {
        key: dict(
            state="accepted", primary="economics-indifference", secondary=[], printed=1
        )
    }
    with pytest.raises(ValueError, match="printed numbers disagree"):
        topic_columns(key, 41, leaves_from_release, labels)


# Frozen Parquet baseline; revised hash updated for the 21b6e8fe ledger snapshot.
PARQUET_BASELINE = {
    "output-1st/data/original/train.parquet": "a2bb8116d1138e3b916d14b289328a41ab44154486d14d7b82f3c908065b4d64",
    "output-1st/data/revised/train.parquet": "1a48e17e010ed62f42243245cc19d632c90c76b51d3ac40fc88bf456464ddd2a",
    "output-1st/data/taxonomy/train.parquet": "38cb16161889f7f37a09efa517ee292cfe4711bb1db53c87f09c56f3c6dad615",
    "output-1st/data/topic_stats/train.parquet": "53ed4260c5061fe92b25ef52791f6ce05edb4f8eb3e3195cade898aa671bc44d",
    "output-1st/data/topic_stats_full/train.parquet": "4d7e70ac6338971ac7d341766f834ff7fe2708194ae44f86e549bb1d77ffc76b",
    "output-2nd/data/original/train.parquet": "2f406d0d000e47e44b6766e5271fca76beab0ac3a1443b7dab6ab421610c4d58",
    "output-2nd/data/taxonomy/train.parquet": "38cb16161889f7f37a09efa517ee292cfe4711bb1db53c87f09c56f3c6dad615",
    "output-2nd/data/topic_stats/train.parquet": "e97ff83b787d4c2d4840a54b2027d554ab6ead7cd9cd462f4a13a410097a6ea3",
    "output-2nd/data/topic_stats_full/train.parquet": "a027f8a88f8274f6d2a9cdb725ebaa9cf68d37a1182800655808e8d56e139be0",
}


def test_frozen_parquet_bytes(output):
    for path, digest in PARQUET_BASELINE.items():
        assert sha256((output / path).read_bytes()).hexdigest() == digest


@pytest.mark.parametrize("exam,folder", [(1, "output-1st"), (2, "output-2nd")])
def test_reviewed_stats_and_card_links(output, exam, folder):
    from build_exam import STATS_SHA256, STATS_GENERATOR_SHA256, load_stats, STATS_ROOT

    dest = output / folder
    files = load_stats(STATS_ROOT, exam)
    assert set(p.name for p in (dest / "stats").iterdir()) == set(files)
    provenance = json.loads((dest / "provenance.json").read_bytes())
    assert provenance["topic_statistics"]["reviewed_source_sha256"] == STATS_SHA256
    assert provenance["topic_statistics"]["generator_sha256"] == STATS_GENERATOR_SHA256
    for name, content in files.items():
        assert (dest / "stats" / name).read_bytes() == content
        assert provenance["file_sha256"][f"stats/{name}"] == sha256(content).hexdigest()
        if name.endswith(".svg"):
            assert sha256(content).hexdigest() == STATS_SHA256[name]
    report = files["REPORT.md"].decode("utf-8")
    assert f"## {exam}차 시험" in report
    assert f"## {3 - exam}차 시험" not in report
    assert "AGPL-3.0-only" in report and "does not predict" in report
    card = (dest / "README.md").read_text(encoding="utf-8")
    links = re.findall(r"\]\((stats/[^)#]+)(?:#[^)]*)?\)", card)
    assert set(links) == {f"stats/{name}" for name in files}
    assert all((dest / link).is_file() for link in links)


def test_changed_reviewed_stats_fail_closed(tmp_path):
    from build_exam import STATS_ROOT, load_stats

    shutil.copytree(STATS_ROOT / "out", tmp_path / "out")
    for name in ("build_stats.py", "requirements.txt"):
        shutil.copyfile(STATS_ROOT / name, tmp_path / name)
    asset = next((tmp_path / "out").glob("1-*.svg"))
    asset.write_bytes(asset.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        load_stats(tmp_path, 1)


def test_next_pr35_exact_scope_and_blob_guard(exam_repo):
    commit = "5a9b3ed3809b7a97a46f8c0501e16140a77794d4"
    pin, root = PINS[1], "appraisal_practice"
    with pytest.raises(ValueError, match=root):
        ReleaseView(exam_repo.root, commit).prove(pin, root)
    view = ReleaseView(exam_repo.root, commit, hf_next=True)
    snap = view.snapshot(pin, (root,))
    proof = view.receipt()["proofs"][f"{pin}:{root}"]
    assert proof["oid"] == "07b352ab89c5548f12ae09c8badf088c72fd1a22"
    assert proof["legacy_oid"] == "c5e0bd49195dcf8d501c0d9c9fad7dc0234005e4"
    with pytest.raises(ValueError, match="legacy-map row does not prove"):
        snap.read(["appraisal_practice/20/figures/01-1.png"])
    assert ReleaseView(exam_repo.root, commit + "^", hf_next=True).prove(pin, root)


def test_next_pr35_rejects_changed_tree(exam_repo, monkeypatch):
    view = ReleaseView(exam_repo.root, exam_repo.commit, hf_next=True)
    real_git = release_compat.git

    def altered(repo, *args, **kwargs):
        if args == (
            "rev-parse",
            "--verify",
            f"{view.commit}:second/appraisal_practice",
        ):
            return b"07b352ab89c5548f12ae09c8badf088c72fd1a23"
        return real_git(repo, *args, **kwargs)

    monkeypatch.setattr(release_compat, "git", altered)
    with pytest.raises(ValueError, match="appraisal_practice"):
        view.prove(PINS[1], "appraisal_practice")
    assert not view.proofs


PR89_COMMIT = "b6906e5299c270ecb5529cea4c04dcbee689c9c4"
PR89_ROOT = "revised/civil_law"
PR89_PATH = f"{PR89_ROOT}/20/26.yaml"


def test_next_pr89_exact_scope_and_blob_guard(exam_repo):
    parent = ReleaseView(exam_repo.root, PR89_COMMIT + "^")
    old = parent.snapshot(REVISED_PIN, (PR89_ROOT,))
    strict = ReleaseView(exam_repo.root, PR89_COMMIT)
    with pytest.raises(ValueError, match=PR89_ROOT):
        strict.prove(REVISED_PIN, PR89_ROOT)
    assert not strict.proofs

    view = ReleaseView(exam_repo.root, PR89_COMMIT, hf_next=True)
    current = view.snapshot(REVISED_PIN, ("revised",))
    assert current.read([PR89_PATH]) == source_blobs(
        ExamCommit(exam_repo.root, PR89_COMMIT), REVISED_PIN, [PR89_PATH]
    )
    assert json.loads(old.read([PR89_PATH])[PR89_PATH])["revision"] == 1
    assert json.loads(current.read([PR89_PATH])[PR89_PATH])["revision"] == 2
    assert view.receipt()["proofs"][f"{REVISED_PIN}:{PR89_ROOT}"] == {
        "new_path": f"first/{PR89_ROOT}",
        "kind": "hf-next-pr89",
        "legacy_oid": "bcfbc2d89b473903c1029dc3edf57265672f2e98",
        "oid": "9e168887aa8549dab238005f35ee7981ac67c56d",
        "replacement": {
            "new_path": f"first/{PR89_PATH}",
            "legacy_blob_oid": old.blobs[PR89_PATH].decode("ascii"),
            "blob_oid": current.blobs[PR89_PATH].decode("ascii"),
        },
    }
    with pytest.raises(ValueError, match="proven #89 replacement"):
        view.check_blob(REVISED_PIN, PR89_PATH, old.blobs[PR89_PATH])
    sibling = f"{PR89_ROOT}/20/27.yaml"
    assert current.read([sibling]) == old.read([sibling])
    with pytest.raises(ValueError, match="legacy-map row does not prove"):
        view.check_blob(REVISED_PIN, sibling, current.blobs[PR89_PATH])


@pytest.mark.parametrize(
    ("tamper", "message"),
    [
        ("tree", "release pin"),
        ("diff", "Unexpected #89 tree changes"),
        ("legacy", "legacy-map row does not prove the #89 base ledger"),
    ],
)
def test_next_pr89_rejects_unproven_change(exam_repo, monkeypatch, tamper, message):
    view = ReleaseView(exam_repo.root, PR89_COMMIT, hf_next=True)
    real_git = release_compat.git

    def altered(repo, *args, **kwargs):
        result = real_git(repo, *args, **kwargs)
        if tamper == "tree" and args == (
            "rev-parse",
            "--verify",
            f"{view.commit}:first/{PR89_ROOT}",
        ):
            return git(repo, "rev-parse", f"{view.commit}:first/revised/accounting")
        if tamper == "diff" and args[0] == "diff-tree":
            return result + result.replace(b"20/26.yaml", b"20/27.yaml")
        return result

    monkeypatch.setattr(release_compat, "git", altered)
    if tamper == "legacy":
        view.rows[("kapa_edu_1", PR89_PATH)]["intentional_change"] = "unproven"
    with pytest.raises(ValueError, match=message):
        view.prove(REVISED_PIN, PR89_ROOT)
    assert not view.proofs


def test_release_view_rejects_wrong_subtree(exam_repo, monkeypatch):
    spec = release_compat.RELEASES[PINS[1]]
    trees = {**spec["trees"], "appraisal_theory": spec["trees"]["compensation_law"]}
    monkeypatch.setitem(release_compat.RELEASES, PINS[1], {**spec, "trees": trees})
    with pytest.raises(ValueError, match="appraisal_theory"):
        ReleaseView(exam_repo.root, exam_repo.commit).snapshot(
            PINS[1], ("appraisal_theory",)
        )


def test_release_view_rejects_unproven_and_changed_paths(exam_repo):
    view = ReleaseView(exam_repo.root, exam_repo.commit)
    with pytest.raises(ValueError, match="not covered"):
        view.snapshot(PINS[0], ("tools",))
    snap = view.snapshot(REVISED_PIN, ("revised",))
    with pytest.raises(
        ValueError, match="no proven root"
    ):  # README.md changed in kapa_exam (legacy-map)
        snap.read(["revised/README.md"])
    with pytest.raises(ValueError, match="legacy-map row does not prove"):
        view.check_blob(PINS[0], "civil_law/25/01.tex", b"0" * 40)
    assert len(snap.read(["revised/appraisal_law/37/13.yaml"])) == 1
    assert (
        view.proofs[f"{REVISED_PIN}:revised/appraisal_law"]["kind"] == "object"
    )  # subtree proven on read


def test_release_view_rejects_other_legacy_source(exam_repo, monkeypatch):
    spec = release_compat.RELEASES[PINS[0]]
    monkeypatch.setitem(release_compat.RELEASES, PINS[0], {**spec, "bridge": PINS[0]})
    with pytest.raises(ValueError, match="bridge"):
        ReleaseView(exam_repo.root, exam_repo.commit).snapshot(PINS[0], ("civil_law",))


def test_public_tree_has_no_private_labels():
    assert not [p for p in PRIVATE_LABELS if (TOPICS / p).exists()]
    assert set(PRIVATE_LABELS) <= set(private_inputs.pins())


def test_missing_private_inputs_fail_closed(exam_repo, tmp_path):
    run = run_build(exam_repo, tmp_path / "out")
    assert (
        run.returncode == 1
        and "--private-labels" in run.stderr
        and "--public-only" in run.stderr
    )
    assert not (tmp_path / "out").exists()
    run = run_build(
        exam_repo, tmp_path / "out2", "--private-labels", tmp_path / "empty"
    )
    assert run.returncode == 1 and "missing 18" in run.stderr
    assert not (tmp_path / "out2").exists()


def test_public_only_build_withholds_private_outputs(exam_repo, tmp_path, request):
    run = run_build(exam_repo, tmp_path / "out", "--public-only")
    assert run.returncode == 0, run.stderr
    result = json.loads(run.stdout)
    assert result["withheld"] and "topic_stats_full" not in result["second_exam"]
    second = tmp_path / "out" / "output-2nd"
    assert (
        not (second / "data/topic_stats_full").exists()
        and not (second / "stats").exists()
    )
    assert not (second / "provenance.json").exists()
    assert result["first_exam"] == CONFIG_COUNTS[0]
    root = tmp_path / "out" / "output-1st"
    for name in ("original", "revised", "evaluation_history"):
        data = pq.read_table(root / "data" / name / "train.parquet")
        assert data.num_rows == 2520 and data.schema.field("difficulty") == pa.field(
            "difficulty", pa.int32()
        )
        assert all(
            int(r["source_path"].split("/")[1]) >= 25 and r["difficulty"] in range(1, 5)
            for r in data.to_pylist()
        )
    if PRIVATE_DIR:  # every public-only file equals the full build's file
        full = request.getfixturevalue("output")
        for root in (tmp_path / "out" / "output-1st", second):
            for path in root.rglob("*"):
                if path.is_file():
                    rel = path.relative_to(tmp_path / "out")
                    assert path.read_bytes() == (full / rel).read_bytes(), rel


@needs_private
def test_tampered_private_input_fails_closed(exam_repo, tmp_path):
    private = tmp_path / "private"
    for rel in PRIVATE_LABELS:
        (private / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(PRIVATE_DIR) / rel, private / rel)
    target = private / PRIVATE_LABELS[0]
    target.write_bytes(target.read_bytes().replace(b'"accepted"', b'"pending"', 1))
    run = run_build(exam_repo, tmp_path / "out", "--private-labels", private)
    assert (
        run.returncode == 1
        and "SHA-256 mismatch 1" in run.stderr
        and PRIVATE_LABELS[0] in run.stderr
    )
    assert not (tmp_path / "out").exists()


def test_private_label_in_public_tree_is_rejected(tmp_path):
    shutil.copytree(
        TOPICS,
        tmp_path,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    leaked = tmp_path / PRIVATE_LABELS[0]
    leaked.parent.mkdir(parents=True, exist_ok=True)
    leaked.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="must not be in"):
        load_reviewed_topics(tmp_path)


@pytest.fixture(scope="session")
def public_builds(exam_repo, tmp_path_factory):
    """Public-only builds of both releases; no private input needed."""
    outs = {}
    for release in build_exam.RELEASE_MODES:
        out = tmp_path_factory.mktemp(f"public-{release}") / "out"
        run = run_build(exam_repo, out, "--public-only", release=release)
        assert run.returncode == 0, run.stderr
        assert json.loads(run.stdout)["release"] == release
        outs[release] = out
    return outs


def file_digests(root):
    return {
        p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*")
        if p.is_file()
    }


def published_record(release):
    return json.loads(RELEASE_RECORDS[release].read_bytes())


def published_digests(nickname, release):
    files = published_record(release)["published"][f"kapanet-dev/kapa-exam-{nickname}"][
        "files"
    ]
    return {
        name: entry["sha256"]
        for name, entry in files.items()
        if name != ".gitattributes"
    }


@pytest.mark.parametrize("release", build_exam.FROZEN_RELEASES)
def test_frozen_public_build_matches_published_release(public_builds, release):
    for exam, nickname in NICKNAMES.items():
        files = published_digests(nickname, release)
        produced = file_digests(public_builds[release] / f"output-{nickname}")
        if exam == 1:
            assert produced == files
        else:  # public-only withholds topic_stats_full, stats/ and provenance.json
            assert (
                {"README.md", "data/original/train.parquet"}
                <= produced.keys()
                < files.keys()
            )
            assert all(files[name] == digest for name, digest in produced.items())
    card = (public_builds[release] / "output-1st" / "README.md").read_text(
        encoding="utf-8"
    )
    commit = build_exam.frozen(release)["commit"]
    assert (
        f"kapanet-dev/kapa_exam@{commit}" in card
    )  # the published card is frozen as released


@needs_private
@pytest.mark.parametrize("release", build_exam.FROZEN_RELEASES)
def test_frozen_full_build_reproduces_published_release(
    exam_repo, output, tmp_path, release
):
    commit = build_exam.frozen(release)["commit"]
    receipt = tmp_path / "receipt.json"
    run = run_build(
        exam_repo,
        tmp_path / "out",
        "--receipt",
        receipt,
        "--private-labels",
        PRIVATE_DIR,
        release=release,
    )
    assert run.returncode == 0, run.stderr
    assert json.loads(receipt.read_bytes())["kapa_exam_commit"] == commit
    assert json.loads(receipt.read_bytes())["release"] == release
    for nickname in NICKNAMES.values():
        root = tmp_path / "out" / f"output-{nickname}"
        assert file_digests(root) == published_digests(
            nickname, release
        )  # every uploaded file, byte for byte
        provenance = json.loads((root / "provenance.json").read_bytes())
        assert provenance["source_shas"] == {"kapa_exam": commit}
        for path in (root / "data").rglob("*.parquet"):
            if nickname == "1st" and path.parent.name in ("original", "revised"):
                continue
            assert (
                path.read_bytes()
                == (output / f"output-{nickname}" / path.relative_to(root)).read_bytes()
            )


@pytest.mark.parametrize("release", build_exam.FROZEN_RELEASES)
def test_frozen_release_rejects_another_exam_commit(exam_repo, tmp_path, release):
    other = (
        git(exam_repo.root, "rev-parse", f"{build_exam.frozen(release)['commit']}^")
        .decode()
        .strip()
    )
    run = run_build(
        exam_repo, tmp_path / "out", "--public-only", release=release, commit=other
    )
    assert (
        run.returncode == 1
        and f"--release {release} reproduces kapa_exam" in run.stderr
    )
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("release", build_exam.FROZEN_RELEASES)
def test_frozen_record_matches_pins_and_cards(release):
    pins = build_exam.frozen(release)
    raw = RELEASE_RECORDS[release].read_bytes()
    assert (
        sha256(raw).hexdigest() == pins["record_sha256"]
        and pins["record"] == RELEASE_RECORDS[release]
    )
    record = json.loads(raw)
    assert record["release"] == release and record["kapa_exam_commit"] == pins["commit"]
    assert record["card_templates"] == {
        f"publishing/hf-exam/release-{release}/dataset_card_{exam}.md": digest
        for exam, digest in pins["card_sha256"].items()
    }
    assert set(record["published"]) == set(build_exam.HF_REPOS.values())
    for exam in NICKNAMES:  # the frozen cards are the templates of the pinned commit
        blob = git(
            EXAM_REPO,
            "cat-file",
            "blob",
            f"{pins['commit']}:publishing/hf-exam/dataset_card_{exam}.md",
        )
        assert (pins["cards"] / f"dataset_card_{exam}.md").read_bytes() == blob
        assert sha256(blob).hexdigest() == pins["card_sha256"][exam]
    for release_record in record["published"].values():
        for entry in release_record[
            "files"
        ].values():  # each file was checked against the remote metadata
            assert (
                entry.get("lfs_sha256_matches") is True
                or entry.get("git_blob_oid_matches") is True
            )


@pytest.mark.parametrize("release", build_exam.FROZEN_RELEASES)
def test_frozen_stats_are_byte_copies_of_the_pinned_commit(release):
    root, generator, outputs = build_exam.stats_pins(release)
    assert (
        root == build_exam.STATS_ROOT / f"release-{release}"
    )  # never the live out/ that next regenerates
    commit = build_exam.frozen(release)["commit"] if release == "v3" else None
    for name, digest in generator.items():
        assert sha256((root / name).read_bytes()).hexdigest() == digest
    for name, digest in outputs.items():
        data = (root / "out" / name).read_bytes()
        assert sha256(data).hexdigest() == digest
        if commit:
            assert data == git(
                EXAM_REPO,
                "cat-file",
                "blob",
                f"{commit}:publishing/topic-stats/out/{name}",
            )
    assert {p.name for p in (root / "out").iterdir()} == set(outputs)


def test_v2_record_continues_v1():
    record = published_record("v2")
    v1 = json.loads(GATE3.read_bytes())["published"]
    assert set(record["published"]) == set(v1) == set(build_exam.HF_REPOS.values())
    for repo, release in record["published"].items():
        assert release["parent"] == v1[repo]["revision"]
        changed = {
            name
            for name, entry in release["files"].items()
            if v1[repo]["files"][name]["sha256"] != entry["sha256"]
        }
        assert release["files"].keys() == v1[repo]["files"].keys() and changed == {
            "README.md",
            "provenance.json",
        }


def test_v3_record_continues_v2():
    record, v2 = published_record("v3"), published_record("v2")["published"]
    assert record["supersedes"] == {
        "release": "v2",
        "record": "shared/provenance/release-v2.json",
        "revisions": {repo: v2[repo]["revision"] for repo in v2},
    }
    for repo, release in record["published"].items():
        assert release["parent"] == v2[repo]["revision"]
        assert release["files"].keys() == v2[repo]["files"].keys()
        changed = {
            name
            for name, entry in release["files"].items()
            if v2[repo]["files"][name]["sha256"] != entry["sha256"]
        }
        assert changed == set(release["changed_from_parent"])
        # Only the cards, provenance and the regenerated statistics changed; data/ and .gitattributes are the same bytes.
        assert {"README.md", "provenance.json"} <= changed
        assert all(
            name in {"README.md", "provenance.json"} or name.startswith("stats/")
            for name in changed
        )
    # The v3 statistics pins are the reviewed outputs that the published v3 provenance cites.
    for exam, nickname in NICKNAMES.items():
        files = record["published"][f"kapanet-dev/kapa-exam-{nickname}"]["files"]
        for name, entry in files.items():
            if name.startswith("stats/") and name != "stats/REPORT.md":
                assert (
                    build_exam.STATS_V3_SHA256[name.removeprefix("stats/")]
                    == entry["sha256"]
                )


def test_next_release_cites_kapa_exam(exam_repo, public_builds):
    commit = exam_repo.commit
    for exam, nickname in NICKNAMES.items():
        root = public_builds["next"] / f"output-{nickname}"
        prefix = build_exam.EXAM_PREFIX[exam]
        card = (root / "README.md").read_text(encoding="utf-8")
        assert f"kapanet-dev/kapa_exam@{commit}" in card
        assert (
            f"github.com/kapanet-dev/kapa_exam/tree/{commit}/{prefix.rstrip('/')}"
            in card
        )
        assert (
            f"github.com/kapanet-dev/kapa_exam/blob/{commit}/{prefix}docs/SOURCES.md"
            in card
        )
        assert "github.com/kapanet-dev/kapa_edu" not in card and "{{" not in card
        assert PINS[exam - 1] not in card
        front = yaml.safe_load(card.split("---", maxsplit=2)[1])
        assert front["size_categories"] == [
            ("1K<n<10K", "n<1K")[exam - 1]
        ]  # rendered from the original row count
        assert (
            front["tags"] == ["real-estate", "korea", "appraisal", "exam"]
            and "(비공식)" in front["pretty_name"]
        )
        assert (
            "https://github.com/kapanet-dev/kapa_exam/issues" in card
            and "## 무결성 확인" in card
        )
        for release in build_exam.FROZEN_RELEASES:
            frozen = public_builds[release] / f"output-{nickname}"
            for path in (root / "data").rglob("*.parquet"):
                if exam == 1 and path.parent.name in (
                    "original",
                    "revised",
                    "evaluation_history",
                ):
                    continue
                assert (
                    path.read_bytes() == (frozen / path.relative_to(root)).read_bytes()
                )
    root = public_builds["next"] / "output-1st"
    provenance = json.loads((root / "provenance.json").read_bytes())
    assert provenance["source_shas"] == {"kapa_exam": commit}
    assert provenance["source_paths"] == {"kapa_exam": "first/"}
    assert provenance["revised_source_sha"] == commit
    assert provenance["legacy_source_shas"] == {
        "kapa_edu_1": PINS[0],
        "kapa_edu_1_revised": REVISED_PIN,
    }
    assert provenance["legacy_map"] == "shared/provenance/legacy-map.json"
    assert provenance["file_sha256"] == {
        k: v for k, v in file_digests(root).items() if k != "provenance.json"
    }


def test_next_and_frozen_source_records():
    for release in build_exam.FROZEN_RELEASES:
        assert build_exam.source_record(
            release, 2, "c" * 40
        ) == build_exam.source_record("next", 2, "c" * 40)
    with pytest.raises(ValueError, match="Unknown release"):
        build_exam.source_record("v1", 2, "c" * 40)
    sha, record, revised = build_exam.source_record("next", 2, "c" * 40)
    assert sha == revised == "c" * 40 and record["source_shas"] == {
        "kapa_exam": "c" * 40
    }
    assert record["source_paths"] == {"kapa_exam": "second/"} and record[
        "legacy_source_shas"
    ] == {"kapa_edu_2": PINS[1]}


@pytest.mark.parametrize("release", build_exam.FROZEN_RELEASES)
def test_frozen_output_differing_from_published_fails_closed(tmp_path, release):
    check = (
        build_exam.check_published_v2
        if release == "v2"
        else (lambda *args: build_exam.check_published(*args, release=release))
    )
    (tmp_path / "README.md").write_text("changed", encoding="utf-8")
    published = {
        "kapanet-dev/kapa-exam-1st": {
            "files": {
                ".gitattributes": {"sha256": "0" * 64},
                "README.md": {"sha256": "1" * 64},
            }
        }
    }
    with pytest.raises(ValueError, match=f"{release} output differs.*README.md"):
        check(tmp_path, 1, False, published)
    published["kapanet-dev/kapa-exam-1st"]["files"]["README.md"]["sha256"] = sha256(
        b"changed"
    ).hexdigest()
    check(tmp_path, 1, False, published)
    (tmp_path / "extra.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="extra.json"):
        check(tmp_path, 1, False, published)


def test_frozen_v3_check_uses_the_v3_record(tmp_path):
    (tmp_path / "README.md").write_bytes(b"x")
    with pytest.raises(
        ValueError,
        match="v3 output differs from the published kapanet-dev/kapa-exam-1st",
    ):
        build_exam.check_published(tmp_path, 1, False)


def test_size_category_buckets():
    assert [
        build_exam.size_category(n) for n in (0, 156, 999, 1000, 2520, 9999, 10_000)
    ] == ["n<1K", "n<1K", "n<1K", "1K<n<10K", "1K<n<10K", "1K<n<10K", "10K<n<100K"]


@pytest.mark.parametrize("release", build_exam.FROZEN_RELEASES)
@pytest.mark.parametrize("exam", (1, 2))
def test_frozen_card_is_pinned(tmp_path, monkeypatch, exam, release):
    tag, cards = release.upper(), build_exam.frozen(release)["cards"]
    assert build_exam.card_template(release, exam) == (
        cards / f"dataset_card_{exam}.md"
    ).read_text(encoding="utf-8")
    shutil.copytree(cards, tmp_path / "cards")
    card = tmp_path / "cards" / f"dataset_card_{exam}.md"
    card.write_bytes(card.read_bytes().replace(b"kapa_exam", b"kapa_edu_1", 1))
    monkeypatch.setattr(build_exam, f"{tag}_CARDS", tmp_path / "cards")
    with pytest.raises(ValueError, match=f"Frozen {release} card"):
        build_exam.card_template(release, exam)


@pytest.mark.parametrize("release", build_exam.FROZEN_RELEASES)
def test_published_record_is_pinned(tmp_path, monkeypatch, release):
    tag, commit = release.upper(), build_exam.frozen(release)["commit"]
    assert set(build_exam.published_release(release)) == set(
        build_exam.HF_REPOS.values()
    )
    record = tmp_path / f"release-{release}.json"
    raw = RELEASE_RECORDS[release].read_bytes()
    for tampered in (raw + b" ", raw.replace(b'"sha256": "a', b'"sha256": "b', 1)):
        assert tampered != raw
        record.write_bytes(tampered)
        monkeypatch.setattr(build_exam, f"{tag}_PUBLISHED", record)
        with pytest.raises(
            ValueError, match="Published-release record SHA-256 mismatch"
        ):
            build_exam.published_release(release)
    # A record re-pinned for another commit is still rejected.
    other = raw.replace(commit.encode(), b"0" * 40)
    record.write_bytes(other)
    monkeypatch.setattr(
        build_exam, f"{tag}_PUBLISHED_SHA256", sha256(other).hexdigest()
    )
    with pytest.raises(ValueError, match=f"not {release} at"):
        build_exam.published_release(release)


def test_release_must_be_explicit(exam_repo, tmp_path):
    run = run_build(exam_repo, tmp_path / "out", "--public-only", release=None)
    assert run.returncode == 2 and "--release" in run.stderr
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("exam", (1, 2))
def test_next_card_explains_subset_and_split(exam):
    card = build_exam.card_template("next", exam)
    assert "subset(config)" in card and "단일 split" in card
    assert "같은 커밋" in card and "출제 예측값이 아닙니다" in card
    assert ("- config_name: revised" in card) == (exam == 1)


@pytest.mark.parametrize(
    "field,value",
    [
        ("difficulty", "0"),
        ("difficulty", "5"),
        ("difficulty", "1.0"),
        ("steps", "01"),
        ("reading", ""),
        ("knowledge", "-1"),
        ("revision", "1"),
        ("as_of", "2026-01-01"),
        ("hash", "a" * 64),
        ("eligible", "1"),
        ("status", "valid"),
        ("review_state", "accepted"),
    ],
)
def test_score_requires_exact_version(field, value):
    raw = b"original\r\n"
    row = dict(
        id="civil_law/25/01",
        status="unreviewed",
        as_of="",
        revision="",
        hash=sha256(b"original\n").hexdigest(),
        steps="1",
        knowledge="2",
        reading="4",
        difficulty="2",
        review_state="unreviewed",
        eligible="0",
    )
    assert build_exam.score_entry(row, None, raw, None, None, "new")["difficulty"] == 2
    with pytest.raises(ValueError):
        build_exam.score_entry({**row, field: value}, None, raw, None, None, "new")


def test_next_build_rejects_swapped_revised_source_paths(tmp_path, monkeypatch):
    originals = [
        dict(
            round=37,
            subject="civil_law",
            question_no=n,
            source_path=f"civil_law/37/{n:02}.tex",
        )
        for n in (1, 2)
    ]
    revised = [
        dict(row, has_accepted_revision=False, ledger_status=None) for row in originals
    ]
    revised[0]["source_path"], revised[1]["source_path"] = (
        revised[1]["source_path"],
        revised[0]["source_path"],
    )
    assert {r["source_path"] for r in revised} == {r["source_path"] for r in originals}

    monkeypatch.setattr(
        build_exam,
        "ReleaseView",
        lambda *_args, **_kwargs: SimpleNamespace(repo=tmp_path, commit="mock"),
    )
    monkeypatch.setattr(build_exam, "git", lambda *_args: b"")
    monkeypatch.setattr(private_inputs, "pins", lambda _manifest: {})
    monkeypatch.setattr(build_exam, "load_reviewed_topics", lambda *_args: ({}, {}))
    monkeypatch.setattr(
        build_exam,
        "collect",
        lambda exam, *_args, **_kwargs: (originals, revised) if exam == 1 else ([], []),
    )
    first_out, second_out = tmp_path / "first", tmp_path / "second"
    with pytest.raises(
        ValueError, match="revised: source_path disagrees with question identity"
    ):
        build_exam.build(
            tmp_path / "repo", None, first_out, second_out, public_only=True
        )
    assert not first_out.exists() and not second_out.exists()


def test_local_only_history_and_public_boundary(exam_repo, tmp_path):
    run = run_build(exam_repo, tmp_path / "local", "--public-only", "--local-only")
    assert run.returncode == 0, run.stderr
    root = tmp_path / "local" / "output-1st"
    assert json.loads((root / "provenance.json").read_bytes())["local_only"]
    original, revised, history = [
        pq.read_table(root / "data" / name / "train.parquet").to_pylist()
        for name in ("original", "revised", "evaluation_history")
    ]
    assert len(original) == len(revised) == len(history) == 3480
    assert sum(r["round"] < 25 for r in original) == 960
    ledger = json.loads(source_blobs(exam_repo, REVISED_PIN, [PR89_PATH])[PR89_PATH])
    assert (
        sum(len(r["evaluations"]) for r in history) == 3480 + 1166 + ledger["revision"]
    )
    by_id = {r["source_path"]: r for r in history}
    assert len(by_id) == 3480
    civil = by_id["civil_law/20/26.tex"]["evaluations"]
    assert civil[-1]["revision"] == ledger["revision"]
    assert civil[-1]["hash"] == ledger["content_sha256"]
    build_exam.verify_question_join(original, revised)
    for a, b in zip(original, revised, strict=True):
        record = by_id[a["source_path"]]
        assert record["id"] + ".tex" == a["source_path"]
        events = record["evaluations"]
        assert events[0]["kind"] == "original"
        assert events[0]["difficulty"] == a["difficulty"] in range(1, 5)
        assert events[-1]["difficulty"] == b["difficulty"] in range(1, 5)
        assert not any(e["eligible"] for e in events[:-1])
        assert events[-1]["revision"] == b["ledger_revision"]
        assert [e["revision"] for e in events[1:]] == list(
            range(1, (b["ledger_revision"] or 0) + 1)
        )
        for e in events[1:]:
            ledger = json.loads(e["ledger_json"])
            assert ledger["content_sha256"] == e["hash"]
            assert ledger["revision"] == e["revision"]
            assert ledger["basis"] is not None
