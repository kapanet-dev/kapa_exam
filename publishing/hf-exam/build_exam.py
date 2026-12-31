#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Build the local Hugging Face export of the exam datasets from one kapa_exam commit.

The exam sources are read from ``first/`` and ``second/`` of a kapa_exam commit through
``publishing/release_compat.py``, which proves offline (subtree OIDs + legacy-map rows) that
they are the bytes of the label-source pins below. ``--release`` selects what the output cites:

* ``v3`` reproduces the last published release (HF kapa-exam-1st 4917790, kapa-exam-2nd
  6bc2f1b, built with ``next`` at kapa_exam fdbc173) byte for byte: it reads that pinned
  kapa_exam commit, uses the frozen cards in ``release-v3/`` and statistics in
  ``topic-stats/release-v3``, and checks every output file
  against the published SHA-256s recorded in ``shared/provenance/release-v3.json`` before the
  build succeeds. The check is offline.
* ``v2`` reproduces the previous release (HF kapa-exam-1st b07e9da, kapa-exam-2nd 3e4fec0,
  built with ``next`` at kapa_exam d055672) the same way (``release-v2/``,
  ``topic-stats/release-v2``, ``shared/provenance/release-v2.json``).
* ``next`` is the next release: the cards (``dataset_card_{1,2}.md``) and provenance.json cite
  ``kapanet-dev/kapa_exam`` at the kapa_exam commit with the ``first/``/``second/`` paths;
  the legacy pins appear only as recorded label-source IDs (see the legacy map).

The kapa_exam commit and the proofs go to the separate ``--receipt`` file.

