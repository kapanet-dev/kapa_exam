---
language:
- ko
license: agpl-3.0
pretty_name: KAPA 감정평가사 제2차 시험
task_categories:
- question-answering
configs:
- config_name: original
  default: true
  data_files:
  - split: train
    path: data/original/train.parquet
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

# KAPA 감정평가사 제2차 시험

> **비공식 프로젝트입니다.** 한국산업인력공단(Q-Net), 국토교통부, 한국감정평가사협회와 무관하며, 이들 기관의 승인·후원을 받지 않았습니다. 공식 정답·법령 해석·감정평가 결과를 보증하지 않으니 중요한 판단은 원문과 공식 자료로 확인하세요.
>
> *Unofficial project — not affiliated with or endorsed by HRDK (Q-Net), the Ministry of Land, Infrastructure and Transport (MOLIT), or the Korea Association of Property Appraisers.*

## 범위와 이용 조건

`original`은 제25–37회(2014–2026)의 서술형 156문항을 수록합니다. 회차당 감정평가실무·감정평가이론·감정평가 및 보상법규 3과목이며 과목당 4문항입니다. 제19–24회(2008–2013)는 Q-Net 개방 공지 범위 밖이고 재배포 허락이 확인되지 않아 제외했습니다. 공식 모범답안은 공개되지 않았으며 이 데이터셋은 정답·해설·개정판을 제공하지 않습니다. **모든 문항은 원본입니다.** 출제 당시의 문구를 그대로 보존하며, 현행 법령·판례·기준과 다를 수 있습니다(*all questions are originals as set at the exam and may differ from current law and standards*). `train`은 전체 데이터의 저장 분할명입니다.

