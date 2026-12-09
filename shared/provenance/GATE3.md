<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# 이행 2단계 관문 3 — HF 출력 동일성

`_orchestrator/ARCH-MIGRATION.md` §1 2단계 관문 3과 §5 개정(우선)의 기록입니다. 기계 판독용 결과는 [gate3.json](gate3.json)입니다. **결과: 통과(FAIL 0).**

## 무엇을 비교했나

- 새 생산기: kapa_exam `af60fd7adccf1058e39a9af8264f308765600cb8`(`migrate/step2-publishing`)의 `publishing/hf-exam/build_exam.py`, release-compatibility 모드. 원문은 같은 커밋의 `first/`·`second/`에서만 읽습니다. 같은 커밋을 별도 worktree로 풀어 비공개 입력(`--private-labels`, 아래)을 주고 두 번 빌드했습니다(`output`, `repeat`).
- 공개판: HF `kapanet-dev/kapa-exam-1st` `ffa4df8cf4dcc317d017dee183c29537e04cb710`, `kapanet-dev/kapa-exam-2nd` `60dca412fc71f012335c6421f3daafe650e9ce55`. 익명(토큰 없음)으로 그 리비전의 모든 파일을 받아 SHA-256을 쟀고, LFS/Xet 메타데이터 sha256과도 일치했습니다.
- 구 생산기: 이동 전 `_orchestrator/hf-exam/build_exam.py`(publishing 사본과 바이트 동일)를 구 클론 `kapa_edu_1`·`kapa_edu_2`에서 실행했습니다(읽기 전용).
- 통계: 이동한 `publishing/topic-stats/build_stats.py`(HF provenance에 해시 고정)로 새 빌드에서 SVG 16개·REPORT.md를 다시 만들어 검토 고정본 `publishing/topic-stats/out/`과 비교했습니다.
- 툴체인: Python 3.14.5, datasets==4.8.2, huggingface_hub==1.33.0, numpy==2.5.5, pandas==3.1.2, pyarrow==24.0.0, pytest==9.0.3, PyYAML==6.0.3, Windows 11.

## 파일별 결과

공개판 = 새 빌드 = 반복 빌드 = 구 생산기이면 SAME입니다. SVG는 재생성 통계·고정본 `out/`도 같아야 SAME입니다.

