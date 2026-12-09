# SPDX-License-Identifier: AGPL-3.0-only
"""Gate 1 verifier: legacy repo paths <-> kapa_exam paths, byte for byte.

Reads Git objects only (never working-tree files), so line-ending filters cannot hide
differences. Standard library only; run with ``python -I -B``.

  python -I -B shared/tools/verify_legacy_map.py --new-only
      Offline check of the new side (used in CI): every mapped new path holds the
      recorded blob OID and SHA-256, every other tracked file is a declared new file,
      and shared/manifest.json hashes match the tree. It cannot detect a mapped file
      edited together with its map row; the full check below must be run and recorded
      (shared/provenance/) at the final branch head before merge.

  python -I -B shared/tools/verify_legacy_map.py --old kapa_edu_1=PATH --old kapa_edu_2=PATH
      Full check: additionally reads each old repo at the recorded commit and checks that
      every old path is mapped (identical bytes) or dropped with a reason, with nothing
      unmapped and no rows for paths that do not exist. Without --old, sibling checkouts
      ../<repo> next to the repository root are used.

Mapped rows are byte-identical (old blob == new blob) unless the row carries
``intentional_change`` (a reason): gate 1 allows recorded, intentional changes to tool
code and tool documentation only (``first|second|shared/tools/**`` and ``*.md`` outside
question round directories), never to question sources, figures, answers or ledgers.

Exit status is non-zero on any discrepancy.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

MAP_PATH = 'shared/provenance/legacy-map.json'
MANIFEST_PATH = 'shared/manifest.json'
HEX40 = re.compile(r'[0-9a-f]{40}\Z')
HEX64 = re.compile(r'[0-9a-f]{64}\Z')
ROW_FIELDS = ('old_repo', 'old_commit', 'old_path', 'old_blob_oid', 'old_bytes_sha256',
              'new_path', 'new_blob_oid', 'new_bytes_sha256')
DROP_FIELDS = ('old_repo', 'old_commit', 'old_path', 'old_blob_oid', 'old_bytes_sha256', 'reason')
# Categories of files that exist only in the new repository.
NEW_RULES = {
    'base': None,  # existed at target.base_commit (scaffold; may be edited to merge policy)
    'manifest': lambda p: p == MANIFEST_PATH,
    'provenance': lambda p: p.startswith('shared/provenance/') or p == 'shared/tools/verify_legacy_map.py',
    'readme': lambda p: PurePosixPath(p).name == 'README.md',
    'skill-entry': lambda p: re.fullmatch(r'skills/[a-z0-9-]+/SKILL\.md', p) is not None,
    'changes': lambda p: re.fullmatch(r'changes/[a-z0-9][a-z0-9._-]{0,79}\.md', p) is not None,
    # Gate 2 layout adapters: exam shims for byte-unchanged shared tools and the shared adapter.
    'adapter': lambda p: re.fullmatch(
        r'(?:(?:first|second)/tools/(?:build|optimize_figures|ci_layout_check|ci_tests_supervise)'
        r'|shared/tools/(?:exam_layout|build_exam|test_exam_layout))\.py', p) is not None,
}


def intentional_change_allowed(path):
    """Tool code/tests and tool documentation only; never exam sources, answers or ledgers."""
    if re.fullmatch(r'(?:first|second|shared)/tools/.+', path):
        return True
    return (path.endswith('.md') and not re.fullmatch(r'(?:first|second)/[^/]+/[0-9]+/.+', path)
            and not re.fullmatch(r'first/revised/[^/]+/.+', path))


class Repo:
    def __init__(self, path):
        self.path = Path(path)

    def git(self, *args, data=None, check=True):
        result = subprocess.run(['git', '-C', str(self.path), *args], input=data,
                                capture_output=True, check=False)
        if check and result.returncode:
            raise RuntimeError(f'git {" ".join(args)} failed in {self.path}: '
                               + result.stderr.decode('utf-8', 'replace').strip())
        return result

    def has(self, spec):
        return self.git('cat-file', '-e', spec, check=False).returncode == 0

    def tree(self, rev):
        """Return {path: (mode, type, oid)} for every entry of rev, recursively."""
        out = self.git('ls-tree', '-r', '-z', '--full-tree', rev).stdout
        entries = {}
        for item in filter(None, out.split(b'\0')):
            meta, name = item.split(b'\t', 1)
            mode, kind, oid = meta.decode('ascii').split()
            entries[name.decode('utf-8')] = (mode, kind, oid)
        return entries

    def blob(self, spec):
        return self.git('cat-file', 'blob', spec).stdout

    def sha256(self, oids):
        """Return {oid: sha256 hex} for blob OIDs, streamed through one cat-file process."""
        result, oids = {}, sorted(set(oids))
        if not oids:
            return result
        proc = subprocess.Popen(['git', '-C', str(self.path), 'cat-file', '--batch'],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            for oid in oids:
                proc.stdin.write(oid.encode('ascii') + b'\n')
                proc.stdin.flush()
                header = proc.stdout.readline().split()
                if len(header) != 3 or header[1] != b'blob':
                    raise RuntimeError(f'{self.path}: object {oid} is not a readable blob')
                size, digest = int(header[2]), hashlib.sha256()
                while size:
                    chunk = proc.stdout.read(min(size, 1 << 20))
                    if not chunk:
                        raise RuntimeError(f'{self.path}: short read for {oid}')
                    digest.update(chunk)
                    size -= len(chunk)
                proc.stdout.read(1)
                result[oid] = digest.hexdigest()
        finally:
            proc.stdin.close()
            proc.wait()
        return result


def check_fields(row, fields, label, errors):
    missing = [f for f in fields if not isinstance(row.get(f), str) or not row.get(f)]
    if missing:
        errors.append(f'{label}: missing fields {missing}')
        return False
    for key in ('old_commit', 'old_blob_oid', 'new_blob_oid'):
        if key in fields and not HEX40.match(row[key]):
            errors.append(f'{label}: {key} is not a full SHA-1')
            return False
    for key in ('old_bytes_sha256', 'new_bytes_sha256'):
        if key in fields and not HEX64.match(row[key]):
            errors.append(f'{label}: {key} is not a SHA-256 hex digest')
            return False
    return True


def verify(root, rev, olds, new_only):
    errors, notes = [], []
    new = Repo(root)
    data = json.loads(new.blob(f'{rev}:{MAP_PATH}'))
    manifest = json.loads(new.blob(f'{rev}:{MANIFEST_PATH}'))
    tree = new.tree(rev)
    sources = {s['repo']: s['commit'] for s in data['sources']}
    mapped, dropped, declared = data['mapped'], data['dropped'], data['declared_new']

    # --- new side -----------------------------------------------------------------
    targets = {}
    changed = 0
    for i, row in enumerate(mapped):
        label = f'mapped[{i}] {row.get("old_repo")}:{row.get("old_path")}'
        if not check_fields(row, ROW_FIELDS, label, errors):
            continue
        if sources.get(row['old_repo']) != row['old_commit']:
            errors.append(f'{label}: old_commit differs from sources entry')
        identical = (row['old_blob_oid'] == row['new_blob_oid']
                     and row['old_bytes_sha256'] == row['new_bytes_sha256'])
        change = row.get('intentional_change')
        if change is not None:
            if not isinstance(change, str) or not change.strip():
                errors.append(f'{label}: intentional_change needs a reason')
            elif identical:
                errors.append(f'{label}: intentional_change recorded but bytes are identical')
            elif not intentional_change_allowed(row['new_path']):
                errors.append(f'{label}: intentional change not allowed for {row["new_path"]}')
            changed += 1
        elif not identical:
            errors.append(f'{label}: old and new blob/hash differ (bytes not identical)')
        prior = targets.setdefault(row['new_path'], row)
        if prior['new_blob_oid'] != row['new_blob_oid']:
            errors.append(f'{label}: new_path {row["new_path"]} has conflicting blobs')
    new_paths = {}
    for i, item in enumerate(declared):
        path, category = item.get('path'), item.get('category')
        if not path or not item.get('reason') or category not in NEW_RULES:
            errors.append(f'declared_new[{i}]: needs path, reason and a known category')
            continue
        if path in new_paths or path in targets:
            errors.append(f'declared_new {path}: duplicated or also mapped')
        new_paths[path] = category
        rule = NEW_RULES[category]
        if rule is not None and not rule(path):
            errors.append(f'declared_new {path}: path not allowed for category {category}')
    base = data['target']['base_commit']
    base_tree = new.tree(base) if new.has(f'{base}^{{commit}}') else None
    if base_tree is None:
        message = f'base commit {base} not available; base-category paths not checked'
        (notes if new_only else errors).append(message)
    for path, category in new_paths.items():
        if category == 'base' and base_tree is not None and path not in base_tree:
            errors.append(f'declared_new {path}: category base but absent at {base}')

    for path, (mode, kind, _) in tree.items():
        if kind != 'blob' or mode not in ('100644', '100755'):
            errors.append(f'{path}: unexpected tree entry {mode} {kind}')
    tracked = set(tree)
    for path in sorted(tracked - set(targets) - set(new_paths)):
        errors.append(f'{path}: new file is neither mapped nor declared new')
    for path in sorted((set(targets) | set(new_paths)) - tracked):
        errors.append(f'{path}: listed in legacy map but not in {rev}')
    present = {p: r for p, r in targets.items() if p in tree}
    hashes = new.sha256(tree[p][2] for p in present)
    for path, row in present.items():
        oid = tree[path][2]
        if oid != row['new_blob_oid']:
            errors.append(f'{path}: blob {oid} != recorded {row["new_blob_oid"]}')
        elif hashes[oid] != row['new_bytes_sha256']:
            errors.append(f'{path}: SHA-256 differs from recorded value')

    # --- shared manifest ------------------------------------------------------------
    entries = [manifest['builder'], manifest['style'], *manifest['tools']]
    m_hashes = new.sha256(tree[e['path']][2] for e in entries if e['path'] in tree)
    for entry in entries:
        path = entry['path']
        if path not in tree:
            errors.append(f'manifest {path}: not in {rev}')
            continue
        oid = tree[path][2]
        if oid != entry['blob_oid'] or m_hashes[oid] != entry['sha256']:
            errors.append(f'manifest {path}: blob OID or SHA-256 differs from {MANIFEST_PATH}')
    m_inputs = {i['repo'].split('/')[-1]: i['commit'] for i in manifest['inputs']}
    if m_inputs != sources:
        errors.append('manifest inputs differ from legacy-map sources')

    # --- old side -------------------------------------------------------------------
    old_checked = 0
    rows_by_repo = {}
    for kind, rows in (('mapped', mapped), ('dropped', dropped)):
        for i, row in enumerate(rows):
            if kind == 'dropped' and not check_fields(row, DROP_FIELDS, f'dropped[{i}]', errors):
                continue
            if kind == 'dropped' and sources.get(row['old_repo']) != row['old_commit']:
                errors.append(f'dropped[{i}]: old_commit differs from sources entry')
            rows_by_repo.setdefault(row.get('old_repo'), []).append((kind, row))
    for name, commit in sources.items():
        rows = rows_by_repo.get(name, [])
        kinds = {}
        for kind, row in rows:
            kinds.setdefault(row['old_path'], set()).add(kind)
        for path, ks in kinds.items():
            if ks == {'mapped', 'dropped'}:
                errors.append(f'{name}:{path}: both mapped and dropped')
        if new_only:
            continue
        location = olds.get(name) or root.parent / name
        old = Repo(location)
        if not old.has(f'{commit}^{{commit}}'):
            errors.append(f'{name}: commit {commit} not found in {location}')
            continue
        old_tree = old.tree(commit)
        old_hashes = old.sha256(oid for _, _, oid in old_tree.values())
        for path in sorted(set(old_tree) - set(kinds)):
            errors.append(f'{name}:{path}: old path is unmapped (neither mapped nor dropped)')
        for kind, row in rows:
            path = row['old_path']
            if path not in old_tree:
                errors.append(f'{name}:{path}: {kind} row for a path absent at {commit}')
                continue
            mode, _, oid = old_tree[path]
            if oid != row['old_blob_oid']:
                errors.append(f'{name}:{path}: old blob {oid} != recorded {row["old_blob_oid"]}')
            elif old_hashes[oid] != row['old_bytes_sha256']:
                errors.append(f'{name}:{path}: old SHA-256 differs from recorded value')
            if kind == 'mapped' and row['new_path'] in tree and tree[row['new_path']][0] != mode:
                errors.append(f'{name}:{path}: file mode {mode} changed at {row["new_path"]}')
        old_checked += len(old_tree)

    summary = {
        'mapped_rows': len(mapped), 'mapped_new_paths': len(targets), 'intentional_changes': changed,
        'dropped': len(dropped),
        'declared_new': len(new_paths), 'tracked': len(tracked), 'manifest_entries': len(entries),
        'old_paths_checked': old_checked, 'mode': 'new-only' if new_only else 'full',
    }
    return errors, notes, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--rev', default='HEAD', help='new-repository revision to check')
    parser.add_argument('--new-only', action='store_true', help='skip old repositories (offline CI)')
    parser.add_argument('--old', action='append', default=[], metavar='NAME=PATH',
                        help='old repository checkout, e.g. kapa_edu_1=../kapa_edu_1')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    olds = {}
    for item in args.old:
        name, sep, path = item.partition('=')
        if not sep or not name or not path:
            parser.error(f'--old expects NAME=PATH, got {item!r}')
        olds[name] = Path(path)
    try:
        errors, notes, summary = verify(root, args.rev, olds, args.new_only)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        print(f'legacy map error: {exc}', file=sys.stderr)
        return 1
    for note in notes:
        print(f'note: {note}')
    for error in errors[:200]:
        print(f'ERROR {error}', file=sys.stderr)
    if len(errors) > 200:
        print(f'... {len(errors) - 200} more errors', file=sys.stderr)
    print('legacy map: ' + ', '.join(f'{k}={v}' for k, v in summary.items()))
    print('FAILED' if errors else 'OK')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
