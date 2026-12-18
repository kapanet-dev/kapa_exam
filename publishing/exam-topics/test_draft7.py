# SPDX-License-Identifier: AGPL-3.0-only
"""Draft.7 is a one-question delta, not a replacement for draft.6 labels."""

import unittest

from replay import digest, nodes, parse

# The draft.6 ledgers carry 2nd-exam round 19-24 per-question labels, which are private inputs
# (publishing/private_inputs.py): run against public + private files merged in a temporary root.
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
import private_inputs  # noqa: E402

HERE = private_inputs.test_root()


def setUpModule():
    if HERE is None:
        raise unittest.SkipTest(private_inputs.SKIP_REASON)


def read(name):
    return parse((HERE / name).read_bytes())


class Draft7Tests(unittest.TestCase):
    def test_candidate_and_delta_evidence(self):
        version = "0.1.0-draft.7"
        raw = (HERE / f"history/taxonomy.{version}.json").read_bytes()
        tax = parse(raw)
        res, overlay = (read(f"draft7-{f}.json") for f in ("gap-resolution", "relabel"))
        for doc, key, base in [
            (res, "base_resolution", "draft6-gap-resolution.json"),
            (overlay, "base_relabel", "draft6-relabel.json"),
        ]:
            self.assertEqual(
                doc[key], {"file": base, "sha256": digest((HERE / base).read_bytes())}
            )
            self.assertEqual(
                (doc["taxonomy_version"], doc["taxonomy_sha256"]),
                (version, digest(raw)),
            )
            self.assertEqual(
                doc["previous_taxonomy_sha256"], read(base)["taxonomy_sha256"]
            )
            self.assertEqual(doc["source_revisions"], read(base)["source_revisions"])
        for doc in (tax, res, overlay):
            self.assertEqual(
                (doc["review_state"], doc["independent_reviewer"]), ("proposed", None)
            )
        q = "edu/1/real_estate/37/38"
        self.assertEqual(set(res["issues"]), {q})
        self.assertEqual(set(overlay["assignments"]), {q})
        (decision,) = res["decisions"]
        issue, row = res["issues"][q], overlay["assignments"][q]
        self.assertEqual(decision["question_ids"], [q])
        self.assertEqual(decision["decision_id"], issue["decision_id"])
        self.assertEqual(row["decision_id"], issue["decision_id"])
        self.assertEqual(
            (decision["action"], issue["action"], issue["target_role"]),
            ("widen", "widen", "primary"),
        )
        self.assertEqual(row["primary"], decision["target_leaf"])
        self.assertEqual(row["primary"], issue["target_leaf"])
        self.assertEqual(
            (row["primary"], row["secondary"], row["printed_number"]),
            ("real-estate-asset-method", [], 118),
        )
        self.assertEqual(
            row["original_sha256"],
            "811a5f2e77c67aecd938bce6bd9b9aeb2b4d847e9404a98b8145053d11b9cbfa",
        )
        shard, index = next(
            ref.split("#/rows/") for ref in issue["sources"] if "#/rows/" in ref
        )
        self.assertEqual(read(shard)["rows"][int(index)]["id"], "real_estate/37/38")
        self.assertNotIn(q, read(overlay["base_relabel"]["file"])["assignments"])
        self.assertEqual(
            read(overlay["base_relabel"]["file"])["assignments"][
                "edu/1/real_estate/33/39"
            ]["primary"],
            "real-estate-qualifying-land-sale",
        )

    def test_unchanged_ids_and_boundary_examples(self):
        old = read("history/taxonomy.0.1.0-draft.6.json")
        new = read("history/taxonomy.0.1.0-draft.7.json")
        scopes = {}
        self.assertEqual(nodes(old).keys(), nodes(new, scopes).keys())
        self.assertEqual(old["retired_ids"], new["retired_ids"])
        for leaf, examples in [
            (
                "real-estate-asset-method",
                ["35/96", "35/100", "37/118", "과잉유휴시설", "33/119"],
            ),
            ("economics-money-demand", ["32/65", "화폐중립성", "수량방정식"]),
            (
                "real-estate-public-pricing",
                ["32/91", "37/86", "표준지조사평가보고서", "land-standard"],
            ),
        ]:
            for text in examples:
                self.assertIn(text, scopes[leaf]["description"])