| 데이터셋 | 파일 | 공개판 SHA-256 | 결과 |
|---|---|---|---|
| kapa-exam-1st | `.gitattributes` | `9e75dd981de037ec3769f24f790e126bc5a160b6871f510214e68dc70649aeeb` | 빌더 출력 아님(아래) |
| kapa-exam-1st | `README.md` | `d5131666323d980f350e0e2a241f3e6b8d2a1684b78ad857dcc992ec22b3b780` | SAME |
| kapa-exam-1st | `data/original/train.parquet` | `a2bb8116d1138e3b916d14b289328a41ab44154486d14d7b82f3c908065b4d64` | SAME |
| kapa-exam-1st | `data/revised/train.parquet` | `1a48e17e010ed62f42243245cc19d632c90c76b51d3ac40fc88bf456464ddd2a` | SAME |
| kapa-exam-1st | `data/taxonomy/train.parquet` | `38cb16161889f7f37a09efa517ee292cfe4711bb1db53c87f09c56f3c6dad615` | SAME |
| kapa-exam-1st | `data/topic_stats/train.parquet` | `53ed4260c5061fe92b25ef52791f6ce05edb4f8eb3e3195cade898aa671bc44d` | SAME |
| kapa-exam-1st | `data/topic_stats_full/train.parquet` | `4d7e70ac6338971ac7d341766f834ff7fe2708194ae44f86e549bb1d77ffc76b` | SAME |
| kapa-exam-1st | `provenance.json` | `f1010d4d9bd3ffce049198bd791f782bc90575c0786c7fe7174131d28bc53c5b` | SAME |
| kapa-exam-1st | `stats/1-accounting-areas.svg` | `22f055ca4bed2b7708b1ac9350b9bb85039bb38a30ecb8f03fbc2a53224482a4` | SAME |
| kapa-exam-1st | `stats/1-accounting-heatmap.svg` | `aa57c7dcd50f1aa4a28db36b462c603c7a8f202cb7f73ca41258c580bd220669` | SAME |
| kapa-exam-1st | `stats/1-appraisal_law-areas.svg` | `ea731218b5fd99c6008c8e8d84bb87f4872256f205bc6f6972a593ff5558f30f` | SAME |
| kapa-exam-1st | `stats/1-appraisal_law-heatmap.svg` | `25873b42bf9d41961c555b25b67daa519014e12cac48fc44ca214653e20856dc` | SAME |
| kapa-exam-1st | `stats/1-civil_law-areas.svg` | `4a0b08bc155babe3785fc391aa30f09cb826646caba7356ed7f59460ae61e900` | SAME |
| kapa-exam-1st | `stats/1-civil_law-heatmap.svg` | `a260c1938540581f2b649e8129c4d55b88fdb2d793f132d1ac8c2deca1533a70` | SAME |
| kapa-exam-1st | `stats/1-economics-areas.svg` | `8cbc221ff617085d45fbb1ff66187d58a8b843bfc58d7e62b6b940a44d907bc5` | SAME |
| kapa-exam-1st | `stats/1-economics-heatmap.svg` | `a20c779fd2d9657adf30c184061a551ce24c2b13b0cc8530050d69c1e982db73` | SAME |
| kapa-exam-1st | `stats/1-real_estate-areas.svg` | `587deaa3277e50f550e1aabe3563cfb85696921bf0b2f9add0d46a124337ac09` | SAME |
| kapa-exam-1st | `stats/1-real_estate-heatmap.svg` | `d19a3bb6d083a4cb0103ecc59c39cc72b14b8fcd4abf8ec1993c0a801944be1f` | SAME |
| kapa-exam-1st | `stats/REPORT.md` | `19dd5eb57ab602f99516bc16f129fd775da387f2cc99b0d294115866cd90ef54` | SAME |
| kapa-exam-2nd | `.gitattributes` | `9e75dd981de037ec3769f24f790e126bc5a160b6871f510214e68dc70649aeeb` | 빌더 출력 아님(아래) |
| kapa-exam-2nd | `README.md` | `3e9a3667542e1f2d394c83e7739eb2d772bd52c4ec873811628d4d940d5f251e` | SAME |
| kapa-exam-2nd | `data/original/train.parquet` | `2f406d0d000e47e44b6766e5271fca76beab0ac3a1443b7dab6ab421610c4d58` | SAME |
| kapa-exam-2nd | `data/taxonomy/train.parquet` | `38cb16161889f7f37a09efa517ee292cfe4711bb1db53c87f09c56f3c6dad615` | SAME |
| kapa-exam-2nd | `data/topic_stats/train.parquet` | `e97ff83b787d4c2d4840a54b2027d554ab6ead7cd9cd462f4a13a410097a6ea3` | SAME |
| kapa-exam-2nd | `data/topic_stats_full/train.parquet` | `a027f8a88f8274f6d2a9cdb725ebaa9cf68d37a1182800655808e8d56e139be0` | SAME |
| kapa-exam-2nd | `provenance.json` | `681b3bd055182ad397529b1583622f099132c7c1397a3ac52f1fb147a77d1e03` | SAME |
| kapa-exam-2nd | `stats/2-appraisal_practice-areas.svg` | `cb05bb6ff861d5d280c245a8615b5bb7fd1301f9992130b0c2176f7f1bdaa0e7` | SAME |
| kapa-exam-2nd | `stats/2-appraisal_practice-heatmap.svg` | `5c15a47059ad09d38f97341a963384c111ef93a312b52d338c3bc32c8fbcc32f` | SAME |
| kapa-exam-2nd | `stats/2-appraisal_theory-areas.svg` | `5636c9685b6e1c3c94b575a85bc57e63dc7607d5bb7e42ad7a2a408f868dcc07` | SAME |
| kapa-exam-2nd | `stats/2-appraisal_theory-heatmap.svg` | `09760632330b1ef523dbf7a407b0aace651bd6089b3c4702293644319c39178a` | SAME |
| kapa-exam-2nd | `stats/2-compensation_law-areas.svg` | `48a8d47f820833853b61a40bc8a354f8caf7d30859a9bf1bd8b52a64a8e83bfa` | SAME |
| kapa-exam-2nd | `stats/2-compensation_law-heatmap.svg` | `94c65b09ae3fb11771567d917e21c6b201ec1b1296fffbab26642f2a10dfffa1` | SAME |
| kapa-exam-2nd | `stats/REPORT.md` | `b37f48b4d55468ec66b4d0d687c726a7b92f4e64ad2c9c46f9f190f549691cbf` | SAME |

