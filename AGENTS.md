<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# AGENTS.md — 작업 가이드 (사람·AI 에이전트 공통)

이 저장소는 감정평가사 1차·2차 시험 자료의 통합 저장소입니다. 이 저장소가 두 시험의 **편집 정본**이며 시험 자료는 여기서 직접 고칩니다. 자료는 이전 저장소 kapa_edu_1·kapa_edu_2에서 옮겨 왔고 두 저장소는 삭제되었습니다. 구 경로→새 경로 대응은 [shared/provenance/legacy-map.json](shared/provenance/legacy-map.json)에 있으며, 문서·검사·게시 도구는 구 저장소가 있어야 하는 링크나 절차에 의존하지 않습니다.

1. 자격 증명·비밀값은 절대 커밋하지 않고 로그·PR·이슈에도 남기지 않습니다.
2. 자체 파일에는 `SPDX-License-Identifier: AGPL-3.0-only` 헤더를 답니다. 구 저장소에서 옮긴 파일(`shared/provenance/legacy-map.json`의 `mapped`)과 `_orchestrator`에서 바이트 그대로 옮긴 `publishing/` 파일(`shared/provenance/publishing-origin.json`, `intentional_change` 없는 행)은 바이트를 바꾸지 않으므로 헤더 검사에서 제외됩니다. 원자료의 조건은 [NOTICE.md](NOTICE.md)를 따릅니다.
3. 기본 브랜치에 직접 커밋하지 말고 작업 브랜치와 PR로 반영합니다. 공통 규칙: [CONVENTIONS.md](https://github.com/kapanet-dev/.github/blob/main/CONVENTIONS.md).
4. 시험별 작업 규칙은 각 디렉터리의 안내를 따릅니다. 1차: [first/AGENTS.md](first/AGENTS.md), 2차: [second/AGENTS.md](second/AGENTS.md). 명령은 해당 시험 디렉터리(`first/`, `second/`)에서 실행합니다. 빌드·그림 최적화는 시험별 `tools/` 어댑터를 사용하고, LaTeX 스타일과 원본 처리 공용 도구는 [`shared/`](shared/README.md)에 있습니다.
5. 기출문제 수집·변환·검증 절차는 공용 진입 스킬 [skills/kapa-past-exam/SKILL.md](skills/kapa-past-exam/SKILL.md)에서 시작합니다. 같은 이름의 스킬을 시험별로 따로 설치하지 않습니다.
6. 이동 기록: [shared/provenance/ASSIGNMENT.md](shared/provenance/ASSIGNMENT.md), [shared/provenance/legacy-map.json](shared/provenance/legacy-map.json), 공통 도구 목록: [shared/manifest.json](shared/manifest.json), 생산 도구 이동 기록: [shared/provenance/publishing-origin.json](shared/provenance/publishing-origin.json), HF 출력 동일성: [shared/provenance/GATE3.md](shared/provenance/GATE3.md).
7. 검사: `python -I -B tools/validate.py`, `python -I -B tools/changelog_fragments.py --check`, `python -I -B -m unittest discover -s publishing/exam-topics -p test_public_scope.py`(2차 제19–24회 문항별 ID·라벨과 비공개 입력이 저장소에 들어오지 않았는지 검사), `publishing/exam-topics/subq/`를 고쳤다면 `python -I -B -m unittest discover -s publishing/exam-topics/subq -p test_segment.py`(동결 분할기, 약 80초). 구 저장소 대응 검증기는 이행 완료 후 제거했고, `shared/provenance/legacy-map.json`은 이행 커밋 그대로 고정된 기록입니다(CI가 바이트 동일 여부만 확인).
