---
language:
- ko
license: agpl-3.0
pretty_name: KAPA 감정평가사 제2차 시험 (비공식)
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

## 대상과 용도

- **수험생**: 회차·과목·주제별로 기출 원문을 찾아 답안 구성을 연습하며, 주제별 출제 통계로 학습 범위를 점검합니다.
- **감정평가 실무자**: 시험에서 다룬 법령·이론·실무 쟁점을 원문으로 찾아보고 사내 교육·자료 정리에 활용합니다.
- **연구자·개발자**: 출제 경향 분석, 검색·분류 모델과 문서 조판 도구의 평가용 자료로 씁니다.

이 데이터셋이 **아닌 것**: 2차 시험의 공식 모범답안·채점 기준이 아니며(공식 답안은 공개되지 않았습니다), 법령 해석·법률 검증 결과나 감정평가 결과도 아닙니다. 주제 라벨과 통계는 검토된 편집 분류이며 공식 분류가 아닙니다. 실제 업무·소송·시험 대응에서는 현행 법령과 공식 자료를 직접 확인하세요.

**개인정보**: 시험 문제지 등 공개 시험 자료만 수록하며 응시자 정보, 성명, 연락처 등 개인정보는 포함하지 않습니다.

## English summary

Unofficial dataset by KAPANET-DEV of the Korean Certified Appraiser exam (2nd exam: 156 essay questions, originals only, with no official model answers), rounds 25–37 (2014–2026), transcribed in LaTeX with reviewed topic labels (taxonomy 0.1.1) and per-round topic statistics. Exam texts come from HRDK (Q-Net) under KOGL Type 1 and require the attribution "출처: 한국산업인력공단(Q-Net)"; KAPANET-DEV's transcription, structure and card are AGPL-3.0-only. Originals keep the wording at exam time and may differ from current law. Not official answers, not legal verification, no personal data. Verify files with `provenance.json` hashes and pin a dataset commit (`revision`) for reproducibility.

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
| `revised_answer`, `revised_status`, `ledger_path`, `ledger_revision`, `revised_note` | 앞의 네 열은 모든 행에서 null이고, `revised_note`는 `2차 시험 개정 대장 미제공` 안내입니다. 2차 시험에는 공식 정답·정오표가 없고 이 프로젝트도 개정 대장을 만들지 않았지만, 1차 데이터셋(`revised` 구성)과 같은 열 이름을 유지해 두 시험을 같은 코드로 읽을 수 있도록 열을 삭제하지 않았습니다. 값이 생기면 이 열에 채웁니다. |
| `license`, `source_license`, `attribution` | KAPANET-DEV 라이선스, 원문 이용 조건, 필수 출처표시. |

## 주제 분류와 회차별 통계

`original`의 `topic_primary_id`는 대표 주제 ID, `topic_primary_path_ko`는 `과목 > 영역 > 말단` 형식의 한국어 경로, `topic_secondary_ids`는 보조 주제 ID 목록(없으면 `[]`)입니다. `taxonomy_version`은 `0.1.1`입니다. 영어는 분류표 범위 밖이라 네 열 모두 null로 처리합니다. 이 내보내기에는 영어 문항이 없습니다.

제안 라벨 → 별도 모델의 블라인드 독립 분류 → 불일치 시 제3 모델 판정 → 이해충돌 시 제4 모델 검토를 거쳤습니다. 제안과 블라인드 분류의 과목별 대표 주제 일치율은 91–98%였습니다. 주제 라벨은 검색·학습용 분류이며, 법률적 검증이나 정답 검증을 뜻하지 않습니다. `provenance.json`에 분류표·승인 기록·라벨 묶음·보정본의 SHA-256을 기록합니다.

