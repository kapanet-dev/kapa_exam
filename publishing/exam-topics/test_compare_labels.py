import copy
import json
from pathlib import Path
import tempfile
import unittest

import compare_labels as c


def document(labeler, rows):
    return {'taxonomy_version': c.VERSION, 'taxonomy_sha256': c.SHA, 'source_commit': 'abc',
            'subject': 'economics', 'round': '28', 'labeler': labeler, 'rows': rows}


def row(i, primary='x', secondary=None, **kwargs):
    return {'id': f'economics/28/{i:02}', 'primary': primary, 'secondary': secondary or [], **kwargs}


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.p = document('coverage-derived', [row(1, proposer='model:author')])
        self.b = document('model:reviewer', [row(1)])

    def compare(self):
        return c.compare_pair(self.p, self.b, 'economics', '28')

    def test_classes_and_acceptance(self):
        self.p['rows'] = [row(i, proposer='model:author') for i in range(1, 6)]
        self.b['rows'] = [row(1), row(2, secondary=['y']), row(3, primary='z'),
                          row(4, primary=None), row(5)]
        self.p['rows'][4]['overlay_proposer'] = 'model:reviewer'
        comp, accepted = self.compare()
        self.assertEqual([r['classification'] for r in comp['rows']], list(c.CLASSES))
        self.assertEqual([r['state'] for r in accepted['rows']], ['accepted', 'accepted'] + ['pending_adjudication'] * 3)
        self.assertEqual(accepted['rows'][1]['secondary'], [])
        self.assertEqual(accepted['rows'][1]['secondary_pending'], ['y'])
        self.assertEqual(accepted['rows'][0]['authors'][0]['id'], 'model:author')
        self.assertEqual(accepted['rows'][0]['reviewers'][0]['id'], 'model:reviewer')

    def test_blind_gap_and_unresolved(self):
        self.p['rows'].append(row(2, proposer='model:author'))
        self.b['rows'] = []
        self.b['gaps'] = [{'id': 'economics/28/01', 'why': 'missing topic'}]
        self.b['unresolved'] = [{'id': 'economics/28/02'}]
        comparison, accepted = self.compare()
        self.assertEqual([r['classification'] for r in comparison['rows']], ['gap', 'gap'])
        self.assertEqual([r['state'] for r in accepted['rows']], ['pending_adjudication'] * 2)
        self.b['rows'].append(row(1))
        with self.assertRaises(ValueError):
            self.compare()

    def test_frozen_draft_version_normalized(self):
        self.b['taxonomy_version'] = '0.1.0-draft.7'
        comparison, accepted = self.compare()
        self.assertEqual(comparison['taxonomy_version'], '0.1.0')
        self.assertEqual(accepted['taxonomy_version'], '0.1.0')
        self.b['taxonomy_sha256'] = 'other'
        with self.assertRaises(ValueError):
            self.compare()

    def test_identity_is_fail_closed(self):
        for reviewer in ('model:author', '', 'coverage-derived', None):
            self.b['labeler'] = reviewer
            self.assertEqual(self.compare()[0]['rows'][0]['classification'], 'invalid_reviewer')
        self.b['labeler'] = 'model:reviewer'
        self.p['rows'][0].pop('proposer')
        self.assertEqual(self.compare()[0]['rows'][0]['classification'], 'invalid_reviewer')

    def test_validate_metadata_ids_duplicates(self):
        for doc, key, value in [(self.p, 'taxonomy_version', 'bad'), (self.b, 'taxonomy_sha256', 'bad'),
                                (self.b, 'source_commit', 'other'), (self.b, 'subject', 'other')]:
            old = doc[key]
            doc[key] = value
            with self.assertRaises(ValueError):
                self.compare()
            doc[key] = old
        self.b['rows'].append(row(2))
        with self.assertRaises(ValueError):
            self.compare()
        self.b['rows'] = [row(1), row(1)]
        with self.assertRaises(ValueError):
            self.compare()

    def test_deterministic_run_and_unpaired(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for category, doc in [('proposed', self.p), ('blind', self.b)]:
                c.write_json(root / 'labels' / category / 'economics' / '28.json', doc)
            c.write_json(root / 'labels' / 'proposed' / 'economics' / '29.json', self.p)
            first = c.run(root)
            summary_path = root / 'labels' / 'compare' / 'summary.json'
            before = summary_path.read_bytes()
            self.assertEqual(first, c.run(root))
            self.assertEqual(before, summary_path.read_bytes())
            self.assertEqual(first['subjects']['economics']['counts']['agree'], 1)
            self.assertFalse((root / 'labels' / 'compare' / 'economics' / '29.json').exists())
            self.assertEqual(json.loads(summary_path.read_text(encoding='utf-8')), first)
            (root / 'labels' / 'blind' / 'economics' / '28.json').unlink()
            c.run(root)
            self.assertFalse((root / 'labels' / 'compare' / 'economics' / '28.json').exists())
            self.assertFalse((root / 'labels' / 'accepted' / 'economics' / '28.json').exists())

    def test_validation_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            c.write_json(root / 'labels/proposed/economics/28.json', self.p)
            bad = copy.deepcopy(self.b)
            bad['source_commit'] = 'other'
            c.write_json(root / 'labels/blind/economics/28.json', bad)
            c.write_json(root / 'labels/accepted/economics/28.json', {'old': True})
            c.write_json(root / 'labels/compare/economics/28.json', {'old': True})
            result = c.run(root)
            self.assertFalse((root / 'labels/compare/economics/28.json').exists())
            self.assertEqual(len(result['errors']), 1)
            self.assertFalse((root / 'labels/accepted/economics/28.json').exists())


if __name__ == '__main__':
    unittest.main()
