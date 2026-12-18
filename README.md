<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# kapa_exam — 감정평가사 1차·2차 시험 자료

> **비공식 프로젝트입니다.** 한국산업인력공단(Q-Net), 국토교통부, 한국감정평가사협회와 무관하며, 이들 기관의 승인·후원을 받지 않았습니다. 공식 정답·법령 해석·감정평가 결과를 보증하지 않으니 중요한 판단은 원문과 공식 자료로 확인하세요.
>
> *Unofficial project — not affiliated with or endorsed by HRDK (Q-Net), the Ministry of Land, Infrastructure and Transport (MOLIT), or the Korea Association of Property Appraisers.*

[![visitors](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/kapanet-dev/kapa_exam/traffic/.traffic/badge-views.json)](https://github.com/kapanet-dev/kapa_exam)
[![clones](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/kapanet-dev/kapa_exam/traffic/.traffic/badge-clones.json)](https://github.com/kapanet-dev/kapa_exam)

## 최신 분류 통계 다운로드

[1차 HF](https://huggingface.co/datasets/kapanet-dev/kapa-exam-1st) 또는 [2차 HF](https://huggingface.co/datasets/kapanet-dev/kapa-exam-2nd)의 카드에서 **최신 분류 통계 다운로드**를 확인하세요. 두 곳의 `stats/current/`는 동일한 CSV 5개와 검증용 manifest입니다. 해당 안내가 아직 없으면 [고정판 생성 방법](publishing/topic-stats/current-export/README.md)을 이용하세요. 기존 Parquet·보고서·그림은 v3 분류표 0.1.1 기준입니다.

[HF 카드와 전체 배포 후보 검증](publishing/hf-exam/current-stats.md)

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

## 변경된 Python 검사

Python 3.12(venv·pip), Git과 Bash 4.4 이상에서 저장소 루트 기준으로 실행합니다.
Windows에서는 Git Bash를 사용합니다. 변경을 커밋하고 최신 origin/main을 반영한 뒤 실행하세요.

```bash
bash tools/ruff-changed.sh origin/main
bash tools/smoke-ruff.sh
```

첫 명령은 기준 커밋과 HEAD 사이에서 추가·수정된 수기 Python 파일 전체를 검사합니다.
이름 변경은 새 경로를 검사하며 삭제와 미추적 파일은 제외합니다. 선택 파일에 미커밋 변경이 있거나
기준 커밋이 없으면 실패합니다. CI의 shared 작업은 PR 병합 트리와 base SHA, main 푸시와
직전 SHA, 수동 실행과 HEAD^를 각각 비교합니다. 포크 PR은 코드 실행 작업을 건너뛰므로
필수 validate가 실패합니다. 워크플로 자체를 바꾸는 외부 기여는 저장소 승인 정책으로도 통제해야 합니다.

대상이 있을 때만 임시 환경에 고정된 Ruff 휠을 설치해 check와 format --check를 실행합니다.
두 검사 모두 자동 수정 없이 실행하며 저장소 설정을 읽지 않습니다. 두 번째 명령은 임시 Git 저장소에서
제외·삭제·무변경, 정상 파일, 미사용 import와 형식 오류를 검증합니다.

다른 저장소에서는 tools/ruff-changed.sh의 paths 목록을 해당 수기 경로로 교체합니다.
여기서는 루트·시험별·공용 도구와 pipeline, 게시 도구 및 현행 통계 코드를 포함합니다.
시험 원문·대장·생성 자료·동결 subq 및 release-v*는 범위 밖입니다. 대장 내용 검증은 별도로 유지합니다.
