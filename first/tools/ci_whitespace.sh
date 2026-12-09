#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
# Only empty-tree fallback excludes verbatim sources; normal diffs check every path,
# except files the legacy migration preserved byte for byte (shared/tools/migration_exempt.py).
set -euo pipefail
base=${1:?whitespace base required}
if [ "$base" = "$(git rev-parse HEAD)" ]; then
  echo 'Whitespace check skipped: no new commits (rewind or unchanged HEAD).'
  exit 0
fi
empty=$(git hash-object -t tree /dev/null)
here=$(dirname "$0")
helper=$here/migration_exempt.py
[ -f "$helper" ] || helper=$here/../../shared/tools/migration_exempt.py
if [ "$base" = "$empty" ]; then
  set -- -- . ':(exclude)real_estate/30/34.tex' ':(exclude)real_estate/31/15.tex'
else
  set --
fi
if [ -f "$helper" ]; then
  python -I -B "$helper" check-whitespace "$base" "$@"
else
  git diff --check "$base" HEAD "$@"
fi
