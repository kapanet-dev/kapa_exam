<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# 이행 2단계 배정표 (kapa_edu_1·kapa_edu_2 → kapa_exam)

`_orchestrator/ARCH-MIGRATION.md` §1 2단계와 §5 개정(우선)에 따른 그림자 구축 배정표입니다. 이 표의 모든 행은 [legacy-map.json](legacy-map.json)에 파일 단위로 기록되어 있고, [verify_legacy_map.py](../tools/verify_legacy_map.py)가 Git 객체를 직접 읽어 대조합니다.

- 입력: `kapanet-dev/kapa_edu_1` origin/main `21b6e8fe310c6e997053eafcb4530469edaa7d62`(4,752파일), `kapanet-dev/kapa_edu_2` origin/main `994132808b383aa49bf025999a6955918c108722`(360파일). 작업 트리가 아니라 위 커밋의 blob만 사용했습니다.
- 대상: `kapa_exam` 브랜치 `migrate/step2-shadow`(기준 `main` `2ac3880ef669d00ab4c71f966bb446c6b3e7990d`). 게시·push 없음, 구 저장소 변경 없음.
- 바이트 보존: 구 blob을 색인에 그대로 넣어(`git update-index --index-info`) 커밋 blob OID가 원본과 같습니다. 줄바꿈 정규화·재포맷 없음. 두 구 저장소와 새 저장소 모두 `* text=auto eol=lf`이고 원본 텍스트 blob에 CR이 없어 체크아웃 후에도 작업 트리가 깨끗합니다. 모든 원본 파일 모드는 `100644`입니다.

## 배정 원칙

1. 시험 자료(과목·회차 문항, 그림, `00.tex`, `answers/`, `revised/` 대장·오버레이, `subjects.json`, `docs/`, `changes/`, `CHANGELOG.md`, `README.md`, `AGENTS.md`)는 경로를 유지한 채 `first/`(1차) 또는 `second/`(2차) 아래로 옮깁니다. 시험별 도구가 `Path(__file__).parents[1]`을 저장소 루트로 쓰므로, 시험 디렉터리 안에서 구 저장소와 같은 상대 배치를 유지합니다.
2. 1차 전용 도구(`revised_*`, `build_revised.py`, `validate_revised.py`, `apply_answers.py`, `pipeline/gen1.py`·`split1.py`)와 수락 대장은 `first/`에 둡니다. 2차 전용 `pipeline/gen2.py`는 `second/`에 둡니다.
3. 두 저장소에서 **blob이 같은** 공통 도구(`build.py`, `optimize_figures.py`, `pipeline/qnet_fetch.py`·`rhwp_pages.py`·`text_crosscheck.py`, `ci_base.sh`, `ci_layout_check.py`, `ci_tests.sh`, `ci_tests_supervise.py`와 그 테스트)와 `latex/kapa-exam.sty`는 `shared/`에 하나만 둡니다. blob이 같아도 대상 모듈이 시험별로 다른 테스트(`test_ci_integrity.py`, `test_ci_whitespace.py`)는 시험별로 둡니다.
4. blob이 다른 동명 도구(`validate.py`, `ci_changes.py`, `ci_integrity.py`, `ci_whitespace.sh`, `pipeline/mdtex.py`, `test_ci_changes.py`)는 각 시험 디렉터리에 둡니다(`mdtex.py`는 의도적 차이, 구 `shared_tools.json` 주석 참고).
5. 저장소 수준 정책 파일은 루트로 병합합니다. 같은 blob이면 그대로 루트에 옮기고(`.devcontainer`, `dependabot.yml`, `LICENSE`, `traffic.yml`, `changelog_fragments.py`), 내용이 다르면 루트 파일에 병합한 뒤 구 파일은 폐기로 기록하거나(AGENTS 제외 정책 파일) 시험별 이름으로 보존합니다(이슈·PR 템플릿).
6. `docs/`는 루트로 합치지 않고 시험별로 둡니다. `docs/STATUS.md`·`status.json`은 각 시험의 `tools/validate.py --write-status`가 그 시험 루트 기준으로 생성하고, `SOURCES.md`·`sources_manifest.json`·`RELEASING.md`도 시험별 출처·릴리스 기록이기 때문입니다(작업 지시의 "docs/ 루트 병합"에서 벗어난 결정).
7. `AGENTS.md`는 시험별 작업 규칙이 길고 서로 달라 `first/AGENTS.md`·`second/AGENTS.md`로 바이트 보존하고, 루트 `AGENTS.md`가 두 문서를 가리키도록 병합했습니다.

## 요약

