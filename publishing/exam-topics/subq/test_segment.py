# SPDX-License-Identifier: AGPL-3.0-only
"""Golden fixtures and AST-enumerated guard disabling mutations."""
import ast
from decimal import Decimal
from functools import lru_cache
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SRC = HERE / 'segment.py'
SPEC = importlib.util.spec_from_file_location('segment', SRC)
S = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(S)
REPO = HERE.parents[2]
P, T, L = 'appraisal_practice', 'appraisal_theory', 'compensation_law'
PATH = f'{T}/30/01.tex'


# The golden corpus predates #35. Keep testing the exact release bytes, including
# the ten original PNGs, without enabling the HF-only tree exception.
GOLDEN_COMMIT = '5fb36b2a5d57e4c53a2707e375357d93004d3dc4'


def setUpModule():
    global REPO
    checkout = HERE.parents[2]
    for root in S.SOURCE_ROOTS:
        path = f'second/{root}'
        expected = (b'07b352ab89c5548f12ae09c8badf088c72fd1a22' if root == P
                    else S.git(checkout, 'rev-parse', f'{GOLDEN_COMMIT}:{path}').strip())
        actual = S.git(checkout, 'rev-parse', f'HEAD:{path}').strip()
        if actual != expected:
            raise AssertionError(f'Unexpected source drift in {path}: {actual!r} != {expected!r}')

    # A private HEAD lets both inventory passes exercise the real ReleaseView.
    tmp = TemporaryDirectory()
    unittest.addModuleCleanup(tmp.cleanup)
    REPO = Path(tmp.name) / 'golden.git'
    S.git(checkout, 'clone', '--bare', '--shared', '--quiet', '.', str(REPO))
    S.git(REPO, 'update-ref', '--no-deref', 'HEAD', GOLDEN_COMMIT)


@lru_cache(maxsize=None)
def source():
    # PIN's view from this kapa_exam checkout (publishing/release_compat.py), as segment.inventory reads it.
    return S.source_tree(REPO)


def blob(path):
    return S.git(REPO, 'cat-file', 'blob', source()[path])


def tex(*body, points=20):
    return ('\n'.join([f'%% kapa: exam=2 round=30 subject={T} seq=1 number=1 points={points}',
                       r'\begin{longquestion}{【문제 1】}', *body, r'\end{longquestion}'])+'\n').encode()


def scenario(module, *body):
    return module.segment(PATH, tex(*body))


def good(*lines):
    return scenario(S, '다음을 설명하시오. (20점)', *lines)


def reflow(module, merged=False, valid=True, bad_offset=False):
    path = f'{T}/19/02.tex'
    raw = blob(path)
    old = module.segment(path,raw)
    converted = raw.decode().replace('\\par\n\\medskip\\noindent (2)', '\\par (2)')
    if merged:
        lines = raw.decode().splitlines(keepends=True)
        converted = ''.join(lines[:4]) + '두 요구를 하나의 통합 지수 평가 문제로 논하시오. (20점)\n' + lines[-1]
    new = converted.encode()
    spec = None if merged else dict(source_sha256=module.digest(new) if valid else 'bad', reviewer='test',
                                   offsets=[0 if bad_offset else converted.index('(2)')])
    return module.segment(path,new,'f'*40,previous=old,reflow=spec), new.decode()


def reason(row):
    return row['reason_codes'][0] if row['reason_codes'] else None


def direct(fn, *a):
    try:
        fn(*a)
    except S.Quarantine as e:
        return str(e)
    except ValueError as e:
        return str(e)
    return None


def leaves(row):
    return {n['id'].split('#')[-1]: n for n in row['nodes'] if n['kind']=='leaf'}


