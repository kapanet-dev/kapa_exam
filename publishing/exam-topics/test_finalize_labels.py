# SPDX-License-Identifier: AGPL-3.0-only
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import finalize_labels as f


class FinalizeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "releases").mkdir()
        shutil.copy(
            Path(f.__file__).parent / "releases/taxonomy-0.1.0.json",
            self.root / "releases",
        )
        self.ids = {"civil_law/19/01", "civil_law/19/02"}
        self.patch = patch.object(
            f, "sources", return_value={"civil_law": set(self.ids)}
        )
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.meta = dict(
            taxonomy_sha256=f.SHA,
            taxonomy_version=f.VERSION,
            source_commit=f.COMMITS["1"],
            subject="civil_law",
            round="19",
        )
        self.left = {
            "id": "civil_law/19/01",
            "printed": 1,
            "primary": "civil-law-good-faith",
            "secondary": [],
            "proposer": "model:a",
        }
        self.right = dict(self.left, secondary=["civil-law-declaration"])
        self.right.pop("proposer")
        self.write_inputs()

    def write(self, category, doc):
        p = self.root / "labels" / category / "civil_law/19.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc), encoding="utf-8")

    def write_inputs(self):
        c = dict(
            self.meta,
            rows=[
                dict(
                    id=self.left["id"],
                    classification="agree_primary_secondary_diff",
                    proposed=self.left,
                    blind=self.right,
                )
            ],
        )
        a = dict(
            self.meta,
            rows=[
                dict(
                    id=self.left["id"],
                    classification="agree_primary_secondary_diff",
                    state="accepted",
                    primary=self.left["primary"],
                    secondary=[],
                    secondary_pending=["civil-law-declaration"],
                )
            ],
        )
        self.write("compare", c)
        self.write("accepted", a)
        self.write("proposed", dict(self.meta, rows=[self.left]))
        self.write("blind", dict(self.meta, labeler="model:b", rows=[self.right]))

    def result(self):
        return json.loads(
            (self.root / "labels/final/civil_law/19.json").read_text(encoding="utf-8")
        )["rows"][0]

    def test_unresolved_and_missing_and_idempotence(self):
        summary = f.run(self.root)
        self.assertEqual(self.result()["secondary"], [])
        self.assertEqual(
            summary["subjects"]["civil_law"]["missing"], ["civil_law/19/02"]
        )
        self.assertEqual(
            len(summary["subjects"]["civil_law"]["unresolved_secondaries"]), 1
        )
        before = (self.root / "labels/final/summary.json").read_bytes()
        f.run(self.root)
        self.assertEqual(before, (self.root / "labels/final/summary.json").read_bytes())

    def test_secondary_decision_and_conflict(self):
        adj = {
            "taxonomy_sha256": f.SHA,
            "adjudicator": "model:c",
            "rows": [
                {
                    "id": self.left["id"],
                    "decision": "blind",
                    "primary": self.left["primary"],
                    "secondary_accepted": ["civil-law-declaration"],
                }
            ],
        }
        self.write("adjudicated", adj)
        f.run(self.root)
        self.assertEqual(self.result()["secondary"], ["civil-law-declaration"])
        adj["adjudicator"] = "model:a"
        self.write("adjudicated", adj)
        with self.assertRaisesRegex(ValueError, "non-independent adjudicator"):
            f.run(self.root)

    def test_disagree_hold_and_decision(self):
        self.right["primary"] = "civil-law-mistake"
        self.right["secondary"] = []
        self.write_inputs()
        for category in ("compare", "accepted"):
            p = self.root / "labels" / category / "civil_law/19.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["rows"][0]["classification"] = "disagree"
            self.write(category, doc)
        f.run(self.root)
        self.assertEqual(self.result()["state"], "pending")
        adj = {
            "taxonomy_sha256": f.SHA,
            "adjudicator": "model:c",
            "rows": [
                {
                    "id": self.left["id"],
                    "decision": "blind",
                    "primary": "civil-law-mistake",
                    "secondary_accepted": [],
                }
            ],
        }
        self.write("adjudicated", adj)
        f.run(self.root)
        self.assertEqual(self.result()["primary"], "civil-law-mistake")
        adj["rows"][0]["decision"] = "hold"
        self.write("adjudicated", adj)
        f.run(self.root)
        self.assertEqual(self.result()["state"], "pending")

    def test_gap_never_final(self):
        self.left["state"] = "gap"
        self.write_inputs()
        summary = f.run(self.root)
        self.assertEqual(self.result()["state"], "pending")
        self.assertEqual(summary["subjects"]["civil_law"]["gap"], 1)

    def test_coi_merge_and_independence(self):
        main = {"taxonomy_sha256": f.SHA, "adjudicator": "model:c", "rows": []}
        coi = {
            "taxonomy_sha256": f.SHA,
            "adjudicator": "model:d",
            "rows": [
                {
                    "id": self.left["id"],
                    "decision": "blind",
                    "primary": self.left["primary"],
                    "secondary_accepted": ["civil-law-declaration"],
                }
            ],
        }
        self.write("adjudicated", main)
        path = self.root / "labels/adjudicated/civil_law/19.coi.json"
        path.write_text(json.dumps(coi), encoding="utf-8")
        f.run(self.root)
        self.assertEqual(self.result()["secondary"], ["civil-law-declaration"])
        self.assertEqual(self.result()["reviewers"][-1]["id"], "model:d")
        coi["adjudicator"] = "model:c"
        path.write_text(json.dumps(coi), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "matches main"):
            f.run(self.root)
        coi["adjudicator"] = "model:b"
        path.write_text(json.dumps(coi), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "non-independent adjudicator"):
            f.run(self.root)
        coi["adjudicator"] = "model:d"
        path.write_text(json.dumps(coi), encoding="utf-8")
        main["rows"] = coi["rows"]
        self.write("adjudicated", main)
        with self.assertRaisesRegex(ValueError, "duplicate main and COI"):
            f.run(self.root)

    def test_gap_in_separate_input_section(self):
        self.write_inputs()
        path = self.root / "labels/blind/civil_law/19.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["gaps"] = doc.pop("rows")
        doc["rows"] = []
        self.write("blind", doc)
        summary = f.run(self.root)
        self.assertEqual(summary["subjects"]["civil_law"]["gap"], 1)
        self.assertEqual(self.result()["state"], "pending")

    def test_sources_exclude_english(self):
        self.patch.stop()
        # sources() lists the release pins through publishing/release_compat.py; the fake view
        # returns English too, which sources() itself must drop.
        listings = iter(
            [
                ["english/19/01.tex", "civil_law/19/01.tex"],
                ["appraisal_practice/25/01.tex"],
            ]
        )

        class View:
            def snapshot(self, commit, roots):
                return type(
                    "Snap", (), {"blobs": dict.fromkeys(next(listings), b"0" * 40)}
                )()

        import sys

        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        import release_compat

        with patch.object(release_compat, "ReleaseView", View):
            source = f.sources(self.root)
        self.assertNotIn("english", source)
        self.assertEqual(source["civil_law"], {"civil_law/19/01"})
        self.assertEqual(source["appraisal_practice"], {"appraisal_practice/25/01"})

    def test_wrong_subject_leaf_rejected(self):
        self.left["primary"] = self.right["primary"] = "economics-scarcity"
        self.write_inputs()
        with self.assertRaisesRegex(ValueError, "invalid subject leaf"):
            f.run(self.root)


if __name__ == "__main__":
    unittest.main()
