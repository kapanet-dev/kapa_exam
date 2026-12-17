# SPDX-License-Identifier: AGPL-3.0-only

from collections import Counter
from copy import deepcopy
import unittest

from build_cadastre_stats import (
    CADASTRE, HISTORICAL, REPO, UNMAPPED, load_inputs, statistics, validate_revision,
)


class CadastreStatisticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry, cls.areas, cls.assignments = load_inputs(REPO)

    def validate(self, registry):
        return validate_revision(REPO, registry, self.areas, self.assignments)

    def test_current_framework_counts_each_question_once(self):
        mappings = self.validate(self.registry)
        self.assertEqual((len(mappings), sum(leaf is not None for leaf in mappings.values())), (32, 29))
        before = {(r, a, l): n for _, r, a, l, n, _ in statistics(self.assignments, self.areas, {})}
        after = {}
        totals = Counter()
        leaves = Counter()
        for _, round_no, area, leaf, count, share in statistics(self.assignments, self.areas, mappings):
            key = round_no, area, leaf
            self.assertNotIn(key, after)
            after[key] = count
            self.assertAlmostEqual(share, count / 40)
            if leaf:
                leaves[round_no, area] += count
                totals[round_no] += count
        self.assertEqual(totals, {r: 40 for r in range(19, 38)})
        self.assertEqual(leaves, {(r, a): n for (r, a, l), n in after.items() if not l})
        self.assertEqual(sum(totals.values()), 760)
        cadastre_counts = {r: n for (r, a, l), n in after.items() if a == CADASTRE and not l}
        self.assertEqual(cadastre_counts, {r: 4 for r in range(19, 38)})
        self.assertEqual(sum(cadastre_counts.values()), 76)
        self.assertEqual({r: n for (r, a, l), n in after.items() if a == CADASTRE and l == UNMAPPED},
                         {19: 1, 21: 1, 22: 1})
        self.assertFalse(any(l == HISTORICAL for _, _, l in after))
        historical_area = self.areas[HISTORICAL]
        for round_no in range(19, 38):
            moved = before.get((round_no, historical_area, HISTORICAL), 0)
            self.assertEqual(cadastre_counts[round_no] - before.get((round_no, CADASTRE, ""), 0), moved)
        self.assertEqual(self.assignments["appraisal_law/19/33"], HISTORICAL)

    def test_invalid_revision_records_fail_before_aggregation(self):
        cases = (
            ("duplicate statistics mapping", lambda rows: rows.append(rows[0])),
            ("Missing cadastre mapping decisions", lambda rows: rows.pop()),
            ("accepted historical cadastre primary", lambda rows: rows[0].update(id="appraisal_law/37/01")),
            ("spatial-information cadastre leaf", lambda rows: rows[0].update(statistics_leaf=HISTORICAL)),
            ("cannot cite corresponding articles", lambda rows: rows[0].update(statistics_leaf=None)),
            ("original TeX has changed", lambda rows: rows[0].update(original_sha256="0" * 64)),
            ("unexpected statistics mapping fields", lambda rows: rows[0].update(status="revised")),
        )
        for message, mutate in cases:
            with self.subTest(message=message):
                registry = deepcopy(self.registry)
                mutate(registry["rows"])
                with self.assertRaisesRegex(ValueError, message):
                    self.validate(registry)


if __name__ == "__main__":
    unittest.main()