class Golden(unittest.TestCase):
    def fixture(self, rel):
        path = rel + '.tex'
        raw = blob(path)
        row = S.segment(path, raw, resolve_asset=S.asset_resolver(REPO, source()))
        self.assertNotEqual(row['status'],'quarantined',row['reason_codes'])
        text = raw.decode()
        spans = [x['span'] for x in row['stem_spans']] + [ab for n in row['nodes'] for ab in n['owned_spans']]
        S.validate_partition(text,spans)
        self.assertEqual(''.join(text[a:b] for a,b in sorted(spans)).encode(),raw)
        return row,text,leaves(row)

    def test_scores(self):
        for path, expected, missing in [
            (f'{P}/25/04',{'q1':'10','q2.1':'5','q2.2':'5'},'0'),
            (f'{P}/19/01',dict.fromkeys(('q1','q2','q3')),'40'),
            (f'{P}/21/05',dict.fromkeys(('q1','q2','q3')),'10'),
            (f'{P}/26/03',{'q1':'10','q2.1':'5','q2.2':'5'},'0'),
            (f'{T}/19/01',{'q1':'10','q2':'10','q3.1':'10','q3.2':'10'},'0'),
            (f'{T}/29/03',{'q1':'5','q2':'15'},'0'),
            (f'{L}/37/01',{'q1':'15','q2':'10','q3':'15'},'0'),
            (f'{L}/36/01',{'q1':'10','q2':'20','q3':'10'},'0'),
        ]:
            with self.subTest(path=path):
                row,text,nodes=self.fixture(path)
                self.assertEqual({k:n['points'] for k,n in nodes.items()},expected)
                self.assertEqual(row['point_ledger']['unallocated'],missing)
        row,text,nodes=self.fixture(f'{L}/37/01')
        self.assertEqual(nodes['q3']['points_attribution_hint'],'mixed_unallocated')
        self.assertIn('이 사건 공장',S.effective_input(text,nodes['q3']))
        row,text,nodes=self.fixture(f'{P}/25/04')
        group=next(n for n in row['nodes'] if n['kind']=='group')
        self.assertEqual(group['points'],'10')
        self.assertIn(r'\begin{tabular}',S.effective_input(text,nodes['q1']))
        self.assertNotIn(r'\begin{tabular}',S.effective_input(text,nodes['q2.1']))
        self.assertIn('완전소유권의 시장가치는',S.effective_input(text,nodes['q2.1']))

    def test_ownership(self):
        for f,needle in [(f'{P}/25/01','<자료 1>'),(f'{P}/35/02','< 자료 >')]:
            row,text,nodes=self.fixture(f)
            self.assertTrue(any(x['kind']=='shared' and needle in text[slice(*x['span'])] for x in row['stem_spans']))
            for n in nodes.values():
                self.assertEqual(S.effective_input(text,n).count(needle),1)
                self.assertFalse(any(needle in text[a:b] for a,b in n['owned_spans']))
        row,text,nodes=self.fixture(f'{P}/28/01')
        for i,n in enumerate(nodes.values(),1):
            effective=S.effective_input(text,n)
            self.assertIn('<공통 자료>',effective)
            self.assertIn(f'<물음 {i}) 관련 자료>',effective)
            self.assertNotIn(f'<물음 {i%3+1}) 관련 자료>',effective)
        for f,needle in [(f'{T}/34/02',r'\begin{tabular}'),(f'{T}/36/02','<참고 사항>')]:
            row,text,nodes=self.fixture(f)
            self.assertNotIn(needle,S.effective_input(text,nodes['q1']))
            self.assertIn(needle,S.effective_input(text,nodes['q2']))
        for f in [f'{L}/20/03',f'{P}/20/04',f'{T}/20/05']:
            row,text,nodes=self.fixture(f)
            self.assertIn('K-IFRS',text)
            self.assertTrue(any(x['kind']=='non_answer' for x in row['stem_spans']))
            self.assertTrue(all('K-IFRS' not in S.effective_input(text,n) for n in nodes.values()))

    def test_reconversion(self):
        row,text=reflow(S)
        self.assertEqual(list(leaves(row)),['q1','q2'],row['reason_codes'])
        self.assertEqual(row['prior_diff'],dict(added=[],removed=[],changed=[]))
        unreviewed=S.segment(f'{T}/19/02.tex',text.encode(),'f'*40,previous=S.segment(f'{T}/19/02.tex',blob(f'{T}/19/02.tex')))
        self.assertEqual(unreviewed['status'],'quarantined')
        self.assertEqual(reflow(S,merged=True)[0]['status'],'quarantined')

    def test_tex_and_references(self):
        data=tex('한글 (20점)',r'\medskip (물음 1) 질문입니다 (10점) % (100점)',
                 r'\\% (물음 9)',r'\%는 이스케이프',r'물음 2) 물음 1)의 결과를 참조 (10점)')
        row=S.segment(PATH,data.replace(b'\n',b'\r\n'))
        nodes=leaves(row)
        self.assertEqual(list(nodes),['q1','q2'])
        self.assertEqual(nodes['q2']['dependencies'],[nodes['q1']['id']])
        self.fixture(f'{P}/22/04')
        self.fixture(f'{P}/36/02')
        self.fixture(f'{P}/19/02')
        self.assertEqual(S.segment(f'{T}/30/00.tex',blob(f'{T}/30/00.tex'))['status'],'instructions')

    def test_full(self):
        a=S.inventory(REPO); b=S.inventory(REPO)
        self.assertEqual(S.serialized(a),S.serialized(b))
        self.assertEqual(a['quarantine'],[])
        self.assertEqual(len(a['rows']),286)
        self.assertEqual(a['leaf_origin_counts'],dict(explicit=243,numbered=147,implicit=76))
        self.assertEqual(a['leaf_origin_counts_25_37'],dict(explicit=214,numbered=61,implicit=48))
        self.assertEqual(sum(Decimal(r['point_ledger']['known']) for r in a['rows'] if 'point_ledger' in r),5630)
        ids=set()
        for row in a['rows']:
            self.assertEqual(row['segmentation_sha256'],S.output_hash(row))
            for n in row['nodes']:
                self.assertNotIn(n['id'],ids); ids.add(n['id'])
                for ref in n['context_refs']:
                    self.assertNotEqual(ref.get('node_id'),n['id'])
                self.assertTrue(n['parent_id'] is None or n['parent_id'] in ids)


def reject(module, path, raw, **kw):
    return reason(module.segment(path,raw,**kw))


def corpus_guard(module, mode):
    # Small in-memory Git inventory: the mutation test needs no generated file.
    by_path = {}
    for subject in (P,T,L):
        for rnd in range(19,38):
            p = f'{subject}/{rnd}/00.tex'
            by_path[p] = dict(source_path=p, source_sha256='fixture', status='instructions', nodes=[], question_id=None)
            sizes = (25,25,25,25)
            for seq, pts in enumerate(sizes,1):
                p = f'{subject}/{rnd}/{seq:02}.tex'
                by_path[p] = dict(source_path=p, question_points=str(pts), status='segmented', nodes=[], question_id=p[:-4])
    # 57 × 5 = 285; an additional question in one round keeps its sum 100.
    by_path[f'{P}/19/01.tex']['question_points']='15'
    p=f'{P}/19/05.tex'
    by_path[p] = dict(source_path=p, question_points='10', status='segmented', nodes=[], question_id=p[:-4])
    if mode=='points':
        by_path[PATH]['question_points']='1'
    else:
        by_path.pop(PATH)
    def git(_repo, cmd, *args):
        return b''.join(f'100644 blob {p}\t{p}\0'.encode() for p in by_path) if cmd=='ls-tree' else args[-1]
    with patch.object(module,'git',git),patch.object(module,'segment',lambda p,_blob,**kw:by_path[p]),\
         patch.object(module,'source_tree',lambda repo:module.pinned_tree(repo,module.PIN)):
        return direct(module.inventory,REPO)


def grade(module):
    return lambda *args: reason(scenario(module,'지문 (20점)',*args))


