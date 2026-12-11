---
# SPDX-License-Identifier: AGPL-3.0-only
name: kapa-past-exam
description: 감정평가사 1차·2차 기출문제(1차는 최종 정답 포함)를 Q-Net 에서 수집해 문항별 LaTeX 로 변환하고 원본과 대조·검증하는 공용 진입 절차. 새 회차 추가, 기존 문항 교정, 1차 정답 재확인, 처리 현황 갱신 작업에 사용한다.
---

# kapa-past-exam (공용 진입, 초안)

1차·2차 공통 진입점입니다. 시험별 세부 절차는 아래 안내 문서를 읽고 따릅니다. 같은 이름의 스킬을 시험별로 따로 설치하지 않습니다.

## 1. 대상 확인
- 시험(1차/2차), 회차, (선택) 과목·문항 범위를 확인합니다.
- 편집 정본은 `kapanet-dev/kapa_exam`입니다(1차 `first/`, 2차 `second/`). 자료는 구 저장소 `kapa_edu_1`·`kapa_edu_2`(삭제됨)에서 옮겨 왔으며 구 경로 대응은 `shared/provenance/legacy-map.json`에 있습니다. 작업·이슈는 kapa_exam에서 합니다.
- 자격 증명은 작업 파일·로그·커밋에 남기지 않습니다. 원자료의 회차별 이용 조건은 [NOTICE.md](../../NOTICE.md)를 확인합니다. 2차 제19–24회는 별도 재이용 허락 미확인 상태이며, Q-Net 공지의 2014년 이후 개방을 소급 적용하지 않습니다.

## 2. 시험별 안내
| 시험 | 안내 문서 | 작업 규칙 |
| --- | --- | --- |
| 1차 (문항·최종 정답·개정 대장) | [first/docs/skill-kapa-past-exam.md](../../first/docs/skill-kapa-past-exam.md) | [first/AGENTS.md](../../first/AGENTS.md) |
| 2차 (문항만, 공식 모범답안 없음) | [second/docs/skill-kapa-past-exam.md](../../second/docs/skill-kapa-past-exam.md) | [second/AGENTS.md](../../second/AGENTS.md) |

안내 문서는 구 저장소의 `skills/kapa-past-exam/SKILL.md`를 바이트 그대로 옮긴 것으로, 그 안의 `tools/`·`docs/`·`answers/` 경로는 구 저장소 루트(지금은 `first/` 또는 `second/`) 기준입니다. 공통 도구(`build.py`, `optimize_figures.py`, `pipeline/qnet_fetch.py`·`rhwp_pages.py`·`text_crosscheck.py`)는 `shared/tools/`에 있으며, 새 경로에서 실행하는 어댑터는 이행 관문 2에서 마련합니다.

## 3. 공통 원칙
- 원문·도형·정답은 원본과 대조해 교정하고, 판단할 수 없는 항목은 `\reviewflag{}`와 이슈로 남깁니다.
- 원본 문항은 출제 당시의 문구와 공식 정답을 그대로 보존하며 현행 기준에 맞춰 고치지 않습니다. 1차의 개정 문항은 개정 시점(기준일 `as_of`)의 최신 법령·판례·기준을 따르며, 문항을 보여 주는 문서·PDF·이슈에 이 기준 시점을 밝힙니다([기준 시점](../../first/revised/README.md#원본과-개정-문항의-기준-시점)). 2차 문제는 모두 원본입니다.
- 1차 정답은 서로 다른 두 판독자의 독립 판독과 대조로 확정합니다. 2차에는 정답·해설을 만들지 않습니다.
- 해결하지 않은 이슈에 `Closes`를 쓰지 않습니다. 작업 브랜치 → PR로 반영합니다.
