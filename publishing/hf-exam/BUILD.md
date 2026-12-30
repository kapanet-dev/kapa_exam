<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# Build the KAPA exam dataset locally

> **비공식 프로젝트입니다.** 한국산업인력공단(Q-Net), 국토교통부, 한국감정평가사협회와 무관하며, 이들 기관의 승인·후원을 받지 않았습니다. 공식 정답·법령 해석·감정평가 결과를 보증하지 않으니 중요한 판단은 원문과 공식 자료로 확인하세요.
>
> *Unofficial project — not affiliated with or endorsed by HRDK (Q-Net), the Ministry of Land, Infrastructure and Transport (MOLIT), or the Korea Association of Property Appraisers.*

> **Security hold on the historical writer environment.** The commands below document the pinned build. Do not install the old writer or frozen v2/v3 environments for CI or routine processing. Use the [statistics checks](../topic-stats/README.md) with PyArrow 26.0.1 or later. A separate writer migration must compare the Parquet schemas, values, bytes, cards and provenance of both exams against reviewed references before publishing. Preserve historical hashes and record any approved byte changes in a new release.

Run from the root of a `kapa_exam` checkout in PowerShell with Git and Python 3.14 available. The builder reads the exam sources from `first/` and `second/` of one kapa_exam commit (`--exam-commit`, default `HEAD`) as Git objects, never from the working tree, and never fetches. The commands below build two fresh copies in a new scratch directory outside the checkout.

```powershell
$ErrorActionPreference = 'Stop'
$src = 'publishing/hf-exam'
$private = '<private exam-topics directory>'  # 2nd-exam round 19-24 labels; never inside the checkout
$scratch = Join-Path ([IO.Path]::GetTempPath()) ('exam-' + [guid]::NewGuid().ToString('N').Substring(0,8))
python -I -m venv "$scratch/venv"
if ($LASTEXITCODE) { throw 'venv creation failed' }
$python = "$scratch/venv/Scripts/python.exe"
$env:PIP_CONFIG_FILE = 'nul'
& $python -I -m pip --isolated install --disable-pip-version-check --no-cache-dir --index-url https://pypi.org/simple -r "$src/requirements.txt"
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
$release = 'v3'  # v3: reproduce the last published release; v2: the previous release; next: the next release citing kapa_exam
& $python -I -B "$src/build_exam.py" --release $release --private-labels $private --receipt "$scratch/receipt.json" --out-1st "$scratch/output/output-1st" --out-2nd "$scratch/output/output-2nd"
if ($LASTEXITCODE) { throw 'First build failed' }
& $python -I -B "$src/build_exam.py" --release $release --private-labels $private --out-1st "$scratch/repeat/output-1st" --out-2nd "$scratch/repeat/output-2nd"
if ($LASTEXITCODE) { throw 'Repeat build failed' }
$env:HF_HOME = "$scratch/hf"
$env:HF_HUB_OFFLINE = '1'
$env:HF_DATASETS_OFFLINE = '1'
& $python -I -B "$src/verify_exam.py" --release $release "$scratch/output" "$scratch/repeat"
if ($LASTEXITCODE) { throw 'Reproducibility or load check failed' }
$env:KAPA_EXAM_PRIVATE_LABELS = $private
& $python -I -B -m pytest -q -p no:cacheprovider --basetemp "$scratch/pytest" "$src/test_build_exam.py"
if ($LASTEXITCODE) { throw 'Tests failed' }
```

`--release` is required. `v3` and `v2` must reproduce their published files byte for byte and fail otherwise (see below); each always reads its pinned kapa_exam commit (`fdbc173` and `d055672`), so the checkout needs those commits in its history (full clone, not shallow). `next` builds the next release, whose cards and `provenance.json` cite `kapanet-dev/kapa_exam` at `--exam-commit` (default `HEAD`). Use new or empty directories for `--out-1st` and `--out-2nd`. The tests build `next` at `KAPA_EXAM_COMMIT` (default `HEAD`) and `v3` and `v2` at their pinned commits; to test another commit, set `KAPA_EXAM_COMMIT` before running pytest and pass the same value as `--exam-commit` with `--release next`. After checking or saving the results, remove this run's scratch directory with `Remove-Item -LiteralPath $scratch -Recurse -Force -Confirm:$false`. No command uploads data. Matching SHA-256s are expected for repeated builds on the same platform with the pinned PyArrow wheel.