# Each literal require-site must be registered and tested against its mutant.
GUARDS = {
    'unsupported_environment': lambda m: grade(m)(r'\begin{unknown}',r'\end{unknown}'),
    'unbalanced_tex': lambda m: grade(m)(r'\begin{center}', r'\end{tabular}'),
    'unclosed_tex': lambda m: grade(m)(r'\begin{center}', '미완료'),
    'orphan_nested_marker': lambda m: grade(m)('1-1) 독립되지 않은 물음 (20점)'),
    'unrecognized_prompt_marker': lambda m: grade(m)('물음 1 답하시오'),
    'unscored_numbered_candidate': lambda m: grade(m)('(1) 설명하시오'),
    'invalid_numbered_run': lambda m: grade(m)('(1) 설명 (10점)','3) 설명 (10점)'),
    'exception_marker_mismatch': lambda m: direct(m.add_reviewed_markers,PATH,{}, {}, (6,)),
    'exception_marker_number': lambda m: direct(m.add_reviewed_markers,PATH,{}, {5:(2,True,'(2)')},(6,)),
    'invalid_prompt_sequence': lambda m: grade(m)('물음 1) 답 (10점)','물음 1) 답 (10점)'),
    'invalid_nested_sequence': lambda m: grade(m)('물음 1-2) 답 (20점)'),
    'unknown_material_target': lambda m: grade(m)('물음 1) 답 (20점)','<물음 2) 관련 자료>'),
    'exception_block_mismatch': lambda m: direct(m.ownership,[(0,1,'x')],0,1,{}, {}, {0:'x'}, {}, ((1,'q2'),)),
    'split_atomic_block': lambda m: direct(m.ownership,[(0,1,'x'),(1,2,'y')],0,2,{1:((1,),'','implicit')}, {}, {0:'x',1:'y'}, {0:2}, ()),
    'unowned_atomic_block': lambda m: grade(m)('물음 1) 답 (20점)',r'\begin{center}', '모호한 후속 내용',r'\end{center}'),
    'invalid_partition': lambda m: direct(m.validate_partition,'abc',[[0,2],[1,3]]),
    'reconstruction_failed': lambda m: direct(m.validate_partition,'abc',[[0,2]]),
    'question_points_mismatch': lambda m: grade(m)('물음 1) 답 (10점)'),
    'group_points_mismatch': lambda m: direct(m.total_for,[dict(id='g',kind='group',points='10'),dict(id='x',parent_id='g',kind='leaf',points='20')],Decimal(20),False),
    'invalid_source_path': lambda m: reject(m,'other.tex',tex('답 (20점)')),
    'unreviewed_reflow': lambda m: reason(reflow(m,valid=False)[0]),
    'invalid_reflow_offset': lambda m: reason(reflow(m,bad_offset=True)[0]),
    'missing_header': lambda m: reject(m,PATH,b'no header'),
    'header_identity_mismatch': lambda m: reject(m,PATH,tex('답 (20점)').replace(b'exam=2',b'exam=1')),
    'invalid_instructions_header': lambda m: reject(m,f'{T}/30/00.tex',tex('답').replace(b'seq=1',b'seq=0')),
    'invalid_question_metadata': lambda m: reject(m,PATH,tex('답 (20점)').replace(b'number=1',b'number=0')),
    'invalid_wrapper': lambda m: reject(m,PATH,tex('답 (20점)')+b'extra\n'),
    'exception_hash_mismatch': lambda m: reject(m,f'{P}/25/04.tex',blob(f'{P}/25/04.tex')+b'\n'),
    'printed_total_mismatch': lambda m: reason(scenario(m,'문제 (90점)','물음 1) 답 (20점)')),
    'ambiguous_node_points': lambda m: grade(m)('물음 1) 질문 (10점)','다른 점수 (10점)'),
    'empty_leaf_demand': lambda m: grade(m)('물음 1) (20점)'),
    'prior_node_map_changed': lambda m: reason(reflow(m,merged=True)[0]),
    'corpus_inventory_mismatch': lambda m: corpus_guard(m,'missing'),
    'round_points_mismatch': lambda m: corpus_guard(m,'points'),
}


class Mutations(unittest.TestCase):
    def test_all_registered_guards_are_killed(self):
        source=SRC.read_bytes()
        guards={}
        for n in ast.walk(ast.parse(source)):
            if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='require':
                code=n.args[1]
                self.assertIsInstance(code,ast.Constant)
                self.assertNotIn(code.value,guards)
                guards[code.value]=n.lineno
        self.assertEqual(set(guards),set(GUARDS))
        for name,probe in GUARDS.items():
            with self.subTest(guard=name):
                self.assertEqual(probe(S),name)
                class Disable(ast.NodeTransformer):
                    def visit_Call(self,node):
                        if node.lineno==guards[name] and isinstance(node.func,ast.Name) and node.func.id=='require':
                            node.args[0]=ast.copy_location(ast.Constant(True),node.args[0])
                        return self.generic_visit(node)
                mutant=importlib.util.module_from_spec(SPEC)
                tree=Disable().visit(ast.parse(source))
                exec(compile(ast.fix_missing_locations(tree),str(SRC),'exec'),mutant.__dict__)
                try:
                    result=probe(mutant)
                except (ValueError, IndexError, KeyError, AttributeError, UnboundLocalError) as e:
                    result=type(e).__name__+':'+str(e)
                self.assertNotEqual(result,name,'guard disabling mutant survived')


def box(n):
    return tex('총점 (20점)','물음 1) 첫 질문 (10점)','물음 2) 둘째 질문 (10점)',
               r'\begin{framedtext}',f'<물음 {n}) 관련 자료>','전용 자료',r'\end{framedtext}')


def trailing(module):
    path=f'{T}/19/02.tex'
    raw=blob(path).replace(b'\\end{longquestion}', '(3) 추가 요구를 설명하시오. \\par\n\\end{longquestion}'.encode())
    return reject(module,path,raw)


def image_tex(command=r'\qfigure{figures/a.png}'):
    return tex('총점 (20점)','물음 1) 첫 질문 (10점)','물음 2) 둘째 질문 (10점)',
               '<물음 1) 관련 자료>',command)


def pin_guard(module):
    with patch.object(module, 'git', return_value=b''):
        return direct(module.pinned_tree, REPO, '--help')


GUARDS.update({
    'partial_numbered_run': trailing,
    'invalid_box_target': lambda m: reject(m,PATH,box(9)),
    'conflicting_box_target': lambda m: reject(m,PATH,box(2).replace(b'\\begin{framedtext}',
                    '<물음 1) 관련 자료>\n\\begin{framedtext}'.encode())),
    'invalid_dependency_range': lambda m: direct(m.references,'물음 3)～물음 1)'),
    'invalid_dependency_edge': lambda m: reason(scenario(m,'총점 (20점)','물음 1) 질문 (20점)',
                    '<자료>','물음 9)에서는 물음 8)의 결과를 쓴다.')),
    'dependency_exception_hash_mismatch': lambda m: reject(m,f'{P}/30/01.tex',blob(f'{P}/30/01.tex')+b'\n'),
    'unresolved_external_include_syntax': lambda m: reject(m,PATH,image_tex(r'\qfigure foo.png')),
    'invalid_external_include_path': lambda m: reject(m,PATH,image_tex(r'\qfigure{../foo.png}')),
    'external_include_missing': lambda m: reject(m,PATH,image_tex()),
    'invalid_source_pin': pin_guard,
})