`.gitattributes`(두 저장소 같은 바이트)는 빌더가 만들지 않는 HF 플랫폼 기본 파일입니다. 두 저장소 모두 파일 1개짜리 `initial commit`(1st `8d78025d…`, 2nd `81d4157e…`)에서 생겼고 이후 모든 커밋에서 sha256 `9e75dd98…`로 바뀌지 않았으며, provenance의 `file_sha256`에도 없습니다. 그래서 비교 대상이 아닙니다.

공개 README(카드)도 현재 템플릿 `dataset_card_1/2.md`의 빌드 결과와 바이트가 같습니다. 이후 변경으로 설명해야 할 차이는 없습니다.

## 공개 범위

- 2차 `original`은 제25–37회 156문항뿐입니다. 제19–24회는 `topic_stats_full`의 전수 집계(과목·회차·영역·leaf·count·share)로만 나오고, 원문과 문항별 라벨은 출력에 없습니다(REPORT.md·카드에도 19–24회 문항 ID 없음).
- 기대 수량(동결 리비전): 1차 original/revised 2,520, 수락 개정 779, 2차 original 156, taxonomy 405, topic_stats 2,211/271, topic_stats_full 2,935/392.
- 저장소 범위(결정 반영): 저장소도 3단계에서 공개되므로 2차 제19–24회 문항별 ID·라벨이 든 파일 135개는 이 저장소에 두지 않습니다(라벨 6단계·coverage 회차 파일 126개, 이해충돌 기록 3개, 그 행을 포함한 draft6 대장·coverage 요약·compare 요약 6개). 원본 `_orchestrator/exam-topics/`에 비공개 입력으로 남고 `shared/manifest.json` `publishing.private_inputs`에 SHA-256으로 고정되어 있습니다. `exam-topics/test_public_scope.py`가 추적 파일 전체를 검사합니다(비공개 분리 전 트리에서는 3건 실패함을 확인).
- 구조 전용 `subq/` 파일(`inventory.json`, `segment.py`, `construct-allowlist.json`, `test_segment.py`)의 2차 제19–24회 경로는 유지합니다. 이미 `second/`에 공개된 원문에서 나온 분할 구조(스팬·배점·노드 ID)이고, 주제 필드나 분류 leaf ID가 없음을 테스트가 확인합니다.

## 비공개 입력

- 이력: 비공개 입력이 어떤 커밋에도 들어가지 않도록 이 브랜치를 `453b6f4` 위의 단일 커밋 `af60fd7adccf1058e39a9af8264f308765600cb8`로 다시 만들었습니다(트리는 재작성 전과 동일, 관문 3은 이 커밋에서 실행). `git rev-list --objects 453b6f4..HEAD`에 비공개 135개의 경로는 없고, blob은 내용이 빈 판정 파일 2개(`adjudicated/compensation_law/22·24.json`, `rows: []`)가 공개 `adjudicated/compensation_law/25.json`과 바이트가 같아 같은 blob을 가리킬 뿐입니다(문항 ID·라벨 없음).