## Upload and resume

Uploads go through the orchestrator's approval procedure only. `hf_exam_upload.py --repo <dataset> --source <build>/output-1st --parent <40-hex head> --message "<message>"` checks the build against its `provenance.json`; with `--upload` it creates one HF commit pinned to `--parent` and then verifies the remote LFS/Xet sha256 (or the bytes of small non-LFS files) against the local files. The token comes from `--token-file` or `HF_TOKEN` and is never printed.

Stopping and rerunning loses nothing. Rerun the same command with the same `--parent` and `--message`:

- Stopped before the commit landed: the dataset is unchanged, so the rerun uploads again (already uploaded LFS/Xet objects are deduplicated) and creates the commit once.
- Stopped after the commit landed (for example during verification): the rerun finds the head moved and reports `already landed` without committing again, but only if the head is exactly this upload: its parent is `--parent`, its title is `--message` with no description, its only author is the token's account, its file list is the parent's plus the uploaded files, each uploaded file matches the local size and SHA-256 (LFS/Xet metadata) or Git blob OID (non-LFS), and every other file is unchanged from the parent. This check reads file metadata only. The normal verification then runs against that head.
- Any other head (a foreign commit, another message or author, a later commit, a differing file) stops with `nothing uploaded`; inspect the dataset before choosing a new `--parent`.

`test_hf_exam_upload.py` covers these cases offline with a fake `HfApi`: `& $python -I -B -m pytest -q -p no:cacheprovider --basetemp "$scratch/pytest-upload" "$src/test_hf_exam_upload.py"`.

## Private inputs (2nd-exam rounds 19–24)

Only aggregates are published for 2nd-exam rounds 19–24, and this repository becomes public, so every file with a per-question ID or label for those rounds stays outside it: 135 files (all label stages and coverage files of those rounds, conflict-of-interest notes, and the whole draft.6 ledgers, coverage summaries and compare summary that contain such rows). They are pinned by SHA-256 in `shared/manifest.json` `publishing.private_inputs` (paths relative to the private exam-topics directory) and listed in `shared/provenance/publishing-origin.json` `withheld_private`.

- The builder needs the 18 final label shards among them, and only for the 2nd exam's `topic_stats_full`, its `stats/` report and charts, and its `provenance.json`. Pass `--private-labels DIR`; a missing file or a SHA-256 mismatch fails before anything is written. Without the option the build fails with a message; `--public-only` builds every other file (all of `output-1st`, and the 2nd exam's `original`, `taxonomy`, `topic_stats`, README) and withholds those three. Those files are byte-identical to the full build's.
- The pinned label-set digest still covers all shards: public shards by their bytes and private ones by their pinned SHA-256, so the public files are verified even without the private input.
- Tests that need the private files read `KAPA_EXAM_PRIVATE_LABELS` and are skipped without it. The label-pipeline CLIs (`finalize_labels.py`, `compare_labels.py`, `build_proposed_labels.py`) rewrite every round, so they refuse a root without the private files: run them on the private directory or on `publishing/private_inputs.py` `merged_root()`.
- `publishing/exam-topics/test_public_scope.py` checks that no tracked `publishing/` file has a round 19–24 question ID, per-round file or subject/round-keyed row for the 2nd exam. The frozen segmenter's `subq/` files keep those questions' segmentation structure (spans, points, node IDs) because it derives from the already-public `.tex` in `second/`; the test checks they carry no topic fields.

## Releases and release compatibility