| 배정 | kapa_edu_1 | kapa_edu_2 | 새 경로 수 |
|---|---:|---:|---:|
| `first/` | 4,716 (+`tools/__init__.py` 1, shared와 겸용) | — | 4,717 |
| `second/` | — | 326 (+`tools/__init__.py` 1, shared와 겸용) | 327 |
| `shared/` | 13 (+`tools/__init__.py`) | 13 (+`tools/__init__.py`) | 14 |
| 루트 | 11 | 9 | 14 |
| 폐기 | 11 | 11 | — |
| **구 파일 합계** | **4,752** | **360** | 매핑 행 5,092 / 새 경로 5,072 |

`tools/__init__.py`(빈 파일)는 한 구 경로가 `shared/tools/`와 시험별 `tools/` 두 곳에 매핑되어 매핑 행이 구 파일 수보다 2개 많습니다. 루트 14개 중 `LICENSE`, `.github/workflows/traffic.yml`, `tools/changelog_fragments.py`는 기준 커밋에 이미 같은 blob으로 있던 파일입니다.

## 폐기 목록 (양쪽 각 11개, 총 22개)

| 구 경로 | 사유 |
|---|---|
| `tools/shared_tools.json` | [shared/manifest.json](../manifest.json)으로 명시 대체(§1 2단계). 기존 4도구 SHA-256은 manifest `previous_shared_tools_sha256`에 보존 |
| `tools/ci_shared_tools.py`, `tools/test_ci_shared_tools.py` | `shared_tools.json` 전용 검사기와 테스트. manifest 검사는 `verify_legacy_map.py`가 대신함 |
| `.gitattributes` | 루트 `.gitattributes`(같은 규칙 + `LICENSE -text`)가 상위 집합 |
| `.gitignore` | 루트 `.gitignore`에 병합(`/first/revised/index.json`, `.proofread-build/`) |
| `CLAUDE.md` | 루트 `CLAUDE.md`에 병합 |
| `SECURITY.md` | 루트 `SECURITY.md`로 대체(구 저장소 전용 제보 주소) |
| `NOTICE.md` | 루트 `NOTICE.md`에 병합, 저작권자 표기를 이전 계정에서 `kapanet-dev`로 정정 |
| `.github/CODEOWNERS` | 루트 `CODEOWNERS`에 병합(`first/`·`second/`·`shared/`·`publishing/` 경로별 행) |
| `.github/workflows/ci.yml` | 루트 `ci.yml`로 대체. 시험별 검사 잡 재구성은 관문 2 어댑터 |
| `.github/workflows/codex-gate.yml` | 루트 `codex-gate.yml`(비공개 저장소용 중앙 SHA 고정)로 대체 |

폐기 파일도 구 커밋에 그대로 남아 있으며 legacy-map의 `dropped`에 blob OID·SHA-256과 함께 기록했습니다.

## `kapa-past-exam` 스킬 정리

두 `skills/kapa-past-exam/SKILL.md`는 같은 이름(`name: kapa-past-exam`)이지만 내용이 다릅니다(입력·사전 확인 단계의 공개 정책·2차 19–24회 이용 조건 문구). 동명 스킬을 동시에 설치하지 않도록 다음과 같이 나눴습니다.

- 공용 진입 스킬(신규, 설치 대상 하나): [skills/kapa-past-exam/SKILL.md](../../skills/kapa-past-exam/SKILL.md) — 시험 선택, 원본 저장소·이용 조건 확인, 시험별 안내로 분기.
- 시험별 안내(바이트 보존, 스킬로 설치하지 않음): `first/docs/skill-kapa-past-exam.md`, `second/docs/skill-kapa-past-exam.md`.
- `kapa-practice-set`은 1차 전용이고 이름 충돌이 없어 루트 `skills/kapa-practice-set/SKILL.md`로 옮겼습니다.

## 새 저장소에만 있는 파일

legacy-map의 `declared_new`에 범주와 사유를 적었습니다. 범주는 `base`(기준 커밋의 뼈대 파일, 병합으로 수정 가능), `manifest`, `provenance`(이 디렉터리와 검증기), `readme`, `skill-entry`, `changes`뿐이며, 검증기는 이 밖의 파일이 생기면 실패합니다.

## 관문 2 어댑터 (처리 결과)

관문 1 시점에 깨지는 가정으로 기록한 항목과 관문 1 검토에서 추가된 항목(†)의 처리 결과입니다. 방식·CI·조판 비교·MCP 변경 목록은 [GATE2.md](GATE2.md)에 있습니다. 매핑 파일을 고친 경우 legacy-map 행에 `intentional_change`로 사유를 기록했습니다.

