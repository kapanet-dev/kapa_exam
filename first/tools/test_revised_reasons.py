# SPDX-License-Identifier: AGPL-3.0-only
import unittest

if __package__:
    from .revised_reasons import group_reasons, reconcile
else:
    from revised_reasons import group_reasons, reconcile


class ReasonTests(unittest.TestCase):
    def test_groups_only_unreviewed_in_id_order(self):
        def held(reason):
            return {"status": "unreviewed", "unreviewed_reason": reason}

        self.assertEqual(
            group_reasons(
                {
                    "b/2": held(" source "),
                    "a/1": held("source"),
                    "a/2": held("date"),
                    "a/3": {"status": "valid"},
                }
            ),
            {"source": ["a/1", "b/2"], "date": ["a/2"]},
        )

    def test_empty(self):
        self.assertEqual(group_reasons({}), {})

    def test_reconcile(self):
        ledgers = {
            q: {"status": "unreviewed", "unreviewed_reason": " source "}
            for q in ("a", "b")
        }
        ledgers["c"] = {"status": "valid"}
        result = reconcile(ledgers, {"source": ["b", "a"]})
        self.assertEqual(
            result,
            {
                "unreviewed": 2,
                "listed": 2,
                "duplicates": [],
                "missing": [],
                "unexpected": [],
                "wrong_reason": [],
            },
        )
        for groups in ({"source": ["a", "a"]}, {"source": ["a"], "date": ["a"]}):
            with self.subTest(groups=groups):
                result = reconcile(ledgers, groups)
                self.assertEqual(result["duplicates"], ["a"])
                self.assertEqual(result["missing"], ["b"])
        result = reconcile(ledgers, {"date": ["b", "c", "unknown"]})
        self.assertEqual(result["unexpected"], ["c", "unknown"])
        self.assertEqual(result["wrong_reason"], ["b"])

    def test_invalid_report(self):
        for groups in ([], {"date": "a"}, {"date": []}, {"date": [1]}):
            with (
                self.subTest(groups=groups),
                self.assertRaises((TypeError, ValueError)),
            ):
                reconcile({}, groups)
