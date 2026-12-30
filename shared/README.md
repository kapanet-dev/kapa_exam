<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# shared/

> **비공식 프로젝트입니다.** 한국산업인력공단(Q-Net), 국토교통부, 한국감정평가사협회와 무관하며, 이들 기관의 승인·후원을 받지 않았습니다. 공식 정답·법령 해석·감정평가 결과를 보증하지 않으니 중요한 판단은 원문과 공식 자료로 확인하세요.
>
> *Unofficial project — not affiliated with or endorsed by HRDK (Q-Net), the Ministry of Land, Infrastructure and Transport (MOLIT), or the Korea Association of Property Appraisers.*

1차·2차가 함께 쓰는 도구, LaTeX 스타일, 출처·이동 기록입니다.

| 경로 | 내용 |
| --- | --- |
| `tools/` | 두 구 저장소에서 바이트가 같던 공통 도구(`build.py`, `optimize_figures.py`, `pipeline/` 공통 3종, CI 보조 도구와 테스트) |
| `latex/kapa-exam.sty` | 공통 조판 스타일 |
| `manifest.json` | 소유자, 레이아웃 버전, 입력 커밋, 공통 도구·스타일의 blob OID와 SHA-256, 공개 범위, 검증 workflow. 구 `tools/shared_tools.json`을 대체합니다. |
| `provenance/` | 배정표(`ASSIGNMENT.md`)와 구 경로↔새 경로 대응(`legacy-map.json`) |

`shared/` 변경은 1차·2차 양쪽 검증 대상입니다. 빌드·그림 최적화 어댑터는 `first/tools/`와 `second/tools/`에 있습니다. 실행 위치와 옵션은 [공용 스킬](../skills/kapa-past-exam/SKILL.md#3-실행-경로)을 참고합니다.

_English:_ Tools, LaTeX style and provenance shared by both stages. `manifest.json` replaces the former `tools/shared_tools.json`; `provenance/` records the legacy path map. Use the adapters in `first/tools/` or `second/tools/` to build PDFs or optimize figures.