- 빌더가 쓰는 것은 그중 `labels/final`의 18개뿐이고, 2차 `topic_stats_full`, 2차 `stats/`(REPORT·SVG), 2차 `provenance.json`에만 필요합니다. `--private-labels <dir>`로 받으며, 없거나 SHA-256이 다르면 아무것도 쓰기 전에 실패합니다. 라벨 집합 해시(`LABELS_MANIFEST_SHA256`)는 공개 파일의 실제 해시와 비공개 파일의 고정 해시로 계속 대조합니다.
- `--public-only` 빌드: 22개 파일이 전체 빌드와 바이트 동일, 보류 9개(`output-2nd/data/topic_stats_full/train.parquet`, `output-2nd/provenance.json`, `output-2nd/stats/2-appraisal_practice-areas.svg`, `output-2nd/stats/2-appraisal_practice-heatmap.svg`, `output-2nd/stats/2-appraisal_theory-areas.svg`, `output-2nd/stats/2-appraisal_theory-heatmap.svg`, `output-2nd/stats/2-compensation_law-areas.svg`, `output-2nd/stats/2-compensation_law-heatmap.svg`, `output-2nd/stats/REPORT.md`).
- 비공개 입력이 필요한 테스트는 `KAPA_EXAM_PRIVATE_LABELS`가 없으면 건너뜁니다. 라벨 파이프라인 CLI는 비공개 파일이 다 있는 루트에서만 실행됩니다.

## release-compatibility 증명

공개판 provenance와 승인 라벨은 구 커밋(`kapa_edu_1` b82ed98·21b6e8fe, `kapa_edu_2` 1cdd53d)을 인용합니다. 빌더는 그 SHA를 출력에 그대로 두고, 입력은 kapa_exam 커밋+경로로 읽습니다. [release_compat.py](../../publishing/release_compat.py)가 읽기 전에 다음을 확인합니다(자세한 설명: [BUILD.md](../../publishing/hf-exam/BUILD.md)).

1. 부분트리 OID: `first/<과목>`, `first/subjects.json`, `first/answers`, `first/revised/<과목>` 등 빌드가 쓴 23개 근거(읽은 blob을 덮는 `revised/<과목>` 5개 포함)의 Git 객체가 고정 커밋의 같은 경로와 같습니다(트리 OID는 이름·모드·바이트의 해시). `revised/`는 경로 목록만 같고(b82ed98 이후 대장 13개 수정, `first/revised/README.md`는 관문 2 의도적 변경), 그 아래 blob은 증명된 `revised/<과목>` 밖에서는 읽지 않습니다.
2. legacy-map 행: 읽은 blob 3510개마다 같은 커밋의 legacy-map 행이 `old_blob_oid == new_blob_oid ==` 읽은 OID, `intentional_change` 없음을 보입니다.
3. bridge: legacy-map의 원천 커밋(21b6e8fe, 994132808b)과 고정 커밋에서 기록된 OID·목록이 모두 같음을 `release_compat.py --old`로 구 클론에서 다시 계산해 확인했습니다(기록된 근거 33개 전부).

## 검사

- `verify_exam.py`: 두 빌드 31개 파일 해시 일치, 9개 config 로컬 `load_dataset` 건수·특성 일치.
- 이동 테스트(비공개 입력 제공): `hf-exam/test_build_exam.py` 50개(누락·변조·유출·공개 전용 음성 테스트 포함), `topic-stats/test_build_stats.py` 4개, exam-topics 7개 묶음 44개(공개 범위 5개 포함), 동결 `subq/test_segment.py` 38개 통과. 비공개 입력 없이: hf-exam 24개 통과·26개 건너뜀, exam-topics 공개 묶음 통과, 비공개 의존 묶음 건너뜀(분할기는 동결 바이트라 `REPO`를 구 `kapa_edu_2` 클론으로 주는 실행기로 돌림 — 이중 레이아웃은 Q2b 범위).
- `finalize_labels.py`를 공개 트리+비공개 입력 병합 루트(`private_inputs.merged_root`)에서 다시 실행해 `labels/final`이 비공개 18개를 포함해 바이트 그대로 재생성됨(1,066개 파일 변경 0). 공개 트리만으로 실행하면 비공개 파일 135개 부족으로 거부함. `check_sample.py` 800/48/40 통과.
- `verify_legacy_map.py` 전체 모드(`--old` 두 개, `--orchestrator`) 통과, `tools/validate.py`, 변경 조각, 공통 테스트, 작업 트리 무결성 통과.

## 남은 일

- CI에 `publishing/` 테스트 잡이 없습니다(pyarrow·datasets 필요). 3단계 전에 경로 필터와 함께 추가합니다.
- HF 쓰기·push 없음. 새 provenance/ID/config(커밋+경로 인용)는 후속 비호환 릴리스에서 다룹니다.
