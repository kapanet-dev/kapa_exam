# SPDX-License-Identifier: AGPL-3.0-only
import copy
import unittest
from pathlib import Path

import build_proposed_labels as b
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import private_inputs  # noqa: E402


def setUpModule():
    # prepare() reads the draft.6 ledgers, which are private inputs (2nd-exam rounds 19-24).
    root = private_inputs.test_root()
    if root is None:
        raise unittest.SkipTest(private_inputs.SKIP_REASON)
    b.HERE = root


class ProposedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.leaves, cls.transitions, cls.overlays, cls.ledgers = b.prepare(b.HERE)

    def shard(self):
        return b.load(b.HERE / "coverage/economics/19.json")

    def build(self, shard):
        return b.build_shard(
            shard,
            "economics",
            "19",
            self.leaves,
            self.transitions,
            self.overlays,
            self.ledgers,
        )

    def test_frozen_and_all_generated_leaves(self):
        self.assertEqual(
            b.digest((b.HERE / "releases/taxonomy-0.1.0.json").read_bytes()), b.FROZEN
        )
        for path in (b.HERE / "labels/proposed").glob("*/*.json"):
            doc = b.load(path)
            for row in doc["rows"]:
                self.assertEqual(self.leaves[row["primary"]], doc["subject"])
                self.assertTrue(
                    all(self.leaves[v] == doc["subject"] for v in row["secondary"])
                )
                self.assertEqual(row["state"], "proposed")
                self.assertTrue(row["proposer"])

    def test_overlay_delta_and_gap(self):
        doc = b.build_shard(
            b.load(b.HERE / "coverage/real_estate/37.json"),
            "real_estate",
            "37",
            self.leaves,
            self.transitions,
            self.overlays,
            self.ledgers,
        )
        row = next(r for r in doc["rows"] if r["id"] == "real_estate/37/38")
        self.assertEqual(row["primary"], "real-estate-asset-method")
        self.assertEqual(row["overlay_proposer"], "model:gpt-6.2-astra")
        doc = b.build_shard(
            b.load(b.HERE / "coverage/accounting/19.json"),
            "accounting",
            "19",
            self.leaves,
            self.transitions,
            self.overlays,
            self.ledgers,
        )
        self.assertEqual(
            next(r for r in doc["rows"] if r["id"] == "accounting/19/18")["primary"],
            "accounting-financial-instruments",
        )

    def test_split_retire_and_replace(self):
        def op(kind, src, dst):
            return {"op": kind, "from": [src], "to": dst}

        self.assertEqual(
            b.map_id("x", [[op("replace", "x", ["y"])], [op("move", "y", ["y"])]])[0],
            "y",
        )
        self.assertIsNone(b.map_id("x", [[op("split", "x", ["y", "z"])]])[0])
        self.assertIsNone(b.map_id("x", [[op("retire", "x", [])]])[0])

    def test_missing_or_wrong_leaf_unresolved(self):
        shard = self.shard()
        shard["rows"][0]["leaf"] = "civil-law-capacity"
        doc = self.build(shard)
        self.assertIn("same-subject", doc["unresolved"][0]["reason"])
        shard["rows"][0]["leaf"] = None
        self.assertIn("missing primary", self.build(shard)["unresolved"][0]["reason"])

    def test_unoverlaid_gap_and_conflict(self):
        shard = self.shard()
        row = shard["rows"].pop(0)
        shard["gaps"].append({"id": row["id"], "printed": row["printed"]})
        self.assertIn(
            "no relabel overlay", self.build(shard)["unresolved"][0]["reason"]
        )
        shard = self.shard()
        shard["conflicts"].append({"id": shard["rows"][0]["id"]})
        self.assertIn("conflict", self.build(shard)["unresolved"][0]["reason"])

    def test_shard_pins_and_duplicates(self):
        shard = self.shard()
        shard["taxonomy_sha256"] = "bad"
        with self.assertRaises(ValueError):
            self.build(shard)
        shard = self.shard()
        shard["rows"].append(copy.deepcopy(shard["rows"][0]))
        with self.assertRaises(ValueError):
            self.build(shard)

    def test_provenance(self):
        self.assertEqual(
            b.proposer({}, "appraisal_theory", 19)[0], "model:deepseek-3.2"
        )
        self.assertEqual(
            b.proposer({}, "appraisal_theory", 20)[0], "model:gpt-6.1-terra"
        )
        self.assertEqual(
            b.proposer({"verified_full_source": True}, "real_estate", 30)[0],
            "model:gpt-6.1-terra",
        )
        self.assertEqual(
            b.proposer({"labeler": "model:example"}, "economics", 19)[0],
            "model:example",
        )


if __name__ == "__main__":
    unittest.main()