The exam materials were moved from the former repositories kapa_edu_1 and kapa_edu_2, which have been removed; `shared/provenance/legacy-map.json` records the old-to-new path mapping. The approved label shards cite the old source commits as IDs (the superseded release v1 also cited them as source SHAs): `kapa_edu_1` `b82ed982e5dc6f01a3bd65553846e4bd5516e329` (original), `kapa_edu_1` `21b6e8fe310c6e997053eafcb4530469edaa7d62` (revised ledgers) and `kapa_edu_2` `1cdd53d0fc4b5f3c7b8c156c1c54dcaf895ce5cd`. The input is always the kapa_exam commit plus the path; nothing reads or links the old repositories.

- **`--release v3`** (last published release: HF `kapa-exam-1st` `491779036a96755e532bc79ce7b72263db93cf8d`, `kapa-exam-2nd` `6bc2f1b5353e09b7096c30261b9db53a95cbad41`, uploaded 2026-12-14 UTC). It is the `next` build of kapa_exam `fdbc173042c1b728985cd1308f797cc72d099a04`, frozen like `v2` below: the builder reads only that commit (`--exam-commit` may be omitted; any other commit fails), takes the cards from `release-v3/` (SHA-256 pinned byte copies of `dataset_card_{1,2}.md` at that commit, filled with `{{source_sha}}` and `{{size_category}}` as `next` does) and the statistics from `publishing/topic-stats/release-v3/` (SHA-256 pinned byte copies of `topic-stats/out/`, including the reviewed `*-topic-matrix.csv` files the published provenance pins cite, and of `build_stats.py`/`requirements.txt` at that commit), and writes the same `provenance.json` fields as `next`. Every output file must match the published SHA-256 recorded in `shared/provenance/release-v3.json` (SHA-256 pinned in the builder, together with the commit), or the build fails; `--public-only` output is checked the same way. The record lists every file of both HF commits (SHA-256, size, LFS sha256 or Git blob OID, compared with the anonymous file metadata of the exact revisions); against the parent commits (v2) only `README.md`, `provenance.json` and the regenerated `stats/` files (대분류 2단 행렬) changed, and `data/` and `.gitattributes` are the same bytes. Later regenerations of `topic-stats/out/` for `next` therefore do not affect `v3`.
- **`--release v2`** (previous release: HF `kapa-exam-1st` `b07e9da9a21aa7cfddb416a5dee0cf9d23204407`, `kapa-exam-2nd` `3e4fec0e40d56269a384dbb929b12cbb23e36379`, uploaded 2026-12-10 UTC). It is the `next` build of kapa_exam `d055672ebb9582580cc28af23f53bfb34d17449b`, frozen: the builder reads only that commit (`--exam-commit` may be omitted; any other commit fails), takes the cards from `release-v2/` (SHA-256 pinned byte copies of `dataset_card_{1,2}.md` at that commit) and writes the same `provenance.json` fields as `next`. After writing, every output file must match the published SHA-256 recorded in `shared/provenance/release-v2.json` (itself SHA-256 pinned in the builder, together with the commit), or the build fails. With `--public-only` the produced files are checked the same way. This gate is offline. The record lists every file of both HF commits (SHA-256, size, LFS sha256 or Git blob OID checked when it was made); against the parent commits (v1) only `README.md` and `provenance.json` changed.
- **`--release next`** (next upload). The cards (`dataset_card_1.md`, `dataset_card_2.md`) link `kapanet-dev/kapa_exam@<kapa_exam commit>` with `first/` or `second/` paths and the legacy map. The builder fills `{{source_sha}}` with that commit and `{{size_category}}` (YAML `size_categories`) from the `original` row count; the HF dataset commit is created at upload, so the cards keep `<HF_COMMIT_SHA>` for readers to fill in. `provenance.json` has `source_shas: {"kapa_exam": <commit>}`, `source_paths`, `revised_source_sha` (1st exam, the same commit), `legacy_source_shas` (the old pin IDs the label shards cite) and `legacy_map`. The first-exam question tables add difficulty and a separate evaluation_history config. Statistics and second-exam data retain the frozen scope.
- **Superseded v1** (HF `ffa4df8c`/`60dca412`, cards linking the removed kapa_edu_1/kapa_edu_2 repositories). The builder no longer reproduces it; its published SHA-256s stay recorded in the frozen `shared/provenance/gate3.json`.

