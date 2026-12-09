<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# 이행 2단계 관문 2 기록 (kapa_exam 쪽)

`_orchestrator/ARCH-MIGRATION.md` §1 2단계 관문 2와 §5 개정에 따른 `kapa_exam` 쪽 결과입니다. MCP 쪽 어댑터(`kapa_mcp` `readers.py`·`render.py`·`setup.py`·`upstream_pins.json`)는 이 기록의 범위 밖이며, 필요한 변경은 아래 "MCP 변경 목록"에 적었습니다.

## 1. 어댑터 방식 — 빌더 바이트 불변

- `shared/tools/build.py`는 **바이트 불변**입니다(SHA-256 `2d05e0a5b9e33e4906283c85812d85e1bd4ab96de6ea7c02052f76453f4a3484`, blob `098a52a2ffe40fcad6e9855d7ddec7e6b8b5cae0`). kapa_mcp `_BUILD_HASHES`의 현재 값 그대로 유효합니다. `latex/kapa-exam.sty`도 바이트 불변입니다.
- [`shared/tools/exam_layout.py`](../tools/exam_layout.py)의 `adopt()`가 바이트 불변 공통 도구를 **시험 shim의 이름공간**에서 실행합니다. `__file__`이 shim 경로(`first/tools/build.py` 등)이므로 도구의 `ROOT`가 구 저장소와 같은 위치(시험 디렉터리)가 되고, `build/`·`subjects.json`·과목 디렉터리·`\subimport{../<과목>/<회차>/}` 래퍼가 구 저장소와 바이트 단위로 같습니다.
- `build.py`만 스타일 위치 차이를 보정합니다. 소스를 고치지 않고 두 함수를 감쌉니다.
  - `compile_tex`: 호출 동안 `TEXINPUTS` 앞에 `shared/latex`를 둡니다. 실효 검색 경로는 `.`, `<시험>/latex`(없음), `shared/latex`, TeX 기본 경로입니다(로그에서 `shared/latex/kapa-exam.sty` 로드 확인).
  - `preflight_files`: `ROOT/latex`에 스타일이 없으면 같은 파서로 `shared/latex/kapa-exam.sty`를 읽습니다.
  - 실행 전 `build.py` SHA-256을 `shared/manifest.json`의 builder 값과 대조하고 다르면 거부합니다.
- 시험 shim 8개: `first/tools/`·`second/tools/`의 `build.py`, `optimize_figures.py`, `ci_layout_check.py`, `ci_tests_supervise.py`. 구 저장소 사용법(`cd first && python tools/build.py civil_law/37`)이 그대로 동작하고, `first/tools/build_revised.py`(`runpy.run_path(TOOLS / 'build.py')`)와 `test_revised.py`(`from . import build`)는 **무수정**으로 동작합니다.
- 진입점 [`shared/tools/build_exam.py`](../tools/build_exam.py): `--exam first|second [--tool build|build_revised|optimize_figures] <구 인자>`. cwd를 시험 루트로 바꾸고 해당 shim을 실행합니다.

### 의도적 변경(legacy-map `intentional_change`)

`verify_legacy_map.py`는 `intentional_change`(사유)가 있는 매핑 행만 바이트 차이를 허용하며, 도구 코드(`first|second|shared/tools/**`)와 원문 회차 디렉터리·대장 밖의 `.md` 문서로 한정합니다.

| 경로 | 사유 |
|---|---|
| `first/tools/ci_changes.py` | 저장소 경로→시험 상대 경로 대응, `ci_base.sh` 위치, 기준 대장 `rev:./path` |
| `second/tools/ci_changes.py` | 저장소 경로→시험 상대 경로 대응, `ci_base.sh` 위치 |
| `first/tools/test_revised.py` | PR 선택기 fixture의 `ci_base.sh`·`.gitignore`·`.gitattributes` 출처, 이슈 양식 위치 |
| `first/tools/validate_revised.py` | `--default-bound` CI 변경 대장 조회에 `git diff --relative` |
| `first/revised/README.md` | 대장 PR 검사 명령을 `first/` 기준으로, 폐기된 `ci_shared_tools.py` 대체 |

