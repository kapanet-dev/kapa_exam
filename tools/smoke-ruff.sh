#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
# Run from the repository root. No changes to the caller's Git index.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp/tools" "$tmp/shared/provenance"
cp tools/ruff_all.py tools/ruff-all.sh "$tmp/tools/"
cd "$tmp"
git init -q
mkdir -p publishing/topic-stats/{out,release-v3} publishing/exam-topics/subq
for dir in publishing/topic-stats/{out,release-v3} publishing/exam-topics/subq; do
  echo 'bad =' >"$dir/excluded.py"
done
echo 'bad =' >original.py
git add original.py
printf '{"mapped":[{"new_path":"original.py","new_blob_oid":"%s"}]}' \
  "$(git rev-parse :original.py)" >shared/provenance/legacy-map.json
echo '{"files":[]}' >shared/provenance/publishing-origin.json
echo 'raise RuntimeError("never execute")' >'space name.py'
git add .
bash tools/ruff-all.sh
mkdir nested
echo 'import os' >original.py
echo 'import sys' >'nested/window app.pyw'
echo 'x:int' >nested/example.pyi
git add .
git -c user.name=fixture -c user.email=fixture@example.invalid commit -qm fixture
# The tree is clean. All three defects must still be found.
if bash tools/ruff-all.sh >result 2>&1; then exit 1; fi
cat result
grep -q F401 result
grep -Fq 'original.py:' result
grep -Fq 'window app.pyw:' result
grep -q 'Would reformat: .*example.pyi' result
echo 'Smoke tests passed.'
