"""Rebuild every taxonomy from only the genesis bytes and the ordered patches.

Run: python replay.py. Patches use RFC 6901 paths and RFC 6902 add/remove/replace.
Object order is significant for serialization: new members append; replacement keeps
position. Arrays use explicit decimal positions. No target file is used by replay.
"""
import copy
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
GENESIS = 'aa3b4518bfe8583402d14f3f8fe2a7556d67215af9e0ae55e9b48351f1003474'
FORM = 'UTF-8 without BOM; insertion-order JSON, ensure_ascii=false, indent=2, separators=(comma, colon-space), finite numbers only; LF, including one trailing LF.'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def parse(raw):
    def unique(pairs):
        d = dict(pairs)
        require(len(d) == len(pairs), 'duplicate JSON key')
        return d
    return json.loads(raw.decode('utf-8'), object_pairs_hook=unique)


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2, separators=(',', ': ')) + '\n').encode('utf-8')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def index(token, length, insert=False):
    require(re.fullmatch('0|[1-9][0-9]*', token), f'invalid array index {token}')
    i = int(token)
    require(i < length + int(insert), f'out of bounds: {token}')
    return i


def rebuild(raw, patch):
    doc = parse(raw)
    for row in patch:
        op, path = row['op'], row['path']
        require(op in ('add', 'remove', 'replace') and path.startswith('/'), f'unsupported operation: {row}')
        require(set(row) == ({'path', 'op'} if op == 'remove' else {'path', 'op', 'value'}), path)
        require(not re.search('~(?![01])', path), path)
        parts = [k.replace('~1', '/').replace('~0', '~') for k in path[1:].split('/')]
        parent = doc
        for k in parts[:-1]:
            parent = parent[index(k, len(parent)) if isinstance(parent, list) else k]
        k = parts[-1]
        if isinstance(parent, list):
            k = index(k, len(parent), op == 'add')
            if op == 'add':
                parent.insert(k, copy.deepcopy(row['value']))
                continue
        else:
            require(isinstance(parent, dict) and (op == 'add' or k in parent), path)
        if op == 'remove':
            del parent[k]
        else:
            parent[k] = copy.deepcopy(row['value'])
    return canonical(doc)


# The original 1→2 ledger omitted these two area annotations. Only the exact
# historical endpoints are exempt, and only for these two individual fields.
LEGACY_SCOPE_EXCEPTIONS = {
    ('accounting-financial', 'scope_note'),
    ('accounting-managerial', 'scope_note'),
}
DRAFT2 = 'd94dbf0f89f7f423d69dab803984cc9f067dc40faa2556104243decc0e588980'
SCOPE_FIELDS = ('description', 'scope_note', 'scope_kind')


def nodes(doc, scope_text=None):
    table = {}
    def visit(node, parent, path):
        key = node['id']
        require(key not in table, f'duplicate active ID: {key}')
        path = [*path, node['name_ko']]
        table[key] = dict(id=key, parent=parent, path=path)
        if scope_text is not None:
            scope_text[key] = {f: node[f] for f in SCOPE_FIELDS if f in node}
        for child in node.get('areas', node.get('topics', [])):
            visit(child, key, path)
    for subject in doc['subjects']:
        visit(subject, None, [])
    return table


def check_reviews(obj, author=None, reviewer=None):
    if isinstance(obj, list):
        for child in obj:
            check_reviews(child, author, reviewer)
    elif isinstance(obj, dict):
        author = obj.get('author', author)
        reviewer = obj.get('independent_reviewer', reviewer)
        if obj.get('review_state') == 'accepted':
            # Closed model registry: reject unknown aliases, session IDs, unregistered actors.
            models = {'model:gpt-6.2-astra', 'model:gpt-6.2-sol', 'model:gpt-6.1-terra', 'model:gpt-6-luna'}
            require(author in models and reviewer in models and author != reviewer, 'accepted: two distinct registered models required')
        for child in obj.values():
            check_reviews(child, author, reviewer)


