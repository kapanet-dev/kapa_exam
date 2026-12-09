<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# kapa_exam — 감정평가사 1차·2차 시험 자료

> **비공식 프로젝트입니다.** 한국산업인력공단(Q-Net), 국토교통부, 한국감정평가사협회와 무관하며, 이들 기관의 승인·후원을 받지 않았습니다. 공식 정답·법령 해석·감정평가 결과를 보증하지 않으니 중요한 판단은 원문과 공식 자료로 확인하세요.
>
> *Unofficial project — not affiliated with or endorsed by HRDK (Q-Net), the Ministry of Land, Infrastructure and Transport (MOLIT), or the Korea Association of Property Appraisers.*

[![visitors](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/kapanet-dev/kapa_exam/traffic/.traffic/badge-views.json)](https://github.com/kapanet-dev/kapa_exam)
[![clones](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/kapanet-dev/kapa_exam/traffic/.traffic/badge-clones.json)](https://github.com/kapanet-dev/kapa_exam)

## 이행 중

이 저장소는 감정평가사 제1차·제2차 시험 자료의 통합 저장소입니다. 지금은 이행 2단계 그림자 구축 중으로, [kapa_edu_1](https://github.com/kapanet-dev/kapa_edu_1)과 [kapa_edu_2](https://github.com/kapanet-dev/kapa_edu_2)의 자료를 바이트 그대로 옮겨 두었습니다. 조판·MCP 재현(관문 2)과 Hugging Face 출력 동일성(관문 3)을 통과하고 전환이 끝나기 전까지는 두 구 저장소가 원본입니다.

## 구성

| 경로 | 용도 |
| --- | --- |
| [`first/`](first/README.md) | 1차 시험 문항·최종 정답·개정 대장과 1차 전용 도구 |
| [`second/`](second/README.md) | 2차 시험 문항과 2차 전용 도구 (공식 모범답안 없음) |
| [`shared/`](shared/README.md) | 1차·2차 공통 도구·LaTeX 스타일·[manifest](shared/manifest.json)·[이동 기록](shared/provenance/ASSIGNMENT.md) |
| [`publishing/`](publishing/README.md) | 주제 분류·통계·Hugging Face 게시 도구 (이행 2단계 후속) |
| [`skills/`](skills/) | 공용 진입 스킬 `kapa-past-exam`, 1차 연습 문제지 스킬 `kapa-practice-set` |

`first/README.md`와 `second/README.md`는 구 저장소 README를 그대로 옮긴 것이라 그 안의 배지·상대 경로는 구 저장소 기준입니다.

[기여 안내](CONTRIBUTING.md) · [보안 신고](SECURITY.md) · [이용 조건·출처 (NOTICE)](NOTICE.md)

## 라이선스

이 저장소의 자체 코드와 문서는 [AGPL-3.0-only](LICENSE)를 따릅니다. 원자료(Q-Net 시험 문항·정답)에는 원출처의 이용 조건이 적용됩니다. 자세한 범위는 [NOTICE.md](NOTICE.md)를 확인하세요.

## English summary

**Migration in progress (step 2 shadow build).** This repository is the merged home of the 1st- and 2nd-stage appraiser exam materials: `first/`, `second/`, `shared/` and `publishing/`. The content of [kapa_edu_1](https://github.com/kapanet-dev/kapa_edu_1) and [kapa_edu_2](https://github.com/kapanet-dev/kapa_edu_2) has been copied byte-for-byte; those repositories remain the source until the switch.
