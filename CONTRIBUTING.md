<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# kapa_exam 기여 안내

1. PR에 변경 이유·범위·실행한 검사를 적고, 관련 이슈는 `Refs kapanet-dev/kapa_exam#N` 형식으로 연결합니다. 실행하지 못한 검사는 이유를 적습니다. 비밀값·개인정보·로컬 경로는 예제나 로그에도 넣지 않습니다.
2. 주석을 지원하는 자체 파일의 첫머리에 SPDX 헤더를 붙입니다. 표준 JSON 파일에는 주석을 넣지 않습니다. 사용자에게 보이는 변경은 [변경 기록 조각](changes/README.md)으로 남깁니다.
3. 새 파일을 Git에 추가한 뒤 저장소 루트에서 아래 검사를 실행합니다. 외부 패키지는 필요하지 않습니다.

   ```sh
   python -I -B tools/validate.py
   python -I -B tools/changelog_fragments.py --check
   ```

4. 검토 지적을 수정하거나 근거를 답하고, 해결된 스레드만 닫은 뒤 PR에서 `@codex review`로 재검토를 요청합니다. 현재 PR head의 필수 CI, CodeQL, `codex-review` 상태, Codex 일반 코드 리뷰 완료, 미해결 지적과 스레드가 없음을 확인한 뒤 squash 병합합니다.

자세한 절차는 [공통 작업 규칙](https://github.com/kapanet-dev/.github/blob/main/CONVENTIONS.md)을 참고하세요.

## English summary

Document the reason, scope, and checks for the PR. Add a fragment for user-visible changes. Merge only after required CI, CodeQL and the `codex-review` status pass on the current PR head, the standard Codex code review is complete, and all findings and review threads are resolved.