class ReviewRegressions(unittest.TestCase):
    def test_dependencies(self):
        self.assertEqual(S.references('물음 1)～3)의 답 및 물음 4), 6)과 8)의 답'), {1,2,3,4,6,8})
        for path, consumer, expected in [(f'{P}/34/01','q4',[1,2,3]), (f'{P}/30/01','q3',[1,2]),
                                         (f'{P}/30/01','q2',[1]),(f'{P}/34/02','q2',[1])]:
            path += '.tex'
            row = S.segment(path,blob(path))
            node = leaves(row)[consumer]
            self.assertEqual(node['dependencies'],[row['question_id']+f'#q{i}' for i in expected])
            self.assertEqual(set(node['dependency_evidence']),set(node['dependencies']))
        raw = tex('총점 (20점)','물음 1) 첫 질문 (5점)','물음 2) 두번째 질문 (5점)',
                  '물음 3) 세번째 질문 (10점)','<자료>','물음 3)에서는 물음 1), 물음 2)의 답을 적용한다.',
                  '<물음 1) 관련 자료>','첫 항목 전용 자료')
        nodes = leaves(S.segment(PATH,raw))
        self.assertEqual(nodes['q3']['dependencies'],[nodes['q1']['id'],nodes['q2']['id']])
        self.assertNotIn('첫 항목 전용 자료',S.effective_input(raw.decode(),nodes['q3']))

    def test_trailing_demand(self):
        self.assertEqual(trailing(S),'partial_numbered_run')

    def test_box_ownership(self):
        source = box(2)
        nodes = leaves(S.segment(PATH,source))
        self.assertNotIn('전용 자료',S.effective_input(source.decode(),nodes['q1']))
        self.assertIn('전용 자료',S.effective_input(source.decode(),nodes['q2']))
        self.assertEqual(reject(S,PATH,box(9)),'invalid_box_target')

    def test_figure_repin(self):
        p = f'{T}/30/figures/a.png'
        old, new = 'a'*40, 'b'*40
        def fake_git(_repo, cmd, *args):
            if cmd == 'ls-tree':
                oid = '1'*40 if args[-1]==old else '2'*40
                return f'100644 blob {oid}\t{p}\0'.encode()
            return b'first image' if args[-1]=='1'*40 else b'replacement image'
        with patch.object(S,'git',fake_git):
            def load(pin):
                return S.asset_resolver(REPO,S.pinned_tree(REPO,pin))
            for command in (r'\qfigure{figures/a.png}',r'\includegraphics[width=1cm]{figures/a.png}'):
                raw = image_tex(command)
                baseline = S.segment(PATH,raw,old,resolve_asset=load(old))
                self.assertEqual(baseline['external_includes'][0]['owner'],'q1')
                nodes = leaves(baseline)
                self.assertEqual(nodes['q1']['asset_refs'][0]['sha256'],S.digest(b'first image'))
                self.assertEqual(nodes['q2']['asset_refs'],[])
                changed = S.segment(PATH,raw,new,previous=baseline,resolve_asset=load(new))
                self.assertEqual(reason(changed),'prior_node_map_changed')
                self.assertEqual(changed['prior_diff']['changed'],[nodes['q1']['id']])


def inline_box(n):
    return box(n).replace(b'\\begin{framedtext}\n', b'\\begin{framedtext} ')


def mixed_box():
    return inline_box(2).replace(b'\\end{framedtext}', '<공통 자료>\n공통 내용\n\\end{framedtext}'.encode())


def bad_reviewed_evidence(module):
    path = f'{P}/31/02.tex'
    pin, _ = module.REVIEWED_DEPS[path]
    with patch.dict(module.REVIEWED_DEPS, {path:(pin, ((2,1,117,117),))}):
        return reject(module,path,blob(path))


GUARDS.update({
    'invalid_box_target': lambda m: reject(m, PATH, inline_box(9)),
    'mixed_box_scopes': lambda m: reject(m, PATH, mixed_box()),
    'unresolved_dependency_range': lambda m: reason(scenario(m,'총점 (20점)',
                               '물음 1) 답 (10점)','물음 2) 물음 1)～', '미상 항목의 답을 적용 (10점)')),
    'dependency_range_outside_prior_nodes': lambda m: reason(scenario(m,'총점 (20점)',
                               '물음 1) 답 (10점)','물음 2) 물음 1)～', '물음 3)의 답을 적용 (10점)')),
    'reviewed_dependency_evidence_mismatch': bad_reviewed_evidence,
})


class RoundTwoRegressions(unittest.TestCase):
    def test_reflowed_range_and_list(self):
        path = f'{P}/34/01.tex'
        raw = blob(path).decode().replace('물음 1)～물음 3)의', '물음 1)～\n물음 3)의')
        # Reference continuations may resemble a prompt, but the missing
        # delimiter after its trailing particle still identifies a reference.
        self.assertEqual(reject(S,path,raw.encode()), 'dependency_exception_hash_mismatch')
        # A synthetic reflow tests the range parser, not the pinned q6 review.
        with patch.object(S, 'REVIEWED_DEPS', {k:v for k,v in S.REVIEWED_DEPS.items() if k != path}):
            row = S.segment(path, raw.encode())
        nodes = leaves(row)
        q2 = nodes['q2']['id']
        self.assertEqual(nodes['q4']['dependencies'],[nodes[f'q{i}']['id'] for i in (1,2,3)])
        self.assertTrue(any('물음 1)～\n물음 3)의' in raw[a:b] for a,b in nodes['q4']['dependency_evidence'][q2]))
        self.assertEqual(S.references('물음 1),\n 2) 및 \\par\n 3)의 답'), {1,2,3})
        for key in ('unresolved_dependency_range','dependency_range_outside_prior_nodes'):
            self.assertEqual(GUARDS[key](S), key)

    def test_inline_and_mixed_box_headings(self):
        raw = inline_box(2)
        nodes = leaves(S.segment(PATH, raw))
        self.assertNotIn('전용 자료', S.effective_input(raw.decode(), nodes['q1']))
        self.assertIn('전용 자료', S.effective_input(raw.decode(), nodes['q2']))
        self.assertEqual(reject(S, PATH, inline_box(9)), 'invalid_box_target')
        self.assertEqual(reject(S, PATH, mixed_box()), 'mixed_box_scopes')

    def test_reviewed_dependency_evidence(self):
        for path, (_, edges) in S.REVIEWED_DEPS.items():
            raw = blob(path)
            text = raw.decode()
            resolver = S.asset_resolver(REPO,source())
            nodes = leaves(S.segment(path,raw,resolve_asset=resolver))
            for consumer, producer, start, stop, *extra in edges:
                producer_id = nodes[f'q{producer}']['id']
                node = nodes[f'q{consumer}']
                spans = node['dependency_evidence'][producer_id]
                if extra:
                    kind, phrase = extra
                    self.assertIn([start,stop],spans)
                    self.assertIn(phrase,text[start:stop])
                    self.assertEqual(node['dependency_kinds'][producer_id],kind)
                else:
                    expected = ''.join(text.splitlines(keepends=True)[start-1:stop])
                    self.assertIn(expected,[text[a:b] for a,b in spans])
                    self.assertRegex(expected, rf'물음\s*{producer}(?:\)|에서)')
        self.assertEqual(bad_reviewed_evidence(S),'reviewed_dependency_evidence_mismatch')


