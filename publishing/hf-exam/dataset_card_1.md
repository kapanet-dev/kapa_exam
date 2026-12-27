---
# SPDX-License-Identifier: AGPL-3.0-only
language:
- ko
license: agpl-3.0
pretty_name: KAPA 감정평가사 제1차 시험 (비공식)
task_categories:
- question-answering
tags:
- real-estate
- korea
- appraisal
- exam
size_categories:
- {{size_category}}
configs:
- config_name: original
  default: true
  data_files:
  - split: train
    path: data/original/train.parquet
- config_name: revised
  data_files:
  - split: train
    path: data/revised/train.parquet
- config_name: evaluation_history
  data_files:
  - split: train
    path: data/evaluation_history/train.parquet
- config_name: taxonomy
  data_files:
  - split: train
    path: data/taxonomy/train.parquet
- config_name: topic_stats
  data_files:
  - split: train
    path: data/topic_stats/train.parquet
- config_name: topic_stats_full
  data_files:
  - split: train
    path: data/topic_stats_full/train.parquet
---

# KAPA 감정평가사 제1차 시험

> **비공식 프로젝트입니다.** 한국산업인력공단(Q-Net), 국토교통부, 한국감정평가사협회와 무관하며, 이들 기관의 승인·후원을 받지 않았습니다. 공식 정답·법령 해석·감정평가 결과를 보증하지 않으니 중요한 판단은 원문과 공식 자료로 확인하세요.
>
> *Unofficial project — not affiliated with or endorsed by HRDK (Q-Net), the Ministry of Land, Infrastructure and Transport (MOLIT), or the Korea Association of Property Appraisers.*

## 대상과 용도

- **수험생**: 회차·과목·주제별로 기출 원문을 찾아 풀고 공식 정답과 개정 대장 기준의 답을 비교하며, 주제별 출제 통계로 학습 범위를 점검합니다.
- **감정평가 실무자**: 시험에서 다룬 법령·이론·실무 쟁점을 원문으로 찾아보고 사내 교육·자료 정리에 활용합니다.
- **연구자·개발자**: 출제 경향 분석, 검색·분류 모델과 문서 조판 도구의 평가용 자료로 씁니다.

이 데이터셋이 **아닌 것**: 공식 자료 자체나 공식 정오표가 아닙니다. `original`의 정답은 Q-Net 최종 정답을 옮긴 것이지만 `revised`의 개정 대장은 KAPANET-DEV의 편집 판단이며, 법령 해석·법률 검증 결과나 감정평가 결과도 아닙니다. 주제 라벨과 통계는 검토된 편집 분류이며 공식 분류가 아닙니다. 실제 업무·소송·시험 대응에서는 현행 법령과 공식 자료를 직접 확인하세요.

**개인정보**: 시험 문제지·정답표 등 공개 시험 자료만 수록하며 응시자 정보, 성명, 연락처 등 개인정보는 포함하지 않습니다.

## English summary

Unofficial dataset by KAPANET-DEV of the Korean Certified Appraiser exam (1st exam: {{question_count}} multiple-choice questions with official answers and a separate `revised` view following accepted revision ledgers), rounds {{round_scope}}, transcribed in LaTeX with reviewed topic labels (taxonomy 0.1.1) and per-round topic statistics. For rounds 25–37, exam text and official answers come from HRDK (Q-Net) under KOGL Type 1 and require the attribution "출처: 한국산업인력공단(Q-Net)"; KAPANET-DEV's transcription, structure and card are AGPL-3.0-only. Originals keep the wording at exam time and may differ from current law. Not official answers, not legal verification, no personal data. Verify files with `provenance.json` hashes and pin a dataset commit (`revision`) for reproducibility.

## 범위와 이용 조건

{{scope_ko}}

