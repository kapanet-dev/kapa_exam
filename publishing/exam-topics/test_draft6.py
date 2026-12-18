# SPDX-License-Identifier: AGPL-3.0-only
"""Check the proposed issue ledger against its taxonomy and relabel overlay."""

from collections import Counter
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


class Draft6Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tax = read("history/taxonomy.0.1.0-draft.6.json")
        cls.res = read("draft6-gap-resolution.json")
        cls.overlay = read("draft6-relabel.json")

    def test_pins_roles_and_issue_bijection(self):
        version = self.tax["taxonomy_version"]
        sha = digest((HERE / f"history/taxonomy.{version}.json").read_bytes())
        for file in (self.overlay, self.res):
            self.assertEqual(
                (file["taxonomy_version"], file["taxonomy_sha256"]), (version, sha)
            )
            self.assertEqual(file["review_state"], "proposed")
            self.assertIsNone(file["independent_reviewer"])
        table = nodes(self.tax)
        index = self.res["issues"]
        self.assertEqual(set(index), set(self.overlay["assignments"]))
        seen = set()
        for d in self.res["decisions"]:
            self.assertTrue(d["question_ids"])
            for q in d["question_ids"]:
                self.assertNotIn(q, seen)
                seen.add(q)
                row, issue = self.overlay["assignments"][q], index[q]
                self.assertEqual(d["decision_id"], row["decision_id"])
                for key in ("decision_id", "action", "target_leaf"):
                    self.assertEqual(d[key], issue[key])
                target = d["target_leaf"]
                self.assertIn(
                    target,
                    [row["primary"]]
                    if issue["target_role"] == "primary"
                    else row["secondary"],
                )
                leaves = [row["primary"], *row["secondary"]]
                self.assertEqual(len(leaves), len(set(leaves)))
                self.assertRegex(row["original_sha256"], "^[0-9a-f]{64}$")
                for leaf in leaves:
                    self.assertEqual(len(table[leaf]["path"]), 3)
                    self.assertEqual(
                        table[table[leaf]["parent"]]["parent"], q.split("/")[2]
                    )
        self.assertEqual(seen, set(index))
        self.assertEqual(
            Counter(d["action"] for d in self.res["decisions"]),
            self.res["counts"]["unique_decisions"],
        )

    def test_evidence_pointers(self):
        cache = {}
        for q, issue in self.res["issues"].items():
            for ref in issue["sources"]:
                name, anchor = ref.split("#")
                if name not in cache:
                    cache[name] = (
                        read(name)
                        if name.endswith(".json")
                        else (HERE / name).read_text(encoding="utf-8").splitlines()
                    )
                if anchor.startswith("/"):
                    _, kind, i = anchor.split("/")
                    self.assertEqual(
                        cache[name][kind][int(i)]["id"], q.split("/", 2)[2]
                    )
                else:
                    self.assertTrue(
                        cache[name][int(anchor.removeprefix("L")) - 1].strip()
                    )

    def test_discriminators_and_mixed_marks(self):
        rows = self.overlay["assignments"]
        cases = {
            "edu/1/civil_law/27/09": "mistake",
            "edu/1/accounting/35/18": "financial-instruments",
            "edu/1/real_estate/33/39": "qualifying-land-sale",
            "edu/1/economics/37/09": "elasticity",
            "edu/1/economics/37/23": "intertemporal",
            "edu/2/appraisal_theory/36/02": "purpose-app",
            "edu/2/appraisal_practice/27/01": "investment",
            "edu/2/appraisal_practice/31/01": "enterprise",
            "edu/2/appraisal_practice/32/01": "income",
            "edu/2/appraisal_practice/33/03": "leasehold-rights",
            "edu/2/appraisal_practice/36/04": "land",
        }
        for q, suffix in cases.items():
            self.assertEqual(
                rows[q]["primary"], q.split("/")[2].replace("_", "-") + "-" + suffix
            )
        self.assertEqual(
            rows["edu/2/appraisal_theory/36/02"]["secondary"],
            ["appraisal-theory-purpose"],
        )
        self.assertIn(
            "appraisal-practice-multiple-appraisals",
            rows["edu/2/appraisal_practice/33/03"]["secondary"],
        )
        self.assertEqual(
            rows["edu/2/appraisal_practice/36/04"]["secondary"],
            ["appraisal-practice-encumbrance-analysis"],
        )