After uploading a `next` build, freeze it the same way: add `release-v<N>/` byte copies of the templates at the built commit, a `shared/provenance/release-v<N>.json` record of every file of the uploaded HF commits (read anonymously at the exact revisions), pin the commit, card and record SHA-256s in `build_exam.py`, keep the previous release modes while they still reproduce (retire one together with its frozen cards when it no longer does, keeping its provenance record), and confirm `--release v<N>` reproduces the upload byte for byte.

`publishing/release_compat.py` proves before reading that the new-layout bytes are the pinned blobs:

1. **Subtree OIDs.** For each listed root, `<kapa_exam commit>:first/<root>` (or `second/<root>`) must be the same Git object as `<release pin>:<root>` recorded in `RELEASES`. Git tree and blob OIDs hash names, modes and bytes, so equal OIDs mean identical subtrees. `revised/` is only path-listed (its ledgers changed between b82ed98 and 21b6e8fe, and `first/revised/README.md` was edited in gate 2): its sorted path list must match, and no blob under it may be read unless it lies under a proven `revised/<subject>` subtree.
2. **legacy-map rows.** Every blob read must have a `shared/provenance/legacy-map.json` row of the same commit with `old_path` = the release path, `new_path` = prefix + path, `old_commit` = the map's source commit, no `intentional_change`, and `old_blob_oid == new_blob_oid ==` the blob read.
3. **Bridge.** The legacy map's source commits are 21b6e8fe (kapa_edu_1) and 994132808b383aa49bf025999a6955918c108722 (kapa_edu_2). That the recorded OIDs and listings hold at both the release pin and the bridge commit was verified from the old repositories at migration gate 3 (`shared/provenance/GATE3.md`); the recorded constants make the proof offline. `python -I -B publishing/release_compat.py` runs the proof at a kapa_exam commit. The optional `--old kapa_edu_1=PATH --old kapa_edu_2=PATH` audit re-derives the constants from a local full-history backup (read-only); the old GitHub repositories no longer exist and CI does not need it.

`--receipt FILE` records the release mode, the kapa_exam commit, the proofs, the legacy-map SHA-256 and the output hashes outside the dataset directories. New provenance fields, IDs or configs belong to `--release next`, never to a frozen release (`v3`, `v2`).

For `next`, the receipt's `revised_source_sha` is the actual kapa_exam input commit, as in the first-exam dataset provenance. The receipt keeps the historical pin in `legacy_revised_source_sha`. The #89 proof admits the exact replacement civil law subtree only after verifying a single regular-file change against the historical tree and checking the old blob against the legacy map. The receipt records both trees and both blobs. The corrected ledger can enter the first-exam question and evaluation tables only in a `--local-only` build.

## Reviewed topics (L4)

Keep `publishing/exam-topics` alongside this directory. Before reading the exam snapshots, the build checks the pinned SHA-256s of taxonomy 0.1.1, its acceptance sidecar, and the accepted 0.1.1 overlay. It pins the complete 0.1.0 final-label shard set by hashing a compact sorted JSON object mapping each POSIX path relative to `exam-topics` to the shard's raw SHA-256. Shards must cite the original-question source commits. The first-exam ledger pin may differ only after every exported question's raw TeX bytes, including printed-number metadata, are checked identical against the label-source commit; a missing or changed file fails the build. The acceptance sidecar is authoritative; the immutable taxonomy JSON retains its draft metadata. The 0.1.1 overlay resolves six pending rows and supersedes `appraisal_law/29/32`. An exported question must match an accepted primary by `(round, subject, question_no)` plus its original printed number. Only active leaves from that subject may be primary or secondary labels. English is out of scope; if present, its four topic fields are null. The current 25–37 export contains no English questions.