경로 대응 규칙(`exam_paths`): `<시험>/x` → `x`, `shared/tools/x` → `tools/x`, `shared/latex/x` → `latex/x`, 다른 시험과 `publishing/`은 제외, 그 밖의 저장소 경로(`.github/workflows/`, 루트 `tools/`, `changes/`, `shared/manifest.json` 등)는 이름을 유지해 기존 규칙대로 fail-open. 따라서 `shared/` 공통 도구·스타일 변경은 두 시험 모두 전체 검사를 고릅니다. 접두가 없는 단독 checkout(구 저장소·테스트 fixture)에서는 동작이 바뀌지 않습니다.

## 2. CI 구성 (`.github/workflows/ci.yml`)

| 잡 | 내용 |
|---|---|
| `first-pr-impact` | 구 kapa_edu_1 `changes` 잡. PR만, `first/tools/ci_changes.py` sparse checkout, 대장 전용 PR 판정 |
| `shared` | SPDX, 루트 changelog 조각, `verify_legacy_map.py --new-only`, 루트 `tools/` 테스트, `shared/` 테스트(빌드 사전 검사·어댑터·CI 보조), 빌더·어댑터 구문, `first/`·`second/` 밖 diff 공백, 작업 트리 |
| `first` | 구 kapa_edu_1 `offline-checks`를 `first/`에서: 심볼릭 링크, `ci_changes` 선택, `first/changes` 조각, `validate.py --write-status`, `revised_index.py --check`, 상태 파일 최신, `apply_answers.py --check`, 단위 테스트(`../shared/tools/ci_tests.sh`), 빌드 구문, 생성물·작업 트리, diff 공백 |
| `second` | 구 kapa_edu_2 `offline-checks`를 `second/`에서 같은 방식으로 |
| `validate` (필수) | `always()`로 항상 실행. `shared`·`first`·`second`가 모두 success여야 하고, `first-pr-impact`는 PR에서 success, 그 밖에는 skipped/success. 실패·취소·예상 밖 skip이면 실패 |

경로 필터는 잡을 건너뛰지 않고 각 시험 잡 안의 단계만 줄입니다. 그래서 필수 결과가 항상 보고됩니다. `on:`에도 경로 필터가 없습니다.

## 3. 실제 조판 비교

- 환경: Windows 11, TeX Live 2026 (`XeTeX 3.141592653-2.6-0.999998`), Python 3.14. 같은 엔진·글꼴로 양쪽을 빌드했습니다.
- 구판: `git archive`로 kapa_edu_1 `21b6e8fe310c6e997053eafcb4530469edaa7d62`, kapa_edu_2 `994132808b383aa49bf025999a6955918c108722`를 임시 디렉터리에 풀고 각자의 `tools/build.py`·`tools/build_revised.py`로 빌드.
- 신판: `migrate/step2-shadow` `e439155ef32cf9e24b9d4fe650e1a627b104e51f`(CI 재구성 커밋, 이후 커밋은 기록 문서만)를 `git archive`로 풀고 `shared/tools/build_exam.py --exam …`로 빌드.
- **비결정 메타데이터(사전 열거):** XeTeX/xdvipdfmx 출력에서 시간에 따라 바뀌는 것은 Info 사전의 `/CreationDate`(객체 스트림 안)와 trailer/XRef `/ID` 두 가지뿐입니다. 시간 고정 없이 `appraisal_law/37`을 구·신으로 빌드했을 때 차이는 이 둘뿐이었고(같은 길이 141,009바이트, `pdftotext` 텍스트 동일, `pdftoppm` 72dpi 10쪽 PNG 해시 동일), 비교 빌드는 `SOURCE_DATE_EPOCH=1765324800`, `FORCE_SOURCE_DATE=1`로 이 둘을 고정해 **PDF 전체 SHA-256**을 비교했습니다.