| 위치 | 깨지는 가정 | 처리 |
|---|---|---|
| `shared/tools/build.py` | `ROOT = parent.parent`(이제 `shared/`)에서 `subjects.json`, 과목 디렉터리, `latex/`(`TEXINPUTS`, `ROOT/'latex'/'kapa-exam.sty'` 사전 검사)를 찾음 | 바이트 불변. 시험 shim `first·second/tools/build.py` + `shared/tools/exam_layout.py`(TEXINPUTS·사전 검사를 `shared/latex`로), 진입점 `shared/tools/build_exam.py --exam` |
| `shared/tools/test_build.py` | `from . import build`와 `ROOT/latex` 구조 가정 | 무수정. `shared/`에서 실행하면 `ROOT/latex` = `shared/latex`라 그대로 통과 |
| `shared/tools/optimize_figures.py` | `ROOT.glob('*/*/figures/*.png')`가 `shared/` 기준 | 바이트 불변. 시험 shim `first·second/tools/optimize_figures.py` |
| `shared/tools/ci_tests.sh`, `ci_tests_supervise.py`, `ci_layout_check.py`, `test_ci_discovery.py` | 저장소 루트의 `tools/` 전제 | 바이트 불변. 시험 shim(`ci_tests_supervise.py`·`ci_layout_check.py`)으로 각 시험 디렉터리에서 `bash ../shared/tools/ci_tests.sh`, `shared/`에서 `bash tools/ci_tests.sh` |
| `first/tools/build_revised.py` | `runpy.run_path(TOOLS / 'build.py')` | 무수정(시험 shim이 같은 경로에 있음) |
| `first/tools/test_revised.py` | `from . import build`; † `:1872` fixture가 자기 디렉터리의 `ci_base.sh`를 복사, `.gitignore`·`.gitattributes`·이슈 양식 위치 | `from . import build`는 shim으로 해결. fixture·양식 위치만 의도적 변경 |
| `first/tools/ci_changes.py`, `second/tools/ci_changes.py` | 저장소 루트 기준 경로 분류와 `cwd=ROOT` git 호출; † `Path(__file__).with_name('ci_base.sh')`(first `:218`, second `:39`) | 의도적 변경: 저장소 경로→시험 상대 경로 대응(`shared/` 변경 = 양쪽 전체 검사), `ci_base.sh`를 `shared/tools/`에서 찾음, 기준 대장 `rev:./path` |
| `first/tools/validate_revised.py` | `--default-bound`의 변경 대장 diff가 저장소 경로를 돌려줌 | 의도적 변경: `git diff --relative` |
| `first/tools/ci_integrity.py`, `ci_whitespace.sh`(양쪽) | 저장소 전체 `git status`/diff 기준 | 무수정. 생성물 검사는 저장소 루트에서 `first/docs/…` 인자로, 공백 검사는 시험 디렉터리에서 실행(빈 트리 대체 경로의 제외 목록이 시험 상대) |
| 구 `.github/workflows/ci.yml`(폐기) | 시험별 검사 재구성 | 루트 `ci.yml`: `first-pr-impact`·`shared`·`first`·`second` 잡, 필수 집계 `validate` |
| `first/tools/validate.py`·`apply_answers.py`·`revised_*`, `second/tools/validate.py` | 시험 디렉터리를 루트로 사용 | 재확인: 오류 0(1차 경고 1,072), 상태 파일 변경 없음 |
| † `first/revised/README.md:158` | 폐기된 `tools/ci_shared_tools.py` 참조 | 의도적 변경: `first/` 기준 명령, `verify_legacy_map.py --new-only`·`exam_layout.py --check-fragments`로 대체 |
| `first/tools/pipeline/gen1.py`, `second/tools/pipeline/gen2.py` | 공통 `qnet_fetch.py`·`rhwp_pages.py`가 `shared/tools/pipeline/`에 있음 | 남음: 문서의 실행 경로 갱신(3단계 전) |
| kapa_mcp `render.py`·`readers.py`·`setup.py`·`upstream_pins.json` | 구 저장소 이름·레이아웃 | 범위 밖. [GATE2.md](GATE2.md) §5 변경 목록 |
| 문서 내 상대 경로 | `first·second/README.md`·`AGENTS.md`·스킬 안내의 `tools/`·`latex/`·`docs/` 경로와 배지·구 저장소 링크 | 남음(3단계 전). 시험 디렉터리 기준 `tools/…` 명령은 shim으로 동작 |

## 그 밖의 후속 확인

- 이슈 템플릿 `first-new-exam-round.md`·`second-new-exam-round.md`의 `name`이 같아 선택 화면에서 구분되지 않습니다(바이트 보존 때문). PR 템플릿은 `PULL_REQUEST_TEMPLATE/` 디렉터리라 기본 템플릿이 없습니다. 3단계 전에 이름·기본 템플릿을 정합니다.
- `first/changes/`(207개 조각)·`second/changes/`(10개 조각)는 구 저장소의 미배포 변경 조각입니다. 루트 `tools/changelog_fragments.py --check`는 루트 `changes/`만 검사합니다. 시험별 `CHANGELOG.md`로 수집할지 3단계에서 결정합니다.
- `first/CHANGELOG.md`·`second/CHANGELOG.md`의 과거 릴리스 링크에는 이전 계정 이름이 남아 있습니다(역사 기록, 바이트 보존).
- §1 2단계의 `publishing/` 이동과 관문 3은 아래 "publishing 이동 (관문 3)" 절에 기록했습니다.

