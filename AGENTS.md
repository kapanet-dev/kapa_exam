<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# AGENTS.md — 작업 가이드 (사람·AI 에이전트 공통)

이 저장소는 감정평가사 1차·2차 시험 자료의 통합 저장소입니다. 지금은 이행 2단계 **그림자 구축** 중이며, 전환(3단계) 전까지 [kapa_edu_1](https://github.com/kapanet-dev/kapa_edu_1)과 [kapa_edu_2](https://github.com/kapanet-dev/kapa_edu_2)가 원본입니다. 이 저장소의 시험 자료를 직접 고치지 말고 원본 저장소에서 고칩니다.

1. 자격 증명·비밀값은 절대 커밋하지 않고 로그·PR·이슈에도 남기지 않습니다.
2. 자체 파일에는 `SPDX-License-Identifier: AGPL-3.0-only` 헤더를 답니다. 구 저장소에서 옮긴 파일(`shared/provenance/legacy-map.json`의 `mapped`)과 `_orchestrator`에서 바이트 그대로 옮긴 `publishing/` 파일(`shared/provenance/publishing-origin.json`, `intentional_change` 없는 행)은 바이트를 바꾸지 않으므로 헤더 검사에서 제외됩니다. 원자료의 조건은 [NOTICE.md](NOTICE.md)를 따릅니다.
3. 기본 브랜치에 직접 커밋하지 말고 작업 브랜치와 PR로 반영합니다. 공통 규칙: [CONVENTIONS.md](https://github.com/kapanet-dev/.github/blob/main/CONVENTIONS.md).
4. 시험별 작업 규칙은 각 디렉터리의 안내를 따릅니다. 1차: [first/AGENTS.md](first/AGENTS.md), 2차: [second/AGENTS.md](second/AGENTS.md). 두 문서는 구 저장소의 AGENTS.md를 바이트 그대로 옮긴 것이므로, 그 안의 상대 경로(`tools/`, `latex/` 등)는 구 저장소 루트 기준입니다. 새 경로에 맞춘 정리는 이행 관문 2 이후에 합니다.
5. 기출문제 수집·변환·검증 절차는 공용 진입 스킬 [skills/kapa-past-exam/SKILL.md](skills/kapa-past-exam/SKILL.md)에서 시작합니다. 같은 이름의 스킬을 시험별로 따로 설치하지 않습니다.
6. 이동 기록: [shared/provenance/ASSIGNMENT.md](shared/provenance/ASSIGNMENT.md), [shared/provenance/legacy-map.json](shared/provenance/legacy-map.json), 공통 도구 목록: [shared/manifest.json](shared/manifest.json), 생산 도구 이동 기록: [shared/provenance/publishing-origin.json](shared/provenance/publishing-origin.json), HF 출력 동일성: [shared/provenance/GATE3.md](shared/provenance/GATE3.md).
7. 검사: `python -I -B tools/validate.py`, `python -I -B tools/changelog_fragments.py --check`, `python -I -B shared/tools/verify_legacy_map.py --new-only`(구 저장소 checkout이 있으면 `--new-only` 없이 전체 대조).