Each dataset has the shared 405-leaf `taxonomy` config and two stats configs. `topic_stats` counts original questions only in rounds 25–37. `topic_stats_full` counts the accepted labels for all reviewed rounds (19–37), including aggregates for questions not exported in `original` or `revised`. Counts use only primary IDs; area totals have a null `leaf`; all shares are within one subject and round. Filter by level before summing. For exam 2 and frozen releases, rounds 19–24 remain aggregate-only.

For an update, review any changes to `first/tools/revised_build.py`, add the new pin and its proven subtree OIDs to `publishing/release_compat.py`, and freeze the SHAs in `build_exam.py` and the tests before regenerating. Approved label shards must match the original-question source pins; never change their metadata or refresh digests to bypass a mismatch. The independent first-exam revised ledger pin is recorded separately in provenance. Update the pinned-ledger and topic fixture counts when the corresponding accepted inputs change.
## Reviewed topic statistics (N2d)

Keep `topic-stats` beside this directory. The build verifies the frozen SHA-256 of the reviewed combined report, all 16 SVGs, `build_stats.py`, and its requirements before writing statistics. It copies only the matching exam SVGs and extracts the shared caveats/method and that exam’s report section. Provenance records source, generator and output hashes. `build_stats.py` is itself hash-pinned, so regenerate statistics with `publishing/topic-stats/build_stats.py --source <build directory> --out <new directory>` and compare against `publishing/topic-stats/out/` (`--release v2` instead uses the frozen generator and outputs in `publishing/topic-stats/release-v2/`, which reproduce the published v2 statistics; `--release next` uses the 대분류-grouped matrix, and `--release v3` uses the frozen generator and outputs in `publishing/topic-stats/release-v3/`. The `*-topic-matrix.csv` files are pinned reviewed outputs that are not copied into the HF repositories). The dataset cards summarize the reviewed report; when updating, independently review new statistics and refresh pins and card summaries together, never merely replace hashes to bypass a mismatch. No upload is performed.

## 1차 next 로컬 검토

기본 next는 공개 제25~37회 2,520문항입니다. 빌드와 검증 양쪽에 --local-only를 추가한 경우에만 제19~37회 영어 제외 3,480문항을 original, revised, evaluation_history에 각각 한 번씩 수록합니다. 제19~24회 재배포 허락이 확인되지 않아 확장 결과는 로컬 검토 전용입니다. provenance.json의 local_only 표시와 3,480건 범위를 업로드 도구가 거부합니다. 공개 업로드하지 마세요. 2차와 동결판 v2·v3의 범위 및 스키마는 유지합니다. 비공개 입력 없이 검증할 때는 두 빌드에 --public-only를 사용하고 검증기에도 --release next --public-only를 지정합니다.

전체 Git 이력이 필요합니다. 원문은 tools/first_difficulty.py의 original_scores로 별도 평가합니다. 대장과 CSV는 지정 커밋의 첫 부모 이력에서 평가표 도입(090b2a3) 이후의 변경을 순서대로 읽습니다. 같은 판도 점수나 근거가 달라지면 기록을 추가합니다. 최초 932건 형식에만 대장의 승인 상태로 조판 여부를 복원합니다. 새 판은 대장·TeX·평가표를 함께 갱신하고 tools/first_difficulty.py로 재검사하세요.

legacy-revisions.jsonl은 구 1차 저장소 21b6e8fe310c6e997053eafcb4530469edaa7d62의 첫 부모 이력에서 revised/**/*.yaml 변경을 오래된 순으로 추출하고 문항별 마지막 판을 제외한 235판입니다. id, 구 커밋, 원 대장 전체를 저장합니다. 해시와 연속 판번호를 검사합니다. 이 판들은 모두 원문 유지 판정이며 당시 난이도 자료가 없어 원문 일치를 확인하고 현 규칙으로 소급 평가합니다. 당시 조판 가능 여부는 null입니다. 현재 대장 932판과 합쳐 총 1,167판입니다. 데이터셋 카드에서 필드 의미를 확인하세요.