Per-question labels for 2nd-exam rounds 19-24 are private inputs (publishing/private_inputs.py):
they are needed only for the 2nd-exam ``topic_stats_full`` config, its ``stats/`` files and its
provenance, and are supplied with ``--private-labels DIR`` (SHA-256 pinned in shared/manifest.json).
Without them the build fails closed; ``--public-only`` builds every output that does not need them
and withholds those three.
"""

import argparse
from collections import Counter, defaultdict
import csv
import tomllib
from hashlib import sha256
import io
import json
from pathlib import Path
import posixpath
import re
import runpy
import subprocess
import sys

import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from release_compat import REPO_ROOT, ReleaseView, git  # noqa: E402
import private_inputs  # noqa: E402

# Release pins: cited by the published provenance and the approved label shards.
PINS = {
    "kapa_edu_1": "b82ed982e5dc6f01a3bd65553846e4bd5516e329",
    "kapa_edu_2": "1cdd53d0fc4b5f3c7b8c156c1c54dcaf895ce5cd",
}
REVISED_PIN = "21b6e8fe310c6e997053eafcb4530469edaa7d62"
RELEASE_MODES = ("v3", "v2", "next")
EXAM_PREFIX = {1: "first/", 2: "second/"}
# Frozen published releases (each = ``next`` built at its exam commit): the kapa_exam commit it cites,
# byte copies of that commit's card templates, and the published file SHA-256s.
# Last published release: v3.
V3_EXAM_COMMIT = "fdbc173042c1b728985cd1308f797cc72d099a04"
V3_CARDS = Path(__file__).resolve().parent / "release-v3"
V3_CARD_SHA256 = {
    1: "0e69f98c4d031eec31f9b8c5ccaad46bb6a6b288576fdf650df18cc940ca829a",
    2: "bbfef37d264ed1a3b00b6d2bc2639b5cdfc7bde42c5a5c31450c43de6fc19d7f",
}
V3_PUBLISHED = REPO_ROOT / "shared" / "provenance" / "release-v3.json"
V3_PUBLISHED_SHA256 = "c3b9a2ba1e537f0780ff6cd70ef5a09d841577c288f11a6f97e34004dcd6eadc"
# Previous release: v2.
V2_EXAM_COMMIT = "d055672ebb9582580cc28af23f53bfb34d17449b"
V2_CARDS = Path(__file__).resolve().parent / "release-v2"
V2_CARD_SHA256 = {
    1: "96471fd55f3d20068cba21310bfada8939eb5cd616ecf529dcd99317a85ab349",
    2: "a3d5386afe825780345021ffd3fadf1e220d23b7bfbad0bfe1c59edcfefec10a",
}
V2_PUBLISHED = REPO_ROOT / "shared" / "provenance" / "release-v2.json"
V2_PUBLISHED_SHA256 = "b7283dd7d36ea2134a7db747a9169c12836dfd2b29417d08948ef2f2ed3fab58"
HF_REPOS = {1: "kapanet-dev/kapa-exam-1st", 2: "kapanet-dev/kapa-exam-2nd"}
PLATFORM_FILES = {".gitattributes"}  # created by HF, not by this builder
ROUNDS = range(25, 38)
SUBJECTS = (
    ("civil_law", "economics", "real_estate", "appraisal_law", "accounting"),
    ("appraisal_practice", "appraisal_theory", "compensation_law"),
)
QUESTION_COUNTS = ({"original": 2520, "revised": 2520}, {"original": 156})
TOPICS_ROOT = Path(__file__).resolve().parent.parent / "exam-topics"
TAXONOMY_VERSION = "0.1.1"
BASE_TAXONOMY_VERSION = "0.1.0"
BASE_TAXONOMY_SHA256 = (
    "2b46f1fe944c487c296225dfe45dcf201e60ed20b730e054766feea3dd79400b"
)
TAXONOMY_SHA256 = "8915efe41126ac662a694c117b0e2d1eb92176674d785da2234f5f655b7c1e1f"
ACCEPTANCE_SHA256 = "0a702c5cc0c5b6d7fed52f21081195cf02565cadaa55ce472c92fbd06fd71134"
OVERLAY_SHA256 = "d70ee904c693fcf192b7c4ca33c1280bccba432a744b8d77bb621e6c832aa9e1"
LABELS_MANIFEST_SHA256 = (
    "7b97c9a5f2a91d327ecc54703056de16bd8aa1ec696858c39873ba6114c99390"
)
# Reviewed statistics: v2 and v3 are frozen published releases (topic-stats/release-v2, release-v3); next uses the current generator
# (대분류-grouped matrix, topic-stats/out). The .csv matrices are reviewed outputs that are not copied into the HF repos.
STATS_ROOT = Path(__file__).resolve().parent.parent / "topic-stats"
STATS_V2_ROOT = STATS_ROOT / "release-v2"
STATS_V2_SHA256 = {
    "1-accounting-areas.svg": "22f055ca4bed2b7708b1ac9350b9bb85039bb38a30ecb8f03fbc2a53224482a4",
    "1-accounting-heatmap.svg": "aa57c7dcd50f1aa4a28db36b462c603c7a8f202cb7f73ca41258c580bd220669",
    "1-appraisal_law-areas.svg": "ea731218b5fd99c6008c8e8d84bb87f4872256f205bc6f6972a593ff5558f30f",
    "1-appraisal_law-heatmap.svg": "25873b42bf9d41961c555b25b67daa519014e12cac48fc44ca214653e20856dc",
    "1-civil_law-areas.svg": "4a0b08bc155babe3785fc391aa30f09cb826646caba7356ed7f59460ae61e900",
    "1-civil_law-heatmap.svg": "a260c1938540581f2b649e8129c4d55b88fdb2d793f132d1ac8c2deca1533a70",
    "1-economics-areas.svg": "8cbc221ff617085d45fbb1ff66187d58a8b843bfc58d7e62b6b940a44d907bc5",
    "1-economics-heatmap.svg": "a20c779fd2d9657adf30c184061a551ce24c2b13b0cc8530050d69c1e982db73",
    "1-real_estate-areas.svg": "587deaa3277e50f550e1aabe3563cfb85696921bf0b2f9add0d46a124337ac09",
    "1-real_estate-heatmap.svg": "d19a3bb6d083a4cb0103ecc59c39cc72b14b8fcd4abf8ec1993c0a801944be1f",
    "2-appraisal_practice-areas.svg": "cb05bb6ff861d5d280c245a8615b5bb7fd1301f9992130b0c2176f7f1bdaa0e7",
    "2-appraisal_practice-heatmap.svg": "5c15a47059ad09d38f97341a963384c111ef93a312b52d338c3bc32c8fbcc32f",
    "2-appraisal_theory-areas.svg": "5636c9685b6e1c3c94b575a85bc57e63dc7607d5bb7e42ad7a2a408f868dcc07",
    "2-appraisal_theory-heatmap.svg": "09760632330b1ef523dbf7a407b0aace651bd6089b3c4702293644319c39178a",
    "2-compensation_law-areas.svg": "48a8d47f820833853b61a40bc8a354f8caf7d30859a9bf1bd8b52a64a8e83bfa",
    "2-compensation_law-heatmap.svg": "94c65b09ae3fb11771567d917e21c6b201ec1b1296fffbab26642f2a10dfffa1",
    "REPORT.md": "30d23efb4a9b67b6da82d778422f3a1bd6bd90f211275e0b47db54c4b1581dfd",
}
STATS_V2_GENERATOR_SHA256 = {
    "build_stats.py": "3e003b849a187275ca873d24a6341dfdf3b63617d3c2a1f8ade1946ed6704aa8",
    "requirements.txt": "0f53f66c64af2a3eafd35c242e7ab9798f81025eaa1071b05fac61000c8edcb5",
}
STATS_SHA256 = {
    "1-accounting-areas.svg": "22f055ca4bed2b7708b1ac9350b9bb85039bb38a30ecb8f03fbc2a53224482a4",
    "1-accounting-heatmap.svg": "6d7f9db97478fb5648225184b2073441bac5b6c092a0866bed704c527249acd7",
    "1-accounting-topic-matrix.csv": "813f36c7504bdb6b3a9ba2a17f0aa96bf87d9cfdb3177ff8d4232bddf46959f2",
    "1-appraisal_law-areas.svg": "b161f3bdec4b5560a3ec16dd332d3703932822b252010006c821a07cadf8b822",
    "1-appraisal_law-heatmap.svg": "675dac58a6f1683543924e38a400821f5539a90643a6a11cda21f2bcc7ed8165",
    "1-appraisal_law-topic-matrix.csv": "b78d5b2ee4c3fdb1bf2c3cb1a7fc932c49c5911b24b61a623f222fe1ec1aaec9",
    "1-civil_law-areas.svg": "4a0b08bc155babe3785fc391aa30f09cb826646caba7356ed7f59460ae61e900",
    "1-civil_law-heatmap.svg": "cc28108820bc43bb07c7af9b4f04fbdc647c4fcf9e315de26bdd584fb3d7b138",
    "1-civil_law-topic-matrix.csv": "8d1b4412c6e1c8ead893253cc72fd8d005c69a2d7757b53b1beb3057c90e5b6f",
    "1-economics-areas.svg": "87987d1e7747b00bd006207012a45e58592af48b27eb8eb1d549d958516fa995",
    "1-economics-heatmap.svg": "e8741cb712aad002651bddce360b53b561b5823617e7849f2dba5bec47ef0c50",
    "1-economics-topic-matrix.csv": "afe87a9346924c421991e0bd9fffa855019e83a01d95883ba16ab54158e53798",
    "1-real_estate-areas.svg": "58fccd39c94d2e4a025aeb44cc3617d8054349e6e94042ff36efe442ed864947",
    "1-real_estate-heatmap.svg": "50c4d14d455ef4dda20cee34903f0944608f2f4c2957dd60e837aded533008ac",
    "1-real_estate-topic-matrix.csv": "232fcaaad490d021bd034c29809b21ef5dfe6b46d290f4a13eef7d7995949e35",
    "2-appraisal_practice-areas.svg": "4869e8b37b381daf0040d6a227e06076e3e95be855bb4dc43e2f6acc2f9c7701",
    "2-appraisal_practice-heatmap.svg": "82ddfb6dac4aadc7a8dff8d689e8edcfa98e74ffd9790a155942dde4126418fa",
    "2-appraisal_practice-topic-matrix.csv": "5d9c5be7b3553549623f1759663c3473cc650e712e215677d484470f21674a8c",
    "2-appraisal_theory-areas.svg": "b4b00399d0a36920c2b363228e7129bea4eb7e07523ac27172172c3ed90cc33f",
    "2-appraisal_theory-heatmap.svg": "95c0e7f86b9b2fd2f0f008a3dfe6d6504a2350c4c19a896ff8d712de84a5cffd",
    "2-appraisal_theory-topic-matrix.csv": "0b583c344601aa05fb54dc1705b5397b1e316e8b6dec81e9d4f4860ab603758b",
    "2-compensation_law-areas.svg": "514e3a7a6ccb656e127f12d303b3fbfb6895fa94ee641962077dd00f3713920b",
    "2-compensation_law-heatmap.svg": "002809cc296b2aee84ccf5ffc28234faf8d0d1b48a7db4b257542e6acf61c747",
    "2-compensation_law-topic-matrix.csv": "e553b8f346edc5b1a74d349c2e117ee65e1126c454dc6bfa8cf0005c8bc9ea43",
    "REPORT.md": "fc51af69abe818968d01c9fc9e9e48420cfe7378aa6733648572d1994db0c1e4",
}
STATS_GENERATOR_SHA256 = {
    "build_stats.py": "73dd84733ba998cdff99c3b1755091041bb1e7002fc62ad39d78042e07962e61",
    "requirements.txt": "e4d9b7aaa374e8d154ffee51ac12d373e2f6d230e13f594333ee43b72cffa705",
}
# v3 is frozen like v2: byte copies of topic-stats/out (including the reviewed .csv matrices, which the published
# provenance pins cite but the HF repos do not carry), build_stats.py and requirements.txt at kapa_exam fdbc173.
STATS_V3_ROOT = STATS_ROOT / "release-v3"
STATS_V3_SHA256 = {
    "1-accounting-areas.svg": "22f055ca4bed2b7708b1ac9350b9bb85039bb38a30ecb8f03fbc2a53224482a4",
    "1-accounting-heatmap.svg": "6d7f9db97478fb5648225184b2073441bac5b6c092a0866bed704c527249acd7",
    "1-accounting-topic-matrix.csv": "813f36c7504bdb6b3a9ba2a17f0aa96bf87d9cfdb3177ff8d4232bddf46959f2",
    "1-appraisal_law-areas.svg": "b161f3bdec4b5560a3ec16dd332d3703932822b252010006c821a07cadf8b822",
    "1-appraisal_law-heatmap.svg": "675dac58a6f1683543924e38a400821f5539a90643a6a11cda21f2bcc7ed8165",
    "1-appraisal_law-topic-matrix.csv": "b78d5b2ee4c3fdb1bf2c3cb1a7fc932c49c5911b24b61a623f222fe1ec1aaec9",
    "1-civil_law-areas.svg": "4a0b08bc155babe3785fc391aa30f09cb826646caba7356ed7f59460ae61e900",
    "1-civil_law-heatmap.svg": "cc28108820bc43bb07c7af9b4f04fbdc647c4fcf9e315de26bdd584fb3d7b138",
    "1-civil_law-topic-matrix.csv": "8d1b4412c6e1c8ead893253cc72fd8d005c69a2d7757b53b1beb3057c90e5b6f",
    "1-economics-areas.svg": "87987d1e7747b00bd006207012a45e58592af48b27eb8eb1d549d958516fa995",
    "1-economics-heatmap.svg": "e8741cb712aad002651bddce360b53b561b5823617e7849f2dba5bec47ef0c50",
    "1-economics-topic-matrix.csv": "afe87a9346924c421991e0bd9fffa855019e83a01d95883ba16ab54158e53798",
    "1-real_estate-areas.svg": "58fccd39c94d2e4a025aeb44cc3617d8054349e6e94042ff36efe442ed864947",
    "1-real_estate-heatmap.svg": "50c4d14d455ef4dda20cee34903f0944608f2f4c2957dd60e837aded533008ac",
    "1-real_estate-topic-matrix.csv": "232fcaaad490d021bd034c29809b21ef5dfe6b46d290f4a13eef7d7995949e35",
    "2-appraisal_practice-areas.svg": "4869e8b37b381daf0040d6a227e06076e3e95be855bb4dc43e2f6acc2f9c7701",
    "2-appraisal_practice-heatmap.svg": "82ddfb6dac4aadc7a8dff8d689e8edcfa98e74ffd9790a155942dde4126418fa",
    "2-appraisal_practice-topic-matrix.csv": "5d9c5be7b3553549623f1759663c3473cc650e712e215677d484470f21674a8c",
    "2-appraisal_theory-areas.svg": "b4b00399d0a36920c2b363228e7129bea4eb7e07523ac27172172c3ed90cc33f",
    "2-appraisal_theory-heatmap.svg": "95c0e7f86b9b2fd2f0f008a3dfe6d6504a2350c4c19a896ff8d712de84a5cffd",
    "2-appraisal_theory-topic-matrix.csv": "0b583c344601aa05fb54dc1705b5397b1e316e8b6dec81e9d4f4860ab603758b",
    "2-compensation_law-areas.svg": "514e3a7a6ccb656e127f12d303b3fbfb6895fa94ee641962077dd00f3713920b",
    "2-compensation_law-heatmap.svg": "002809cc296b2aee84ccf5ffc28234faf8d0d1b48a7db4b257542e6acf61c747",
    "2-compensation_law-topic-matrix.csv": "e553b8f346edc5b1a74d349c2e117ee65e1126c454dc6bfa8cf0005c8bc9ea43",
    "REPORT.md": "fc51af69abe818968d01c9fc9e9e48420cfe7378aa6733648572d1994db0c1e4",
}
STATS_V3_GENERATOR_SHA256 = {
    "build_stats.py": "73dd84733ba998cdff99c3b1755091041bb1e7002fc62ad39d78042e07962e61",
    "requirements.txt": "0f53f66c64af2a3eafd35c242e7ab9798f81025eaa1071b05fac61000c8edcb5",
}
STATS_PUBLISHED_SUFFIXES = (".svg", ".md")
PRIVATE_LABEL_SUBJECTS, PRIVATE_LABEL_ROUNDS = SUBJECTS[1], range(19, 25)
PRIVATE_LABELS = tuple(
    f"labels/final/{subject}/{round_no}.json"
    for subject in PRIVATE_LABEL_SUBJECTS
    for round_no in PRIVATE_LABEL_ROUNDS
)
WITHHELD_WITHOUT_PRIVATE = (
    "output-2nd/data/topic_stats_full/train.parquet",
    "output-2nd/stats/*",
    "output-2nd/provenance.json",
)
ENGLISH = "english"  # Not represented in 25–37, and out of scope for the taxonomy.
RIGHTS = {
    "license": "AGPL-3.0-only",
    "source_license": "KOGL Type 1 (공공누리 제1유형)",
    "attribution": "출처: 한국산업인력공단(Q-Net)",
}


def frozen(release):
    """Pins of a frozen published release (looked up at call time so tests can patch the module globals)."""
    g = globals()
    tag = {"v2": "V2", "v3": "V3"}[release]
    return {
        "commit": g[f"{tag}_EXAM_COMMIT"],
        "cards": g[f"{tag}_CARDS"],
        "card_sha256": g[f"{tag}_CARD_SHA256"],
        "record": g[f"{tag}_PUBLISHED"],
        "record_sha256": g[f"{tag}_PUBLISHED_SHA256"],
        "stats_root": g[f"STATS_{tag}_ROOT"],
        "stats_sha256": g[f"STATS_{tag}_SHA256"],
        "generator_sha256": g[f"STATS_{tag}_GENERATOR_SHA256"],
    }


FROZEN_RELEASES = ("v3", "v2")


def stats_pins(release):
    """(stats root, generator SHA-256s, reviewed output SHA-256s) used by ``release``."""
    if release in FROZEN_RELEASES:
        pins = frozen(release)
        return pins["stats_root"], pins["generator_sha256"], pins["stats_sha256"]
    return STATS_ROOT, STATS_GENERATOR_SHA256, STATS_SHA256


NO_ACCEPTED_LEDGER = "현행 기준 미검토 — 기출 원문·원정답"
SECOND_EXAM_NOTE = "2차 시험 개정 대장 미제공"

S, INT32, B = pa.string(), pa.int32(), pa.bool_()
REQUIRED_RIGHTS = [pa.field(name, S, nullable=False) for name in RIGHTS]
BASIS_FIELDS = (
    "law",
    "article",
    "effective_on",
    "effective_on_basis",
    "role",
    "source_url",
)
CHANGE_FIELDS = ("kind", "target", "summary")
QUESTION_FIELDS = [
    pa.field("round", INT32, nullable=False),
    pa.field("year", INT32, nullable=False),
    pa.field("subject", S, nullable=False),
    pa.field("subject_ko", S, nullable=False),
    pa.field("period", INT32, nullable=False),
    pa.field("question_no", INT32, nullable=False),
    pa.field("printed_question_no", INT32, nullable=False),
    pa.field("source_path", S, nullable=False),
    pa.field("question_latex", S, nullable=False),
    pa.field("common_instructions_latex", S),
    pa.field("has_figure", B, nullable=False),
    pa.field("figure_paths", pa.list_(S), nullable=False),
    pa.field("figures_included", B, nullable=False),
]
OFFICIAL_FIELDS = [
    pa.field("official_answer", S),
    pa.field("official_answer_set", pa.list_(INT32)),
    pa.field("official_answer_note", S),
]
TOPIC_FIELDS = [
    pa.field("topic_primary_id", S),
    pa.field("topic_primary_path_ko", S),
    pa.field("topic_secondary_ids", pa.list_(S)),
    pa.field("taxonomy_version", S),
]
FIRST_ORIGINAL_SCHEMA = pa.schema(
    [*QUESTION_FIELDS, *OFFICIAL_FIELDS, *TOPIC_FIELDS, *REQUIRED_RIGHTS]
)
SECOND_ORIGINAL_SCHEMA = pa.schema(
    [
        *QUESTION_FIELDS,
        *OFFICIAL_FIELDS,
        pa.field("revised_answer", S),
        pa.field("revised_status", S),
        pa.field("ledger_path", S),
        pa.field("ledger_revision", INT32),
        pa.field("revised_note", S),
        *TOPIC_FIELDS,
        *REQUIRED_RIGHTS,
    ]
)
BASIS = pa.list_(pa.struct([pa.field(k, S) for k in BASIS_FIELDS]))
REVISED_SCHEMA = pa.schema(
    [
        *(f for f in QUESTION_FIELDS if f.name != "question_latex"),
        pa.field("revised_latex", S, nullable=False),
        pa.field("revised_answer", S, nullable=False),
        pa.field("has_accepted_revision", B, nullable=False),
        pa.field("ledger_status", S),
        pa.field(
            "changes",
            pa.list_(pa.struct([pa.field(k, S) for k in CHANGE_FIELDS])),
            nullable=False,
        ),
        pa.field("basis", BASIS, nullable=False),
        pa.field("pending_amendments", BASIS, nullable=False),
        pa.field("as_of", S),
        pa.field("ledger_revision", INT32),
        pa.field("content_sha256", S),
        pa.field("ledger_path", S),
        pa.field("revised_note", S),
        *TOPIC_FIELDS,
        *REQUIRED_RIGHTS,
    ]
)
TAXONOMY_SCHEMA = pa.schema(
    [
        pa.field(name, S, nullable=False)
        for name in ("id", "subject", "area", "label_ko", "path_ko", "scope_kind")
    ]
    + [pa.field("historical", B, nullable=False)]
)
TOPIC_STATS_SCHEMA = pa.schema(
    [
        pa.field("subject", S, nullable=False),
        pa.field("round", INT32, nullable=False),
        pa.field("area", S, nullable=False),
        pa.field("leaf", S),
        pa.field("count", INT32, nullable=False),
        pa.field("share", pa.float64(), nullable=False),
    ]
)
TEX_PATH = re.compile(r"([a-z_]+)/(\d{2})/(\d{2})\.tex", re.ASCII)
LEDGER_PATH = re.compile(r"revised/([a-z_]+)/(\d{2})/(\d{2})\.(yaml|tex)", re.ASCII)
PNG_REF = re.compile(r"\{([^{}\r\n]+\.png)\}", re.IGNORECASE)
INLINE_FIGURE = re.compile(r"\\begin\s*\{\s*(?:tikzpicture|picture)\s*\}")
ANSWER = re.compile(r"[1-5](?:\|[1-5]){0,4}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked_json(path, digest):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == digest, f"SHA-256 mismatch: {path}")
    return json.loads(raw)


def taxonomy_leaves(taxonomy):
    leaves = {}
    seen = set(taxonomy["retired_ids"])
    for subject in taxonomy["subjects"]:
        for area in subject["areas"]:
            for topic in area["topics"]:
                leaf = topic["id"]
                require(leaf not in seen, f"Duplicate or retired taxonomy leaf: {leaf}")
                seen.add(leaf)
                scope = topic.get("scope_kind", area["scope_kind"])
                require(
                    scope in {"current", "historical", "applied"},
                    f"Unknown scope for {leaf}",
                )
                leaves[leaf] = dict(
                    id=leaf,
                    subject=subject["id"],
                    area=area["id"],
                    label_ko=topic["name_ko"],
                    path_ko=" > ".join(x["name_ko"] for x in (subject, area, topic)),
                    scope_kind=scope,
                    historical=scope == "historical",
                )
    return leaves


def validate_topic_assignment(row, key, leaves, *, accepted):
    _, subject, _ = key
    primary, secondary = row["primary"], row["secondary"]
    require(isinstance(secondary, list), f"Invalid secondary topics: {key}")
    if not accepted:
        require(primary is None and not secondary, f"Pending row has topics: {key}")
        return
    require(
        isinstance(primary, str) and primary, f"Missing accepted primary topic: {key}"
    )
    for leaf in (primary, *secondary):
        require(
            isinstance(leaf, str)
            and leaf in leaves
            and leaves[leaf]["subject"] == subject,
            f"Not an active same-subject leaf: {key}: {leaf!r}",
        )
    require(
        len({primary, *secondary}) == 1 + len(secondary), f"Duplicate topics: {key}"
    )


def load_reviewed_topics(root, private=None, private_pins=None):
    """``private``: verified {path: bytes} of PRIVATE_LABELS, or None (public rounds only).

    The pinned label-set digest covers public and private shards together: public shards by their
    actual bytes, private ones by their actual bytes when supplied, else by their pinned SHA-256.
    """
    release = f"releases/taxonomy-{TAXONOMY_VERSION}"
    taxonomy = checked_json(root / f"{release}.json", TAXONOMY_SHA256)
    acceptance = checked_json(root / f"{release}.accepted.json", ACCEPTANCE_SHA256)
    require(
        (
            acceptance["version"],
            acceptance["file"],
            acceptance["review_state"],
            acceptance["sha256"],
        )
        == (TAXONOMY_VERSION, f"{release}.json", "accepted", TAXONOMY_SHA256),
        "Taxonomy not accepted",
    )
    # Frozen bytes retain the reviewed draft's internal version/state. The sidecar is authoritative.
    require(
        acceptance["base"]
        == {"version": BASE_TAXONOMY_VERSION, "sha256": BASE_TAXONOMY_SHA256}
        and taxonomy["previous_taxonomy_sha256"] == BASE_TAXONOMY_SHA256,
        "Taxonomy base release mismatch",
    )
    taxonomy_subjects = {(s["id"], s["exam"]) for s in taxonomy["subjects"]}
    subject_pins = {
        subject: PINS[f"kapa_edu_{exam}"]
        for exam, subjects in enumerate(SUBJECTS, 1)
        for subject in subjects
        if subject != ENGLISH
    }
    require(
        taxonomy_subjects
        == {
            (s, exam)
            for exam, subjects in enumerate(SUBJECTS, 1)
            for s in subjects
            if s != ENGLISH
        },
        "Taxonomy subject mismatch",
    )
    leaves = taxonomy_leaves(taxonomy)

    shards = {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in (root / "labels/final").glob("*/*.json")
    }
    leaked = sorted(set(shards) & set(PRIVATE_LABELS))
    require(
        not leaked,
        f"Private 2nd-exam round 19-24 labels must not be in {root}: {leaked[:3]}",
    )
    if private_pins is None:
        private_pins = private_inputs.pins()
    require(
        all(name in private_pins for name in PRIVATE_LABELS),
        "Private label pins are incomplete",
    )
    manifest = {name: sha256(raw).hexdigest() for name, raw in shards.items()}
    manifest.update({name: private_pins[name] for name in PRIVATE_LABELS})
    if private is not None:
        require(
            sorted(private) == sorted(PRIVATE_LABELS),
            "Private label input set mismatch",
        )
        shards.update(private)
    payload = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    require(
        sha256(payload).hexdigest() == LABELS_MANIFEST_SHA256,
        "Final-label manifest SHA-256 mismatch",
    )
    assignments, pending = {}, set()
    version_and_sha = (BASE_TAXONOMY_VERSION, BASE_TAXONOMY_SHA256)
    for name, raw in sorted(shards.items()):
        doc = json.loads(raw)
        subject, round_str = doc["subject"], doc["round"]
        require(
            name == f"labels/final/{subject}/{round_str}.json"
            and subject in subject_pins
            and doc["source_commit"] == subject_pins[subject],
            f"Final-label source mismatch: {name}",
        )
        require(
            (doc["taxonomy_version"], doc["taxonomy_sha256"]) == version_and_sha,
            f"Final-label taxonomy mismatch: {name}",
        )
        for row in doc["rows"]:
            match = TEX_PATH.fullmatch(row["id"] + ".tex")
            require(
                match and match.groups()[:2] == (subject, round_str),
                f"Final-label ID mismatch: {row['id']}",
            )
            key = key_from_path(match)
            require(key not in assignments, f"Duplicate label: {key}")
            require(
                (row["taxonomy_version"], row["taxonomy_sha256"]) == version_and_sha,
                f"Final-label row taxonomy mismatch: {key}",
            )
            require(
                row["state"] in {"accepted", "pending"},
                f"Invalid label review state: {key}",
            )
            accepted = row["state"] == "accepted"
            validate_topic_assignment(row, key, leaves, accepted=accepted)
            assignments[key] = row
            if not accepted:
                pending.add(key)

    overlay = checked_json(root / "labels/final-0.1.1/overlay.json", OVERLAY_SHA256)
    require(
        (overlay["taxonomy_version"], overlay["taxonomy_sha256"], overlay["state"])
        == (TAXONOMY_VERSION, TAXONOMY_SHA256, "accepted"),
        "Topic overlay not accepted",
    )
    overlaid = set()
    for row in overlay["rows"]:
        match = TEX_PATH.fullmatch(row["id"] + ".tex")
        require(match, f"Invalid overlay ID: {row['id']}")
        key = key_from_path(match)
        require(
            key in assignments and key not in overlaid,
            f"Unknown or duplicate overlay label: {key}",
        )
        expected = None if key in pending else "0.1.0 final label"
        require(row["supersedes"] == expected, f"Overlay supersession mismatch: {key}")
        validate_topic_assignment(row, key, leaves, accepted=True)
        assignments[key] = {
            **assignments[key],
            "primary": row["primary"],
            "secondary": row["secondary"],
            "state": "accepted",
        }
        overlaid.add(key)
    require(
        pending <= overlaid,
        f"Missing accepted primary topic for pending labels: {sorted(pending - overlaid)}",
    )
    return leaves, assignments


def topic_columns(key, printed, leaves, assignments):
    if key[1] == ENGLISH:
        return dict.fromkeys(field.name for field in TOPIC_FIELDS)
    row = assignments.get(key)
    require(
        row is not None and row["state"] == "accepted" and row["primary"],
        f"Missing accepted primary topic: {key}",
    )
    require(
        row["printed"] == printed,
        f"Label and exam source printed numbers disagree: {key}",
    )
    return dict(
        topic_primary_id=row["primary"],
        topic_primary_path_ko=leaves[row["primary"]]["path_ko"],
        topic_secondary_ids=row["secondary"],
        taxonomy_version=TAXONOMY_VERSION,
    )


def topic_stats(items, leaves):
    """One count per primary, with either a leaf ID or null (area total)."""
    totals, areas, topics = Counter(), Counter(), Counter()
    for subject, round_no, leaf in items:
        area = leaves[leaf]["area"]
        totals[subject, round_no] += 1
        areas[subject, round_no, area] += 1
        topics[subject, round_no, area, leaf] += 1
    rows = []
    for (subject, round_no, area), count in sorted(areas.items()):
        rows.append(
            dict(
                subject=subject,
                round=round_no,
                area=area,
                leaf=None,
                count=count,
                share=count / totals[subject, round_no],
            )
        )
    for (subject, round_no, area, leaf), count in sorted(topics.items()):
        rows.append(
            dict(
                subject=subject,
                round=round_no,
                area=area,
                leaf=leaf,
                count=count,
                share=count / totals[subject, round_no],
            )
        )
    return pa.Table.from_pylist(rows, schema=TOPIC_STATS_SCHEMA)


def grid(exam, rounds=ROUNDS):
    for round_no in rounds:
        for subject in SUBJECTS[exam - 1]:
            if subject != "real_estate" or round_no >= 27:
                for seq in range(1, 41 if exam == 1 else 5):
                    yield round_no, subject, seq


def question_path(key):
    round_no, subject, seq = key
    return f"{subject}/{round_no:02}/{seq:02}.tex"


def key_from_path(match):
    subject, round_no, seq = match.groups()
    return int(round_no), subject, int(seq)


def answer_set(value):
    require(
        isinstance(value, str) and ANSWER.fullmatch(value), f"Invalid answer {value!r}"
    )
    choices = [int(choice) for choice in value.split("|")]
    require(len(choices) == len(set(choices)), f"Duplicate choices in answer {value!r}")
    return choices


def official_answers(blob, subjects, rounds=ROUNDS):
    aliases = {
        re.sub(r"\s", "", alias): info["folder"]
        for info in subjects
        for alias in info["aliases"]
    }
    groups = defaultdict(list)
    for row in csv.DictReader(io.StringIO(blob.decode("utf-8-sig"), newline="")):
        round_no = int(row["round"])
        if round_no in rounds:
            # CSV order within each round/period/subject, not its printed number,
            # is authoritative (some early answer sheets restart at 1 by subject).
            subject = aliases[re.sub(r"\s", "", row["subject"])]
            if subject != ENGLISH:
                groups[round_no, subject].append(row)
    result = {}
    for (round_no, subject), rows in groups.items():
        require(
            len(rows) == 40
            and len({r["period"] for r in rows}) == 1
            and len({r["form"] for r in rows}) == 1
            and len({r["number"] for r in rows}) == 40,
            f"Invalid official answer block: {round_no}/{subject}",
        )
        for seq, row in enumerate(rows, 1):
            choices = answer_set(row["answer"])
            require(
                len(choices) == 1 or row["note"],
                f"Missing official note: {round_no}/{subject}/{seq}",
            )
            result[round_no, subject, seq] = row
    require(
        result.keys() == set(grid(1, rounds)),
        "Official answer grid does not match first exam",
    )
    return result


def basis_row(evidence):
    kind = evidence["type"]
    # Generalize names and locators for the non-statute evidence in the pinned ledger.
    names = {
        "statute": "law_name",
        "case": "court",
        "rule": "agency",
        "standard": "standard_number",
        "interpretation": "agency",
        "reference": "document_title",
    }
    locators = {
        "statute": "article",
        "case": "case_number",
        "rule": "notice_number",
        "standard": "paragraph",
        "interpretation": "case_number",
        "reference": "section",
    }
    roles = list(
        dict.fromkeys(link["role"] for link in evidence.get("supports", []))
    ) or [None]
    return [
        dict(
            law=evidence[names[kind]],
            article=evidence.get(locators[kind]),
            effective_on=evidence.get("effective_on"),
            effective_on_basis=evidence.get("effective_on_basis"),
            role=role,
            source_url=evidence["source_url"],
        )
        for role in roles
    ]


def accepted_ledger(blob, key, original, instructions):
    ledger = json.loads(blob)  # Upstream deliberately accepts only YAML's JSON subset.
    if ledger.get("review_state") != "accepted":
        return None
    require(
        ledger["original_sha256"] == sha256(original).hexdigest(),
        f"Ledger source mismatch: {key}",
    )
    require(
        ledger["context_sha256"] == sha256(instructions).hexdigest(),
        f"Ledger context mismatch: {key}",
    )
    require(
        ledger["status"] in {"valid", "revised", "answer-changed", "unreviewed"},
        f"Unsupported accepted ledger status: {key}",
    )
    return ledger


def revised_row(original, ledger_path, ledger, overlay_tex, available_paths):
    # Match tools/revised_build.py's non-preview selection. TeX is the selected
    # fragment, not the assembled wrapper; revised_answer is the effective answer.
    row = {
        field: original[field]
        for field in (
            "round",
            "year",
            "subject",
            "subject_ko",
            "period",
            "question_no",
            "printed_question_no",
            "source_path",
            "common_instructions_latex",
            "figures_included",
            *RIGHTS,
        )
    }
    status = ledger["status"] if ledger is not None else None
    if ledger is not None:
        require(
            (status == "revised") == (overlay_tex is not None),
            f"Overlay .tex is required iff status=revised: {ledger_path}",
        )
    tex = (
        overlay_tex.decode("utf-8")
        if status == "revised"
        else original["question_latex"]
    )
    fallback = status in (None, "unreviewed")
    answer = original["official_answer"] if fallback else str(ledger["answer"])
    answer_set(answer)
    has_figure, figures = figure_info(
        original["source_path"], tex, row["common_instructions_latex"], available_paths
    )
    row.update(
        revised_latex=tex,
        revised_answer=answer,
        has_figure=has_figure,
        figure_paths=figures,
        has_accepted_revision=ledger is not None,
        ledger_status=status,
        revised_note=NO_ACCEPTED_LEDGER if fallback else None,
        changes=[],
        basis=[],
        pending_amendments=[],
    )
    if ledger is not None:
        row.update(
            ledger_path=ledger_path,
            as_of=ledger["as_of"],
            ledger_revision=ledger["revision"],
            content_sha256=ledger["content_sha256"],
            changes=[
                {k: change[k] for k in CHANGE_FIELDS} for change in ledger["changes"]
            ],
            basis=[row for item in ledger["basis"] for row in basis_row(item)],
            pending_amendments=[
                row
                for item in ledger.get("pending_amendments", [])
                for row in basis_row(item)
            ],
        )
    return row


def figure_info(path, text, instructions, available_paths):
    latex = text + "\n" + (instructions or "")
    paths = sorted(
        {
            posixpath.normpath(posixpath.join(posixpath.dirname(path), ref.strip()))
            for ref in PNG_REF.findall(latex)
        }
    )
    require(
        all(ref in available_paths for ref in paths),
        f"Unresolved PNG reference in {path}: {paths}",
    )
    return bool(paths or INLINE_FIGURE.search(latex)), paths


FIRST_SCORES = "090b2a3071f481695762ca06f2d8f01f24a0f552"
SCORE_FIELDS = "id status as_of revision hash steps knowledge reading difficulty review_state eligible".split()
EVALUATION = pa.struct(
    [
        ("commit", S),
        ("evaluation_source", S),
        ("kind", S),
        ("revision", INT32),
        ("hash", S),
        ("as_of", S),
        ("status", S),
        ("review_state", S),
        ("eligible", B),
        ("eligible_at_evaluation", B),
        ("steps", INT32),
        ("knowledge", INT32),
        ("reading", INT32),
        ("difficulty", INT32),
        ("reason", S),
        ("ledger_json", S),
        ("latex", S),
    ]
)
HISTORY = pa.schema(
    [
        ("id", S),
        ("source_path", S),
        ("original_sha256", S),
        ("difficulty", INT32),
        ("evaluations", pa.list_(EVALUATION)),
    ]
)


def score_entry(row, ledger, original, overlay, feedback, commit):
    key = row["id"]
    revision = ledger["revision"] if ledger else None
    status = ledger["status"] if ledger else "unreviewed"
    state = ledger["review_state"] if ledger else "unreviewed"
    eligible = state == "accepted" and status in ("valid", "revised", "answer-changed")
    digest = (
        ledger["content_sha256"]
        if ledger
        else sha256(original.replace(b"\r\n", b"\n")).hexdigest()
    )
    date = ledger["as_of"] if ledger else None
    require(
        not ledger or (type(revision) is int and revision > 0 and state == "accepted"),
        key,
    )
    require((status == "revised") == (overlay is not None), key)
    expected = [
        status,
        date or "",
        str(revision or ""),
        digest,
        state,
        str(int(eligible)),
    ]
    if commit == FIRST_SCORES:
        require(eligible, key)
        row.update(review_state=state, eligible="1")
    require(
        [
            row[k]
            for k in ("status", "as_of", "revision", "hash", "review_state", "eligible")
        ]
        == expected,
        f"Evaluation version mismatch: {key}",
    )
    scores = {}
    for field in SCORE_FIELDS[5:9]:
        require(row[field] in ("1", "2", "3", "4"), f"Invalid {field}: {key}")
        scores[field] = int(row[field])
    value = sorted([scores[k] for k in SCORE_FIELDS[5:8]])[1]
    reason = None
    if feedback is not None:
        reason = feedback["reason"]
        value = feedback["difficulty"]
        require(
            type(value) is int and feedback["hash"] == digest and reason.strip(), key
        )
    require(scores["difficulty"] == value, f"Evaluation score mismatch: {key}")
    return dict(
        evaluation_source="difficulty/first.csv",
        kind="revision" if ledger else "original",
        revision=revision,
        hash=digest,
        as_of=date,
        status=status,
        review_state=state,
        eligible=eligible,
        ledger_json=json.dumps(ledger, ensure_ascii=False, sort_keys=True)
        if ledger
        else None,
        latex=(overlay if overlay is not None else original).decode(),
        reason=reason,
        **scores,
    )


def score_snapshot(repo, commit, content_hash):
    paths = (
        git(repo, "ls-tree", "-r", "--name-only", commit, "--", "first", "difficulty")
        .decode()
        .splitlines()
    )
    pattern = r"(?:" + "|".join(SUBJECTS[0]) + r")/[0-9]+/(?!00)[0-9]{2}"
    keys = {p[6:-4] for p in paths if re.fullmatch("first/" + pattern + r"\.tex", p)}
    names = [
        p
        for p in paths
        if (p.startswith("first/") and p.endswith((".tex", ".yaml")))
        or p in ("difficulty/first.csv", "difficulty/feedback.toml")
    ]
    stream = io.BytesIO(
        git(
            repo,
            "cat-file",
            "--batch",
            data="".join(f"{commit}:{p}\n" for p in names).encode(),
        )
    )
    blobs = {}
    for name in names:
        _, kind, size = stream.readline().split()
        require(kind == b"blob", name)
        blobs[name] = stream.read(int(size))
        require(stream.read(1) == b"\n", name)
    reviews = {
        p[14:-5]
        for p in names
        if p.startswith("first/revised/") and p.endswith(".yaml")
    }
    require(reviews <= keys, "Orphan ledger")
    feedback = tomllib.loads(blobs["difficulty/feedback.toml"].decode())
    reader = csv.DictReader(
        io.StringIO(blobs["difficulty/first.csv"].decode().split("\n", 1)[1]),
        strict=True,
    )
    require(
        reader.fieldnames
        == (SCORE_FIELDS[:-2] if commit == FIRST_SCORES else SCORE_FIELDS),
        "Evaluation header",
    )
    seen = set()
    for row in reader:
        key = row["id"]
        require(
            None not in row and key in keys and key not in seen,
            f"Unexpected evaluation: {key}",
        )
        seen.add(key)
        original = blobs[f"first/{key}.tex"]
        base = "first/revised/" + key
        overlay = blobs.get(base + ".tex")
        ledger = None
        if key in reviews:
            context = blobs.get("first/" + key.rsplit("/", 1)[0] + "/00.tex", b"")
            ledger = accepted_ledger(blobs[base + ".yaml"], key, original, context)
            require(
                ledger and content_hash(ledger, overlay) == ledger["content_sha256"],
                f"Ledger mismatch: {key}",
            )
        yield (
            key,
            sha256(original).hexdigest(),
            score_entry(
                row, ledger, original, overlay, feedback.pop(key, None), commit
            ),
        )
    require(
        not feedback and seen == (reviews if commit == FIRST_SCORES else keys),
        "Incomplete evaluations",
    )


def verify_question_join(first, revised):
    """Check the ordered join before history is projected from the original rows."""
    require(len(first) == len(revised), "Original and revised row counts differ")
    seen = set()
    for original, selected in zip(first, revised, strict=True):
        for name, row in (("original", original), ("revised", selected)):
            expected = question_path((row["round"], row["subject"], row["question_no"]))
            require(
                row["source_path"] == expected,
                f"{name}: source_path disagrees with question identity: "
                f"{row['source_path']!r} != {expected!r}",
            )
        path = original["source_path"]
        require(
            selected["source_path"] == path, f"Revised question out of order: {path}"
        )
        require(path not in seen, f"Duplicate first-exam question: {path}")
        seen.add(path)


def evaluation_history(view, first, revised):
    repo = view.repo
    require(
        git(repo, "rev-parse", "--is-shallow-repository").strip() == b"false",
        "Full history required",
    )
    commits = (
        git(
            repo,
            "log",
            "--first-parent",
            "--reverse",
            "--format=%H",
            view.commit,
            "--",
            "difficulty/first.csv",
            "difficulty/feedback.toml",
            "first/revised",
        )
        .decode()
        .splitlines()
    )
    require(FIRST_SCORES in commits, "Missing evaluation baseline")
    commits = commits[commits.index(FIRST_SCORES) :]
    content_hash = runpy.run_path(str(REPO_ROOT / "first/tools/validate_revised.py"))[
        "content_sha256"
    ]
    original_scores = runpy.run_path(str(REPO_ROOT / "tools/first_difficulty.py"))[
        "original_scores"
    ]
    history = defaultdict(list)
    archive = (
        Path(__file__)
        .with_name("legacy-revisions.jsonl")
        .read_bytes()
        .replace(b"\r\n", b"\n")
    )
    require(
        sha256(archive).hexdigest()
        == "4142c60da1c30eda96659fdc2f25d46544ad9cd23952685a6d585dd9e2f55c24",
        "Legacy history mismatch",
    )
    for line in archive.splitlines():
        item = json.loads(line)
        key, ledger = item["id"], item["ledger"]
        require(
            ledger["revision"] == len(history[key]) + 1
            and ledger["content_sha256"] == content_hash(ledger)
            and ledger["status"] == "valid",
            key,
        )
        history[key].append(
            dict(
                commit=item["commit"],
                kind="revision",
                revision=ledger["revision"],
                hash=ledger["content_sha256"],
                as_of=ledger["as_of"],
                status=ledger["status"],
                review_state=ledger["review_state"],
                eligible=None,
                ledger_json=json.dumps(ledger, ensure_ascii=False, sort_keys=True),
            )
        )
    current = {}
    for commit in dict.fromkeys([*commits, view.commit]):
        current = {}
        for key, digest, entry in score_snapshot(repo, commit, content_hash):
            versions = history[key]
            if versions and versions[-1]["revision"] is not None:
                previous = versions[-1]
                require(
                    entry["revision"]
                    in (previous["revision"], previous["revision"] + 1)
                    and (
                        (entry["revision"] == previous["revision"])
                        == (entry["hash"] == previous["hash"])
                    ),
                    f"Broken revision sequence: {key}",
                )
            elif entry["revision"] is not None:
                require(entry["revision"] == 1, key)
            if not versions or entry != {
                k: v for k, v in versions[-1].items() if k != "commit"
            }:
                versions.append(dict(commit=commit, **entry))
            current[key] = dict(
                id=key,
                source_path=key + ".tex",
                original_sha256=digest,
                difficulty=entry["difficulty"],
                evaluations=versions,
            )
    require(
        history.keys() == current.keys() and len(current) == 3480,
        "Incomplete evaluation history",
    )
    for source, selected in zip(first, revised, strict=True):
        key = source["source_path"][:-4]
        record = current[key]
        latest = record["evaluations"][-1]
        require(
            record["original_sha256"]
            == sha256(source["question_latex"].encode()).hexdigest()
            and latest["revision"] == selected.get("ledger_revision")
            and (
                latest["revision"] is None
                or latest["hash"] == selected["content_sha256"]
            )
            and latest["latex"] == selected["revised_latex"],
            key,
        )
        selected["difficulty"] = latest["difficulty"]
        for prior in record["evaluations"][:-1]:
            if "eligible" in prior:
                prior["eligible_at_evaluation"] = prior["eligible"]
                prior["eligible"] = False
        latest["eligible_at_evaluation"] = latest["eligible"]
        scores = original_scores(source["question_latex"])
        require(
            set(scores) == set(SCORE_FIELDS[5:9])
            and all(type(v) is int and 1 <= v <= 4 for v in scores.values()),
            key,
        )
        source["difficulty"] = scores["difficulty"]
        versions = record["evaluations"]
        for old in versions:
            if "latex" not in old:
                require(
                    json.loads(old["ledger_json"])["original_sha256"]
                    == record["original_sha256"],
                    key,
                )
                old.update(
                    latex=source["question_latex"],
                    evaluation_source="retrospective",
                    eligible=False,
                    **scores,
                )
        if (
            versions[0]["kind"] != "original"
            or any(versions[0][k] != v for k, v in scores.items())
            or versions[0].get("reason")
        ):
            versions.insert(
                0,
                dict(
                    commit=view.commit,
                    evaluation_source="original_scores",
                    kind="original",
                    hash=record["original_sha256"],
                    status="unreviewed",
                    review_state="unreviewed",
                    eligible=False,
                    latex=source["question_latex"],
                    **scores,
                ),
            )
    scoped = sorted(row["source_path"].removesuffix(".tex") for row in first)
    return pa.Table.from_pylist([current[k] for k in scoped], schema=HISTORY)


def verify_topic_source(source, revised_source, keys):
    """Require identical raw original TeX, including its printed number metadata."""
    paths = list(map(question_path, keys))
    missing = [
        p for p in paths if p not in source.blobs or p not in revised_source.blobs
    ]
    changed = [
        p
        for p in paths
        if p not in missing and source.blobs[p] != revised_source.blobs[p]
    ]
    require(
        not missing and not changed,
        f"Topic source TeX mismatch: missing={missing}, changed={changed}",
    )


def collect(exam, view, leaves, assignments, *, local_only=False):
    pin = PINS[f"kapa_edu_{exam}"]
    extras = (
        ("subjects.json", "answers/answers.csv", "revised")
        if exam == 1
        else ("subjects.json",)
    )
    source = view.snapshot(pin, (*SUBJECTS[exam - 1], *extras))
    revised_source = (
        view.snapshot(REVISED_PIN, (*SUBJECTS[0], "revised")) if exam == 1 else source
    )
    rounds = range(19, 38) if exam == 1 and local_only else ROUNDS
    keys = list(grid(exam, rounds))
    if exam == 1:
        verify_topic_source(source, revised_source, keys)
    observed, commons, ledgers, overlays = set(), {}, {}, {}
    for path in revised_source.blobs:
        if match := LEDGER_PATH.fullmatch(path):
            subject, round_no, seq, extension = match.groups()
            key = int(round_no), subject, int(seq)
            if key[0] in rounds:
                require(key in keys, f"Overlay without an in-scope question: {path}")
                (ledgers if extension == "yaml" else overlays)[key] = path
    for path in source.blobs:
        if match := TEX_PATH.fullmatch(path):
            round_no, subject, seq = key = key_from_path(match)
            if round_no not in rounds:
                continue
            if seq == 0:
                commons[round_no, subject] = path
            else:
                observed.add(key)
    require(overlays.keys() <= ledgers.keys(), "Overlay TeX without a ledger")
    require(
        observed == set(keys),
        f"Exam {exam} unexpected grid: missing={sorted(set(keys) - observed)}, "
        f"extra={sorted(observed - set(keys))}",
    )
    inputs = ["subjects.json", *map(question_path, keys), *commons.values()]
    if exam == 1:
        inputs.append("answers/answers.csv")
    blobs = source.read(inputs)
    subjects = json.loads(blobs["subjects.json"])["subjects"]
    official = (
        official_answers(blobs["answers/answers.csv"], subjects, rounds)
        if exam == 1
        else {}
    )
    shared = {key: blobs[path].decode("utf-8") for key, path in commons.items()}

    ledger_blobs = revised_source.read(ledgers.values()) if ledgers else {}
    approved = {
        key: ledger
        for key, path in ledgers.items()
        if (
            ledger := accepted_ledger(
                ledger_blobs[path],
                key,
                blobs[question_path(key)],
                blobs.get(commons.get(key[:2]), b""),
            )
        )
        is not None
    }
    overlay_blobs = (
        revised_source.read([overlays[key] for key in approved if key in overlays])
        if overlays
        else {}
    )
    questions, revised = [], []
    for key in keys:
        round_no, subject, seq = key
        path = question_path(key)
        question = blobs[path].decode("utf-8")
        header = question.splitlines()[0]
        require(header.startswith("%% kapa: "), f"Missing metadata: {path}")
        meta = dict(re.findall(r"(\w+)=(.*?)(?= \w+=|$)", header))
        require(
            (int(meta["exam"]), int(meta["round"]), meta["subject"], int(meta["seq"]))
            == (exam, *key)
            and int(meta["year"]) == round_no + 1989,
            f"Metadata mismatch: {path}",
        )
        common = shared.get((round_no, subject))
        has_figure, figures = figure_info(path, question, common, source.blobs)
        row = dict(
            round=round_no,
            year=int(meta["year"]),
            subject=subject,
            subject_ko=meta["subject_ko"],
            period=int(meta["period"]),
            question_no=seq,
            printed_question_no=int(meta["number"]),
            source_path=path,
            question_latex=question,
            common_instructions_latex=common,
            has_figure=has_figure,
            figure_paths=figures,
            figures_included=False,
            **RIGHTS,
        )
        if exam == 1:
            if round_no < 25:
                row["source_license"] = "Redistribution unconfirmed (local review only)"
            answer = official[key]
            require(
                answer["period"] == meta["period"]
                and (answer["form"] == meta["form"] or answer["form"] == "-"),
                f"Official answer period/form mismatch: {path}",
            )
            choices = answer_set(answer["answer"])
            # A second check against the pinned TeX guards against ordinal shifts.
            macro = (
                r"\answerall"
                if len(choices) == 5
                else r"\answer{" + ",".join(map(str, choices)) + "}"
            )
            require(
                question.partition(r"\end{question}")[2].split()[:1] == [macro],
                f"CSV and LaTeX official answers disagree: {path}",
            )
            row.update(
                official_answer=answer["answer"],
                official_answer_set=choices,
                official_answer_note=answer["note"] or None,
            )

        topics = topic_columns(key, row["printed_question_no"], leaves, assignments)
        row.update(topics)
        if exam == 1:
            selected = revised_row(
                row,
                ledgers.get(key),
                approved.get(key),
                overlay_blobs.get(overlays.get(key)),
                source.blobs,
            )
            selected.update(topics)
            revised.append(selected)
        else:
            row["revised_note"] = SECOND_EXAM_NOTE
        questions.append(row)
    return questions, revised


def load_stats(root, exam, release="next"):
    """Validate the frozen reviewed outputs and generator before copying anything."""
    _, generator, outputs = stats_pins(release)
    for name, digest in generator.items():
        require(
            sha256((root / name).read_bytes()).hexdigest() == digest,
            f"Stats generator SHA-256 mismatch: {name}",
        )
    raw = {}
    for name, digest in outputs.items():
        data = (root / "out" / name).read_bytes()
        require(sha256(data).hexdigest() == digest, f"Stats SHA-256 mismatch: {name}")
        raw[name] = data
    report = raw["REPORT.md"].decode("utf-8")
    header, first = report.split("## 1차 시험\n", 1)
    first, second = first.split("## 2차 시험\n", 1)
    section = ("## 1차 시험\n" + first) if exam == 1 else ("## 2차 시험\n" + second)
    result = {
        name: data
        for name, data in raw.items()
        if name.startswith(f"{exam}-") and name.endswith(STATS_PUBLISHED_SUFFIXES)
    }
    result["REPORT.md"] = (header + section).encode("utf-8")
    return result


def card_template(release, exam):
    if release in FROZEN_RELEASES:
        pins = frozen(release)
        path = pins["cards"] / f"dataset_card_{exam}.md"
        raw = path.read_bytes()
        require(
            sha256(raw).hexdigest() == pins["card_sha256"][exam],
            f"Frozen {release} card SHA-256 mismatch: {path}",
        )
        return raw.decode("utf-8")
    # Isolated (-I) builds load the sibling by path, without changing sys.path.
    guide = runpy.run_path(str(Path(__file__).with_name("current_stats.py")))[
        "HF_SUBSET_GUIDE"
    ]
    template = (
        Path(__file__).with_name(f"dataset_card_{exam}.md").read_text(encoding="utf-8")
    )
    return template.replace("{{HF_SUBSET_GUIDE}}", guide)


def size_category(rows):
    """Hugging Face ``size_categories`` bucket for the number of question rows (``original``)."""
    for limit, bucket in (
        (1_000, "n<1K"),
        (10_000, "1K<n<10K"),
        (100_000, "10K<n<100K"),
        (1_000_000, "100K<n<1M"),
    ):
        if rows < limit:
            return bucket
    raise ValueError(f"No size category for {rows} rows")


def source_record(release, exam, commit):
    """Card substitution and provenance source fields (frozen releases and next differ only in the cards and the commit)."""
    require(release in RELEASE_MODES, f"Unknown release {release!r}")
    legacy = f"kapa_edu_{exam}"
    record = dict(
        source_shas={"kapa_exam": commit},
        source_paths={"kapa_exam": EXAM_PREFIX[exam]},
        legacy_source_shas={
            legacy: PINS[legacy],
            **({f"{legacy}_revised": REVISED_PIN} if exam == 1 else {}),
        },
        legacy_map="shared/provenance/legacy-map.json",
    )
    return commit, record, commit


def published_release(release):
    pins = frozen(release)
    path, commit = pins["record"], pins["commit"]
    raw = path.read_bytes()
    require(
        sha256(raw).hexdigest() == pins["record_sha256"],
        f"Published-release record SHA-256 mismatch: {path}",
    )
    record = json.loads(raw)
    require(
        record["release"] == release and record["kapa_exam_commit"] == commit,
        f"Published-release record is not {release} at {commit}: {path}",
    )
    return record["published"]


def published_v2():
    return published_release("v2")


def check_published(out, exam, withhold, published=None, release="v3"):
    """Require every output file of a frozen release to equal the published file (offline, release-v<N>.json)."""
    files = (published or published_release(release))[HF_REPOS[exam]]["files"]
    expected = {
        name: entry["sha256"]
        for name, entry in files.items()
        if name not in PLATFORM_FILES
    }
    actual = {
        path.relative_to(out).as_posix(): sha256(path.read_bytes()).hexdigest()
        for path in sorted(out.rglob("*"))
        if path.is_file()
    }
    if withhold:
        expected = {name: digest for name, digest in expected.items() if name in actual}
    differ = sorted(
        name
        for name in expected.keys() | actual.keys()
        if expected.get(name) != actual.get(name)
    )
    require(
        not differ,
        f"{release} output differs from the published {HF_REPOS[exam]} release: {differ}",
    )


def check_published_v2(out, exam, withhold, published=None):
    check_published(out, exam, withhold, published, "v2")


def write_dataset(
    out,
    exam,
    tables,
    stats=None,
    withhold=False,
    release="next",
    commit=None,
    local_only=False,
):
    """``withhold``: public-only 2nd exam; no stats files and no provenance (incomplete release)."""
    stats_root, stats_generator, stats_outputs = stats_pins(release)
    stats_files = {} if withhold else load_stats(stats_root, exam, release)
    counts = {name: table.num_rows for name, table in tables.items()}
    n = 3480 if local_only else 2520
    expected = (
        {"original": n, "revised": n, "evaluation_history": n}
        if exam == 1 and release == "next"
        else QUESTION_COUNTS[exam - 1]
    )
    require(
        all(counts[name] == count for name, count in expected.items()),
        f"Unexpected exam {exam} row counts: {counts}",
    )
    files = {}
    for name, table in tables.items():
        relpath = f"data/{name}/train.parquet"
        path = out / relpath
        path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(
            table, path, compression="zstd", compression_level=3, version="2.6"
        )
        files[relpath] = sha256(path.read_bytes()).hexdigest()
    for name, data in sorted(stats_files.items()):
        path = out / "stats" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        files[f"stats/{name}"] = sha256(data).hexdigest()
    source_sha, source, revised_sha = source_record(release, exam, commit)
    # The frozen v2 cards have no {{size_category}}, so that substitution leaves them byte-identical
    # (the v3 cards have it, as their ``next`` build did).
    card = (
        card_template(release, exam)
        .replace("{{source_sha}}", source_sha)
        .replace("{{size_category}}", size_category(counts["original"]))
    )
    if exam == 1 and release == "next":
        card = (
            card.replace(
                "{{scope_ko}}",
                "제19–37회(2008–2026) 3,480문항을 구성별로 수록합니다. 제19–26회는 4과목, 제27–37회는 5과목이며 과목당 40문항입니다. A형(유형 구분이 없는 회차는 해당 문제지 그대로)을 수록합니다. 제19–24회(2008–2013)는 Q-Net 개방 공지 범위 밖이며 재배포 허락이 확인되지 않아 로컬 검토용으로만 포함합니다. 이 판본을 공개 배포하지 마세요. `train`은 전체 데이터의 저장 분할명입니다."
                if local_only
                else "제25–37회(2014–2026) 2,520문항을 구성별로 수록합니다. 제25–26회는 4과목, 제27–37회는 5과목이며 과목당 40문항입니다. A형(유형 구분이 없는 회차는 해당 문제지 그대로)을 수록합니다. 제19–24회(2008–2013)는 Q-Net 개방 공지 범위 밖이며 재배포 허락이 확인되지 않아 개별 문항과 이력을 제외했습니다. `train`은 전체 데이터의 저장 분할명입니다.",
            )
            .replace("{{question_count}}", f"{n:,}")
            .replace("{{accepted_count}}", str(stats["accepted"]))
            .replace(
                "{{round_scope}}",
                "19–37 (2008–2026), local review only for rounds 19–24"
                if local_only
                else "25–37 (2014–2026)",
            )
        )
    if release == "next":
        guide = runpy.run_path(str(Path(__file__).with_name("current_stats.py")))[
            "table_guide"
        ]
        card = guide(card, "1st" if exam == 1 else "2nd", counts)
    (out / "README.md").write_bytes(card.encode("utf-8"))
    files["README.md"] = sha256((out / "README.md").read_bytes()).hexdigest()
    if withhold:
        return counts
    provenance = dict(
        source,
        counts=counts,
        file_sha256=files,
        topics={
            "taxonomy_version": TAXONOMY_VERSION,
            "taxonomy_sha256": TAXONOMY_SHA256,
            "taxonomy_acceptance_sha256": ACCEPTANCE_SHA256,
            "base_taxonomy_version": BASE_TAXONOMY_VERSION,
            "base_taxonomy_sha256": BASE_TAXONOMY_SHA256,
            "final_labels_manifest_sha256": LABELS_MANIFEST_SHA256,
            "overlay_sha256": OVERLAY_SHA256,
        },
    )
    provenance["topic_statistics"] = {
        "reviewed_source_sha256": stats_outputs,
        "generator_sha256": stats_generator,
    }
    if local_only:
        provenance["local_only"] = True
    if stats is not None:
        provenance["revised_source_sha"] = revised_sha
        provenance["revision_counts"] = stats
    (out / "provenance.json").write_bytes(
        (json.dumps(provenance, indent=2, sort_keys=True) + "\n").encode("utf-8")
    )
    return counts


def build(
    exam_repo,
    exam_commit,
    out_1st,
    out_2nd,
    receipt=None,
    private_labels=None,
    public_only=False,
    release="next",
    local_only=False,
):
    """``exam_commit`` None: HEAD for ``next``, the pinned commit for a frozen release (which accepts no other)."""
    require(
        release in RELEASE_MODES,
        f"Unknown release {release!r}; expected one of {RELEASE_MODES}",
    )
    exam_repo, out_1st, out_2nd = (
        Path(p).resolve() for p in (exam_repo, out_1st, out_2nd)
    )
    outputs = (out_1st, out_2nd)
    for i, out in enumerate(outputs):
        require(
            out != exam_repo and exam_repo not in out.parents,
            "Output must not be inside the kapa_exam checkout",
        )
        require(
            all(
                out != p and out not in p.parents and p not in out.parents
                for p in outputs[:i]
            ),
            "Output directories must be distinct and not nested",
        )
        require(
            not out.exists() or (out.is_dir() and not any(out.iterdir())),
            f"Output directory must be new or empty: {out}",
        )
    if receipt is not None:
        receipt = Path(receipt).resolve()
        require(
            not receipt.exists()
            and all(
                out != receipt.parent and out not in receipt.parents for out in outputs
            ),
            "Receipt must be a new file outside the outputs",
        )
    require(
        private_labels is not None or public_only,
        "Private inputs missing: per-question labels for 2nd-exam rounds 19-24 are not in this repository. "
        "Pass --private-labels <dir> (pinned in shared/manifest.json publishing.private_inputs) for the full "
        "release, or --public-only to build without "
        + ", ".join(WITHHELD_WITHOUT_PRIVATE),
    )
    require(not local_only or release == "next", "--local-only requires --release next")
    pinned = frozen(release)["commit"] if release in FROZEN_RELEASES else None
    if exam_commit is None:
        exam_commit = pinned or "HEAD"
    view = ReleaseView(exam_repo, exam_commit, hf_next=release == "next")
    require(
        pinned is None or view.commit == pinned,
        f"--release {release} reproduces kapa_exam {pinned}; --exam-commit resolved to {view.commit}",
    )
    manifest_bytes = git(
        view.repo, "cat-file", "blob", f"{view.commit}:{private_inputs.MANIFEST}"
    )
    private_pins = private_inputs.pins(manifest_bytes)
    private = (
        private_inputs.load(private_labels, PRIVATE_LABELS, manifest_bytes)
        if private_labels is not None
        else None
    )
    leaves, assignments = load_reviewed_topics(TOPICS_ROOT, private, private_pins)
    first, revised = collect(1, view, leaves, assignments, local_only=local_only)
    second, _ = collect(2, view, leaves, assignments)
    stats = {
        "accepted": sum(row["has_accepted_revision"] for row in revised),
        "revised_tex": sum(row["ledger_status"] == "revised" for row in revised),
    }
    taxonomy = pa.Table.from_pylist(
        [leaves[k] for k in sorted(leaves)], schema=TAXONOMY_SCHEMA
    )

    withhold = (
        private is None
    )  # only the 2nd exam's full-round statistics need private labels

    def topic_tables(exam, questions):
        tables = {
            "taxonomy": taxonomy,
            "topic_stats": topic_stats(
                (
                    (r["subject"], r["round"], r["topic_primary_id"])
                    for r in questions
                    if r["round"] in ROUNDS and r["topic_primary_id"] is not None
                ),
                leaves,
            ),
            "topic_stats_full": topic_stats(
                (
                    (subject, round_no, row["primary"])
                    for (round_no, subject, _), row in assignments.items()
                    if subject in SUBJECTS[exam - 1]
                ),
                leaves,
            ),
        }
        if exam == 2 and withhold:
            del tables["topic_stats_full"]
        return tables

    extra = {}
    original_schema, revised_schema = FIRST_ORIGINAL_SCHEMA, REVISED_SCHEMA
    if release == "next":
        verify_question_join(first, revised)
        extra["evaluation_history"] = evaluation_history(view, first, revised)
        original_schema = original_schema.append(pa.field("difficulty", INT32))
        revised_schema = revised_schema.append(pa.field("difficulty", INT32))
    first_counts = write_dataset(
        out_1st,
        1,
        {
            "original": pa.Table.from_pylist(first, schema=original_schema),
            "revised": pa.Table.from_pylist(revised, schema=revised_schema),
            **extra,
            **topic_tables(1, first),
        },
        stats,
        release=release,
        commit=view.commit,
        local_only=local_only,
    )
    second_counts = write_dataset(
        out_2nd,
        2,
        {
            "original": pa.Table.from_pylist(second, schema=SECOND_ORIGINAL_SCHEMA),
            **topic_tables(2, second),
        },
        withhold=withhold,
        release=release,
        commit=view.commit,
    )
    if release in FROZEN_RELEASES:
        published = published_release(release)
        check_published(out_1st, 1, False, published, release)
        check_published(out_2nd, 2, withhold, published, release)
    if receipt is not None:
        files = {
            name: json.loads((out / "provenance.json").read_bytes())["file_sha256"]
            for name, out in (("output-1st", out_1st), ("output-2nd", out_2nd))
            if (out / "provenance.json").exists()
        }
        revised_source = {"revised_source_sha": REVISED_PIN}
        if release == "next":
            revised_source = {
                "revised_source_sha": view.commit,
                "legacy_revised_source_sha": REVISED_PIN,
            }
        receipt.write_bytes(
            (
                json.dumps(
                    {
                        **view.receipt(),
                        "release": release,
                        "release_source_shas": PINS,
                        **revised_source,
                        "output_file_sha256": files,
                        "private_labels": {
                            "supplied": private is not None,
                            "files": len(PRIVATE_LABELS),
                            "pins_from": private_inputs.MANIFEST,
                        },
                    },
                    indent=2,
                    sort_keys=True,
                )
                + "\n"
            ).encode("utf-8")
        )
    result = {
        "release": release,
        "first_exam": first_counts,
        "second_exam": second_counts,
        "revision_counts": stats,
    }
    if withhold:
        result["withheld"] = list(WITHHELD_WITHOUT_PRIVATE)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--exam-repo",
        type=Path,
        default=REPO_ROOT,
        help="kapa_exam checkout (default: this one)",
    )
    parser.add_argument(
        "--exam-commit",
        help="kapa_exam commit to read (default: HEAD for next; "
        "v3 and v2 read and accept only their pinned commits)",
    )
    parser.add_argument(
        "--release",
        choices=RELEASE_MODES,
        required=True,
        help="v3: reproduce the last published release byte for byte (kapa_exam "
        f"{V3_EXAM_COMMIT[:7]}, checked against shared/provenance/release-v3.json); "
        f"v2: the previous release (kapa_exam {V2_EXAM_COMMIT[:7]}, release-v2.json); "
        "next: cite kapanet-dev/kapa_exam at --exam-commit",
    )
    parser.add_argument(
        "--receipt",
        type=Path,
        help="write the release-compat proof receipt here (new file)",
    )
    parser.add_argument(
        "--private-labels",
        type=Path,
        metavar="DIR",
        help="private exam-topics directory with the 2nd-exam round 19-24 labels (outside the repo)",
    )
    parser.add_argument(
        "--public-only",
        action="store_true",
        help="build without private inputs; withhold "
        + ", ".join(WITHHELD_WITHOUT_PRIVATE),
    )
    parser.add_argument(
        "--local-only",
        action="store_true",
        help="Include first-exam rounds 19-24 for local use only (next)",
    )
    for arg in ("out-1st", "out-2nd"):
        parser.add_argument(f"--{arg}", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.private_labels is not None and args.public_only:
            parser.error("--private-labels and --public-only are mutually exclusive")
        counts = build(
            args.exam_repo,
            args.exam_commit,
            args.out_1st,
            args.out_2nd,
            args.receipt,
            args.private_labels,
            args.public_only,
            args.release,
            args.local_only,
        )
    except (ValueError, OSError, subprocess.CalledProcessError, KeyError) as exc:
        parser.exit(1, f"Build failed: {exc}\n")
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