| 사례 | 시험·도구 | 인자 | 쪽 | 래퍼 .tex | PDF SHA-256 (구 = 신) | 결과 |
|---|---|---|---:|---|---|---|
| 1차 원문 회차 | 1차 build | `civil_law/37` | 10 | 동일 | `9cc6d188…ffda8ea` | PASS |
| 1차 원문·정답 숨김 | 1차 build | `--noanswers appraisal_law/37` | 9 | 동일 | `53e4bcda…ba407042` | PASS |
| 1차 수락 개정 | 1차 build_revised | `--revised appraisal_law/37` | 10 | 동일 | `b8c36f48…22ebdd48` | PASS |
| 1차 수락 개정·정답 숨김 | 1차 build_revised | `--revised --noanswers civil_law/25` | 9 | 동일 | `b9810449…0d113` | PASS |
| 2차 실무 36회 2번(표) | 2차 build | `--single appraisal_practice/36/02.tex` | 3 | 동일 | `5da3bc9c…925698de` | PASS |
| 2차 실무 36회 회차(00.tex·표) | 2차 build | `appraisal_practice/36` | 8 | 동일 | `9c98c75c…b72a88c` | PASS |
| 2차 PNG 그림(`figures/`) | 2차 build | `appraisal_practice/31` | 10 | 동일 | `3523e9ec…16fc8b55` | PASS |
| 2차 공통 지시문(00.tex) | 2차 build | `compensation_law/37` | 2 | 동일 | `345ef218…182f95c9` | PASS |
| 여러 대상·지정 순서 | 2차 build | `compensation_law/36 appraisal_theory/35` | 1+2 | 동일 | `53199913…`, `257195b7…` | PASS |

- 순서 지정: `build.py`는 지정 순서를 지원하지 않습니다(`question_dirs`가 과목·회차를 정렬). 위 마지막 사례에서 구·신 모두 `appraisal_theory/35`, `compensation_law/36` 순으로 같은 PDF를 만들었습니다. 문항 단위 순서 지정 선택지는 MCP `selection_driver.py`(스냅숏의 `tools/build.py`를 `runpy`로 사용)의 기능이라 MCP 어댑터 관문에서 비교합니다.
- `--single`은 구판과 마찬가지로 `00.tex`를 포함하지 않습니다(동작 동일).

## 4. 검증기·테스트 (이 브랜치, 새 레이아웃)

| 명령 | 결과 |
|---|---|
| `cd first && python -I -B tools/validate.py --write-status` | 오류 0, 경고 1,072, `docs/STATUS.md`·`status.json` 변경 없음 |
| `cd first && python -I -B tools/revised_index.py --check` | 통과 |
| `cd first && python -I -B tools/apply_answers.py --check` | changed 0, problems 0 |
| `cd first && python -I -B tools/validate_revised.py` | 대장 932, 오류 0, 경고 1,072 |
| `cd second && python -I -B tools/validate.py --write-status` | 오류 0, 경고 0, 상태 파일 내용 변경 없음 |
| `cd first && bash ../shared/tools/ci_tests.sh` | 149 tests OK |
| `cd second && bash ../shared/tools/ci_tests.sh` | 9 tests OK |
| `cd shared && bash tools/ci_tests.sh` | 48 tests OK (`test_exam_layout.py` 9건 포함) |
| `python -I -B -m unittest discover -s tools` (루트) | 8 tests OK |
| `python -I -B shared/tools/exam_layout.py --exam first·second --check-fragments` | 207·10 조각, 오류 0 |
| `python -I -B shared/tools/verify_legacy_map.py --new-only` / `--old …` | OK (전체 모드 결과는 [gate1-full.json](gate1-full.json)) |

## 5. MCP 변경 목록 (kapa_mcp, 이 브랜치 범위 밖)

권장 방식은 **스냅숏을 구 레이아웃으로 계속 구성**하는 것입니다. 그러면 `build.py` 바이트·강화 argv 치환·`selection_driver.py`·`render.py:817` argv가 바뀌지 않습니다. `exam_layout.py`·shim은 MCP 스냅숏에 복사하지 않습니다.

