<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# 변경 기록 조각

PR마다 `changes/<slug>.md` 파일을 추가하고 변경 사항을 Markdown 글머리표(`- `)로 작성합니다.
`slug`는 `[a-z0-9][a-z0-9._-]{0,79}` 형식입니다.
CI에서는 `python tools/changelog_fragments.py --check`로 검사합니다.
릴리스 시 `python tools/changelog_fragments.py --collect`는 `CHANGELOG.md`의 `## [Unreleased]` 목록에 조각을 추가하고 파일을 삭제합니다(`CHANGELOG.md`는 첫 릴리스 준비 때 만듭니다).
