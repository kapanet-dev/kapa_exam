# SPDX-License-Identifier: AGPL-3.0-only
import unittest

if __package__:
    from .revised_reasons import group_reasons
else:
    from revised_reasons import group_reasons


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
