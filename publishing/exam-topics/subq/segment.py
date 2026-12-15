# SPDX-License-Identifier: AGPL-3.0-only
"""Lossless second-exam segmentation of pinned UTF-8 Git blobs."""
import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from functools import lru_cache
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

PIN = '1cdd53d0fc4b5f3c7b8c156c1c54dcaf895ce5cd'
VERSION = '1.0.10'
PATH = re.compile(r'(appraisal_practice|appraisal_theory|compensation_law)/([0-9]{2})/([0-9]{2})\.tex')
LAYOUT_WORD = re.compile(r'\\(?:noindent|indent|medskip|smallskip|bigskip|par|quad|qquad|hfill|vfill|centering)(?![A-Za-z])(?:\{\})?')
LAYOUT_SPACE = re.compile(r'\\[hv]space(?![A-Za-z])\*?[ \t]*')
LAYOUT_SYMBOL = re.compile(r'~|\\[ ,;:!]')
LAYOUT_BREAK = re.compile(r'(?<!\\)(?:\\\\)*\\par(?![A-Za-z])')
N = r'[1-9][0-9]*'
EXPLICIT = re.compile(rf'^(?:물음[ \t]*(?:({N})\)|\(({N})\))|\([ \t]*물음[ \t]*({N})[ \t]*\))(?=[ \t]|$)')
NESTED = re.compile(rf'^(물음[ \t]*)?({N})-({N})\)(?=[ \t]|$)')
ALT = re.compile(rf'^(?:\(({N})\)|({N})\))(?=[ \t]|$)')
SCORE = re.compile(r'\(([0-9]+(?:\.[0-9]+)?)[ \t]*점\)(?=[ \t.!?。]*(?:\\par[ \t]*)?$)')
TOKEN = re.compile(r'\\(begin|end)\{([A-Za-z]+\*?)\}|\\[^A-Za-z]|[{}%]')
ENVS = {'tabular', 'tabularx', 'longtable', 'framedtext', 'center', 'tikzpicture'}
TITLE = re.compile(r'^(?:\\textbf\{)?(?:[<〈\[【][ \t]*(?:공통[ \t]*자료|자료(?:[ \t]*[0-9]+(?:-[0-9]+)?)?|물음[ \t]*(?P<target>[1-9][0-9]*)\)[ \t]*관련[ \t]*자료)[ \t]*[>〉\]】]|\[?참조[ \t]*조문(?=[ \t}\]\\]|$))')
NOTICE = re.compile(r'^\\textbf\{【[ \t]*회계관련[ \t]+출제기준[ \t]+적용[ \t]+안내[ \t]*】\}')
CONDITIONS = re.compile(r'^(?:-[ \t]*)?평가[ \t]*조건(?=[ \t\\]|$)|^<사건의 개요>')
SIMILAR = re.compile(r'^(?:\\text(?:bf|it)\{)?(?:\([ \t]*)?물음[ \t]*\(?[0-9０-９]')
REF = re.compile(r'물음[ \t]*(?:\(([1-9][0-9]*)\)|([1-9][0-9]*)\))[ \t]*(?=의|에|과|와|작성)')

REF_NUM = r'물음[ \t]*(?:\(([1-9][0-9]*)\)|([1-9][0-9]*)(?:\)|(?=에서|의|에|을|를|$)))'
REF_TOKEN = re.compile(REF_NUM)
REF_TAIL = r'(?:물음[ \t]*)?(?:\(([1-9][0-9]*)\)|([1-9][0-9]*)\))'
RANGE_START = re.compile(REF_NUM + r'(?:[ \t]|\\par(?![A-Za-z]))*[~～∼–-](?:[ \t]|\\par(?![A-Za-z]))*')
RANGE_END = re.compile(REF_TAIL)
REF_GAP = r'(?:[ \t]|\\par(?![A-Za-z]))*'
REF_LIST = re.compile(REF_NUM + r'((?:[ \t]*(?:[,ㆍ·]|및|와|과|또는)' + REF_GAP + REF_TAIL + r')+)')
DIRECTIVE = re.compile(r'^(?:[0-9]+[.)][ \t]*)?'+ REF_NUM + r'[ \t]*(?:에서는|에서|은|는)')
WRITING_DIRECTIVE = re.compile(REF_NUM + r'[ \t]*작성[ \t]*(?:시|할[ \t]*때)')
INCLUDE_CMD = re.compile(r'\\(?:qfigure|includegraphics\*?|includepdf|input|include)(?![A-Za-z])')
INCLUDE = re.compile(INCLUDE_CMD.pattern + r'[ \t]*(?:\[[^]\r\n]*\][ \t]*)?\{([^{}\r\n]+)\}')
SAFE_ASSET = re.compile(r'(?:[A-Za-z0-9_-][A-Za-z0-9_.-]*/)*[A-Za-z0-9_-][A-Za-z0-9_.-]*')
# Four-field entries are physical line ranges; six-field entries pin exact
# source codepoint offsets, edge kind and a phrase checked in that slice.
REVIEWED_DEPS = {
    'appraisal_practice/19/02.tex': ('9b69e72de84a54d5df54c0239350043fb6d1fb239e2928fab0da9baf4ab061a0',
                                    tuple((5, n, 806, 909, 'explicit', '앞의 세가지 가격') for n in (1, 2, 3))),
    'appraisal_practice/21/01.tex': ('4257e3033289099abfe930defc40a15cf50e1a3790298fde970721eea22afc67',
                                    ((2, 1, 13185, 13288, 'explicit', '물음(1)에서 작성된 가격산출근거'),)),
    'appraisal_practice/34/01.tex': ('b2498265b72b0a560cb3cf324f995fc7c498553e24f5f53bf48537d564cc8039',
                                    tuple((6, n, 810, 870, 'implicit_reviewed', '최유효이용에 미달하는 부분의 가치') for n in (4, 5))),
    'appraisal_practice/36/02.tex': ('55289271667d2e67365f618680ff83ab8509249dec792d6699d8c60ab3a4a4bd',
                                    ((2, 1, 7283, 7338, 'implicit_reviewed', '영업관련 기업가치에서 영업투하자본을 차감'),)),
    'appraisal_practice/30/01.tex': ('b835859ea5e65cf195e738afd92bf43e61758e1ff4aa165d78bdefceb01f0f79',
                                    ((2, 1, 218, 218), (3, 1, 298, 298), (3, 2, 298, 298))),
    'appraisal_practice/31/02.tex': ('4e4580c430353364f210fc9d09d870a00f79eccc81ed7a3ca9dd36066c73b9d1',
                                    ((2, 1, 636, 766, 'implicit_reviewed', '결정된 할인율과 재매도환원율을 적용'),)),
    'appraisal_practice/34/02.tex': ('74febcb5e82c1c7b224c0844a54dc751aab4dbd7c33cdac31d6ebbc2652ac832',
                                    ((2, 1, 317, 317),)),
}