LAYOUT_CASES = (
    r'\noindent', r'\medskip', r'\smallskip', r'\bigskip', r'\vspace{1em}',
    r'\hspace{1em}', r'\par', r'\quad', '~', r'\hspace*{0.5em}',
    r'\vspace*{\dimexpr{1em}+2pt\relax}', r'\centering', r'\hfill',
    r'\qquad', r'\,', r'\noindent\hspace{1em}~\quad',
)


def layout_box(n, prefix, mixed=False):
    common = '\n' + prefix + ' <공통 자료>' if mixed else ''
    return tex('총점 (20점)', '물음 1) 첫 질문 (10점)', '물음 2) 둘째 질문 (10점)',
               rf'\begin{{framedtext}}{prefix} <물음 {n}) 관련 자료>',
               '전용 자료' + common, r'\end{framedtext}')


GUARDS['invalid_layout_prefix'] = lambda m: direct(m.heading_text, r'\hspace malformed')


class RoundThreeRegressions(unittest.TestCase):
    def test_each_layout_prefix(self):
        for prefix in LAYOUT_CASES:
            with self.subTest(prefix=prefix):
                raw = layout_box(2,prefix)
                nodes = leaves(S.segment(PATH,raw))
                self.assertNotIn('전용 자료', S.effective_input(raw.decode(), nodes['q1']))
                self.assertIn('전용 자료', S.effective_input(raw.decode(), nodes['q2']))
                self.assertEqual(reject(S,PATH,layout_box(9,prefix)), 'invalid_box_target')
                self.assertEqual(reject(S,PATH,layout_box(2,prefix,True)), 'mixed_box_scopes')
                for marker, origin in [('물음 {})','explicit'), ('({})','numbered')]:
                    source = tex('총점 (20점)', *(prefix + ' ' + marker.format(n) +
                                                 ' 질문입니다 (10점)' for n in (1,2)))
                    row = S.segment(PATH,source)
                    self.assertEqual([x['origin'] for x in leaves(row).values()], [origin,origin])
                    for node in leaves(row).values():
                        offset = node['owned_spans'][0][0]
                        self.assertTrue(source.decode()[offset:].startswith(prefix))

    def test_opening_suffix_normalization_mutation(self):
        # Mutate the call at the logical-heading boundary while leaving the
        # physical-line scan intact; the latter cannot strip an opening suffix.
        tree = ast.parse(SRC.read_bytes())
        ownership = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'ownership')
        matches = [n for n in ast.walk(ownership) if isinstance(n,ast.Call) and
                   isinstance(n.func,ast.Name) and n.func.id=='heading_text' and
                   len(n.args)==1 and isinstance(n.args[0],ast.Name) and n.args[0].id=='part']
        self.assertEqual(len(matches),1)
        matches[0].func.id = 'str'
        mutant = importlib.util.module_from_spec(SPEC)
        exec(compile(tree,str(SRC),'exec'),mutant.__dict__)
        raw = layout_box(9,r'\noindent')
        self.assertEqual(reject(S,PATH,raw),'invalid_box_target')
        self.assertNotEqual(reject(mutant,PATH,raw),'invalid_box_target')


def wrapped_title(wrapper):
    return tex('총점 (20점)', '물음 1) 첫 질문 (10점)', '물음 2) 둘째 질문 (10점)',
               '<자료>', r'\begin{framedtext}', wrapper + r'{\noindent <물음 9) 관련 자료>}',
               '전용 자료', r'\end{framedtext}')


GUARDS['unrecognized_construct'] = lambda m: reject(m, PATH, wrapped_title(r'\mbox'))


class RoundFourRegressions(unittest.TestCase):
    def test_operator_at_start_of_line(self):
        path = f'{P}/34/01.tex'
        text = blob(path).decode().replace('물음 1)～물음 3)의', '물음 1)\n~물음 3)의')
        with patch.object(S, 'REVIEWED_DEPS', {k:v for k,v in S.REVIEWED_DEPS.items() if k != path}):
            row = S.segment(path,text.encode())
        nodes = leaves(row)
        self.assertEqual(nodes['q4']['dependencies'],[nodes[f'q{i}']['id'] for i in (1,2,3)])
        self.assertTrue(any('물음 1)\n~물음 3)' in text[a:b]
                            for a,b in nodes['q4']['dependency_evidence'][nodes['q2']['id']]))

    def test_unknown_wrappers(self):
        for wrapper in (r'\textbf',r'\emph','',r'\centerline',r'\mbox'):
            for n in (2,9):
                with self.subTest(wrapper=wrapper,n=n):
                    raw = wrapped_title(wrapper).replace('물음 9)'.encode(), f'물음 {n})'.encode())
                    self.assertEqual(reject(S,PATH,raw),'unrecognized_construct')
        raw = box(2).replace('<물음 2) 관련 자료>'.encode(),r'\textbf{<물음 2) 관련 자료>}'.encode())
        nodes = leaves(S.segment(PATH,raw))
        self.assertNotIn('전용 자료',S.effective_input(raw.decode(),nodes['q1']))
        self.assertIn('전용 자료',S.effective_input(raw.decode(),nodes['q2']))
        split = wrapped_title(r'\mbox').replace('관련 자료'.encode(),'관련\n 자료'.encode())
        self.assertEqual(reject(S,PATH,split),'unrecognized_construct')
        for prefix in (r'\emph{(1) 독립 항목}',r'\mbox{① 독립 항목}'):
            self.assertEqual(reject(S,PATH,tex('단일 요구 (20점)',prefix)),
                             'unrecognized_construct')

    def test_nested_includes(self):
        for command in ('includegraphics','qfigure','input','include'):
            nested = rf'\hspace{{\widthof{{\{command}{{figures/a.png}}}}}}'
            raw = tex('총점 (20점)', nested + ' 물음 1) 평가 (20점)')
            calls = []
            def resolve(path):
                calls.append(path)
                return 'a'*64
            row = S.segment(PATH,raw,resolve_asset=resolve)
            self.assertEqual(row['reason_codes'],[])
            self.assertEqual(len(calls),1)
            asset = row['external_includes'][0]
            a,b = asset['span']
            self.assertEqual(raw.decode()[a:b],rf'\{command}{{figures/a.png}}')
            self.assertEqual(reject(S,PATH,raw),'external_include_missing')

    def test_pinned_exception_coordinates(self):
        for (path, sha), positions in S._construct_allowlist().items():
            raw = blob(path)
            self.assertEqual(S.digest(raw),sha)
            text = raw.decode().splitlines()
            for i,a,b,expected in positions:
                token = text[i-1][a:b]
                self.assertEqual(token, expected)
                self.assertTrue(S.SENSITIVE.fullmatch(token) or S.ENUMERATOR.fullmatch(token) or S.MARKER_WIRE.fullmatch(token), token)
        path=f'{L}/37/01.tex'
        raw=blob(path)
        self.assertIn(reject(S,path,raw+b'\n'),{'unrecognized_construct','unresolved_top_level_list'})


