#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
python -I -m venv "$tmp/env"
bin="$tmp/env/bin"
[[ -d "$bin" ]] || bin="$tmp/env/Scripts"
"$bin/python" -I -m pip --isolated install --disable-pip-version-check --only-binary=:all: --no-deps ruff==0.14.10
export RAYON_NUM_THREADS=1
python -I -B tools/ruff_all.py "$bin/ruff"