# The design review enumerated these deviations. Each record is effective only
# on its exact blob. Line numbers are 1-based original-source evidence.
UNSPLIT_GROUP_SCORES = {'appraisal_practice/21/02.tex': (1,), 'appraisal_practice/33/02.tex': (3,)}
EXCEPTIONS = {
    'appraisal_practice/21/02.tex': ('c40e23e804eefd5c4bb0dd8033fecfbe4166090d2894e97e43886366df504ebf', (7, 8), (), True),
    'appraisal_practice/19/01.tex': ('a0634ae9e77fdadb6c5a39e1337ad2a46d97ba1e67321e10b1c234dcf9ff6ac6', (6, 7, 8), (), True),
    'appraisal_practice/21/05.tex': ('dafd3b6618ce8726600429932b59da5c23fa4424de5b3847956138be17a07ea8', (), (), True),
    'appraisal_practice/25/04.tex': ('fc304301373e1d0a6c90f9567ec2ebe2ba74e748ac96ef8532a828c84c459f0e', (25, 26), ((8, 'q1'),), False),
    'appraisal_theory/19/01.tex': ('afca1d4a5022e8f44157cb171f512f80c42d90ced7904d961871838b4cd3a109', (6, 7, 8, 9, 10), (), False),
    'appraisal_theory/34/02.tex': ('544d1894d04ebe5445e5b5c26f0139244b6b75e7ebeb9435ebde8f4914265e52', (), ((8, 'q2'),), False),
    'appraisal_theory/36/02.tex': ('73345214c8c5f2b7228fddf6b8652249035b17b7acbb8d097b35b1162d17b47d', (), ((8, 'q2'),), False),
    'compensation_law/20/03.tex': ('9c548835e88ee7d30acdb7dd2f834019e96e8220dc66ad1fdd1a200515e72537', (), ((7, 'non_answer'),), False),
}


# Known design fixture only; operational attribution belongs to L3, not the parser.
MIXED_FIXTURE = ('compensation_law/37/01.tex', '8c64be900ffe9051c6a82392767bf4a5e10c0a0bd34a8cc1c37446114a7447ce', 'q3')


class Quarantine(ValueError):
    pass


def require(condition, code, details=None):
    if not condition:
        raise Quarantine(code, details) if details else Quarantine(code)


def digest(value):
    return sha256(value).hexdigest()


