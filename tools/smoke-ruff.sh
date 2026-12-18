# SPDX-License-Identifier: AGPL-3.0-only
# Local smoke test. Uses temporary history, never the caller's index.
set -euo pipefail
script="$PWD/tools/ruff-changed.sh"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
git init -q
commit() {
  git add .
  git -c user.name=fixture -c user.email=fixture@example.invalid commit -qm fixture
}
mkdir -p tools first/tools/pipeline publishing/{exam-topics/subq,topic-stats/release-v3} second/docs
echo 'bad =' > tools/deleted.py
echo 'bad =' > tools/unchanged.py
commit
git rm -q tools/deleted.py
for dir in publishing/exam-topics/subq publishing/topic-stats/release-v3 second/docs; do
  echo 'bad =' > "$dir/generated.py"
done
commit
bash "$script" HEAD^ | grep -F 'No changed Python sources.'
echo 'raise RuntimeError("never execute")' > 'tools/space name.py'
commit
bash "$script" HEAD^
echo 'import os' > 'tools/space name.py'
echo 'x=1' > first/tools/pipeline/example.py
commit
if bash "$script" HEAD^ > result 2>&1; then exit 1; fi
cat result
grep -q F401 result
grep -q 'Would reformat: .*example.py' result
echo 'Smoke tests passed.'