## publishing 이동 (관문 3)

구 시험 저장소가 아니라 `_orchestrator`(Git 저장소 아님)에서 옮긴 시험 생산 도구입니다. legacy-map의 `mapped`가 아니라 `declared_new`(범주 `publishing`, 새로 쓴 `publishing/release_compat.py`·`private_inputs.py`·`exam-topics/test_public_scope.py`는 `publishing-new`)로 두고, 파일별 원본 경로·SHA-256·크기·새 blob OID는 [publishing-origin.json](publishing-origin.json)에 기록했습니다. 검증기는 `intentional_change`가 없는 행의 바이트가 원본과 같은지, 변경 행이 코드·테스트·문서(`.py`·`.md`·`.txt`, `subq/`·`out/` 제외)인지 확인하고, `--orchestrator <경로>`를 주면 원본 파일을 다시 해시합니다.

| 원본 | 새 경로 | 파일 | 비고 |
|---|---|---:|---|
| `_orchestrator/exam-topics/` | `publishing/exam-topics/` | 930 | 분류표(`releases/`·`history/`·`taxonomy.*`), 라벨 전 단계(`labels/`, 2차 제19–24회 제외), 재생·검증 도구와 테스트, 결정 대장(`draft6/7-*`, `minor-0.1.1-resolution.json`), 회귀 표본, `coverage/` 자료, 동결 분할기 `subq/` 4개(SHA-256 48899a46…·4d0f67c3…·851bb31a…·20fcdd80… 그대로), 승인 taxonomy 수락 기록이 인용하는 검토 근거 5개 |
| `_orchestrator/hf-exam/` | `publishing/hf-exam/` | 7 | `build_exam.py`, `verify_exam.py`, `test_build_exam.py`, 카드 템플릿 2개, `requirements.txt`, `BUILD.md` |
| `_orchestrator/scripts/hf_exam_upload.py` | `publishing/hf-exam/hf_exam_upload.py` | 1 | 비밀 없는 코드만(의도적 변경). 토큰은 `HF_TOKEN` 또는 `--token-file`(저장소 밖) |
| `_orchestrator/topic-stats/` | `publishing/topic-stats/` | 21 | `build_stats.py`(HF provenance에 해시 고정, 불변), 테스트, README, 검토 고정 산출물 `out/` 17개 |

- 제외(사유는 publishing-origin.json `excluded`): 인용되지 않은 검토 전문, 에이전트 지시문(`*-BRIEF.md`, 로컬 절대경로 포함), 설계 문서(`SUBQ-DESIGN.md`, `CURRENT-LAW-DESIGN.md`), `current-law-survey/`, 일회성 `coverage/analyze_questions.py`, 생성 산출물 `hf-exam/output-*`, `topic-stats/parked/`, `__pycache__`.
- 비공개 입력 135개(`withheld_private`): 2차 제19–24회는 전수 집계만 공개하므로 그 회차의 문항별 ID·라벨이 든 파일을 옮기지 않았습니다. 라벨 6단계(`proposed`·`blind`·`compare`·`adjudicated`·`accepted`·`final`)와 `coverage/`의 해당 회차 파일 126개, `adjudicated/appraisal_theory/{20,21,24}.coi.json` 3개, 그 행을 포함한 파일 6개(`draft6-gap-resolution.json`, `draft6-relabel.json`, `coverage/appraisal_practice.summary.json`, `coverage/compensation_law.json`, `coverage/compensation_law.summary.json`, `labels/compare/summary.json`, 고정 해시 때문에 행만 빼지 않고 파일째)입니다. 원본(`_orchestrator/exam-topics/`)에 그대로 두고 `shared/manifest.json` `publishing.private_inputs`에 SHA-256으로 고정했습니다. 빌더는 `--private-labels`로 받고, 검증기는 이 파일들이 추적되지 않는지와 핀 일치를 확인합니다(`--orchestrator`면 원본 재해시).
- 구조 전용 `subq/inventory.json`·`segment.py`·`construct-allowlist.json`·`test_segment.py`의 2차 제19–24회 경로는 유지했습니다. 이미 공개된 `second/` 원문에서 나온 분할 구조(스팬·배점·노드 ID)이고 주제 필드가 없습니다(`test_public_scope.py`가 확인).
- 의도적 변경 14개: `build_exam.py`·`test_build_exam.py`·`BUILD.md`, `finalize_labels.py`·`compare_labels.py`·`build_proposed_labels.py`·`check_sample.py`, `test_finalize_labels.py`·`test_draft6.py`·`test_draft7.py`·`test_build_proposed_labels.py`, `test_build_stats.py`·topic-stats `README.md`, `hf_exam_upload.py`. 사유는 각 행의 `intentional_change`.
- 바이트 보존: 원본 일부(승인 라벨·수락 기록·`construct-allowlist.json` 등)가 CRLF이고 해시로 고정되어 있어 `.gitattributes`에 `publishing/** -text whitespace=-blank-at-eof,cr-at-eol`을 두었습니다.
- 레이아웃 연결: [publishing/release_compat.py](../../publishing/release_compat.py)가 `first/`·`second/`에서 구 고정 커밋 보기를 증명하며 제공합니다. 결과: [GATE3.md](GATE3.md).
- `shared/manifest.json`의 `publishing` 절에 원본 기록, release 고정 커밋, HF 리비전, 생산기 7개(blob OID·SHA-256), 비공개 입력 135개 핀(`private_inputs`)를 두었고 검증기가 해시를 대조합니다.