KAPANET-DEV의 편집·편성, 데이터 구조, LaTeX 전사·마크업 및 카드는 **AGPL-3.0-only**입니다. 제25–37회 시험 원문과 공식 정답은 [공공누리 제1유형](https://www.kogl.or.kr/info/licenseType1.do)을 유지하며 AGPL로 재라이선스되지 않습니다. 이용·재배포 시 **출처: 한국산업인력공단(Q-Net)** 을 표시하세요. 별도 제3자 권리표시는 텍스트 검색으로 신뢰성 있게 확인할 수 없어, 권리 확인 전까지 PNG 파일은 제외합니다. TikZ/`picture` 코드는 보존하지만 그림 내용에 별도 권리를 부여하지 않습니다.

## 원본과 개정판

> **기준 시점**: 원본 문항(`original`)은 출제 당시의 문구와 공식 정답을 그대로 보존하며, 현행 법령·판례·기준과 다를 수 있습니다. 개정 문항(`revised`)은 개정 시점(기준일 `as_of`)의 최신 법령·판례·기준에 따라 수정했으며, 그 이후의 변경은 반영되지 않았을 수 있습니다. 자세한 기준: [원본과 개정 문항의 기준 시점](https://github.com/kapanet-dev/kapa_exam/blob/main/first/revised/README.md#원본과-개정-문항의-기준-시점).
>
> *Original questions keep the wording and official answer as set at the exam and may differ from current law and standards. Revised questions follow the latest law, precedents and standards as of their revision date (`as_of`); later changes may not be reflected.*

- **`evaluation_history`**는 문항별 1행입니다. `id`는 `source_path`에서 .tex를 뺀 값입니다. `evaluations`의 원문(original)과 대장판(revision)을 판번호·해시·커밋으로 구별합니다. `ledger_json`은 해당 판의 정답·변경·판단 근거·이슈 이력을 보존합니다. `latex`는 평가 문안입니다. 검토 상태는 review_state, 판단은 status, 당시 조판 가능 여부는 eligible_at_evaluation(기록 없으면 null), 현재 후보 여부는 eligible입니다.
- **난이도**는 nullable int32입니다. `original.difficulty`는 원문 자체를 평가해 전 행 1~4로 채웁니다. `revised`와 이력 표의 최상위 값은 현재 선택판의 평가입니다. 풀이 단계(steps), 전문 지식(knowledge), 독해(reading)의 중앙값을 사용하며 피드백 조정 사유는 reason에 기록합니다. 1은 기초, 2는 보통, 3은 심화, 4는 고난도입니다. 실제 정답률과 다를 수 있습니다. evaluation_source가 retrospective인 과거 판본은 당시 점수 기록이 없어 같은 문안을 현 규칙으로 다시 평가했습니다. 과거 판은 현재 조판에서 제외합니다.
- **`original` (기본)**: 당시 시험지의 LaTeX와 공식 정답을 보존합니다. 공식 CSV의 `3`, `1|4`, `1|2|3|4|5`는 각각 단일, 복수, 전원 정답입니다. 정답표와 문제지의 인쇄 번호가 다를 수 있어 회차·교시·과목과 과목 내 순번으로 연결합니다.
- **`revised`**: 원본 문항과 1:1로 대응하는 조판용 뷰입니다. 원문·주제 분류·개정 대장의 기준은 `kapanet-dev/kapa_exam` 커밋 `{{source_sha}}`입니다(원문 `first/`, 개정 대장 `first/revised/`). {{question_count}}문항 중 수락된 대장은 {{accepted_count}}건입니다. 수락된 대장(`review_state: accepted`)에서 `status: revised`이면 `revised/<과목>/<회차>/NN.tex`를 선택합니다. `valid` 및 `answer-changed`는 문안은 원본, 답은 대장 값을 사용합니다. 수락된 대장이 없거나 `unreviewed`이면 원문·원정답과 미검토 안내를 제공합니다. 초안과 제안은 반영하지 않습니다. `has_accepted_revision`은 대장 수락 여부이며, 문안이 바뀌었다는 뜻은 아닙니다.

### 개정판 조판과 업데이트

`(round, subject, question_no)`로 행을 선택하거나 원본과 연결하세요. `common_instructions_latex`가 있으면 과목·회차별로 한 번 넣고, 이어 `revised_latex`를 원본의 [`kapa-exam.sty`](https://github.com/kapanet-dev/kapa_exam/blob/{{source_sha}}/shared/latex/kapa-exam.sty)를 사용하는 문서에 삽입합니다. 이 조각 선택은 upstream `--revised` 조판([`first/tools/build_revised.py --revised`](https://github.com/kapanet-dev/kapa_exam/blob/{{source_sha}}/first/tools/build_revised.py), `shared/tools/build.py`의 공용 조판 도구 사용)과 같습니다. 전체 PDF 래퍼는 포함하지 않습니다. 외부 PNG 참조에는 별도 권리 확인과 원본 회차 기준의 파일 경로가 필요합니다.

답안을 조판할 때는 `revised_answer`를 사용하세요. `revised_latex`가 원본 조각이면 공식 정답 매크로가 남아 있으므로, 새 답을 표시하기 전에 그 매크로(`\answer`, `\answerall`, `\answerunknown`, `\answernote`)를 조각 안에서 숨겨 중복 또는 오래된 답 표시를 피하세요. 개정 대장은 공식 정오표가 아닙니다. `as_of`는 개별 대장이 판단한 기준일이며 최신 법령 적용을 보장하지 않습니다. `pending_amendments`는 예정 근거로, 현재 답에 적용된 근거가 아닙니다.

법령 개정 등으로 `kapa_exam` `first/revised/`의 수락된 대장이 바뀌면 개정 부분을 다시 생성합니다. 릴리스마다 원본 Git 커밋을 `provenance.json`에 기록합니다. 같은 조판 결과를 재현하려면 `load_dataset`의 `revision`에 **Hugging Face 데이터셋 커밋 SHA**를 고정하세요.

## 열 사전

| 공통 열 | 의미 |
|---|---|
| `round`, `year`, `subject`, `subject_ko`, `period` | 회차·연도·과목 ID·인쇄 과목명·교시. |
| `question_no`, `printed_question_no`, `source_path` | 과목 내 순번(조인 키), 인쇄 번호, 원본 TeX의 저장소 상대경로. |
| `common_instructions_latex` | 같은 과목·회차의 원본 `00.tex`, 없으면 null. |
| `has_figure`, `figure_paths`, `figures_included` | 조각 또는 공통 지시문에 그림 참조/환경이 있으면 참. 경로는 원본 저장소 기준 PNG 목록(참고용)이며 `figures_included=false`. |
| `license`, `source_license`, `attribution` | KAPANET-DEV 라이선스, 원문 이용 조건, 필수 출처표시. |

| 구성 | 추가 열과 의미 |
|---|---|
| `original` | `question_latex`: 원본 TeX 전체. `official_answer`, `official_answer_set`, `official_answer_note`: CSV 값 그대로인 정답 문자열, 선택 번호 목록, 원본 비고(없으면 null). |
| `revised` | `revised_latex`, `revised_answer`: 선택된 TeX 전체와 조판할 답(문자열). `has_accepted_revision`, `ledger_status`, `revised_note`: 수락 여부, 대장 상태, 원문·원정답 사용 안내(해당 시). `as_of`, `ledger_revision`, `content_sha256`, `ledger_path`: 대장 기준일·개정 번호·대장 내용의 해시·상대경로. 수락 대장 없으면 대장 필드는 null, 목록은 비어 있습니다. |
| `revised` 목록 | `changes`: 변경 종류(`kind`), 대상(`target`), 요약(`summary`). `basis`, `pending_amendments`: 검토 근거/시행 예정 근거; `law`와 `article`은 법령명·조문 또는 법원·사건번호, 기관·고시번호, 기준서·문단 등이며, `effective_on`, `effective_on_basis`(조항 `provision`/판본 `version`), `role`, `source_url`을 함께 제공합니다. 한 근거에 여러 역할이 있으면 역할별로 한 원소를 두며 역할이 없으면 null입니다. |

## 주제 분류와 회차별 통계

`original`과 `revised`의 `topic_primary_id`는 대표 주제 ID, `topic_primary_path_ko`는 `경제학원론 > 미시경제학 > 무차별곡선` 같은 한국어 경로, `topic_secondary_ids`는 보조 주제 ID 목록(없으면 `[]`)입니다. `taxonomy_version`은 `0.1.1`입니다. 라벨은 원본 문항에 부여했으며 `revised`에서 동일 문항 키로 재사용합니다(개정 문안의 재분류가 아님). 영어는 분류표 범위 밖이라 네 열 모두 null로 처리합니다. 이 내보내기에는 영어 문항이 없습니다.

제안 라벨 → 별도 모델의 블라인드 독립 분류 → 불일치 시 제3 모델 판정 → 이해충돌 시 제4 모델 검토를 거쳤습니다. 제안과 블라인드 분류의 과목별 대표 주제 일치율은 91–98%였습니다. 주제 라벨은 검색·학습용 분류이며, 법률적 검증이나 정답 검증을 뜻하지 않습니다. `provenance.json`에 분류표·승인 기록·라벨 묶음·보정본의 SHA-256을 기록합니다.

- **`taxonomy`**: 두 시험에서 공유하는 0.1.1의 활성 말단 전체. `id`, `subject`, `area`(영역 ID), `label_ko`, `path_ko`, `scope_kind`(`current`/`applied`/`historical`), `historical`(역사 범위 여부)을 제공합니다.
- **`topic_stats`**: 기존 통계 범위(25–37회)의 대표 주제만 집계합니다. `subject`, `round`, `area`, `leaf`, `count`, `share`를 제공하며, `leaf`가 null이면 영역 합계, 값이 있으면 말단 합계입니다. `share`는 해당 과목·회차 문항 중 비율(0–1)입니다. 두 수준은 별도로 집계하세요. 0건 항목은 생략합니다.
- **`topic_stats_full`**: 같은 형식의 19–37회 검토 라벨 전수 집계입니다. 19–24회 960문항을 포함합니다.

{{HF_SUBSET_GUIDE}}

## 불러오기

```python
from datasets import load_dataset

original = load_dataset("kapanet-dev/kapa-exam-1st", "original", split="train")
revised = load_dataset("kapanet-dev/kapa-exam-1st", "revised", revision="<HF_COMMIT_SHA>", split="train")
row = next(r for r in revised if (r["round"], r["subject"], r["question_no"]) == (25, "civil_law", 19))
```

```python
import pandas as pd

original = pd.read_parquet("hf://datasets/kapanet-dev/kapa-exam-1st/data/original/train.parquet")
```

## 무결성 확인

`provenance.json`은 원본 `kapanet-dev/kapa_exam` 커밋(`source_shas`)과 이 저장소의 각 파일 SHA-256(`file_sha256`, `provenance.json` 자신은 제외)을 기록합니다. Parquet 같은 LFS/Xet 파일은 Hugging Face가 파일 메타데이터에 SHA-256을 함께 제공하므로, 데이터를 다시 내려받지 않고 비교할 수 있습니다. 웹에서는 **Files and versions** 탭에서 파일을 열어 LFS의 SHA256 값을 확인하세요.

```python
import json
from huggingface_hub import HfApi, hf_hub_download

repo, rev = "kapanet-dev/kapa-exam-1st", "<HF_COMMIT_SHA>"  # 확인할 데이터셋 커밋
manifest = json.load(open(hf_hub_download(repo, "provenance.json", repo_type="dataset", revision=rev), encoding="utf-8"))
infos = HfApi().get_paths_info(repo, sorted(manifest["file_sha256"]), repo_type="dataset", revision=rev, expand=True)
for info in infos:
    expected = manifest["file_sha256"][info.path]
    if info.lfs is not None:  # LFS/Xet: 메타데이터의 sha256만 비교(다운로드 없음)
        print(info.path, "OK" if info.lfs.sha256 == expected else "MISMATCH")
    else:  # README.md 등 작은 일반 파일은 Git blob ID만 제공 → 내려받아 SHA-256 비교
        print(info.path, "작은 일반 파일: 내려받아 hashlib.sha256으로 확인")
```

받은 파일이 한 릴리스와 같은지 재현하려면 위와 같이 `revision`에 데이터셋 커밋 SHA를 고정하고, `load_dataset("kapanet-dev/kapa-exam-1st", "revised", revision="<HF_COMMIT_SHA>")`처럼 같은 값을 계속 사용하세요. `main`은 다음 릴리스에서 바뀔 수 있습니다.

## 출처

- [Q-Net 기출문제](https://www.q-net.or.kr/cst003.do?id=cst00309&gSite=L&gId=60) · [최종 정답](https://www.q-net.or.kr/cst003.do?id=cst00310&gSite=L&gId=60) · [공공누리 적용 공지(5259147)](https://www.q-net.or.kr/cst003.do?id=cst00309&gSite=L&gId=60&artlSeq=5259147)
- [kapanet-dev/kapa_exam@{{source_sha}}](https://github.com/kapanet-dev/kapa_exam/tree/{{source_sha}}/first) (`first/`) · [원자료 목록](https://github.com/kapanet-dev/kapa_exam/blob/{{source_sha}}/first/docs/SOURCES.md) · 구 저장소 kapa_edu_1(삭제됨)에서 옮긴 경로 대응: [`shared/provenance/legacy-map.json`](https://github.com/kapanet-dev/kapa_exam/blob/{{source_sha}}/shared/provenance/legacy-map.json)
- `provenance.json`에 원본 커밋과 파일 해시를 기록합니다([무결성 확인](#무결성-확인)).

## 인용

데이터셋 커밋 SHA는 업로드 때 Hugging Face에서 정해지므로 빌드 시점의 카드에는 넣을 수 없습니다. 아래 `<HF_COMMIT_SHA>`는 사용한 버전의 40자리 커밋 SHA로 바꾸세요. 데이터셋 페이지 **Files and versions** → **History**에서 커밋을 고르거나, `HfApi().dataset_info("kapanet-dev/kapa-exam-1st").sha`로 현재 `main`의 커밋을 확인할 수 있습니다. 원본 기준은 `kapanet-dev/kapa_exam` 커밋 `{{source_sha}}`입니다.

인용 예시: KAPANET-DEV, *KAPA 감정평가사 제1차 시험*, `kapanet-dev/kapa-exam-1st`, `revised`, revision `<HF_COMMIT_SHA>`, 제25회 민법 19번. 출처: 한국산업인력공단(Q-Net).

```bibtex
@misc{kapanet_dev_kapa_exam_1st,
  author = {KAPANET-DEV},
  title = {KAPA 감정평가사 제1차 시험 (비공식)},
  howpublished = {\url{https://huggingface.co/datasets/kapanet-dev/kapa-exam-1st}},
  note = {Hugging Face dataset, revision <HF_COMMIT_SHA>. 출처: 한국산업인력공단(Q-Net), 공공누리 제1유형}
}
```

## 관련 자료

- [kapanet-dev/kapa-exam-2nd](https://huggingface.co/datasets/kapanet-dev/kapa-exam-2nd): 감정평가사 제2차 시험 데이터셋(같은 분류표·통계 형식).
- [kapanet-dev/kapa-market-data](https://huggingface.co/datasets/kapanet-dev/kapa-market-data): 공공데이터 기반 부동산 실거래 관측 자료.
- [kapanet-dev/rone-stats](https://huggingface.co/datasets/kapanet-dev/rone-stats): 한국부동산원 R-ONE 주간 아파트 가격지수·월간 지가변동률.
- GitHub: [kapanet-dev/kapa_exam](https://github.com/kapanet-dev/kapa_exam)(시험 원문·이 데이터셋의 빌드 도구) · [kapanet-dev/kapa_skills](https://github.com/kapanet-dev/kapa_skills)(감정평가 작업 절차·비교 자료) · [kapanet-dev/kapa_knowledge](https://github.com/kapanet-dev/kapa_knowledge)(법령·기준 등 근거 자료 저장소) · [kapanet-dev/kapa_mcp](https://github.com/kapanet-dev/kapa_mcp)(기출·근거 검색용 MCP 서버)
- 이용 안내 허브: [kapanet.dev](https://kapanet.dev/) — 수험·실무·AI 도구 사용 등 역할별 시작점. AI 도구에서 이 기출을 검색하려면 기본 로컬 MCP `kapa`를 [kapa_mcp 안내](https://kapanet.dev/kapa_mcp/)대로 설치합니다. 거래 조회 MCP `kapa-data`는 선택이며 `kapa`와 별도로 등록하고, 없어도 `kapa`는 그대로 동작합니다.

## 문의·오류 신고

전사 오류, 정답·분류 오류, 권리 문제는 [kapanet-dev/kapa_exam 이슈](https://github.com/kapanet-dev/kapa_exam/issues)에 회차·과목·문항 번호와 데이터셋 커밋 SHA를 적어 알려 주세요.

## 주제별 출제 통계 / Topic statistics

과거 원문 문항의 대표 주제를 집계한 기술통계입니다. 최근 5회는 33–37회이며 전체 평균에 포함됩니다. 1차는 문항, 2차는 대문항 기준이고 소문항·배점은 세지 않습니다. 1차 부동산학은 27–37회, 나머지는 19–37회입니다. 라벨은 공식 분류가 아닌 검토된 편집 분류입니다.

Descriptive statistics of primary editorial topic labels, not an official classification. The last five rounds (33–37) are included in the overall average. First-exam counts use questions; second-exam counts use main questions, not subquestions or scores. Real estate covers rounds 27–37; other subjects cover 19–37.

아래 영역 표는 분류표(0.1.1)의 대분류(영역) 순서이며, 히트맵은 대분류 머리 행 아래 소분류(말단 주제)를 묶은 2단 세로축으로 상위 주제를 보여 줍니다. Area tables follow the taxonomy order; heatmaps group leaf topics under their area on a two-level axis.

**과거 빈도는 미래 출제를 예측하지 않습니다. / Past frequency does not predict future questions.** 자세한 방법과 수치는 [통계 보고서 / statistics report](stats/REPORT.md)를 참조하세요.

### 회계학 (`accounting`)

| 영역 / Area | 전체 평균 / All rounds | 최근 5회 / Last 5 |
| --- | ---: | ---: |
| 재무회계 | 75.00% | 75.00% |
| 원가관리회계 | 25.00% | 25.00% |

![회계학 영역별 회차 비중](stats/1-accounting-areas.svg)

![회계학 상위 주제 히트맵](stats/1-accounting-heatmap.svg)

### 감정평가관계법규 (`appraisal_law`)

| 영역 / Area | 전체 평균 / All rounds | 최근 5회 / Last 5 |
| --- | ---: | ---: |
| 국토의 계획 및 이용에 관한 법률 | 32.24% | 31.50% |
| 건축법 | 10.00% | 10.00% |
| 공간정보의 구축 및 관리 등에 관한 법률 | 5.79% | 10.00% |
| 국유재산법 | 10.00% | 10.00% |
| 도시 및 주거환경정비법 | 5.39% | 10.00% |
| 부동산등기법 | 9.87% | 10.00% |
| 감정평가 및 감정평가사에 관한 법률 | 3.95% | 7.50% |
| 부동산 가격공시에 관한 법률 | 3.95% | 7.50% |
| 동산·채권 등의 담보에 관한 법률 | 1.45% | 2.50% |
| 구법(출제 당시) | 17.37% | 1.00% |

![감정평가관계법규 영역별 회차 비중](stats/1-appraisal_law-areas.svg)

![감정평가관계법규 상위 주제 히트맵](stats/1-appraisal_law-heatmap.svg)

### 민법 (`civil_law`)

| 영역 / Area | 전체 평균 / All rounds | 최근 5회 / Last 5 |
| --- | ---: | ---: |
| 민법총칙 | 49.08% | 49.00% |
| 물권법 | 50.92% | 51.00% |

![민법 영역별 회차 비중](stats/1-civil_law-areas.svg)

![민법 상위 주제 히트맵](stats/1-civil_law-heatmap.svg)

### 경제학원론 (`economics`)

| 영역 / Area | 전체 평균 / All rounds | 최근 5회 / Last 5 |
| --- | ---: | ---: |
| 미시경제학 | 51.18% | 49.50% |
| 거시경제학 | 40.92% | 43.00% |
| 국제경제학 | 7.89% | 7.50% |

![경제학원론 영역별 회차 비중](stats/1-economics-areas.svg)

![경제학원론 상위 주제 히트맵](stats/1-economics-heatmap.svg)

### 부동산학원론 (`real_estate`)

| 영역 / Area | 전체 평균 / All rounds | 최근 5회 / Last 5 |
| --- | ---: | ---: |
| 부동산학 총론 | 11.14% | 11.50% |
| 부동산시장 | 6.59% | 6.50% |
| 부동산정책 | 6.82% | 6.50% |
| 부동산투자 | 11.36% | 10.00% |
| 부동산금융 | 12.95% | 13.00% |
| 부동산개발·관리 | 13.18% | 12.50% |
| 부동산중개 | 4.32% | 4.50% |
| 부동산조세 | 5.00% | 5.00% |
| 부동산감정평가 | 18.64% | 18.50% |
| 부동산경제 | 5.00% | 6.50% |
| 부동산권리분석 | 5.00% | 5.50% |

![부동산학원론 영역별 회차 비중](stats/1-real_estate-areas.svg)

![부동산학원론 상위 주제 히트맵](stats/1-real_estate-heatmap.svg)
