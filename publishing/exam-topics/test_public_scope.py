# SPDX-License-Identifier: AGPL-3.0-only
"""Public scope: no per-question ID or label for 2nd-exam rounds 19-24 in any tracked publishing/ file.

Only aggregates are published for those rounds. Their .tex sources are already public under
second/, so this test covers labels and derived per-question data, not the source text. The
frozen segmenter's structural files (subq/) may name those questions: they hold segmentation
structure derived from the public .tex (spans, points, node IDs) and must carry no topic fields.

The withheld private inputs themselves (all 135 label-pipeline files with per-question data for
those rounds, including summaries such as coverage/*.summary.json that the per-round patterns do
not match) are pinned in shared/manifest.json publishing.private_inputs and recorded as
withheld_private in shared/provenance/publishing-origin.json; none of them may be tracked anywhere
in the repository, and the two lists must stay identical so a pin cannot be dropped silently.
"""

import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import unittest

REPO = Path(__file__).resolve().parents[2]
SUBJECTS = ("appraisal_practice", "appraisal_theory", "compensation_law")
ROUNDS = tuple(str(r) for r in range(19, 25))
_S, _R = "|".join(SUBJECTS), "|".join(ROUNDS)
# subject/round/seq question IDs (with or without the edu/2/ prefix or a #q fragment)
QUESTION_ID = re.compile(rf"(?:{_S})/(?:{_R})/\d{{1,3}}(?!\d)")
# per-round files of a 2nd-exam subject (label stages, coverage, conflict-of-interest notes, ...)
ROUND_FILE = re.compile(rf"(?:^|/)(?:{_S})/(?:{_R})(?:\.[^/]*)?$")
# structural files of the frozen segmenter (derived from the already-public .tex)
STRUCTURAL = {
    "publishing/exam-topics/subq/segment.py",
    "publishing/exam-topics/subq/test_segment.py",
    "publishing/exam-topics/subq/inventory.json",
    "publishing/exam-topics/subq/construct-allowlist.json",
}
TOPIC_KEYS = {
    "primary",
    "secondary",
    "secondary_accepted",
    "secondary_pending",
    "topic",
    "topics",
    "topic_primary_id",
    "topic_secondary_ids",
    "leaf_id",
    "taxonomy_version",
    "taxonomy_sha256",
    "labeler",
    "adjudicator",
    "decision",
    "classification",
}


MANIFEST = "shared/manifest.json"
ORIGIN = "shared/provenance/publishing-origin.json"
TOPICS_PREFIX = "publishing/exam-topics/"


def tracked(*pathspec):
    out = subprocess.check_output(
        ["git", "-C", str(REPO), "ls-files", "-z", "--", *(pathspec or ("publishing",))]
    )
    return [p for p in out.decode("utf-8").split("\0") if p]


def private_pins():
    """{repository path: sha256} of the withheld inputs pinned in the manifest."""
    files = json.loads((REPO / MANIFEST).read_bytes())["publishing"]["private_inputs"][
        "files"
    ]
    return {TOPICS_PREFIX + f["path"]: f["sha256"] for f in files}


def withheld_record():
    """{former repository path: sha256} of the withheld inputs in the publishing origin record."""
    rows = json.loads((REPO / ORIGIN).read_bytes())["withheld_private"]
    return {w["former_path"]: w["origin_bytes_sha256"] for w in rows}


def walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk(value)


class PublicScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = tracked()
        assert cls.files, "no tracked publishing/ files found"

    def test_no_per_round_files(self):
        self.assertEqual([p for p in self.files if ROUND_FILE.search(p)], [])

    def test_no_question_ids_outside_structural_files(self):
        hits = {}
        for path in self.files:
            if path in STRUCTURAL or PurePosixPath(path).suffix in (
                ".png",
                ".jpg",
                ".pdf",
                ".parquet",
            ):
                continue
            text = (REPO / path).read_bytes().decode("utf-8", errors="replace")
            found = sorted(set(QUESTION_ID.findall(text)))
            if found:
                hits[path] = found[:5]
        self.assertEqual(hits, {})

    def test_no_json_rows_keyed_by_subject_and_round(self):
        """Label documents may key rows by separate subject/round fields instead of a path ID."""
        hits = []
        for path in self.files:
            if not path.endswith(".json") or path in STRUCTURAL:
                continue
            for node in walk(json.loads((REPO / path).read_bytes())):
                subject, round_no = node.get("subject"), node.get("round")
                if subject in SUBJECTS and str(round_no) in ROUNDS:
                    hits.append(path)
                    break
        self.assertEqual(hits, [])

    def test_structural_files_carry_no_topic_fields(self):
        for path in STRUCTURAL:
            if not path.endswith(".json"):
                continue
            keys = {
                k for node in walk(json.loads((REPO / path).read_bytes())) for k in node
            }
            self.assertEqual(keys & TOPIC_KEYS, set(), path)
            text = (REPO / path).read_text(encoding="utf-8")
            # Taxonomy leaf IDs of the 2nd-exam subjects look like "<subject>-<slug>".
            self.assertIsNone(re.search(rf'"(?:{_S})-[a-z]', text), path)

    def test_private_pins_match_withheld_record(self):
        pinned, recorded = private_pins(), withheld_record()
        self.assertTrue(pinned, f"{MANIFEST} publishing.private_inputs is empty")
        self.assertEqual(
            pinned,
            recorded,
            f"{MANIFEST} private_inputs and {ORIGIN} withheld_private differ",
        )

    def test_private_inputs_not_tracked(self):
        everywhere = set(tracked("."))
        self.assertEqual(
            sorted((set(private_pins()) | set(withheld_record())) & everywhere), []
        )

    def test_detectors_fire_on_known_patterns(self):
        sample = "x " + SUBJECTS[1] + "/" + ROUNDS[0] + "/02 y"
        self.assertTrue(QUESTION_ID.search(sample))
        self.assertTrue(
            QUESTION_ID.search("edu/2/" + SUBJECTS[2] + "/" + ROUNDS[-1] + "/4#q1")
        )
        self.assertIsNone(QUESTION_ID.search(SUBJECTS[0] + "/25/01"))
        self.assertTrue(
            ROUND_FILE.search("labels/final/" + SUBJECTS[0] + "/" + ROUNDS[2] + ".json")
        )
        self.assertTrue(
            ROUND_FILE.search(
                "labels/adjudicated/" + SUBJECTS[1] + "/" + ROUNDS[1] + ".coi.json"
            )
        )
        self.assertIsNone(ROUND_FILE.search("labels/final/" + SUBJECTS[0] + "/25.json"))


if __name__ == "__main__":
    unittest.main()