## 전체 배정표

| 구 저장소 | 구 경로(묶음) | 파일 | 배정 | 새 경로 | 비고·폐기 사유 |
|---|---|---:|---|---|---|
| kapa_edu_1 | `AGENTS.md` | 1 | first | `first/AGENTS.md` |  |
| kapa_edu_1 | `CHANGELOG.md` | 1 | first | `first/CHANGELOG.md` |  |
| kapa_edu_1 | `README.md` | 1 | first | `first/README.md` |  |
| kapa_edu_1 | `accounting/` | 778 | first | `first/accounting/` |  |
| kapa_edu_1 | `answers/` | 1 | first | `first/answers/` |  |
| kapa_edu_1 | `appraisal_law/` | 760 | first | `first/appraisal_law/` |  |
| kapa_edu_1 | `changes/` | 208 | first | `first/changes/` |  |
| kapa_edu_1 | `civil_law/` | 760 | first | `first/civil_law/` |  |
| kapa_edu_1 | `docs/` | 5 | first | `first/docs/` |  |
| kapa_edu_1 | `economics/` | 760 | first | `first/economics/` |  |
| kapa_edu_1 | `english/` | 41 | first | `first/english/` |  |
| kapa_edu_1 | `real_estate/` | 440 | first | `first/real_estate/` |  |
| kapa_edu_1 | `revised/` | 939 | first | `first/revised/` |  |
| kapa_edu_1 | `skills/kapa-past-exam/SKILL.md` | 1 | first | `first/docs/skill-kapa-past-exam.md` | 시험별 안내 문서로만 보존(스킬로 설치하지 않음). 공용 진입: skills/kapa-past-exam/SKILL.md(신규) |
| kapa_edu_1 | `subjects.json` | 1 | first | `first/subjects.json` |  |
| kapa_edu_1 | `tools/__init__.py` | 1 | first, shared | `first/tools/__init__.py`, `shared/tools/__init__.py` | shared/ 와 시험별 tools/ 패키지 초기화에 함께 사용(같은 blob) |
| kapa_edu_1 | `tools/apply_answers.py` | 1 | first | `first/tools/apply_answers.py` |  |
| kapa_edu_1 | `tools/build_revised.py` | 1 | first | `first/tools/build_revised.py` |  |
| kapa_edu_1 | `tools/ci_changes.py` | 1 | first | `first/tools/ci_changes.py` |  |
| kapa_edu_1 | `tools/ci_integrity.py` | 1 | first | `first/tools/ci_integrity.py` |  |
| kapa_edu_1 | `tools/ci_whitespace.sh` | 1 | first | `first/tools/ci_whitespace.sh` |  |
| kapa_edu_1 | `tools/pipeline/gen1.py` | 1 | first | `first/tools/pipeline/gen1.py` |  |
| kapa_edu_1 | `tools/pipeline/mdtex.py` | 1 | first | `first/tools/pipeline/mdtex.py` |  |
| kapa_edu_1 | `tools/pipeline/split1.py` | 1 | first | `first/tools/pipeline/split1.py` |  |
| kapa_edu_1 | `tools/revised_blind.py` | 1 | first | `first/tools/revised_blind.py` |  |
| kapa_edu_1 | `tools/revised_build.py` | 1 | first | `first/tools/revised_build.py` |  |
| kapa_edu_1 | `tools/revised_index.py` | 1 | first | `first/tools/revised_index.py` |  |
| kapa_edu_1 | `tools/revised_issue.py` | 1 | first | `first/tools/revised_issue.py` |  |
| kapa_edu_1 | `tools/revised_recheck.py` | 1 | first | `first/tools/revised_recheck.py` |  |
| kapa_edu_1 | `tools/test_ci_changes.py` | 1 | first | `first/tools/test_ci_changes.py` |  |
| kapa_edu_1 | `tools/test_ci_integrity.py` | 1 | first | `first/tools/test_ci_integrity.py` |  |
| kapa_edu_1 | `tools/test_ci_whitespace.py` | 1 | first | `first/tools/test_ci_whitespace.py` |  |
| kapa_edu_1 | `tools/test_revised.py` | 1 | first | `first/tools/test_revised.py` |  |
| kapa_edu_1 | `tools/validate.py` | 1 | first | `first/tools/validate.py` |  |
| kapa_edu_1 | `tools/validate_revised.py` | 1 | first | `first/tools/validate_revised.py` |  |
| kapa_edu_2 | `AGENTS.md` | 1 | second | `second/AGENTS.md` |  |
| kapa_edu_2 | `CHANGELOG.md` | 1 | second | `second/CHANGELOG.md` |  |
| kapa_edu_2 | `README.md` | 1 | second | `second/README.md` |  |
| kapa_edu_2 | `appraisal_practice/` | 109 | second | `second/appraisal_practice/` |  |
| kapa_edu_2 | `appraisal_theory/` | 96 | second | `second/appraisal_theory/` |  |
| kapa_edu_2 | `changes/` | 11 | second | `second/changes/` |  |
| kapa_edu_2 | `compensation_law/` | 91 | second | `second/compensation_law/` |  |
| kapa_edu_2 | `docs/` | 5 | second | `second/docs/` |  |
| kapa_edu_2 | `skills/kapa-past-exam/SKILL.md` | 1 | second | `second/docs/skill-kapa-past-exam.md` | 시험별 안내 문서로만 보존(스킬로 설치하지 않음). 공용 진입: skills/kapa-past-exam/SKILL.md(신규) |
| kapa_edu_2 | `subjects.json` | 1 | second | `second/subjects.json` |  |
| kapa_edu_2 | `tools/__init__.py` | 1 | second, shared | `second/tools/__init__.py`, `shared/tools/__init__.py` | shared/ 와 시험별 tools/ 패키지 초기화에 함께 사용(같은 blob) |
| kapa_edu_2 | `tools/ci_changes.py` | 1 | second | `second/tools/ci_changes.py` |  |
| kapa_edu_2 | `tools/ci_integrity.py` | 1 | second | `second/tools/ci_integrity.py` |  |
| kapa_edu_2 | `tools/ci_whitespace.sh` | 1 | second | `second/tools/ci_whitespace.sh` |  |
| kapa_edu_2 | `tools/pipeline/gen2.py` | 1 | second | `second/tools/pipeline/gen2.py` |  |
| kapa_edu_2 | `tools/pipeline/mdtex.py` | 1 | second | `second/tools/pipeline/mdtex.py` |  |
| kapa_edu_2 | `tools/test_ci_changes.py` | 1 | second | `second/tools/test_ci_changes.py` |  |
| kapa_edu_2 | `tools/test_ci_integrity.py` | 1 | second | `second/tools/test_ci_integrity.py` |  |
| kapa_edu_2 | `tools/test_ci_whitespace.py` | 1 | second | `second/tools/test_ci_whitespace.py` |  |
| kapa_edu_2 | `tools/validate.py` | 1 | second | `second/tools/validate.py` |  |
| kapa_edu_1 | `latex/kapa-exam.sty` | 1 | shared | `shared/latex/kapa-exam.sty` |  |
| kapa_edu_1 | `tools/build.py` | 1 | shared | `shared/tools/build.py` |  |
| kapa_edu_1 | `tools/ci_base.sh` | 1 | shared | `shared/tools/ci_base.sh` |  |
| kapa_edu_1 | `tools/ci_layout_check.py` | 1 | shared | `shared/tools/ci_layout_check.py` |  |
| kapa_edu_1 | `tools/ci_tests.sh` | 1 | shared | `shared/tools/ci_tests.sh` |  |
| kapa_edu_1 | `tools/ci_tests_supervise.py` | 1 | shared | `shared/tools/ci_tests_supervise.py` |  |
| kapa_edu_1 | `tools/optimize_figures.py` | 1 | shared | `shared/tools/optimize_figures.py` |  |
| kapa_edu_1 | `tools/pipeline/qnet_fetch.py` | 1 | shared | `shared/tools/pipeline/qnet_fetch.py` |  |
| kapa_edu_1 | `tools/pipeline/rhwp_pages.py` | 1 | shared | `shared/tools/pipeline/rhwp_pages.py` |  |
| kapa_edu_1 | `tools/pipeline/text_crosscheck.py` | 1 | shared | `shared/tools/pipeline/text_crosscheck.py` |  |
| kapa_edu_1 | `tools/test_build.py` | 1 | shared | `shared/tools/test_build.py` |  |
| kapa_edu_1 | `tools/test_ci_base.py` | 1 | shared | `shared/tools/test_ci_base.py` |  |
| kapa_edu_1 | `tools/test_ci_discovery.py` | 1 | shared | `shared/tools/test_ci_discovery.py` |  |
| kapa_edu_2 | `latex/kapa-exam.sty` | 1 | shared | `shared/latex/kapa-exam.sty` |  |
| kapa_edu_2 | `tools/build.py` | 1 | shared | `shared/tools/build.py` |  |
| kapa_edu_2 | `tools/ci_base.sh` | 1 | shared | `shared/tools/ci_base.sh` |  |
| kapa_edu_2 | `tools/ci_layout_check.py` | 1 | shared | `shared/tools/ci_layout_check.py` |  |
| kapa_edu_2 | `tools/ci_tests.sh` | 1 | shared | `shared/tools/ci_tests.sh` |  |
| kapa_edu_2 | `tools/ci_tests_supervise.py` | 1 | shared | `shared/tools/ci_tests_supervise.py` |  |
| kapa_edu_2 | `tools/optimize_figures.py` | 1 | shared | `shared/tools/optimize_figures.py` |  |
| kapa_edu_2 | `tools/pipeline/qnet_fetch.py` | 1 | shared | `shared/tools/pipeline/qnet_fetch.py` |  |
| kapa_edu_2 | `tools/pipeline/rhwp_pages.py` | 1 | shared | `shared/tools/pipeline/rhwp_pages.py` |  |
| kapa_edu_2 | `tools/pipeline/text_crosscheck.py` | 1 | shared | `shared/tools/pipeline/text_crosscheck.py` |  |
| kapa_edu_2 | `tools/test_build.py` | 1 | shared | `shared/tools/test_build.py` |  |
| kapa_edu_2 | `tools/test_ci_base.py` | 1 | shared | `shared/tools/test_ci_base.py` |  |
| kapa_edu_2 | `tools/test_ci_discovery.py` | 1 | shared | `shared/tools/test_ci_discovery.py` |  |
| kapa_edu_1 | `.devcontainer/devcontainer.json` | 1 | 루트 | `.devcontainer/devcontainer.json` |  |
| kapa_edu_1 | `.github/ISSUE_TEMPLATE/correction.md` | 1 | 루트 | `.github/ISSUE_TEMPLATE/first-correction.md` |  |
| kapa_edu_1 | `.github/ISSUE_TEMPLATE/new-exam-round.md` | 1 | 루트 | `.github/ISSUE_TEMPLATE/first-new-exam-round.md` |  |
| kapa_edu_1 | `.github/ISSUE_TEMPLATE/revision.yml` | 1 | 루트 | `.github/ISSUE_TEMPLATE/first-revision.yml` |  |
| kapa_edu_1 | `.github/PULL_REQUEST_TEMPLATE.md` | 1 | 루트 | `.github/PULL_REQUEST_TEMPLATE/first.md` |  |
| kapa_edu_1 | `.github/dependabot.yml` | 1 | 루트 | `.github/dependabot.yml` |  |
| kapa_edu_1 | `.github/workflows/traffic.yml` | 1 | 루트 | `.github/workflows/traffic.yml` | 기존 루트 파일과 같은 blob |
| kapa_edu_1 | `LICENSE` | 1 | 루트 | `LICENSE` | 기존 루트 파일과 같은 blob |
| kapa_edu_1 | `skills/kapa-practice-set/SKILL.md` | 1 | 루트 | `skills/kapa-practice-set/SKILL.md` | 1차 전용, 이름 충돌 없음 |
| kapa_edu_1 | `tools/changelog_fragments.py` | 1 | 루트 | `tools/changelog_fragments.py` | 기존 루트 파일과 같은 blob |
| kapa_edu_1 | `tools/test_changelog_fragments.py` | 1 | 루트 | `tools/test_changelog_fragments.py` |  |
| kapa_edu_2 | `.devcontainer/devcontainer.json` | 1 | 루트 | `.devcontainer/devcontainer.json` |  |
| kapa_edu_2 | `.github/ISSUE_TEMPLATE/correction.md` | 1 | 루트 | `.github/ISSUE_TEMPLATE/second-correction.md` |  |
| kapa_edu_2 | `.github/ISSUE_TEMPLATE/new-exam-round.md` | 1 | 루트 | `.github/ISSUE_TEMPLATE/second-new-exam-round.md` |  |
| kapa_edu_2 | `.github/PULL_REQUEST_TEMPLATE.md` | 1 | 루트 | `.github/PULL_REQUEST_TEMPLATE/second.md` |  |
| kapa_edu_2 | `.github/dependabot.yml` | 1 | 루트 | `.github/dependabot.yml` |  |
| kapa_edu_2 | `.github/workflows/traffic.yml` | 1 | 루트 | `.github/workflows/traffic.yml` | 기존 루트 파일과 같은 blob |
| kapa_edu_2 | `LICENSE` | 1 | 루트 | `LICENSE` | 기존 루트 파일과 같은 blob |
| kapa_edu_2 | `tools/changelog_fragments.py` | 1 | 루트 | `tools/changelog_fragments.py` | 기존 루트 파일과 같은 blob |
| kapa_edu_2 | `tools/test_changelog_fragments.py` | 1 | 루트 | `tools/test_changelog_fragments.py` |  |
| kapa_edu_1 | `.gitattributes` | 1 | 폐기 | — | 루트 .gitattributes(동일 규칙 + LICENSE -text)가 상위 집합 |
| kapa_edu_1 | `.github/CODEOWNERS` | 1 | 폐기 | — | 루트 .github/CODEOWNERS 에 병합(first/second/shared 경로별 행 추가) |
| kapa_edu_1 | `.github/workflows/ci.yml` | 1 | 폐기 | — | 루트 .github/workflows/ci.yml 로 대체. 시험별 검사 잡 재구성은 관문 2 어댑터 |
| kapa_edu_1 | `.github/workflows/codex-gate.yml` | 1 | 폐기 | — | 루트 codex-gate.yml(비공개 저장소용 중앙 SHA 고정)로 대체 |
| kapa_edu_1 | `.gitignore` | 1 | 폐기 | — | 루트 .gitignore 에 병합(시험별 항목은 first/·second/ 경로로 옮겨 적음) |
| kapa_edu_1 | `CLAUDE.md` | 1 | 폐기 | — | 루트 CLAUDE.md 에 병합(루트 AGENTS.md → first/·second/AGENTS.md 안내) |
| kapa_edu_1 | `NOTICE.md` | 1 | 폐기 | — | 루트 NOTICE.md 에 병합(저작권자 표기를 이전 계정에서 kapanet-dev 로 정정) |
| kapa_edu_1 | `SECURITY.md` | 1 | 폐기 | — | 루트 SECURITY.md 로 대체(구 저장소 전용 제보 주소) |
| kapa_edu_1 | `tools/ci_shared_tools.py` | 1 | 폐기 | — | tools/shared_tools.json 전용 검사기. shared/manifest.json 검사는 shared/tools/verify_legacy_map.py 가 대신함 |
| kapa_edu_1 | `tools/shared_tools.json` | 1 | 폐기 | — | shared/manifest.json 로 명시 대체(§1 2단계) |
| kapa_edu_1 | `tools/test_ci_shared_tools.py` | 1 | 폐기 | — | ci_shared_tools.py 의 테스트. 대상 도구와 함께 폐기 |
| kapa_edu_2 | `.gitattributes` | 1 | 폐기 | — | 루트 .gitattributes(동일 규칙 + LICENSE -text)가 상위 집합 |
| kapa_edu_2 | `.github/CODEOWNERS` | 1 | 폐기 | — | 루트 .github/CODEOWNERS 에 병합(first/second/shared 경로별 행 추가) |
| kapa_edu_2 | `.github/workflows/ci.yml` | 1 | 폐기 | — | 루트 .github/workflows/ci.yml 로 대체. 시험별 검사 잡 재구성은 관문 2 어댑터 |
| kapa_edu_2 | `.github/workflows/codex-gate.yml` | 1 | 폐기 | — | 루트 codex-gate.yml(비공개 저장소용 중앙 SHA 고정)로 대체 |
| kapa_edu_2 | `.gitignore` | 1 | 폐기 | — | 루트 .gitignore 에 병합(시험별 항목은 first/·second/ 경로로 옮겨 적음) |
| kapa_edu_2 | `CLAUDE.md` | 1 | 폐기 | — | 루트 CLAUDE.md 에 병합(루트 AGENTS.md → first/·second/AGENTS.md 안내) |
| kapa_edu_2 | `NOTICE.md` | 1 | 폐기 | — | 루트 NOTICE.md 에 병합(저작권자 표기를 이전 계정에서 kapanet-dev 로 정정) |
| kapa_edu_2 | `SECURITY.md` | 1 | 폐기 | — | 루트 SECURITY.md 로 대체(구 저장소 전용 제보 주소) |
| kapa_edu_2 | `tools/ci_shared_tools.py` | 1 | 폐기 | — | tools/shared_tools.json 전용 검사기. shared/manifest.json 검사는 shared/tools/verify_legacy_map.py 가 대신함 |
| kapa_edu_2 | `tools/shared_tools.json` | 1 | 폐기 | — | shared/manifest.json 로 명시 대체(§1 2단계) |
| kapa_edu_2 | `tools/test_ci_shared_tools.py` | 1 | 폐기 | — | ci_shared_tools.py 의 테스트. 대상 도구와 함께 폐기 |
