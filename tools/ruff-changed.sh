#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
# Run from repository root, against the checked-out commit.
set -euo pipefail
base=$(git rev-parse --verify --end-of-options "${1:?provide a base commit}^{commit}")
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT

# Repository policy. Only tool sources and maintained publishing modules.
paths=(
  ':(glob)tools/*.py' ':(glob)first/tools/*.py' ':(glob)second/tools/*.py'
  ':(glob)first/tools/pipeline/*.py' ':(glob)second/tools/pipeline/*.py'
  ':(glob)shared/tools/pipeline/*.py' ':(glob)shared/tools/*.py' ':(glob)publishing/*.py'
  ':(glob)publishing/exam-topics/*.py' 'publishing/exam-topics/compensation-review/test_review.py'
  ':(glob)publishing/hf-exam/*.py' ':(glob)publishing/topic-stats/*.py'
  ':(glob)publishing/topic-stats/current-*/*.py'
)
git diff --no-renames --diff-filter=AMT --name-only -z "$base" HEAD -- "${paths[@]}" > "$tmp/files"
mapfile -d '' -t files < "$tmp/files"
if (( ! ${#files[@]} )); then
  echo 'No changed Python sources.'
  exit 0
fi
git --literal-pathspecs diff --quiet HEAD -- "${files[@]}" || { echo "Commit selected edits first."; exit 1; }
for file in "${files[@]}"; do
  [[ -f "$file" && ! -L "$file" ]] || exit 1
done

python -I -m venv "$tmp/env"
bin="$tmp/env/bin"
[[ -d "$bin" ]] || bin="$tmp/env/Scripts"
"$bin/python" -I -m pip --isolated install --disable-pip-version-check --only-binary=:all: --no-deps ruff==0.14.10
status=0
args=(--isolated --no-cache --target-version py312 -- "${files[@]}")
"$bin/ruff" check "${args[@]}" || status=1
"$bin/ruff" format --check "${args[@]}" || status=1
exit "$status"