def unresolved_list(module, first='(가)', second='(나)'):
    raw = tex('다음을 설명하시오. (20점)',first+' 정의를 서술하시오.',second+' 사례를 서술하시오.')
    return reject(module,PATH,raw)


GUARDS['unresolved_top_level_list'] = unresolved_list


class RoundFiveRegressions(unittest.TestCase):
    def test_material_wrappers(self):
        materials = ('<자료 1>', '[자료 1]', '<공통자료>')
        for wrapper in (r'\emph', r'\mbox', r'\centerline', ''):
            for title in materials:
                with self.subTest(wrapper=wrapper,title=title):
                    heading = wrapper + '{' + title + '}'
                    raw = tex('총점 (20점)', '물음 1) 첫 질문 (10점)', '물음 2) 둘째 질문 (10점)', heading, '자료 본문')
                    self.assertEqual(reject(S,PATH,raw),'unrecognized_construct')
        valid=tex('총점 (20점)', '물음 1) 첫 질문 (10점)', '물음 2) 둘째 질문 (10점)',
                  r'\textbf{<자료 1> 공통자료}', '자료 본문')
        self.assertTrue(all('자료 본문' in S.effective_input(valid.decode(),n) for n in leaves(S.segment(PATH,valid)).values()))
        prose=tex('자료 목록 (20점)', '물음 1) 앞에서 제시한 <자료 1>을 평가하시오. (20점)')
        self.assertEqual(reason(S.segment(PATH,prose)),None)

    def test_inline_material_bypass_mutation(self):
        tree=ast.parse(SRC.read_bytes())
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='inline_material')
        fn.body=ast.parse('return True').body
        mutant=importlib.util.module_from_spec(SPEC)
        exec(compile(ast.fix_missing_locations(tree),str(SRC),'exec'),mutant.__dict__)
        raw=tex('총점 (20점)','물음 1) 첫 질문 (10점)','물음 2) 둘째 질문 (10점)',
                r'\emph{<자료 1>}', '자료 본문')
        self.assertEqual(reject(S,PATH,raw),'unrecognized_construct')
        self.assertNotEqual(reject(mutant,PATH,raw),'unrecognized_construct')

    def test_unresolved_list_families(self):
        for a,b in [('(가)','(나)'),('가.','나.'),('1.','2.'),('Ⅰ.','Ⅱ.'),
                    ('I.','II.'),('A.','B.'),('①','②')]:
            with self.subTest(a=a,b=b):
                self.assertEqual(unresolved_list(S,a,b),'unresolved_top_level_list')
        for title in ('<자료 1>', '- 평가조건'):
            raw=tex('한 가지를 설명하시오. (20점)',title,'1. 조건 하나','2. 조건 둘')
            self.assertEqual(list(leaves(S.segment(PATH,raw))),['q1'])

    def test_allowlist_tuple_and_token_mutation(self):
        raw=tex('단일 요구 (20점)', '① 첫 항목')
        sha=S.digest(raw)
        cases = [(PATH,sha,(4,0,1,'①'),None), (PATH,sha,(4,0,1,'②'),'unrecognized_construct'),
                 (PATH,sha,(4,1,2,'①'),'unrecognized_construct'), (PATH,'0'*64,(4,0,1,'①'),'unrecognized_construct'),
                 (f'{T}/30/02.tex',sha,(4,0,1,'①'),'unrecognized_construct')]
        def run(module, fixture):
            path,digest,entry,_=fixture
            with patch.object(module,'_construct_allowlist',return_value={(path,digest):{entry}}):
                return reject(module,PATH,raw)
        for fixture in cases:
            self.assertEqual(run(S,fixture),fixture[-1])
        tree=ast.parse(SRC.read_bytes())
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='exact_exception')
        fn.body=ast.parse('return any(x[:3]==(i+1,a,b) for x in exceptions)').body
        mutant=importlib.util.module_from_spec(SPEC)
        exec(compile(ast.fix_missing_locations(tree),str(SRC),'exec'),mutant.__dict__)
        self.assertNotEqual(run(mutant,cases[1]),cases[1][-1])


def nested_ledger_probe(module, child_points, group_points):
    nodes = [dict(id='g',kind='group',points=group_points),
             dict(id='a',parent_id='g',kind='leaf',points=child_points),
             dict(id='b',parent_id=None,kind='leaf',points='10')]
    return direct(module.total_for,nodes,Decimal('15' if child_points else '20'),True,('g',))


def caption_fixture():
    return tex('총점 (20점)', '물음 1) 첫 요구 (10점)', '물음 2) 다음 요구 (10점)',
               r'<물음 1) 관련 자료> 비교표 \par 공통자료', '귀속 불명 본문')


GUARDS.update({
    'unsplit_group_child_points': lambda m: nested_ledger_probe(m,'5','10'),
    'unsplit_group_points_overflow': lambda m: nested_ledger_probe(m,None,'11'),
})