1. `config.py` `REPOSITORIES`, `upstream_pins.json`, `setup.py`: `kapa_exam` 한 저장소(전체 SHA)와 구 `kapa_edu_1`·`kapa_edu_2` 두 핀을 레이아웃별로 표현(예: `layout: "kapa_exam-first-second-shared"`/`"legacy"`). v0.2.1·마지막 승인 4핀 복원 경로 유지, `setup --update`가 사용자 checkout을 덮어쓰지 않는 기존 규칙 유지.
2. 레이아웃 해석기(공통 함수 하나): exam 1/2 → `(시험 루트, subjects.json, build.py 원본, 스타일 원본)`. 새 레이아웃은 `kapa_exam/first|second/`, `kapa_exam/first|second/subjects.json`, `kapa_exam/shared/tools/build.py`, `kapa_exam/shared/latex/kapa-exam.sty`.
3. `render.py:532` `_source_files`: 위 원본 경로를 쓰되 **스냅숏 상대 경로는 구 이름**(`subjects.json`, `tools/build.py`, `latex/kapa-exam.sty`, `<과목>/<회차>/…`)으로 명시 대응. 현재 `_plan_sources`(576)와 `_prepare`(788 부근)가 `path.relative_to(repo)`로 키·복사 위치를 정하므로, `shared/` 파일은 `relative_to`가 실패합니다 → (원본 경로, 스냅숏 경로) 쌍 목록으로 바꿉니다. `plan['source_hashes']` 키도 구 이름을 유지해 기존 계획과 호환.
4. `render.py:565`·`615`·`755`의 `self.workspace / f"kapa_edu_{exam}"` → 해석기 호출.
5. `render.py:578`·`766` `_BUILD_HASHES`: 값 변경 없음(`2d05e0a5…a3484` 유지). 검사 대상 파일만 `kapa_exam/shared/tools/build.py`로. 레이아웃 기록에 `shared/manifest.json` builder 해시와의 일치 확인을 더하면 좋습니다.
6. `render.py:261` jobs_dir 금지 별칭에 `kapa_exam` 추가.
7. `readers.py:27` `REPOS`, `:739`·`:794` `repo = f"kapa_edu_{number}"`, `:1248` `repo == "kapa_edu_1"`, `:103` `_allowed`의 `kapa_edu_` 접두 규칙, `:567` 순회 제외 목록(`tools`, `build`, `latex`, `sources`): ID의 `edu/` 접두는 유지(§5 `kapa-ref/1`)하고 ID→(저장소, 시험 디렉터리) 매핑을 해석기로. 새 레이아웃에서 허용 경로는 `first|second/subjects.json`, `first/answers/answers.csv`, `first|second/docs/SOURCES.md`, `first|second/<과목>/<회차>/<NN>.tex`이고, 순회 제외에 `shared`, `publishing`, `revised`, `changes`, `docs`, `skills`, `tools`를 더합니다. 증거 묶음 앵커 `(repo, path)`는 구 ID 재생을 위해 구 표기를 읽을 수 있어야 합니다.
8. 테스트: `tests/test_render.py`·`test_readers.py`·`test_setup.py`·`test_dependency_pins.py`에 두 레이아웃 fixture, 스냅숏 경로 대응·해시 키 호환·`shared/` 경로 거부/허용 음성 시험, 구 조합 복귀 재검사.
9. 관문 2 나머지(이 브랜치 밖): 깨끗한 홈에서 v0.2.1과 마지막 승인 4핀 후보 각각 복원해 `read_question`, 증거 묶음 검증/재생, 원문/개정 선택, 조회/조판, jobs, 사용자 checkout 비덮어쓰기, 통합 모드 뒤 구 조합 복귀 재검사. MCP `selection_driver` 순서 지정 조판도 이때 구·신 PDF로 비교.

## 6. 남은 일

- 시험별 문서의 상대 경로(`first/README.md`·`second/README.md`·`first|second/AGENTS.md`·`skills/kapa-practice-set/SKILL.md`·시험별 스킬 안내): `cd first`/`cd second` 기준이면 `tools/…`는 shim으로 동작하지만, `latex/` 언급과 배지·구 저장소 링크는 3단계 전에 정리합니다.
- Windows Git Bash에서 `first/`·`second/` 안에서 `ci_whitespace.sh`를 실행하면 `/dev/null` 경로 변환 때문에 실패합니다(`MSYS_NO_PATHCONV=1`로 통과, Linux CI 무관).