KAPANET-DEV의 편집·편성, 데이터 구조, LaTeX 전사·마크업과 카드는 **AGPL-3.0-only**입니다. 시험 원문은 [공공누리 제1유형](https://www.kogl.or.kr/info/licenseType1.do)을 유지하며 AGPL로 재라이선스되지 않습니다. 이용·재배포 시 **출처: 한국산업인력공단(Q-Net)** 을 표시하세요. 별도 제3자 권리표시는 텍스트 검색으로 신뢰성 있게 확인할 수 없어, 권리 확인 전까지 그림 PNG 파일은 제외합니다. TikZ/`picture` 환경은 LaTeX에 보존되며 코드의 라이선스가 그림 내용의 권리를 바꾸지 않습니다.

| 열 | 의미 |
|---|---|
| `round`, `year`, `subject`, `subject_ko`, `period` | 회차·연도·과목 ID·인쇄 과목명·교시. |
| `question_no`, `printed_question_no`, `source_path` | 과목 내 순번, 인쇄 번호 및 원본 TeX 상대경로. |
| `question_latex`, `common_instructions_latex` | 원본 UTF-8 TeX 조각 전체, 같은 과목·회차의 원본 `00.tex`(없으면 null). |
| `has_figure`, `figure_paths`, `figures_included` | 조각 또는 공통 지시문의 그림 존재 여부와 참고용 원본 저장소 상대경로. PNG 파일은 제공하지 않아 `figures_included=false`입니다. |
| `official_answer`, `official_answer_set`, `official_answer_note` | 모두 null. 2차 시험의 공식 정답을 제공하지 않습니다. |
| `revised_answer`, `revised_status`, `ledger_path`, `ledger_revision`, `revised_note` | 개정 관련 필드는 null; `revised_note`는 대장 미제공 안내입니다. |
| `license`, `source_license`, `attribution` | KAPANET-DEV 라이선스, 원문 이용 조건, 필수 출처표시. |

## 주제 분류와 회차별 통계

`original`의 `topic_primary_id`는 대표 주제 ID, `topic_primary_path_ko`는 `과목 > 영역 > 말단` 형식의 한국어 경로, `topic_secondary_ids`는 보조 주제 ID 목록(없으면 `[]`)입니다. `taxonomy_version`은 `0.1.1`입니다. 영어는 분류표 범위 밖이라 네 열 모두 null로 처리합니다. 이 내보내기에는 영어 문항이 없습니다.

제안 라벨 → 별도 모델의 블라인드 독립 분류 → 불일치 시 제3 모델 판정 → 이해충돌 시 제4 모델 검토를 거쳤습니다. 제안과 블라인드 분류의 과목별 대표 주제 일치율은 91–98%였습니다. 주제 라벨은 검색·학습용 분류이며, 법률적 검증이나 정답 검증을 뜻하지 않습니다. `provenance.json`에 분류표·승인 기록·라벨 묶음·보정본의 SHA-256을 기록합니다.

- **`taxonomy`**: 두 시험에서 공유하는 0.1.1의 활성 말단 전체. `id`, `subject`, `area`(영역 ID), `label_ko`, `path_ko`, `scope_kind`(`current`/`applied`/`historical`), `historical`(역사 범위 여부)을 제공합니다.
- **`topic_stats`**: 수록 원본(25–37회)의 대표 주제만 집계합니다. `subject`, `round`, `area`, `leaf`, `count`, `share`를 제공하며, `leaf`가 null이면 영역 합계, 값이 있으면 말단 합계입니다. `share`는 해당 과목·회차 문항 중 비율(0–1)입니다. 두 수준은 별도로 집계하세요. 0건 항목은 생략합니다.
- **`topic_stats_full`**: 같은 형식의 19–37회 검토 라벨 전수 집계입니다. `original`에 없는 19–24회의 집계도 포함하며, 그 회차 문항의 원문·개별 라벨은 제공하지 않습니다.

## 불러오기

```python
from datasets import load_dataset

original = load_dataset("kapanet-dev/kapa-exam-2nd", "original", revision="<HF_COMMIT_SHA>", split="train")
```

```python
import pandas as pd

original = pd.read_parquet("hf://datasets/kapanet-dev/kapa-exam-2nd/data/original/train.parquet")
```

## 출처 및 인용

- [Q-Net 기출문제](https://www.q-net.or.kr/cst003.do?id=cst00309&gSite=L&gId=60) · [공공누리 적용 공지(5259147)](https://www.q-net.or.kr/cst003.do?id=cst00309&gSite=L&gId=60&artlSeq=5259147)
- [kapanet-dev/kapa_exam@{{source_sha}}](https://github.com/kapanet-dev/kapa_exam/tree/{{source_sha}}/second) (`second/`) · [원자료 목록](https://github.com/kapanet-dev/kapa_exam/blob/{{source_sha}}/second/docs/SOURCES.md) · 구 저장소 kapa_edu_2(삭제됨)에서 옮긴 경로 대응: [`shared/provenance/legacy-map.json`](https://github.com/kapanet-dev/kapa_exam/blob/{{source_sha}}/shared/provenance/legacy-map.json)
- `provenance.json`에 원본 커밋과 파일 해시를 기록합니다. 인용할 때 데이터셋 커밋 SHA를 명시하세요: KAPANET-DEV, *KAPA 감정평가사 제2차 시험*, `kapanet-dev/kapa-exam-2nd`, `original`, revision `<HF_COMMIT_SHA>`, 제25회 감정평가실무 1번. 출처: 한국산업인력공단(Q-Net).

## 주제별 출제 통계 / Topic statistics

과거 원문 문항의 대표 주제를 집계한 기술통계입니다. 최근 5회는 33–37회이며 전체 평균에 포함됩니다. 1차는 문항, 2차는 대문항 기준이고 소문항·배점은 세지 않습니다. 1차 부동산학은 27–37회, 나머지는 19–37회입니다. 라벨은 공식 분류가 아닌 검토된 편집 분류입니다.

Descriptive statistics of primary editorial topic labels, not an official classification. The last five rounds (33–37) are included in the overall average. First-exam counts use questions; second-exam counts use main questions, not subquestions or scores. Real estate covers rounds 27–37; other subjects cover 19–37.

**과거 빈도는 미래 출제를 예측하지 않습니다. / Past frequency does not predict future questions.** 자세한 방법과 수치는 [통계 보고서 / statistics report](stats/REPORT.md)를 참조하세요.

### 감정평가실무 (`appraisal_practice`)

| 영역 / Area | 전체 평균 / All rounds | 최근 5회 / Last 5 |
| --- | ---: | ---: |
| 감정평가의 응용 | 19.65% | 15.00% |
| 물건별 감정평가 | 22.11% | 35.00% |
| 감정평가실무의 기초 | 24.65% | 25.00% |
| 목적별 감정평가 | 33.60% | 25.00% |

![감정평가실무 영역별 회차 비중](stats/2-appraisal_practice-areas.svg)

![감정평가실무 상위 주제 히트맵](stats/2-appraisal_practice-heatmap.svg)

### 감정평가이론 (`appraisal_theory`)

| 영역 / Area | 전체 평균 / All rounds | 최근 5회 / Last 5 |
| --- | ---: | ---: |
| 대상·목적별 평가와 응용 | 35.44% | 35.00% |
| 감정평가의 기초·기능 | 7.89% | 5.00% |
| 시장·지역·개별분석 | 16.58% | 25.00% |
| 감정평가방식 | 13.16% | 15.00% |
| 감정평가절차·보고 | 6.58% | 10.00% |
| 가치이론 | 20.35% | 10.00% |

![감정평가이론 영역별 회차 비중](stats/2-appraisal_theory-areas.svg)

![감정평가이론 상위 주제 히트맵](stats/2-appraisal_theory-heatmap.svg)

### 감정평가 및 보상법규 (`compensation_law`)

| 영역 / Area | 전체 평균 / All rounds | 최근 5회 / Last 5 |
| --- | ---: | ---: |
| 감정평가 및 감정평가사에 관한 법률 | 18.86% | 30.00% |
| 공익사업을 위한 토지 등의 취득 및 보상에 관한 법률 | 35.09% | 25.00% |
| 부동산 가격공시에 관한 법률 | 11.84% | 20.00% |
| 구법(출제 당시) | 4.82% | 0.00% |
| 세 법률의 적용·행정구제 | 28.07% | 25.00% |
| 도시 및 주거환경정비법 | 1.32% | 0.00% |

![감정평가 및 보상법규 영역별 회차 비중](stats/2-compensation_law-areas.svg)

![감정평가 및 보상법규 상위 주제 히트맵](stats/2-compensation_law-heatmap.svg)
