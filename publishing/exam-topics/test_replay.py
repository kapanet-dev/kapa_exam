"""Offline regression tests. Replay and storage integrity are independent checks."""
import copy
import unittest
from unittest.mock import patch

from replay import HERE, canonical, check_reviews, check_semantics, digest, parse, rebuild, replay


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.log = parse((HERE/'taxonomy.changelog.json').read_bytes())
        cls.seed = (HERE/cls.log['versions'][0]['file']).read_bytes()

    def test_no_target_or_other_file_reads(self):
        with patch('pathlib.Path.read_bytes', side_effect=AssertionError('target read')), patch('builtins.open', side_effect=AssertionError('target read')):
            self.assertEqual(digest(replay(self.seed, self.log)), self.log['versions'][-1]['sha256'])

    def test_stored_files_equal_independently_rebuilt_bytes(self):
        raw = self.seed
        for step, v in zip(self.log['transitions'], self.log['versions'][1:]):
            raw = rebuild(raw, step['patch'])
            self.assertEqual(raw, (HERE/v['file']).read_bytes())
        self.assertEqual(raw, (HERE/'taxonomy.draft.json').read_bytes())

    def test_missing_accounting_scope_notes_change_hash(self):
        for i in (0,1):
            log = copy.deepcopy(self.log)
            ops = log['transitions'][0]['patch']
            path = f'/subjects/4/areas/{i}/scope_note'
            self.assertTrue(next(x['value'] for x in ops if x['path']==path))
            ops[:] = [x for x in ops if x['path'] != path]
            with self.assertRaisesRegex(ValueError,'hash mismatch'):
                replay(self.seed, log)

    def test_pointer_escaping_array_insertion_and_member_order(self):
        result = rebuild(b'{"first":0,"a~/b":[1,3]}', [dict(op='add',path='/a~0~1b/1',value=2),dict(op='replace',path='/first',value='한'),dict(op='remove',path='/a~0~1b/0'),dict(op='add',path='/last',value=True)])
        self.assertEqual(result, canonical({'first':'한','a~/b':[2,3],'last':True}))
        self.assertNotIn(b'\r', result)

    def test_reject_invalid_pointers_and_indices(self):
        for path in ['bad','/d~2','/a/-1','/a/01','/a/3','/missing']:
            with self.subTest(path=path), self.assertRaises(ValueError):
                rebuild(b'{"a":[1,2]}',[dict(op='replace',path=path,value='x')])

    def test_wrong_hash_and_genesis_rejected(self):
        with self.assertRaisesRegex(ValueError, 'genesis'):
            replay(self.seed+b' ',self.log)
        log = copy.deepcopy(self.log)
        log['transitions'][0]['from_sha256']='0'*64
        with self.assertRaisesRegex(ValueError, 'pin'):
            replay(self.seed,log)

    def test_semantic_parent_checked_even_with_valid_patch(self):
        log=copy.deepcopy(self.log)
        log['transitions'][0]['operations'][0]['new_nodes'][0]['parent']='bogus'
        with self.assertRaisesRegex(ValueError,'ID/parent/path'):
            replay(self.seed,log)

    def test_missing_semantic_id_and_incorrect_retirement_rejected(self):
        one = rebuild(self.seed,self.log['transitions'][0]['patch'])
        step = self.log['transitions'][1]; a,b=parse(one),parse(rebuild(one,step['patch']))
        bad=copy.deepcopy(b);bad['retired_ids'].pop()
        with self.assertRaisesRegex(ValueError,'retired ID'):
            check_semantics(a,bad,step['operations'])
        ops=copy.deepcopy(step['operations']); i=next(i for i,x in enumerate(ops) if x['op']=='add'); del ops[i];del b['changes'][i]
        with self.assertRaisesRegex(ValueError,'unmapped ID'):
            check_semantics(a,b,ops)

    def test_accepted_requires_different_registered_inherited_actors(self):
        for reviewer in [None,'model:gpt-6.2-astra','astra-session-2']:
            with self.subTest(reviewer=reviewer),self.assertRaisesRegex(ValueError,'distinct'):
                check_reviews(dict(author='model:gpt-6.2-astra',independent_reviewer=reviewer,questions=[dict(labels=[dict(review_state='accepted')])]))
        check_reviews(dict(author='model:gpt-6.2-astra',independent_reviewer='model:gpt-6.2-sol',questions=[dict(review_state='accepted')]))
        check_reviews(dict(review_state='proposed',author='model:gpt-6.2-astra',independent_reviewer=None))

    def test_pilot_and_sample_regressions(self):
        doc=parse((HERE/'pilot-economics-37.json').read_bytes()); drop={53,58,68,73,76,77}
        self.assertEqual(sum(x['role']=='secondary' for q in doc['questions'] for x in q['labels']),5)
        for q in doc['questions']:
            if q['printed_number'] in drop:self.assertEqual([x['role'] for x in q['labels']],['primary'])
        data=parse((HERE/'sample-draft5-assignments.json').read_bytes())
        lookup={(r['question_id'].split('/')[2],int(r['question_id'].split('/')[3]),r['printed_number']):r['leaf_id'] for r in data['assignments']}
        for s,r,n,leaf in [('real_estate',29,84,'assessed-area'),('appraisal_law',29,12,'pilot-city'),('appraisal_law',31,37,'renewal-infrastructure'),('appraisal_law',31,11,'infrastructure-types'),('economics',33,48,'monopolistic'),('real_estate',27,102,'underwriting'),('civil_law',27,33,'sectional-ownership'),('real_estate',27,85,'escrow'),('real_estate',33,108,'escrow'),('real_estate',27,98,'capital-cost'),('real_estate',27,111,'capital-cost'),('appraisal_law',27,13,'planning-entry'),('appraisal_law',27,21,'state-ip'),('appraisal_law',33,23,'state-ip'),('appraisal_law',27,37,'old-renewal-types')]:
            self.assertEqual(lookup[s,r,n], s.replace('_','-')+'-'+leaf)

        mixed=next(r for r in data['assignments'] if r['question_id']=='edu/2/appraisal_practice/35/02')
        self.assertEqual(mixed['leaf_id'],'appraisal-practice-income')
        self.assertEqual(set(mixed['secondary']),{'appraisal-practice-cost','appraisal-practice-reconcile'})

    def test_unlogged_scope_edits_fail_even_if_embedded_ops_agree(self):
        # Remove each annotation from its own transition. Do not silently retarget
        # historical fixtures when a candidate is appended to the chain.
        for i, step in enumerate(self.log['transitions']):
            if i < 3:  # draft.5 introduced the scope-annotation regression fixture
                continue
            a, b = [parse((HERE/v['file']).read_bytes()) for v in self.log['versions'][i:i+2]]
            for j, op in enumerate(step['operations']):
                if op['op'] != 'annotate':
                    continue
                key = op['to'][0]
                with self.subTest(version=step['to_version'], key=key):
                    changed = copy.deepcopy(b)
                    del changed['changes'][j]
                    with self.assertRaisesRegex(ValueError, 'unmapped scope/description'):
                        check_semantics(a, changed, step['operations'][:j] + step['operations'][j+1:])

    def test_historical_exceptions_do_not_apply_to_future_edits(self):
        step = self.log['transitions'][-1]
        a,b = [parse((HERE/v['file']).read_bytes()) for v in self.log['versions'][-2:]]
        financial = next(area for subject in b['subjects'] for area in subject['areas'] if area['id']=='accounting-financial')
        del financial['scope_note']
        with self.assertRaisesRegex(ValueError,'unmapped scope/description'):
            check_semantics(a,b,step['operations'])


if __name__ == '__main__':
    unittest.main()