class RoundSixRegressions(unittest.TestCase):
    def test_separate_demands_share_only_parent_score(self):
        path = f'{P}/21/02.tex'
        raw = blob(path)
        row = S.segment(path, raw)
        self.assertFalse(row['reason_codes'])
        parent = next(n for n in row['nodes'] if n['kind']=='group')
        self.assertEqual(parent['id'],path[:-4]+'#q1')
        self.assertEqual(parent['points'],'10')
        nodes = leaves(row)
        self.assertEqual(set(nodes),{'q1.1','q1.2','q2'})
        for k, expected, forbidden in [('q1.1','약술하시오','산정하시오'), ('q1.2','산정하시오','약술하시오')]:
            n = nodes[k]
            self.assertIsNone(n['points'])
            self.assertEqual(n['parent_id'],parent['id'])
            demand = ''.join(raw.decode()[a:b] for a,b in n['demand_spans'])
            self.assertIn(expected,demand)
            self.assertNotIn(forbidden,demand)
        self.assertEqual(row['point_ledger'],dict(group_only='10',known='10',unallocated='10',unknown_leaves=2))
        self.assertNotIn((path,S.digest(raw)),S._construct_allowlist())

    def test_adjacent_korean_enumerators(self):
        for a,b in [('(가)','(나)'),('1.','2.'),('Ⅰ.','Ⅱ.')]:
            raw = tex('다음을 설명하시오. (20점)',a+'요건을 약술하시오.',b+'금액을 산정하시오.')
            self.assertEqual(reject(S,PATH,raw),'unresolved_top_level_list')

    def test_caption_paragraph_boundary_and_mutation(self):
        raw = caption_fixture()
        self.assertEqual(reject(S,PATH,raw),'unrecognized_construct')
        common = raw.replace('비교표 \\par 공통자료'.encode(),'비교표\n<공통자료>'.encode())
        nodes = leaves(S.segment(PATH,common))
        self.assertTrue(all('귀속 불명 본문' in S.effective_input(common.decode(),n) for n in nodes.values()))
        tree = ast.parse(SRC.read_bytes())
        fn = next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='caption_end')
        fn.body = ast.parse('return len(text)').body
        mutant = importlib.util.module_from_spec(SPEC)
        exec(compile(ast.fix_missing_locations(tree),str(SRC),'exec'),mutant.__dict__)
        self.assertNotEqual(reject(mutant,PATH,raw),'unrecognized_construct')


def two_demands():
    return tex('요건을 설명하시오. 사례를 약술하시오. (20점)')


GUARDS['multiple_demands_in_leaf'] = lambda m: reject(m, PATH, two_demands())


class RoundSevenRegressions(unittest.TestCase):
    def test_logical_enumeration(self):
        for sep in (r' \par ', r' \\ ', r' \newline ', '\n'):
            for shell in ('{}', r'\textbf{{{}}}', r'\underline{{{}}}', '{{{}}}'):
                with self.subTest(sep=sep,shell=shell):
                    body = sep.join(shell.format(k) + ' ' + demand for k,demand in
                                    [('(가)','요건을 설명하시오.'),('(나)','사례를 약술하시오.')])
                    raw = tex('다음을 설명하시오. (20점)', *body.split('\n'))
                    self.assertEqual(reject(S,PATH,raw),'unresolved_top_level_list')

    def test_leaf_demands_exclude_recognized_material(self):
        raw = tex('다음을 설명하시오. (20점)', '물음 1) 요건을', '설명하시오. (20점)',
                  '<물음 1) 관련 자료>', '인용문: “사례를 약술하시오.”')
        row = S.segment(PATH,raw)
        self.assertEqual(reason(row),None)
        self.assertIn('약술하시오',S.effective_input(raw.decode(),leaves(row)['q1']))
        self.assertEqual(S.count_demands([r'\textbf{요건을 설명하시오.} \newline 사례를 약술하시오.']),2)
        self.assertEqual(reject(S,PATH,two_demands()),'multiple_demands_in_leaf')

    def test_combined_exception_pinned_to_leaf_and_spans(self):
        raw = two_demands()
        spans = (tuple(S.physical(raw.decode())[2][:2]),)
        key = (PATH,S.digest(raw),PATH[:-4]+'#q1',spans)
        with patch.dict(S.COMBINED_DEMANDS,{key:'Reviewed combined-answer fixture'}):
            self.assertIsNone(reason(S.segment(PATH,raw)))
            self.assertEqual(reject(S,PATH,raw+b'\n'),'multiple_demands_in_leaf')
        with patch.dict(S.COMBINED_DEMANDS,{key[:-1]+((),):'Wrong evidence span'}):
            self.assertEqual(reject(S,PATH,raw),'multiple_demands_in_leaf')


