# SPDX-License-Identifier: AGPL-3.0-only
"""Use synthetic labels only in memory against the real public segmentation."""

import hashlib
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_subq_stats as stats


def fixtures():
    raw = (stats.DATA / "releases/taxonomy-0.1.1.json").read_bytes()
    taxonomy = json.loads(raw)
    topics = {
        s["id"]: [t["id"] for a in s["areas"] for t in a["topics"]]
        for s in taxonomy["subjects"]
    }
    for key, q in stats.inventory().items():
        ids = topics[key.split("/")[0]]
        for n in q["nodes"]:
            if n["kind"] == "leaf":
                yield dict(
                    question_id=key,
                    subquestion_id=n["id"],
                    state="accepted",
                    primary=ids[0],
                    secondary=[ids[1]],
                    points_attribution=n["points_attribution_hint"] or "single_topic",
                    source_sha256=q["source_sha256"],
                    segmentation_sha256=q["segmentation_sha256"],
                    taxonomy_version=taxonomy["taxonomy_version"],
                    taxonomy_sha256=hashlib.sha256(raw).hexdigest(),
                )


class SubqStats(unittest.TestCase):
    def test_regenerate(self):
        self.assertEqual(
            stats.render(), (stats.HERE / "out/subq-coverage.json").read_bytes()
        )
        totals = [stats.build()[s + "/all"] for s in stats.SUBJECTS]
        self.assertEqual([x["leaves"] for x in totals], [126, 104, 93])
        self.assertEqual(sum(int(x["known"]) for x in totals), 3890)
        self.assertEqual(totals[0]["missing_leaf_pct"], "1.5873")
        self.assertEqual(totals[0]["missing_point_pct"], "0.7692")

    def test_once_per_leaf(self):
        rows = list(fixtures())
        result = stats.build(rows)
        self.assertEqual(stats.render(rows), stats.render(reversed(rows)))
        for item in result.values():
            (topic,) = item["topics"].values()
            self.assertEqual(topic["count"], item["leaves"])
            self.assertEqual(topic["points"], item["assigned"])
            self.assertEqual(topic["frequency_pct"], "100.0000")
        law = result["compensation_law/37"]
        self.assertEqual(
            (law["assigned"], law["mixed"], law["unknown"]), ("85", "15", "0")
        )
        practice = result["appraisal_practice/33"]
        self.assertEqual(
            (practice["assigned"], practice["missing"], practice["unknown"]),
            ("90", 2, "10"),
        )

    def test_group_and_children(self):
        q = stats.inventory()["appraisal_practice/25/04"]
        c = stats.ledger(q, None)
        self.assertEqual((c["leaves"], c["known"]), (3, 20))
        q["question_points"] = "21"
        with self.assertRaises(ValueError):
            stats.ledger(q, None)

    def test_block_invalid_inputs(self):
        rows = list(fixtures())
        child = next(
            r for r in rows if r["subquestion_id"] == "appraisal_practice/25/04#q2.1"
        )
        mixed = next(
            r for r in rows if r["subquestion_id"] == "compensation_law/37/01#q3"
        )
        for bad in (
            rows[:-1],
            rows + [child],
            rows + [dict(child, subquestion_id="appraisal_practice/25/04#q2")],
        ):
            with self.assertRaises(ValueError):
                stats.build(bad)
        for field, value in (
            ("state", "hold"),
            ("secondary", [child["primary"]]),
            ("source_sha256", ""),
            ("segmentation_sha256", ""),
            ("taxonomy_sha256", ""),
            ("primary", mixed["primary"]),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                stats.build(
                    [dict(r, **{field: value}) if r is child else r for r in rows]
                )
        mixed["points_attribution"] = "single_topic"
        with self.assertRaises(ValueError):
            stats.build(rows)