- **`taxonomy`**: 두 시험에서 공유하는 0.1.1의 활성 말단 전체. `id`, `subject`, `area`(영역 ID), `label_ko`, `path_ko`, `scope_kind`(`current`/`applied`/`historical`), `historical`(역사 범위 여부)을 제공합니다.
- **`topic_stats`**: 수록 원본(25–37회)의 대표 주제만 집계합니다. `subject`, `round`, `area`, `leaf`, `count`, `share`를 제공하며, `leaf`가 null이면 영역 합계, 값이 있으면 말단 합계입니다. `share`는 해당 과목·회차 문항 중 비율(0–1)입니다. 두 수준은 별도로 집계하세요. 0건 항목은 생략합니다.
- **`topic_stats_full`**: 같은 형식의 19–37회 검토 라벨 전수 집계입니다. `original`에 없는 19–24회의 집계도 포함하며, 그 회차 문항의 원문·개별 라벨은 제공하지 않습니다.

## HF에서 표 선택하기

subset(config)은 자료 종류입니다. 문항은 `original`, 분류 체계는 `taxonomy`, 수록 문항의 회차별 집계는 `topic_stats`에서 확인하세요.
각 표의 `train`은 해당 표 전체를 담은 단일 split입니다. 학습·평가용으로 나누지 않았습니다.
문항 정정이나 분류 변경을 반영해 새 판을 발행할 때 집계가 달라질 수 있습니다. 비교할 때는 같은 커밋의 문항과 통계를 사용하세요. 과거 빈도는 출제 예측값이 아닙니다.

## 불러오기

```python
from datasets import load_dataset

original = load_dataset("kapanet-dev/kapa-exam-2nd", "original", revision="<HF_COMMIT_SHA>", split="train")
```

```python
import pandas as pd

original = pd.read_parquet("hf://datasets/kapanet-dev/kapa-exam-2nd/data/original/train.parquet")
```

## 무결성 확인

`provenance.json`은 원본 `kapanet-dev/kapa_exam` 커밋(`source_shas`)과 이 저장소의 각 파일 SHA-256(`file_sha256`, `provenance.json` 자신은 제외)을 기록합니다. Parquet 같은 LFS/Xet 파일은 Hugging Face가 파일 메타데이터에 SHA-256을 함께 제공하므로, 데이터를 다시 내려받지 않고 비교할 수 있습니다. 웹에서는 **Files and versions** 탭에서 파일을 열어 LFS의 SHA256 값을 확인하세요.

```python
import json
from huggingface_hub import HfApi, hf_hub_download

repo, rev = "kapanet-dev/kapa-exam-2nd", "<HF_COMMIT_SHA>"  # 확인할 데이터셋 커밋
manifest = json.load(open(hf_hub_download(repo, "provenance.json", repo_type="dataset", revision=rev), encoding="utf-8"))
infos = HfApi().get_paths_info(repo, sorted(manifest["file_sha256"]), repo_type="dataset", revision=rev, expand=True)
for info in infos:
    expected = manifest["file_sha256"][info.path]
    if info.lfs is not None:  # LFS/Xet: 메타데이터의 sha256만 비교(다운로드 없음)
        print(info.path, "OK" if info.lfs.sha256 == expected else "MISMATCH")
    else:  # README.md 등 작은 일반 파일은 Git blob ID만 제공 → 내려받아 SHA-256 비교
        print(info.path, "작은 일반 파일: 내려받아 hashlib.sha256으로 확인")
```

받은 파일이 한 릴리스와 같은지 재현하려면 위와 같이 `revision`에 데이터셋 커밋 SHA를 고정하고, `load_dataset("kapanet-dev/kapa-exam-2nd", "original", revision="<HF_COMMIT_SHA>")`처럼 같은 값을 계속 사용하세요. `main`은 다음 릴리스에서 바뀔 수 있습니다.

## 출처