def serialized(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode('utf-8')


def heading_text(text):
    """Strip only leading layout tokens; never modify the source or its spans."""
    text = text.lstrip(' \t')
    while text:
        simple = LAYOUT_WORD.match(text) or LAYOUT_SYMBOL.match(text)
        if simple:
            text = text[simple.end():].lstrip(' \t')
            continue
        space = LAYOUT_SPACE.match(text)
        if space is None:
            break
        start = space.end()
        stop, depth = None, 0
        if text[start:start + 1] == '{':
            for m in re.finditer(r'\\[^A-Za-z]|[{}]', text[start:]):
                depth += int(m[0] == '{') - int(m[0] == '}')
                if depth == 0 and m[0] == '}':
                    stop = start + m.end()
                    break
        require(stop is not None, 'invalid_layout_prefix')
        text = text[stop if stop is not None else space.end():].lstrip(' \t')
    return text.rstrip(' \t')


def normalize(text):
    # Strip line-start layout consistently, then normalize the existing
    # in-line reflow controls for stable semantic hashes and range matching.
    text = ' '.join(heading_text(line) for line in text.splitlines())
    text = re.sub(r'\\(?:medskip|noindent|smallskip|bigskip|par)(?![A-Za-z])', ' ', text)
    return ' '.join(text.split())


def physical(text):
    return [(m.start(), m.end(), m[0].rstrip('\r\n')) for m in re.finditer(r'[^\r\n]*(?:\r\n|\n|\r|\Z)', text) if m[0]]


def scan(lines, first, last, raw_view=None):
    """Return visible line text, top-level lines, and atomic TeX blocks."""
    stack, visible, top, blocks = [], {}, set(), {}
    start = None
    for i in range(first, last):
        raw = lines[i][2]
        if not stack:
            top.add(i)
        end = len(raw)
        for m in TOKEN.finditer(raw):
            tok = m[0]
            if tok == '%':
                end = m.start()
                break
            if m[1] == 'begin':
                require(m[2] in ENVS, 'unsupported_environment')
                stack.append(m[2])
            elif tok == '{':
                stack.append('}')
            elif m[1] == 'end' or tok == '}':
                require(bool(stack) and stack[-1] == (m[2] or '}'), 'unbalanced_tex')
                stack.pop()
            if start is None and stack:
                start = i
            if start is not None and not stack:
                if start != i or '\\end{' in raw:
                    blocks[start] = i + 1
                start = None
        if raw_view is not None:
            raw_view[i] = raw[:end]
        visible[i] = heading_text(raw[:end])
        if i in top and re.match(r'^\\qfigure\b', visible[i]):
            blocks.setdefault(i, i + 1)
    require(not stack, 'unclosed_tex')
    return visible, top, blocks


def scores(visible, top, i, j):
    return [(k, m[1]) for k in range(i, j) if k in top for m in SCORE.finditer(visible[k])]


def point(value):
    return None if value is None else format(Decimal(value).normalize(), 'f')


def classify(path, visible, top, last, ref_lines=()):
    events, candidates, titles, opened = {}, {}, {}, set()
    in_material = False
    for i in sorted(top):
        s = visible[i]
        if i not in ref_lines and (m := material_heading(s)):
            titles[i] = m['target']
            in_material = True
        elif CONDITIONS.match(s):
            in_material = True
        elif m := EXPLICIT.match(s):
            n = int(next(a for a in m.groups() if a))
            events[i] = ((n,), m[0], 'explicit')
            in_material = False
        elif m := NESTED.match(s):
            n, k = int(m[2]), int(m[3])
            require(bool(m[1]) or n in opened, 'orphan_nested_marker')
            opened.add(n)
            events[i] = ((n, k), m[0], 'explicit')
            in_material = False
        elif m := ALT.match(s):
            if not in_material:
                candidates[i] = (int(m[1] or m[2]), bool(m[1]), m[0])
        elif SIMILAR.match(s):
            require(bool(REF.match(s)), 'unrecognized_prompt_marker')
    if events:
        return events, candidates, titles
    # A scored numbered list is only admissible as a complete consecutive run.
    # Stop looking for scores when another list item or a material section begins.
    boundaries = sorted(set(candidates) | set(titles) | {last})
    evidence = [i for i, j in zip(boundaries, boundaries[1:]) if i in candidates and scores(visible, top, i, j)]
    if not evidence:
        suspicion = [i for i in candidates if re.search(r'(?:하시오|하라|쓰시오|있는가\?)', visible[i])]
        if path != 'appraisal_practice/19/01.tex':
            require(not suspicion, 'unscored_numbered_candidate')
        return events, candidates, titles
    run = []
    for i in sorted(candidates):
        if i < evidence[0]:
            continue
        if i > evidence[-1]:
            break
        run.append(i)
    if path == 'appraisal_theory/19/01.tex':
        return events, candidates, titles
    require(len(run) >= 2 and run == evidence and len({candidates[i][1] for i in run}) == 1
            and [candidates[i][0] for i in run] == list(range(1, len(run) + 1)), 'invalid_numbered_run')
    require(set(run) == set(candidates), 'partial_numbered_run')
    for i in run:
        n, _, marker = candidates[i]
        events[i] = ((n,), marker, 'numbered')
    return events, candidates, titles


def add_reviewed_markers(path, events, candidates, forced):
    for j, line in enumerate(forced):
        i = line - 1
        require(i in candidates, 'exception_marker_mismatch')
        n, _, marker = candidates[i]
        if path == 'appraisal_practice/25/04.tex':
            keys, origin = (2, n), 'numbered'
        elif path == 'appraisal_practice/21/02.tex':
            keys, origin = (1, n), 'numbered'
        elif path == 'appraisal_theory/19/01.tex' and j >= 3:
            keys, origin = (3, n), 'numbered'
        else:
            keys, origin = (n,), 'numbered'
        require(n == (j - 2 if path == 'appraisal_theory/19/01.tex' and j >= 3 else j + 1), 'exception_marker_number')
        events[i] = (keys, marker, origin)


def qkey(keys):
    return 'q' + '.'.join(map(str, keys))


def make_nodes(events, first):
    order = [keys for keys, _, _ in events.values()]
    parents = {key[:1] for key in order if len(key) == 2}
    unique = list(dict.fromkeys(key[:1] for key in order))
    require(len(set(order)) == len(order) and order == sorted(order)
            and unique == [(i,) for i in range(1, len(unique) + 1)], 'invalid_prompt_sequence')
    require(all([k[1] for k in order if len(k) == 2 and k[:1] == p] ==
                list(range(1, 1 + sum(len(k) == 2 and k[:1] == p for k in order))) for p in parents), 'invalid_nested_sequence')
    if not events:
        events[first] = ((1,), '', 'implicit')
        order.append((1,))
    meta = {keys: (marker, origin) for keys, marker, origin in events.values()}
    for parent in sorted(parents - set(meta)):
        meta[parent] = ('', meta[parent + (1,)][1])
    return parents, meta


def ownership(lines, first, last, events, titles, visible, blocks, exceptional, recognized=None):
    boundary = set(events) | set(titles) | {last}
    owner = {i: ('wrapper' if i < first or i >= last else 'shared') for i in range(len(lines))}
    current = 'shared'
    for i in range(first, last):
        if i in events:
            current = qkey(events[i][0])
        owner[i] = current
    material_lines = set()
    for i, target in titles.items():
        stop = min(j for j in boundary if j > i)
        key = 'q' + target if target else 'shared'
        require(not target or key in owner.values() or any(qkey(k[:1]) == key for k, _, _ in events.values()), 'unknown_material_target')
        for j in range(i, stop):
            owner[j] = key
            material_lines.add(j)
    valid_targets = {qkey(k[:1]) for k, _, _ in events.values()}
    forced = dict((n - 1, key) for n, key in exceptional)
    require(set(forced) <= set(blocks), 'exception_block_mismatch')
    for i, j in blocks.items():
        require(len({owner[k] for k in range(i, j)}) == 1, 'split_atomic_block')
        logical_heads = []
        inner_titles = []
        for k in range(i, j):
            original = visible[k]
            at = re.match(r'^\\begin\{framedtext\}', original)
            start = at.end() if at else 0
            stops = list(LAYOUT_BREAK.finditer(original, start))
            for a, b in zip([start, *(m.end() for m in stops)],
                            [*(m.start() for m in stops), len(original)]):
                part = original[a:b]
                candidate = heading_text(part)
                logical_heads.append(candidate)
                if m := material_heading(candidate):
                    inner_titles.append(m)
                    if recognized is not None:
                        offset = len(part.rstrip(' \t')) - len(candidate) + a
                        recognized.append((k, offset, offset + m.end()))
        targets = {'q' + m['target'] for m in inner_titles if m['target']}
        require(targets <= valid_targets and len(targets) <= 1, 'invalid_box_target')
        require(not targets or all(m['target'] for m in inner_titles), 'mixed_box_scopes')
        if targets:
            key = next(iter(targets))
            require((i not in forced or forced[i] == key) and (i not in material_lines or owner[i] in {'shared', key}), 'conflicting_box_target')
            material_lines.update(range(i, j))
        elif i in forced:
            key = forced[i]
        elif visible[i].startswith(r'\begin{framedtext}') and any(NOTICE.match(candidate) for candidate in logical_heads):
            key = 'non_answer'
        elif i in material_lines:
            key = owner[i]
        elif owner[i] == 'shared' or inner_titles:
            key = 'shared'
        else:
            require(False, 'unowned_atomic_block')
        for k in range(i, j):
            owner[k] = key
    return owner, material_lines


def ref_number(groups):
    return int(next(x for x in groups if x))


def reference_matches(text):
    for m in RANGE_START.finditer(text):
        end = RANGE_END.match(text, m.end())
        require(end is not None, 'unresolved_dependency_range')
        a, b = ref_number(m.groups()), ref_number(end.groups())
        require(1 <= a <= b <= 99, 'invalid_dependency_range')
        yield range(a, b + 1), m.start(), end.end(), True
    for m in REF_LIST.finditer(text):
        tail = [ref_number(x.groups()) for x in re.finditer(REF_TAIL, m[3])]
        yield [ref_number(m.groups()[:2]), *tail], m.start(), m.end(), False
    for m in REF_TOKEN.finditer(text):
        yield [ref_number(m.groups())], m.start(), m.end(), False


def references(text):
    return {n for numbers, _, _, _ in reference_matches(re.sub(r"[\r\n]", " ", text)) for n in numbers}


def dependency_chunks(raw_view, visible, owners, by_key, events):
    """Join contiguous demand/directive lines without losing their source rows."""
    chunk, scope, consumer = [], None, None
    for i, raw in raw_view.items():
        owner = owners[i]
        text = visible[i]
        offset = len(raw.rstrip(' \t')) - len(text)
        if i in events:
            offset += len(events[i][1])
        directive = (WRITING_DIRECTIVE.search(text) or DIRECTIVE.match(text)) if owner == 'shared' else None
        if directive and chunk and owner == scope:
            _, prev_offset, prev_raw = chunk[-1]
            prev_text = prev_raw[prev_offset:]
            if any(not prev_text[m.end():].strip() for m in RANGE_START.finditer(prev_text)):
                directive = None  # A wrapped range endpoint is not a new directive.
        if owner != scope or i in events or material_heading(text) or directive or not raw.strip():
            if consumer is not None and chunk:
                yield consumer, chunk
            chunk, scope, consumer = [], owner, by_key.get(owner)
        if directive:
            consumer = (ref_number(directive.groups()),)
            offset += directive.end()
        if consumer is not None and not material_heading(text):
            chunk.append((i, offset if i in events or directive else 0, raw))
    if consumer is not None and chunk:
        yield consumer, chunk


def dependencies(path, sha, raw_view, visible, owners, ids, events, lines, source_text):
    edges = {}
    by_key = {qkey(k): k for k in ids}

    def add(consumer, producer, span, kind='explicit'):
        require(consumer in ids and producer in ids and producer < consumer, 'invalid_dependency_edge')
        edges.setdefault(consumer, {}).setdefault(ids[producer], set()).add((*span, kind))

    for consumer, chunk in dependency_chunks(raw_view, visible, owners, by_key, events):
        parts, source = [], []
        for i, offset, raw in chunk:
            part = raw[offset:]
            parts.append(part)
            source.extend([i] * (len(part) + 1))
        text = join_demand_lines(parts) + ' '
        for numbers, a, b, is_range in reference_matches(text):
            if is_range:
                require(all((n,) in ids and (n,) < consumer for n in numbers), 'dependency_range_outside_prior_nodes')
            for n in numbers:
                if n < consumer[0]:
                    add(consumer, (n,), clipped(lines, source[a], source[b - 1] + 1))

    if path in REVIEWED_DEPS:
        expected, reviewed = REVIEWED_DEPS[path]
        require(expected == sha, 'dependency_exception_hash_mismatch')
        for consumer, producer, start, stop, *extra in reviewed:
            if extra:
                kind, phrase = extra
                span = [start, stop]
                evidence_ok = 0 <= start < stop <= len(source_text) and phrase in source_text[start:stop]
            else:
                kind = 'explicit'
                span = clipped(lines, start - 1, stop)
                evidence_ok = any(producer in references(visible.get(i, '')) for i in range(start - 1, stop))
            require(evidence_ok, 'reviewed_dependency_evidence_mismatch')
            add((consumer,), (producer,), span, kind)
    return edges


def active_includes(text, pattern=INCLUDE_CMD):
    for m in pattern.finditer(text):
        before = text[:m.start()]
        if (len(before) - len(before.rstrip('\\'))) % 2 == 0:
            yield m


def external_includes(path, visible, lines, owners, resolve):
    out = []
    base = PurePosixPath(path).parent
    for i, text in visible.items():
        matches = list(active_includes(text, INCLUDE))
        commands = list(active_includes(text))
        require([m.start() for m in commands] == [m.start() for m in matches], 'unresolved_external_include_syntax')
        for m in matches:
            name = m[1]
            require(bool(SAFE_ASSET.fullmatch(name)) and not any(
                p == '_secrets' or p.startswith('_kapa_data') for p in PurePosixPath(name).parts),
                'invalid_external_include_path')
            asset = (base / name).as_posix()
            # No TeX is executed. Accept only explicit paths, refusing to guess
            # packages, graphics search paths, extensions or macro substitutions.
            sha = resolve(asset) if resolve else None
            require(isinstance(sha, str) and bool(re.fullmatch(r'[0-9a-f]{64}', sha)), 'external_include_missing')
            out.append(dict(path=asset, sha256=sha, owner=owners[i], span=[lines[i][0]+m.start(), lines[i][0]+m.end()]))
    return out


CONSTRUCT_EXCEPTIONS_FILE = Path(__file__).with_name("construct-allowlist.json")

# Recognizers operate on exact source intervals. Unknown wrappers are never
# unwrapped into a recognized heading: probe them only to detect markers.
SENSITIVE = re.compile(r'물음|관련[ \t]*자료|공통[ \t]*자료|[<〈\[【][ \t]*자료')
MATERIAL_REF = re.compile(r'[<〈\[【][ \t]*자료(?:[ \t]*[1-9][0-9]*(?:[-~～∼][0-9]+)?)?[ \t]*[>〉\]】]')
RELATED_PROSE = re.compile(r'(?:시점수정|지역요인|개별요인|시장임대료|수익환원법[ \t]+적용|신규임대료)[ \t]+(관련[ \t]+자료)')
TITLE_CAPTION = re.compile(r'(?<=[가-힣 ])(관련자료|공통자료)(?=[ \t}(.]|$)')
STEM_PROMPT = re.compile(r'물음에 (?:답하시오|답하여|대하여|따라|의거하여)')
MARKER_WIRE = re.compile(r'(?:\([ \t]*(?:물음[ \t]*)?[0-9]+[ \t]*\)|[①-⑳㉠-㉻]|물음[ \t]*(?:\([0-9]+\)|[0-9]+\)))')
WRAPPER_PROBE = re.compile(r'^(?:\\[A-Za-z]+\*?[ \t]*)?\{')


def probe_hidden_reference(s, raw, match):
    probe = s
    while wrap := WRAPPER_PROBE.match(probe):
        probe = heading_text(probe[wrap.end():])
    offset = len(raw.rstrip(' \t')) - len(probe)
    return match.start() == offset and not REF.match(probe)


def construct_exceptions(path, sha):
    return _construct_allowlist().get((path, sha), ())


def _load_construct_allowlist():
    if not CONSTRUCT_EXCEPTIONS_FILE.is_file():
        return {}
    records = json.loads(CONSTRUCT_EXCEPTIONS_FILE.read_bytes())
    return {(r['path'], r['source_sha256']): {tuple(x) for x in r['occurrences']} for r in records}


_construct_allowlist = lru_cache(maxsize=1)(_load_construct_allowlist)


def exact_exception(exceptions, i, a, b, token):
    return (i + 1, a, b, token) in exceptions


def inline_material(prefix, event):
    # Restart after the last paragraph break or TeX group opener. Remove
    # control words so a layout or formatting command alone is not prose.
    logical = LAYOUT_BREAK.split(prefix)[-1]
    stack = []
    for m in re.finditer(r'\\[^A-Za-z]|[{}]', logical):
        if m[0] == '{':
            stack.append(m.end())
        elif m[0] == '}' and stack:
            stack.pop()
    if stack:
        logical = logical[stack[-1]:]
    logical = heading_text(logical)
    if event and event[1]:
        logical = logical.removeprefix(event[1])
    return bool(re.search(r'[가-힣A-Za-z0-9]', re.sub(r'\\[A-Za-z]+\*?', '', logical)))


ENUMERATOR = re.compile(
    r'(?:(?P<hangul_par>\([가나다라마바사아자차카타파하]\))|'
    r'(?P<hangul_dot>[가나다라마바사아자차카타파하][.)])|'
    r'(?P<decimal_dot>[1-9][0-9]*\.)|(?P<roman>[Ⅰ-Ⅻⅰ-ⅻ]+[.)])|'
    r'(?P<ascii_roman>[IVXLCDMivxlcdm]+[.)])|(?P<alphabet>[A-Za-z][.)])|'
    r'(?P<numeric_par>\([1-9][0-9]*\))|(?P<numeric_close>[1-9][0-9]*\))|'
    r'(?P<circled>[①-⑳㉠-㉻]))(?=[ \t가-힣}]|$)')


LOGICAL_BREAK = re.compile(r'(?<!\\)\\(?:\\\*?(?:\[[^]\r\n]*\])?|(?:par|newline)(?![A-Za-z]))')
DEMAND_END = re.compile(r'[가-힣]+시오(?=\s*(?:[.!。！]|\(|$))|[?？]+')
# Key: (source path, blob SHA-256, leaf ID, exact tuple of demand spans).
# Value: reviewed rationale for treating separate imperatives as one answer.
COMBINED_DEMANDS = {}
# Reviewed prose split: marker end, second sentence start, printed score start.
PROSE_SPLITS = {'appraisal_practice/33/02.tex': (
    '3e1a74af76041fb59621a9a62c766e576aed82a156ed64c849e74b902e50c29e',
    (3,), (1853, 1986, 2035))}



def logical_parts(raw):
    """Yield slices without losing original columns."""
    start = 0
    for m in LOGICAL_BREAK.finditer(raw):
        yield start, raw[start:m.start()]
        start = m.end()
    yield start, raw[start:]


def logical_start(part):
    """Use the heading layout grammar; wrappers are probes, not approval."""
    probe = heading_text(part)
    while wrap := WRAPPER_PROBE.match(probe):
        probe = heading_text(probe[wrap.end():])
    return len(part.rstrip(' \t')) - len(probe), probe


def material_heading(text):
    m = TITLE.match(text)
    if not m:
        return None
    # A heading can have a noun-phrase caption, but not a grammatical
    # attachment to the tag or a sentence addressed to the examinee.
    caption = text[m.end():caption_end(text, m.end())]
    if re.match(r'[가-힣]', caption) or count_demands([caption]):
        return None
    return m


QUOTES = dict(zip('“‘「『"', '”’」』"'))


def mask_quoted_and_parenthetical(text):
    """Mask balanced quotations and parenthesized asides without joining words."""
    stack, spans = [], []
    for i, ch in enumerate(text):
        if stack and ch == stack[-1][0]:
            _, start = stack.pop()
            if not stack:
                spans.append((start, i + 1))
        elif ch in QUOTES or ch in '(（':
            if ch == '"' and stack and stack[-1][0] != '"' and stack[-1][0] not in ')）':
                continue
            stack.append((QUOTES.get(ch, ')' if ch == '(' else '）'), i))
    for a, b in reversed(spans):
        text = text[:a] + ' ' + text[b:]
    return text


def join_demand_lines(lines):
    return ' '.join(lines)


def count_demands(owned_lines):
    # Join physical reflows, retain logical paragraph boundaries, and keep
    # textual arguments inside formatting groups while removing markup.
    raw = join_demand_lines(owned_lines)
    count = 0
    for _, part in logical_parts(raw):
        plain = re.sub(r'\\[A-Za-z]+\*?|[{}]|~', ' ', part)
        plain = ' '.join(mask_quoted_and_parenthetical(plain).split())
        count += sum(1 for _ in DEMAND_END.finditer(plain))
    return count


def unresolved_enumerators(visible, top, material, events, exceptions, raw_view):
    condition = False
    by_kind = {}
    for i in sorted(top):
        if i in events:
            condition = False
        for offset, part in logical_parts(raw_view[i]):
            delta, s = logical_start(part)
            if CONDITIONS.match(s):
                condition = True
            if condition or i in material or material_heading(s):
                continue
            if m := ENUMERATOR.match(s):
                a = offset + delta
                b = a + m.end()
                if i in events and a == len(raw_view[i].rstrip(' \t')) - len(visible[i]) and m[0] == events[i][1]:
                    continue
                if not exact_exception(exceptions, i, a, b, raw_view[i][a:b]):
                    by_kind.setdefault(m.lastgroup, []).append((i + 1, a, b, m[0]))
    return [item for group in by_kind.values() if len(group) >= 2 for item in group]


def caption_end(text, start):
    boundary = LAYOUT_BREAK.search(text, start)
    return boundary.start() if boundary else len(text)


def tripwire(raw_view, visible, lines, events, titles, box_headings, assets, exceptions, ref_lines=()):
    intervals = {}

    def allow(i, a, b):
        intervals.setdefault(i, []).append((a, b))

    def approved(i, a, b):
        return any(x <= a and b <= y for x,y in intervals.get(i, ())) or exact_exception(exceptions, i, a, b, raw_view[i][a:b])

    for i, raw in raw_view.items():
        s = visible[i]
        shift = len(raw.rstrip(' \t')) - len(s)
        if i in events and (marker := events[i][1]):
            allow(i, shift, shift + len(marker))
        if i in titles:
            title_end = material_heading(s).end()
            allow(i, shift, shift + title_end)
            # Descriptive suffix of an already recognized heading, not a
            # license to recognize another heading in an unknown wrapper.
            for m in TITLE_CAPTION.finditer(s, title_end, caption_end(s, title_end)):
                allow(i, shift + m.start(1), shift + m.end(1))
        for m in STEM_PROMPT.finditer(raw):
            allow(i, m.start(), m.end())
        for m in MATERIAL_REF.finditer(raw):
            if inline_material(raw[:m.start()], events.get(i)) or (
                    m.start() == shift and (i in ref_lines or (not material_heading(s) and bool(count_demands([s[m.end()-shift:]]))))):
                allow(i, m.start(), m.end())
        for m in RELATED_PROSE.finditer(raw):
            allow(i, m.start(1), m.end(1))
        # A numeric reference is not a permit for the enclosing heading.
        for m in REF_TOKEN.finditer(raw):
            if not probe_hidden_reference(s, raw, m):
                allow(i, m.start(), m.end())
    for i, a, b in box_headings:
        shift = len(raw_view[i].rstrip(' \t')) - len(visible[i])
        allow(i, shift + a, shift + b)
    starts = {a['span'][0] for a in assets}
    unknown = []
    for i, raw in raw_view.items():
        checks = [(m.start(),m.end()) for m in SENSITIVE.finditer(raw)]
        probe = visible[i]
        while wrap := WRAPPER_PROBE.match(probe):
            probe = heading_text(probe[wrap.end():])
        if (m := MARKER_WIRE.match(probe)) and not REF.match(probe):
            shift = len(raw.rstrip(' \t')) - len(probe)
            checks.append((shift,shift+m.end()))
        for m in active_includes(raw):
            if lines[i][0] + m.start() not in starts:
                checks.append((m.start(),m.end()))
        unknown.extend((i+1,a,b,raw[a:b]) for a,b in checks if not approved(i,a,b))
    # A split scope phrase cannot be a one-line recognized heading. Detect it
    # independently from the physical-line grammar, including TeX comments.
    items = list(raw_view.items())
    for (i, left), (_, right) in zip(items, items[1:]):
        a = re.search(r'(?:[<〈\[【][ \t]*|(?:관련|공통)[ \t]*)$', left)
        if a and re.match(r'[ \t]*자료', right):
            unknown.append((i + 1, a.start(), a.end(), a[0]))
    require(not unknown, 'unrecognized_construct', unknown)


def evidence_hash(text, ranges):
    return digest(normalize(' '.join(text[a:b] for a, b in ranges)).encode('utf-8'))


def clipped(lines, i, j):
    return [lines[i][0], lines[j - 1][1]]


def validate_partition(text, spans):
    cursor, parts = 0, []
    for a, b in sorted(spans):
        require(a == cursor and a < b <= len(text), 'invalid_partition')
        parts.append(text[a:b]); cursor = b
    require(cursor == len(text) and ''.join(parts) == text, 'reconstruction_failed')


def pack_ranges(lines, owner):
    ranges = {}
    for i, (a, b, _) in enumerate(lines):
        group = ranges.setdefault(owner[i], [])
        if group and group[-1][1] == a:
            group[-1][1] = b
        else:
            group.append([a, b])
    return ranges


def total_for(nodes, total, missing_ok, unsplit_ids=()):
    leaves = [n for n in nodes if n['kind'] == 'leaf']
    missing = sum(n['points'] is None for n in leaves)
    known = sum((Decimal(n['points']) for n in leaves if n['points'] is not None), Decimal(0))
    require((missing == 0 and known == total) or (missing > 0 and missing_ok and known <= total), 'question_points_mismatch')
    group_only = Decimal(0)
    for g in (n for n in nodes if n['kind'] == 'group' and n['points'] is not None):
        children = [n for n in leaves if n['parent_id'] == g['id']]
        if g['id'] in unsplit_ids:
            require(bool(children) and all(n['points'] is None for n in children), 'unsplit_group_child_points')
            group_only += Decimal(g['points'])
            continue
        require(all(n['points'] is not None for n in children) and
                sum(Decimal(n['points']) for n in children) == Decimal(g['points']), 'group_points_mismatch')
    require(known + group_only <= total, 'unsplit_group_points_overflow')
    return {'known': point(known), 'unallocated': point(total - known), 'unknown_leaves': missing,
            **({'group_only': point(group_only)} if group_only else {})}


def shape(row):
    return [(n['id'], n['parent_id'], n['kind'], n['origin'], normalize(n['marker_raw']),
             n['demand_text_sha256'], n['context_sha256'], n['points'], n['points_origin'],
             tuple(n['dependencies']), tuple(sorted(n.get('dependency_kinds', {}).items())), tuple((a['path'], a['sha256']) for a in n.get('asset_refs', []))) for n in row['nodes']]


def output_hash(row):
    return digest(serialized({k: v for k, v in row.items() if k != 'segmentation_sha256'}))


def reviewed_prose_split(path, sha, text, lines):
    if path not in PROSE_SPLITS:
        return None
    expected, parent, (a, b, c) = PROSE_SPLITS[path]
    require(sha == expected, 'prose_split_hash_mismatch')
    containing = [i for i, (lo, hi, _) in enumerate(lines) if lo < a < b < c < hi]
    require(len(containing) == 1 and text.startswith('또한,', b) and SCORE.match(text[c:].splitlines()[0]),
            'prose_split_boundary_mismatch')
    i = containing[0]
    lo, hi, _ = lines[i]
    boundaries = (lo, a, b, c, hi)
    lines[i:i+1] = [(x, y, text[x:y].rstrip('\r\n')) for x,y in zip(boundaries, boundaries[1:])]
    return i, parent


def joined_material_references(raw_view, visible, top, blocks):
    """Reject heading shape when its nonempty caption continues into a demand."""
    refs = set()
    protected = {k for a,b in blocks.items() for k in range(a,b)}
    for i in sorted(top - protected):
        text = visible[i]
        m = material_heading(text)
        if not m or not MATERIAL_REF.match(text) or not text[m.end():].strip() or LOGICAL_BREAK.search(text):
            continue
        shift = len(raw_view[i].rstrip(' \t')) - len(text)
        following = [raw_view[i][shift + m.end():]]
        j = i + 1
        while j in top and j not in protected:
            nxt = visible[j]
            if not nxt or TITLE.match(nxt) or EXPLICIT.match(nxt) or NESTED.match(nxt) or ALT.match(nxt):
                break
            following.append(raw_view[j])
            if LOGICAL_BREAK.search(nxt):
                break
            j += 1
        if len(following) > 1 and count_demands(following):
            refs.add(i)
    return refs


def segment(path, blob, pin=PIN, *, previous=None, reflow=None, resolve_asset=None):
    row = dict(source_path=path, source_commit=pin, source_sha256=digest(blob),
               segmenter_version=VERSION, question_id=path.removesuffix('.tex'), question_points=None,
               nodes=[], stem_spans=[], reason_codes=[], status='segmented')
    text = ''
    try:
        try:
            text = blob.decode('utf-8', errors='strict')
        except UnicodeDecodeError as e:
            raise Quarantine('invalid_utf8') from e
        match = PATH.fullmatch(path)
        require(bool(match), 'invalid_source_path')
        subject, round_no, seq = match.groups()
        lines = physical(text)
        prose = reviewed_prose_split(path, row['source_sha256'], text, lines)
        if reflow is not None:
            require(previous is not None and reflow.get('source_sha256') == row['source_sha256']
                    and bool(reflow.get('reviewer')), 'unreviewed_reflow')
            for at in sorted(set(reflow['offsets'])):
                indices = [i for i,(a,b,s) in enumerate(lines) if a < at < a + len(s)]
                require(len(indices) == 1 and bool(ALT.match(heading_text(text[at:lines[indices[0]][1]].rstrip('\r\n')))), 'invalid_reflow_offset')
                i = indices[0]
                a,b,s = lines[i]
                lines[i:i+1] = [(a,at,text[a:at]), (at,b,text[at:b].rstrip('\r\n'))]
        require(bool(lines) and lines[0][2].startswith('%% kapa: '), 'missing_header')
        pairs = re.findall(r'([a-z_]+)=(.*?)(?= [a-z_]+=|$)', lines[0][2][9:])
        header = dict(pairs)
        require(len(pairs) == len(header) and tuple(header.get(k) for k in ('exam','subject','round','seq'))
                == ('2',subject,round_no,str(int(seq))), 'header_identity_mismatch')
        if seq == '00':
            require(header.get('kind') == 'subject-instructions', 'invalid_instructions_header')
            row.update(status='instructions', question_id=None, stem_spans=[dict(kind='wrapper', span=[0,len(text)])])
            raw_view = {}
            visible, _, _ = scan(lines, 1, len(lines), raw_view)
            row['external_includes'] = external_includes(path, raw_view, lines, dict.fromkeys(raw_view, 'wrapper'), resolve_asset)
            tripwire(raw_view, visible, lines, {}, {}, [], row['external_includes'], ())
        else:
            require(bool(re.fullmatch(r'[1-9][0-9]*(?:\.[0-9]+)?', header.get('points','')))
                    and bool(re.fullmatch(N,header.get('number',''))), 'invalid_question_metadata')
            total = Decimal(header['points'])
            row.update(question_points=point(total), printed_question_no=int(header['number']))
            head = [i for i,(_,_,s) in enumerate(lines) if re.fullmatch(r'\\begin\{longquestion\}\{[^{}]+\}[ \t]*',s)]
            tail = [i for i,(_,_,s) in enumerate(lines) if re.fullmatch(r'\\end\{longquestion\}[ \t]*(?:%.*)?',s)]
            require(len(head) == len(tail) == 1 and head[0]+1 < tail[0] and all(
                not s.strip() or s.lstrip().startswith('%') for _,_,s in lines[tail[0]+1:] + lines[:head[0]]), 'invalid_wrapper')
            first, last = head[0]+1, tail[0]
            raw_view = {}
            visible, top, blocks = scan(lines, first, last, raw_view)
            forced, owned, missing_ok = (), (), False
            if path in EXCEPTIONS:
                expected, forced, owned, missing_ok = EXCEPTIONS[path]
                require(expected == row['source_sha256'], 'exception_hash_mismatch')
            ref_lines = joined_material_references(raw_view, visible, top, blocks)
            events, candidates, titles = classify(path, visible, top, last, ref_lines)
            if prose:
                i, parent = prose
                require(i in events and events[i][0] == parent, 'prose_split_parent_mismatch')
                events[i+1] = (parent + (1,), '', 'explicit')
                events[i+2] = (parent + (2,), '', 'explicit')
                missing_ok = True
            add_reviewed_markers(path, events, candidates, forced)
            events = dict(sorted(events.items()))
            preamble_end = min(events, default=last)
            resolved_events = dict(events)
            parents, meta = make_nodes(events, first)
            box_headings = []
            owners, material_lines = ownership(lines, first, last, events, titles, visible, blocks, owned, box_headings)
            if prose:
                owners[prose[0]+3] = qkey(prose[1])
            exceptions = construct_exceptions(path, row['source_sha256'])
            unresolved = unresolved_enumerators(visible, top, material_lines, resolved_events, exceptions, raw_view)
            require(not unresolved, 'unresolved_top_level_list', unresolved)
            eligible = top - material_lines - {i for a,b in blocks.items() for i in range(a,b)}
            printed = scores(visible, eligible, first, preamble_end)
            require(len(printed) <= 1 and (not printed or Decimal(printed[0][1]) == total), 'printed_total_mismatch')
            printed_line = printed[0][0] if printed else None
            row['question_points_evidence'] = clipped(lines, printed_line, printed_line+1) if printed else None
            ranges = pack_ranges(lines, owners)
            stem = [dict(kind=k,span=ab) for k in ('wrapper','non_answer','shared') for ab in ranges.get(k,[])]
            row['stem_spans'] = sorted(stem,key=lambda v:v['span'])
            ids = {keys: row['question_id']+'#'+qkey(keys) for keys in meta}
            edges = dependencies(path, row['source_sha256'], raw_view, visible, owners, ids, events, lines, text)
            assets = external_includes(path, raw_view, lines, owners, resolve_asset)
            row['external_includes'] = assets
            tripwire(raw_view, visible, lines, events, titles, box_headings, assets,
                     exceptions, ref_lines)
            for keys, (marker, origin) in sorted(meta.items()):
                key = qkey(keys)
                group = keys in parents
                spans = ranges.get(key, [])
                own_lines = [i for i in range(first,last) if owners[i] == key and i in top and
                             not any(a <= i < b for a,b in blocks.items()) and i not in material_lines]
                hits = [(i,v) for i in own_lines for _,v in scores(visible, top, i, i+1)
                        if i != printed_line]
                require(len(hits) <= 1, 'ambiguous_node_points')
                value = point(total if origin == 'implicit' else hits[0][1] if hits else None)
                ctx = [dict(kind='shared',span=ab) for ab in ranges.get('shared',[])]
                if len(keys) == 2:
                    ctx += [dict(kind='ancestor',node_id=ids[keys[:1]],span=ab) for ab in ranges.get(qkey(keys[:1]),[])]
                demand = []
                for i in own_lines:
                    s = visible[i]
                    if i in events and events[i][0] == keys and marker:
                        s = heading_text(s.removeprefix(marker))
                    demand.append(SCORE.sub('',s))
                ds = normalize(' '.join(demand))
                require(group or bool(ds), 'empty_leaf_demand')
                demand_spans = [clipped(lines,i,i+1) for i in own_lines]
                combined_key = (path, row['source_sha256'], ids[keys], tuple(map(tuple, demand_spans)))
                require(group or count_demands(demand) < 2 or bool(COMBINED_DEMANDS.get(combined_key)),
                        'multiple_demands_in_leaf', demand_spans)
                deps = {d:set(e) for d,e in edges.get(keys, {}).items()}
                if len(keys) == 2:
                    for d,e in edges.get(keys[:1], {}).items():
                        deps.setdefault(d, set()).update(e)
                asset_refs = [a for a in assets if a['owner'] in {'shared', key, qkey(keys[:1])}]
                row['nodes'].append(dict(id=ids[keys],parent_id=ids.get(keys[:1]) if len(keys)==2 else None,
                    kind='group' if group else 'leaf',origin=origin,marker_raw=marker,owned_spans=spans,
                    context_refs=sorted(ctx,key=lambda v:v['span']),dependencies=sorted(deps),
                    dependency_evidence={d:[list(ab) for ab in sorted({(a,b) for a,b,_ in e})] for d,e in sorted(deps.items())},
                    dependency_kinds={d:('explicit' if any(k=='explicit' for _,_,k in e) else 'implicit_reviewed')
                                      for d,e in sorted(deps.items())},
                    asset_refs=asset_refs, points=value,
                    points_origin='question_total' if origin=='implicit' else 'printed' if hits else 'not_stated',
                    points_attribution_hint=('mixed_unallocated' if (path, row['source_sha256'], key) == MIXED_FIXTURE else None),
                    points_evidence=clipped(lines,hits[0][0],hits[0][0]+1) if hits else None,
                    demand_spans=demand_spans, demand_text_sha256=digest(ds.encode('utf-8')),
                    context_sha256=evidence_hash(text,sorted([v['span'] for v in ctx]+spans))))
            row['point_ledger'] = total_for(row['nodes'], total, missing_ok,
                                            [ids[(n,)] for n in UNSPLIT_GROUP_SCORES.get(path, ())])
            if row['point_ledger']['unknown_leaves']:
                row['status'] = 'partial_unknown'
            if previous is not None:
                old_nodes = {n['id']: n for n in previous['nodes']}
                new_nodes = {n['id']: n for n in row['nodes']}
                old_shapes = {n[0]: n for n in shape(previous)}
                new_shapes = {n[0]: n for n in shape(row)}
                row['prior_diff'] = dict(added=sorted(new_nodes.keys() - old_nodes.keys()),
                    removed=sorted(old_nodes.keys() - new_nodes.keys()),
                    changed=sorted(k for k in old_nodes.keys() & new_nodes.keys() if old_shapes[k] != new_shapes[k]))
                require(previous.get('question_id') == row['question_id'] and shape(previous) == shape(row), 'prior_node_map_changed')
            row['prior_pin'] = previous.get('source_commit') if previous else None
        validate_partition(text,[v['span'] for v in row['stem_spans']]+[s for n in row['nodes'] for s in n['owned_spans']])
    except Quarantine as e:
        row.update(status='quarantined',reason_codes=[e.args[0]],nodes=[],point_ledger=None,
                   stem_spans=[dict(kind='wrapper',span=[0,len(text)])] if text else [])
        if len(e.args) > 1:
            row['unrecognized_constructs'] = e.args[1]
        if previous is not None:
            row['prior_pin'] = previous.get('source_commit')
    row['segmentation_sha256'] = output_hash(row)
    return row


def effective_input(text, node):
    return ''.join(text[a:b] for a,b in sorted(node['owned_spans']+[v['span'] for v in node['context_refs']]))


def git(repo, *args):
    return subprocess.check_output(['git','-C',str(repo),*args])


def pinned_tree(repo, pin):
    require(bool(re.fullmatch(r'[0-9a-f]{40}', pin)), 'invalid_source_pin')
    tree = {}
    for item in git(repo, 'ls-tree', '-rz', pin).split(b'\0'):
        if not item:
            continue
        meta, path = item.split(b'\t', 1)
        mode, kind, oid = meta.decode('ascii').split()
        if mode in ('100644', '100755') and kind == 'blob':
            tree[path.decode('utf-8')] = oid
    return tree


# PIN roots the segmenter reads: the three subjects' .tex files and figures.
SOURCE_ROOTS = ('appraisal_practice', 'appraisal_theory', 'compensation_law')


def source_tree(repo):
    """{kapa_edu_2 path: blob OID} of PIN under SOURCE_ROOTS, read from a kapa_exam checkout.

    kapa_exam does not contain the legacy commit PIN. publishing/release_compat.py serves its
    view from second/ after proving that each root's tree OID at the checkout's HEAD equals
    the one recorded for PIN (Git OIDs are content hashes, so the bytes are PIN's).
    """
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from release_compat import ReleaseView
    blobs = ReleaseView(repo).snapshot(PIN, SOURCE_ROOTS).blobs
    return {path: oid.decode('ascii') for path, oid in blobs.items()}


def asset_resolver(repo, tree):
    cache = {}
    def resolve(path):
        if path not in tree:
            return None
        oid = tree[path]
        if oid not in cache:
            cache[oid] = digest(git(repo, 'cat-file', 'blob', oid))
        return cache[oid]
    return resolve


def inventory(repo):
    tree = source_tree(repo)
    paths = sorted(p for p in tree if PATH.fullmatch(p))
    resolve = asset_resolver(repo, tree)
    rows = [segment(p, git(repo, 'cat-file', 'blob', tree[p]), resolve_asset=resolve) for p in paths]
    by_round = Counter()
    counts, counts25 = Counter(), Counter()
    instructions = {}
    for row in rows:
        s,r,_ = PATH.fullmatch(row['source_path']).groups()
        if row['status']=='instructions':
            instructions[s,r] = row
        elif row['question_points'] is not None:
            by_round[s,r] += Decimal(row['question_points'])
        for n in row['nodes']:
            if n['kind']=='leaf':
                counts[n['origin']] += 1
                if int(r)>=25:
                    counts25[n['origin']] += 1
    subjects = ('appraisal_practice','appraisal_theory','compensation_law')
    expected = {(s,str(r)) for s in subjects for r in range(19,38)}
    require(len(paths)==286 and set(instructions)==set(by_round)==expected, 'corpus_inventory_mismatch')
    require(all(p==100 for p in by_round.values()), 'round_points_mismatch')
    for row in rows:
        if row['question_id']:
            instr = instructions[tuple(row['source_path'].split('/')[:2])]
            row['instructions_ref'] = {k:instr[k] for k in ('source_path','source_sha256')}
            row['segmentation_sha256'] = output_hash(row)
    return dict(source_commit=PIN,segmenter_version=VERSION,offset_unit='unicode_codepoint',rows=rows,
                leaf_origin_counts=dict(counts),leaf_origin_counts_25_37=dict(counts25),
                quarantine=[{k:r[k] for k in ('source_path','reason_codes','unrecognized_constructs') if k in r}
                            for r in rows if r['status']=='quarantined'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[3])
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    data = inventory(args.repo)
    with args.output.open('xb') as f:
        f.write(serialized(data))
    print(json.dumps({k:v for k,v in data.items() if k not in {'rows','quarantine'}},ensure_ascii=False))
    print(f"quarantined: {len(data['quarantine'])}")


if __name__ == '__main__':
    main()
