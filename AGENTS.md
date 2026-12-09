<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# AGENTS.md — 작업 가이드 (사람·AI 에이전트 공통)

이 저장소는 감정평가사 1차·2차 시험 자료의 통합 저장소가 될 예정이며, 현재는 뼈대만 있습니다. 시험 자료는 이행 2단계(재현 관문 통과 후)에 [kapa_edu_1](https://github.com/kapanet-dev/kapa_edu_1)과 [kapa_edu_2](https://github.com/kapanet-dev/kapa_edu_2)에서 옮깁니다. 전환 전까지 두 저장소가 원본입니다.

1. 자격 증명·비밀값은 절대 커밋하지 않고 로그·PR·이슈에도 남기지 않습니다.
2. 자체 파일에는 `SPDX-License-Identifier: AGPL-3.0-only` 헤더를 답니다. 원자료의 조건은 [NOTICE.md](NOTICE.md)를 따릅니다.
3. 기본 브랜치에 직접 커밋하지 말고 작업 브랜치와 PR로 반영합니다. 공통 규칙: [CONVENTIONS.md](https://github.com/kapanet-dev/.github/blob/main/CONVENTIONS.md).
4. 이행 전에는 `first/`, `second/`, `shared/`, `publishing/`에 자료를 넣지 않습니다.
5. 검사: `python -I -B tools/validate.py`, `python -I -B tools/changelog_fragments.py --check`.