def check_semantics(before, after, ops):
    old_text, new_text = {}, {}
    old, new = nodes(before, old_text), nodes(after, new_text)
    bare = [{k:v for k,v in op.items() if k not in ('old_nodes','new_nodes')} for op in ops]
    require(bare == after['changes'], 'semantic operations disagree with embedded changes')
    added, removed, moved, renamed = set(), set(), set(), set()
    for op in ops:
        kind, src, dst = op['op'], op['from'], op['to']
        a,b = len(src), len(dst)
        valid = {'add': (a,b)==(0,1), 'retire': (a,b)==(1,0), 'split': a==1 and b>=2,
                 'merge': a>=2 and b==1, 'replace': (a,b)==(1,1) and src!=dst}
        same = kind in ('rename','move','annotate')
        require(((a,b)==(1,1) and src==dst) if same else valid.get(kind,False), f'bad arity or identity: {kind}')
        require(len(set(src))==a and len(set(dst))==b, 'duplicate endpoint')
        ends = []
        for side, ids, table in [('old',src,old),('new',dst,new)]:
            refs = [table[k] for k in ids]
            require(refs == op[side+'_nodes'], f'{kind} {side} ID/parent/path: {ids}')
            ends.extend(refs)
            for ref in refs:
                require(op.get(side+'_parent_id', ref['parent']) == ref['parent'], 'wrong declared parent')
                require(op.get(side+'_name_ko', ref['path'][-1]) == ref['path'][-1], 'wrong declared name')
        require(len({len(n['path']) for n in ends}) == 1, 'node kind changed')
        if not same:
            require(not set(src).intersection(new), 'retired source still active')
            if kind in ('add','replace','merge'):
                require(not set(dst).intersection(old), 'destination was already active')
            added.update(set(dst)-old.keys()); removed.update(src)
        elif kind == 'move':
            require(old[src[0]]['parent'] != new[src[0]]['parent'], 'empty move')
            moved.update(src)
        elif kind == 'rename':
            require(old[src[0]]['path'][-1] != new[src[0]]['path'][-1], 'empty rename')
            renamed.update(src)
    common = old.keys() & new.keys()
    require(added == new.keys()-old.keys() and removed == old.keys()-new.keys(), 'unmapped ID change')
    require(moved == {k for k in common if old[k]['parent'] != new[k]['parent']}, 'unmapped parent change')
    require(renamed == {k for k in common if old[k]['path'][-1] != new[k]['path'][-1]}, 'unmapped name change')
    # Added/removed nodes are covered by ID operations above. For surviving
    # nodes, rename/move cannot silently change the node's own definition.
    annotated = {op['to'][0] for op in ops if op['op'] == 'annotate'}
    missing = {(k, f) for k in common - annotated for f in SCOPE_FIELDS
               if old_text[k].get(f) != new_text[k].get(f)}
    historic = (before['taxonomy_version'], after['taxonomy_version']) == ('0.1.0-draft.1', '0.1.0-draft.2')
    exceptions = (LEGACY_SCOPE_EXCEPTIONS if historic and digest(canonical(before)) == GENESIS
                  and digest(canonical(after)) == DRAFT2 else set())
    require(missing == exceptions, f'unmapped scope/description change: {sorted(missing ^ exceptions)}')
    prev, curr = before['retired_ids'], after['retired_ids']
    require(len(curr)==len(set(curr)) and set(curr)==set(prev)|removed and not (new.keys() & set(curr)), 'retired ID mismatch')


def replay(raw, log):
    versions = log['versions']
    require(log['serialization'] == FORM and len(versions)==len(log['transitions'])+1, 'invalid chain')
    require(versions[0]['sha256']==GENESIS and digest(raw)==GENESIS, 'wrong genesis')
    require(len({v['version'] for v in versions})==len(versions), 'reissued version')
    before = parse(raw)
    check_reviews(before)
    for prev, step, nxt in zip(versions, log['transitions'], versions[1:]):
        for tag,v in [('from',prev),('to',nxt)]:
            require((step[tag+'_version'],step[tag+'_sha256'])==(v['version'],v['sha256']), 'broken transition pin')
        require(before['taxonomy_version']==prev['version'], 'wrong source version')
        raw = rebuild(raw, step['patch'])
        require(digest(raw)==nxt['sha256'], f"hash mismatch: {nxt['version']}")
        after = parse(raw)
        require((after['taxonomy_version'],after['previous_version'],after['previous_taxonomy_sha256'])==(nxt['version'],prev['version'],prev['sha256']), 'broken embedded pin')
        check_semantics(before, after, step['operations'])
        check_reviews(after)
        before = after
    return raw


if __name__ == '__main__':
    log = parse((HERE/'taxonomy.changelog.json').read_bytes())
    result = replay((HERE/log['versions'][0]['file']).read_bytes(), log)
    print('Replayed', len(log['transitions']), 'transitions;', digest(result))