- [Q-Net 기출문제](https://www.q-net.or.kr/cst003.do?id=cst00309&gSite=L&gId=60) · [공공누리 적용 공지(5259147)](https://www.q-net.or.kr/cst003.do?id=cst00309&gSite=L&gId=60&artlSeq=5259147)
- [kapanet-dev/kapa_exam@{{source_sha}}](https://github.com/kapanet-dev/kapa_exam/tree/{{source_sha}}/second) (`second/`) · [원자료 목록](https://github.com/kapanet-dev/kapa_exam/blob/{{source_sha}}/second/docs/SOURCES.md) · 구 저장소 kapa_edu_2(삭제됨)에서 옮긴 경로 대응: [`shared/provenance/legacy-map.json`](https://github.com/kapanet-dev/kapa_exam/blob/{{source_sha}}/shared/provenance/legacy-map.json)
- `provenance.json`에 원본 커밋과 파일 해시를 기록합니다([무결성 확인](#무결성-확인)).

## 인용

데이터셋 커밋 SHA는 업로드 때 Hugging Face에서 정해지므로 빌드 시점의 카드에는 넣을 수 없습니다. 아래 `<HF_COMMIT_SHA>`는 사용한 버전의 40자리 커밋 SHA로 바꾸세요. 데이터셋 페이지 **Files and versions** → **History**에서 커밋을 고르거나, `HfApi().dataset_info("kapanet-dev/kapa-exam-2nd").sha`로 현재 `main`의 커밋을 확인할 수 있습니다. 원본 기준은 `kapanet-dev/kapa_exam` 커밋 `{{source_sha}}`입니다.

인용 예시: KAPANET-DEV, *KAPA 감정평가사 제2차 시험*, `kapanet-dev/kapa-exam-2nd`, `original`, revision `<HF_COMMIT_SHA>`, 제25회 감정평가실무 1번. 출처: 한국산업인력공단(Q-Net).

```bibtex
@misc{kapanet_dev_kapa_exam_2nd,
  author = {KAPANET-DEV},
  title = {KAPA 감정평가사 제2차 시험 (비공식)},
  howpublished = {\url{https://huggingface.co/datasets/kapanet-dev/kapa-exam-2nd}},
  note = {Hugging Face dataset, revision <HF_COMMIT_SHA>. 출처: 한국산업인력공단(Q-Net), 공공누리 제1유형}
}
```

## 관련 자료

- [kapanet-dev/kapa-exam-1st](https://huggingface.co/datasets/kapanet-dev/kapa-exam-1st): 감정평가사 제1차 시험 데이터셋(같은 분류표·통계 형식).
- [kapanet-dev/kapa-market-data](https://huggingface.co/datasets/kapanet-dev/kapa-market-data): 공공데이터 기반 부동산 실거래 관측 자료.
- [kapanet-dev/rone-stats](https://huggingface.co/datasets/kapanet-dev/rone-stats): 한국부동산원 R-ONE 주간 아파트 가격지수·월간 지가변동률.
- GitHub: [kapanet-dev/kapa_exam](https://github.com/kapanet-dev/kapa_exam)(시험 원문·이 데이터셋의 빌드 도구) · [kapanet-dev/kapa_skills](https://github.com/kapanet-dev/kapa_skills)(감정평가 작업 절차·비교 자료) · [kapanet-dev/kapa_knowledge](https://github.com/kapanet-dev/kapa_knowledge)(법령·기준 등 근거 자료 저장소) · [kapanet-dev/kapa_mcp](https://github.com/kapanet-dev/kapa_mcp)(기출·근거 검색용 MCP 서버)
- 이용 안내 허브: [kapanet-dev.github.io](https://kapanet-dev.github.io/) — 수험·실무·AI 도구 사용 등 역할별 시작점. AI 도구에서 이 기출을 검색하려면 기본 로컬 MCP `kapa`를 [kapa_mcp 안내](https://kapanet-dev.github.io/kapa_mcp/)대로 설치합니다. 거래 조회 MCP `kapa-data`는 선택이며 `kapa`와 별도로 등록하고, 없어도 `kapa`는 그대로 동작합니다.

## 문의·오류 신고

전사 오류, 정답·분류 오류, 권리 문제는 [kapanet-dev/kapa_exam 이슈](https://github.com/kapanet-dev/kapa_exam/issues)에 회차·과목·문항 번호와 데이터셋 커밋 SHA를 적어 알려 주세요.

## 주제별 출제 통계 / Topic statistics

과거 원문 문항의 대표 주제를 집계한 기술통계입니다. 최근 5회는 33–37회이며 전체 평균에 포함됩니다. 1차는 문항, 2차는 대문항 기준이고 소문항·배점은 세지 않습니다. 1차 부동산학은 27–37회, 나머지는 19–37회입니다. 라벨은 공식 분류가 아닌 검토된 편집 분류입니다.

Descriptive statistics of primary editorial topic labels, not an official classification. The last five rounds (33–37) are included in the overall average. First-exam counts use questions; second-exam counts use main questions, not subquestions or scores. Real estate covers rounds 27–37; other subjects cover 19–37.

아래 영역 표는 분류표(0.1.1)의 대분류(영역) 순서이며, 히트맵은 대분류 머리 행 아래 소분류(말단 주제)를 묶은 2단 세로축으로 상위 주제를 보여 줍니다. Area tables follow the taxonomy order; heatmaps group leaf topics under their area on a two-level axis.

**과거 빈도는 미래 출제를 예측하지 않습니다. / Past frequency does not predict future questions.** 자세한 방법과 수치는 [통계 보고서 / statistics report](stats/REPORT.md)를 참조하세요.

### 감정평가실무 (`appraisal_practice`)

| 영역 / Area | 전체 평균 / All rounds | 최근 5회 / Last 5 |
| --- | ---: | ---: |
| 감정평가실무의 기초 | 24.65% | 25.00% |
| 물건별 감정평가 | 22.11% | 35.00% |
| 목적별 감정평가 | 33.60% | 25.00% |
| 감정평가의 응용 | 19.65% | 15.00% |

![감정평가실무 영역별 회차 비중](stats/2-appraisal_practice-areas.svg)

![감정평가실무 상위 주제 히트맵](stats/2-appraisal_practice-heatmap.svg)

### 감정평가이론 (`appraisal_theory`)

| 영역 / Area | 전체 평균 / All rounds | 최근 5회 / Last 5 |
| --- | ---: | ---: |
| 감정평가의 기초·기능 | 7.89% | 5.00% |
| 가치이론 | 20.35% | 10.00% |
| 시장·지역·개별분석 | 16.58% | 25.00% |
| 감정평가방식 | 13.16% | 15.00% |
| 감정평가절차·보고 | 6.58% | 10.00% |
| 대상·목적별 평가와 응용 | 35.44% | 35.00% |

![감정평가이론 영역별 회차 비중](stats/2-appraisal_theory-areas.svg)

![감정평가이론 상위 주제 히트맵](stats/2-appraisal_theory-heatmap.svg)

### 감정평가 및 보상법규 (`compensation_law`)

| 영역 / Area | 전체 평균 / All rounds | 최근 5회 / Last 5 |
| --- | ---: | ---: |
| 공익사업을 위한 토지 등의 취득 및 보상에 관한 법률 | 35.09% | 25.00% |
| 감정평가 및 감정평가사에 관한 법률 | 18.86% | 30.00% |
| 부동산 가격공시에 관한 법률 | 11.84% | 20.00% |
| 세 법률의 적용·행정구제 | 28.07% | 25.00% |
| 구법(출제 당시) | 4.82% | 0.00% |
| 도시 및 주거환경정비법 | 1.32% | 0.00% |

![감정평가 및 보상법규 영역별 회차 비중](stats/2-compensation_law-areas.svg)

![감정평가 및 보상법규 상위 주제 히트맵](stats/2-compensation_law-heatmap.svg)
