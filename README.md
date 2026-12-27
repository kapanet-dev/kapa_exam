<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# kapa_exam — 감정평가사 1차·2차 시험 자료

> **비공식 프로젝트입니다.** 한국산업인력공단(Q-Net), 국토교통부, 한국감정평가사협회와 무관하며, 이들 기관의 승인·후원을 받지 않았습니다. 공식 정답·법령 해석·감정평가 결과를 보증하지 않으니 중요한 판단은 원문과 공식 자료로 확인하세요.
>
> *Unofficial project — not affiliated with or endorsed by HRDK (Q-Net), the Ministry of Land, Infrastructure and Transport (MOLIT), or the Korea Association of Property Appraisers.*

[![visitors](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/kapanet-dev/kapa_exam/traffic/.traffic/badge-views.json)](https://github.com/kapanet-dev/kapa_exam)
[![clones](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/kapanet-dev/kapa_exam/traffic/.traffic/badge-clones.json)](https://github.com/kapanet-dev/kapa_exam)

## 최신 분류 통계 다운로드

[허브에서 시험 통계 보기](https://kapanet.dev/exams/) · [1차 통계 파일](https://huggingface.co/datasets/kapanet-dev/kapa-exam-1st/tree/main/stats/current) · [2차 통계 파일](https://huggingface.co/datasets/kapanet-dev/kapa-exam-2nd/tree/main/stats/current)

두 시험의 `stats/current/`에는 동일한 CSV 9개와 `manifest.json`이 있습니다. 한 곳에서만 내려받으세요. 1차 출제 빈도는 `first.csv`, 2차 소문항별 분류는 `second_items.csv`, 회차별 주제 집계는 `second_topics.csv`, 여러 소문항이 공유하는 배점은 `group_points.csv`에서 확인할 수 있습니다. 기존 Parquet 주제 통계와 그림은 v3 분류 기준이므로 현행 CSV와 합산하지 마세요.

[통계 파일과 열 설명](publishing/topic-stats/current-export/README.md) · [통계 배포 후보 검증](publishing/hf-exam/current-stats.md)

## 1차 문항의 난이도와 개정 이력

[문항과 조판 후보 선정 기준](difficulty/README.md)을 먼저 확인하세요. 난이도 1~4는 모의고사 구성을 위한 추정치이며 표시 배점은 문항당 2.5점입니다.

[새 빌드](publishing/hf-exam/BUILD.md)의 `original.difficulty`는 출제 당시 문안, `revised.difficulty`는 현재 선택한 문안의 평가입니다. 같은 문항은 `source_path`로 연결하세요. `evaluation_history`에서 각 판의 평가 근거와 조판 가능 여부를 확인할 수 있습니다. 공개 데이터셋에서 이 기능을 쓰려면 해당 판본의 카드에 `evaluation_history`가 있는지 먼저 확인하세요.

## 현재 상태

이 저장소는 감정평가사 제1차·제2차 시험 자료의 통합 저장소입니다. 이 저장소가 1차·2차 시험 자료의 **편집 정본**입니다. 문항·정답·개정 대장·도구의 수정, 이슈·PR은 모두 여기서 합니다. 자료는 이전 저장소 kapa_edu_1(1차)·kapa_edu_2(2차)에서 옮겨 왔으며, 두 저장소는 삭제되었습니다. 구 경로와 새 경로의 대응은 [`shared/provenance/legacy-map.json`](shared/provenance/legacy-map.json)에 기록되어 있습니다. 시험 ID(`edu/1/…`, `edu/2/…`)와 Hugging Face 데이터셋 ID(`kapanet-dev/kapa-exam-1st`, `kapanet-dev/kapa-exam-2nd`)는 그대로입니다.

## 구성

| 경로 | 용도 |
| --- | --- |
| [`first/`](first/README.md) | 1차 시험 문항·최종 정답·개정 대장과 1차 전용 도구 |
| [`second/`](second/README.md) | 2차 시험 문항과 2차 전용 도구 (공식 모범답안 없음) |
| [`shared/`](shared/README.md) | 1차·2차 공통 도구·LaTeX 스타일·[manifest](shared/manifest.json)·[이동 기록](shared/provenance/ASSIGNMENT.md) |
| [`publishing/`](publishing/README.md) | 주제 분류·통계·Hugging Face 게시 도구 |
| [`skills/`](skills/) | 공용 진입 스킬 `kapa-past-exam`, 1차 연습 문제지 스킬 `kapa-practice-set` |

**원본과 개정 문항의 기준 시점**: 원본 문항은 출제 당시의 문구와 공식 정답을 그대로 보존하며, 현행 법령·판례·기준과 다를 수 있습니다. 개정 문항(1차만)은 개정 시점(기준일 `as_of`)의 최신 법령·판례·기준에 따라 수정했으며, 그 이후의 변경은 반영되지 않았을 수 있습니다. 2차 문제는 모두 원본입니다. 자세한 내용: [first/revised/README.md](first/revised/README.md#원본과-개정-문항의-기준-시점).

시험별 사용법(복제·조판·검증 명령)은 각 디렉터리의 README와 AGENTS.md를 보세요. 그 안의 명령은 해당 디렉터리(`first/`, `second/`)에서 실행합니다.

[기여 안내](CONTRIBUTING.md) · [보안 신고](SECURITY.md) · [이용 조건·출처 (NOTICE)](NOTICE.md)

## 라이선스

이 저장소의 자체 코드와 문서는 [AGPL-3.0-only](LICENSE)를 따릅니다. 원자료(Q-Net 시험 문항·정답)에는 원출처의 이용 조건이 적용됩니다. 자세한 범위는 [NOTICE.md](NOTICE.md)를 확인하세요.

## English summary

**Live state.** This repository is the canonical edit source for the 1st- and 2nd-stage appraiser exam materials: `first/`, `second/`, `shared/` and `publishing/`. Make changes, issues and pull requests here. The materials were moved here from the former repositories kapa_edu_1 (1st stage) and kapa_edu_2 (2nd stage), which have been removed; [`shared/provenance/legacy-map.json`](shared/provenance/legacy-map.json) records the old-to-new path mapping. Exam IDs (`edu/1/...`, `edu/2/...`) and the Hugging Face dataset IDs (`kapanet-dev/kapa-exam-1st`, `kapanet-dev/kapa-exam-2nd`) are unchanged.

**Basis dates.** Original questions keep the wording and official answer as set at the exam and may differ from current law and standards. Revised questions (1st stage only) follow the latest law, precedents and standards as of their revision date (the ledger's `as_of`); later changes may not be reflected. All 2nd-stage questions are originals. See [first/revised/README.md](first/revised/README.md#원본과-개정-문항의-기준-시점).

## 전체 Python 검사

Python 3.12(venv와 pip), Git, Bash가 필요합니다. Windows에서는 Git Bash를 사용합니다.
저장소 루트에서 새 파일을 git add로 등록한 뒤 다음 명령을 실행합니다.

```bash
bash tools/ruff-all.sh
bash tools/smoke-ruff.sh
```

첫 명령은 CI의 shared 작업과 같습니다. 임시 환경에 Ruff 0.14.10을 설치하고
`git ls-files -z`로 모든 추적 .py, .pyi, .pyw를 찾습니다. 변경 이력과 무관하게 현재 파일을
`ruff check`와 `ruff format --check`로 한 번씩 검사합니다. 두 명령 모두
`--isolated --target-version py312 --no-cache`를 사용하며 파일을 수정하지 않습니다.
두 번째 명령은 임시 저장소에서 원본·생성물·동결 자료 제외와 정상 파일 통과를 확인하고,
변경이 없는 커밋에서도 편집한 원본과 공백이 있는 .pyw 파일의 F401과 새 하위 폴더의 .pyi 형식 오류를 검출합니다.

다른 저장소에는 실행 스크립트와 tools/ruff_all.py를 함께 옮기고 아래 제외 기준을 조정합니다.

- shared/provenance의 legacy-map.json 및 publishing-origin.json에서 의도적 수정이 없는
  이행 자료는 현재 Git blob 해시가 이행 원본과 같을 때만 제외합니다.
- shared/manifest.json의 해시와 일치하는 공용 빌더와 게시 도구, HF가 생성기 해시를
  고정한 build_stats.py, tools/test_current_stats.py에서 Git 판본과 대조하는 생성기
  5개는 PINS에 경로별로 명시합니다.
- publishing/topic-stats/out은 생성물이며 release-v2·release-v3와
  publishing/exam-topics/subq는 재현용 동결 자료입니다. 시험 원문과 대장 검증은 별도로 유지합니다.

포크 PR에서는 코드 실행 작업을 건너뛰고 필수 validate가 실패합니다.
워크플로 자체를 수정하는 외부 기여는 저장소 승인 정책으로도 통제해야 합니다.

[2차 기출문제 이용 FAQ 검토안](second/FAQ.md)에서 원문 대조와 회차별 조판 방법을 확인할 수 있습니다.
