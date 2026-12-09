# 변경 기록 조각

PR마다 `changes/<slug>.md` 파일을 추가하고 변경 사항을 Markdown 글머리표(`- `)로 작성합니다.
`slug`는 `[a-z0-9][a-z0-9._-]{0,79}` 형식입니다.
CI에서는 `python tools/changelog_fragments.py --check`로 검사합니다.
릴리스 시 `python tools/changelog_fragments.py --collect`를 실행하면 조각이 `## [Unreleased]` 목록 끝에 추가되고 조각 파일은 삭제됩니다.