class RoundEightRegressions(unittest.TestCase):
    def test_generic_demand_endings(self):
        for pair in [('요건을 설명하시오.', '근거를 쓰시오.'),
                     ('금액은?', '근거는 무엇인가?'),
                     ('산출식을 적으시오.', '절차를 그리시오'),
                     ('왜 그런가？', '면적을 구하시오.'),
                     ('정답을 밝히시오.', '단위는 무엇인가?')]:
            for sep in (' ', r' \par ', '\n'):
                with self.subTest(pair=pair,sep=sep):
                    raw = tex(*(sep.join(pair)+' (20점)').split('\n'))
                    self.assertEqual(reject(S,PATH,raw),'multiple_demands_in_leaf')
        self.assertEqual(S.count_demands(['요건에 대하여 금액을 산정하고 그 근거를 설명하시오.']),1)
        self.assertEqual(S.count_demands(['요건에 대하여']),0)
        self.assertEqual(S.count_demands(['금액은???']),1)

    def test_line_start_material_reference_remains_demand(self):
        for tag in ('<자료 1>', '< 자료1 >', '[자료 1]', '<자료>'):
            for suffix in ('에 근거하여 보상액을 산정하시오.', ' (첨부) 근거로 보상액을 산정하시오.', '에 따른 금액은?'):
                with self.subTest(tag=tag,suffix=suffix):
                    reference = tag+suffix
                    raw = tex('총점 (20점)', '물음 1) 요건을 설명하시오. (20점)', reference)
                    self.assertEqual(reject(S,PATH,raw),'multiple_demands_in_leaf')
        raw = tex('총점 (20점)', '물음 1) 요건을 설명하시오. (20점)', '<자료 1> 비교표', '자료 인용: “얼마인가?”')
        row = S.segment(PATH,raw)
        self.assertIsNone(reason(row))
        self.assertIn('얼마인가?',S.effective_input(raw.decode(),leaves(row)['q1']))

    def test_reverting_heading_filter_is_detected(self):
        tree=ast.parse(SRC.read_bytes())
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='material_heading')
        fn.body=ast.parse('return TITLE.match(text)').body
        mutant=importlib.util.module_from_spec(SPEC)
        exec(compile(ast.fix_missing_locations(tree),str(SRC),'exec'),mutant.__dict__)
        raw=tex('총점 (20점)','물음 1) 요건을 설명하시오. (20점)', '<자료 1>에 따라 금액을 산정하시오.')
        self.assertEqual(reject(S,PATH,raw),'multiple_demands_in_leaf')
        self.assertNotEqual(reject(mutant,PATH,raw),'multiple_demands_in_leaf')

    def test_auction_demands_split_at_reviewed_offset(self):
        path=f'{P}/33/02.tex'
        raw=blob(path)
        row=S.segment(path,raw)
        nodes=leaves(row)
        group=next(n for n in row['nodes'] if n['kind']=='group')
        self.assertEqual((group['id'], group['points']), (path[:-4]+'#q3','10'))
        self.assertEqual(row['point_ledger']['group_only'],'10')
        for key, verb in (('q3.1','구하시오'),('q3.2','쓰시오')):
            node=nodes[key]
            self.assertIsNone(node['points'])
            self.assertEqual(node['parent_id'],group['id'])
            demand=''.join(raw.decode()[a:b] for a,b in node['demand_spans'])
            self.assertEqual(S.count_demands([demand]),1)
            self.assertIn(verb,demand)
        self.assertEqual(nodes['q3.2']['demand_spans'][0][0],1986)
        self.assertEqual(reject(S,path,raw+b'\n'),'prose_split_hash_mismatch')


def split_probe(module, index, change):
    path=f'{P}/33/02.tex'
    rule=list(module.PROSE_SPLITS[path])
    rule[index]=change
    with patch.dict(module.PROSE_SPLITS,{path:tuple(rule)}):
        return reject(module,path,blob(path))


GUARDS.update({
    'prose_split_hash_mismatch': lambda m: split_probe(m,0,'0'*64),
    'prose_split_boundary_mismatch': lambda m: split_probe(m,2,(1853,1985,2035)),
    'prose_split_parent_mismatch': lambda m: split_probe(m,1,(4,)),
})


class RoundNineRegressions(unittest.TestCase):
    def test_quoted_questions_and_parenthetical_citations(self):
        for left,right in [('“','”'),('"','"'),('‘','’'),('「','」'),('『','』')]:
            for demand in (f'자료의 {left}얼마인가?{right}라는 문구의 의미를 설명하시오.',
                           f'판례(판시사항: {left}수용 대상인가?{right})의 결론을 설명하시오.'):
                self.assertIsNone(reason(S.segment(PATH,tex(demand+' (20점)'))))
                self.assertEqual(reject(S,PATH,tex(demand+' 근거를 쓰시오. (20점)')),'multiple_demands_in_leaf')
        self.assertEqual(S.count_demands(['판례(수용 대상인가?)의 결론을 설명하시오.']),1)

    def test_wrapped_material_reference(self):
        for tag in ('<자료 1>', '[자료 1]', '< 자료1 >'):
            for continuation in ('금액을 산정하시오.', '근거는 무엇인가?'):
                raw=tex('총점 (20점)','물음 1) 요건을 설명하시오. (20점)',tag+' 거래사례를 활용하여',continuation)
                self.assertEqual(reject(S,PATH,raw),'multiple_demands_in_leaf')
        raw=tex('총점 (20점)','물음 1) 요건을 설명하시오. (20점)', '<자료 1> 비교표 \\par','자료 인용: 얼마인가?')
        self.assertIsNone(reason(S.segment(PATH,raw)))

    def test_quote_and_join_bypass_mutants(self):
        for name, body, raw, expected in (
            ('mask_quoted_and_parenthetical','return text',tex('자료의 “얼마인가?”의 의미를 설명하시오. (20점)'),None),
            ('joined_material_references','return set()',tex('총점 (20점)','물음 1) 요건을 설명하시오. (20점)',
                                                                 '<자료 1> 거래사례를 활용하여','금액을 산정하시오.'),'multiple_demands_in_leaf'),
        ):
            self.assertEqual(reject(S,PATH,raw),expected)
            tree=ast.parse(SRC.read_bytes())
            fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
            fn.body=ast.parse(body).body
            mutant=importlib.util.module_from_spec(SPEC)
            exec(compile(ast.fix_missing_locations(tree),str(SRC),'exec'),mutant.__dict__)
            self.assertNotEqual(reject(mutant,PATH,raw),expected)


class RoundTenRegressions(unittest.TestCase):
    def test_writing_scope_midline(self):
        instruction = ('1) 물음(2) 작성시 감정평가서 필수적 기재사항 중 평가액의 산출근거 및 그 결정에 관한 '
                       '의견서를 목적별로 구체적으로 작성하시오(단, 물음(1)에서 작성된 가격산출근거는 생략).')
        raw = tex('총점 (20점)','물음 1) 첫 질문 (10점)','물음 2) 둘째 질문 (10점)',
                  '<자료 5>', '참고: '+instruction)
        nodes = leaves(S.segment(PATH,raw))
        producer = nodes['q1']['id']
        self.assertEqual(nodes['q2']['dependency_kinds'],{producer:'explicit'})
        self.assertTrue(any(instruction in raw.decode()[a:b] for a,b in nodes['q2']['dependency_evidence'][producer]))

    def test_full_dependency_sets(self):
        resolver = S.asset_resolver(REPO,source())
        for file, consumer, expected in [('19/02','q5',{'q1','q2','q3'}),('21/01','q2',{'q1'}),
                                          ('34/01','q6',{'q4','q5'}),('36/02','q2',{'q1'})]:
            path=f'{P}/{file}.tex'
            nodes=leaves(S.segment(path,blob(path),resolve_asset=resolver))
            self.assertEqual(set(nodes[consumer]['dependencies']),{nodes[n]['id'] for n in expected})
        path=f'{P}/31/02.tex'
        nodes=leaves(S.segment(path,blob(path)))
        self.assertEqual(nodes['q2']['dependency_evidence'],{nodes['q1']['id']:[[636,766]]})


if __name__=='__main__':
    unittest.main()
