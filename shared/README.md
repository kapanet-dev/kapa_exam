<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# shared/

1차·2차가 함께 쓰는 도구, LaTeX 스타일, 출처·이동 기록입니다.

| 경로 | 내용 |
| --- | --- |
| `tools/` | 두 구 저장소에서 바이트가 같던 공통 도구(`build.py`, `optimize_figures.py`, `pipeline/` 공통 3종, CI 보조 도구와 테스트) |
| `latex/kapa-exam.sty` | 공통 조판 스타일 |
| `manifest.json` | 소유자, 레이아웃 버전, 입력 커밋, 공통 도구·스타일의 blob OID와 SHA-256, 공개 범위, 검증 workflow. 구 `tools/shared_tools.json`을 대체합니다. |
| `provenance/` | 배정표(`ASSIGNMENT.md`)와 구 경로↔새 경로 대응(`legacy-map.json`) |

`shared/` 변경은 1차·2차 양쪽 검증 대상입니다. 공통 도구는 바이트 불변으로 옮겼으며, 새 경로에 맞춘 빌드·MCP 어댑터는 이행 관문 2에서 다룹니다.

_English:_ Tools, LaTeX style and provenance shared by both stages. `manifest.json` replaces the former `tools/shared_tools.json`; `provenance/` records the legacy path map. Layout adapters for builds and MCP follow in migration gate 2.
