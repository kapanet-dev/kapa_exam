# 변경 이력 (CHANGELOG)

이 저장소의 모든 주요 변경을 기록한다.
- 형식: [Keep a Changelog](https://keepachangelog.com/ko/1.1.0/)
- 버전: [유의적 버전](https://semver.org/lang/ko/)
- 버전 규칙과 릴리스 절차: [docs/RELEASING.md](docs/RELEASING.md)

새 변경은 먼저 `[Unreleased]` 에 쌓는다. 릴리스할 때 버전 제목으로 옮긴다.
새 시험 회차를 추가할 때는 `docs/RELEASING.md` 의 "새 회차 항목 템플릿"을 복사해 쓴다.

## [Unreleased]

- GitHub 저장소 이전 kapanet → kapanet-dev(개인 계정, 2026-12-07): 배지·보안 신고·재사용 워크플로 주소와 CODEOWNERS 갱신. Hugging Face 경로(pacappkor)는 그대로.

- 라이선스 GPL-3.0-only → AGPL-3.0-only (2026-12-06)
- GitHub 조직 이전 pacappkor → kapanet (2026-12-06): 배지·보안 신고·재사용 워크플로 주소를 `https://github.com/kapanet/…`으로 옮기고 CODEOWNERS를 현재 관리 계정으로 바꿈. Hugging Face 경로와 과거 릴리스 링크는 그대로.

- `.github/CODEOWNERS` 에 기본 검토 소유자를 지정하고 CI 외부 액션을 동일 주 버전의 릴리스 커밋 SHA 로 고정했다.

### 추가
- 공유 도구 4개의 SHA-256 매니페스트와 오프라인 CI 검사·단위 테스트를 추가했다. 도구 원본은 변경하지 않았다.
- 조직 템플릿의 일별 방문·복제 집계 워크플로와 README 배지를 추가했다.
- GitHub 비공개 취약점 제보 경로를 안내하는 `SECURITY.md` 를 추가했다.

### 정정
- 문항 내용과 그림 PNG 의 이용 조건을 회차별로 구분했다. Q-Net 공지의 공공누리 제1유형 개방은 2014년 이후이며, 2008–2013년 자료의 별도 재이용 허락은 미확인이다. 과거 전 회차 일괄 적용 안내는 철회한다.
- 2차 공식 모범답안 미공개와 정답·해설 미수록, 비공식 답안·해설 및 전사 내용의 무보증을 명시했다.

### 변경
- 공개 가능한 저장소 정책으로 문서를 갱신하고, 공개 여부와 무관한 자격증명 커밋 금지를 명시했다.

<!--
### 새 회차             ← 새 시험 문제 추가 (회차별 표: docs/RELEASING.md 템플릿)
### 정정                ← 문항 오탈자·표·그림 정정 (파일, 내용, 근거)
### 추가
### 변경
### 삭제
### 호환성 깨짐         ← 폴더 구조·파일명·메타데이터 형식·LaTeX 매크로 변경
-->

## [v0.1.0] - 2026-11-09

한글 LaTeX 빌드 사전 검사와 경량 GitHub Actions CI 를 도입했다(새 도구 → MINOR). 문항·정답 내용 변경은 없다.

### 추가
- GitHub Actions CI는 모든 PR·`main` 푸시·수동 실행에서 단일 작업으로 오프라인 검사를 수행한다. 권한은 `contents: read`이며 비밀정보나 외부 조회를 사용하지 않는다.
- `tools/ci_tests_supervise.py`가 표준 `python -I -B -m unittest discover -s tools -t . -p "test_*.py" -v` 명령을 실행한다. `tools/ci_layout_check.py`는 unittest와 같은 파일명 정규식·패키지 초기화 파일을 검사한다. 감독 프로세스는 외부 프로세스 종료 직후 버퍼를 비차단으로 수집해 경계를 기록하고, 경계 이전의 마지막 unittest 요약 직후 OK와 종료 코드로 완료를 확인한다. 이후 하위 프로세스 출력은 표시만 하고 판정에서 제외한다. 하위 프로세스가 출력 파이프를 유지하면 제한 시간 뒤 수집을 중단하고 경고한다.
- CI Python 보조 스크립트와 이를 호출하는 테스트는 `python -I -B`로 격리 실행하여 도구 폴더의 동명 모듈이 표준 라이브러리를 가리지 않게 하고 바이트코드 생성을 막는다.
- 변경 경로별로 필요한 검사를 선택하고 실행 요약을 기록한다. `tools/ci_base.sh`는 PR 기준·일반 push의 조상·강제 push의 공통 조상을 확인하며, 기준 누락·고아 루트는 전체 검사와 빈 트리 비교로 대체한다. 되감기 push는 전체 검사를 선택하되 새 커밋이 없어 공백 검사를 건너뛴다.
- `tools/ci_integrity.py`는 추적 심볼릭 링크를 거부하고 생성물의 HEAD 정규 파일·바이트 일치 및 무시된 파일을 포함한 전체 작업 트리 청결을 확인한다.
- 검증·생성 현황 최신성·빌드 도구 구문을 검사하며, `latex/**` 변경은 스타일을 읽는 단위 테스트도 선택한다. 공백 검사는 일반 diff의 모든 경로를 검사하고, 빈 트리 비교에서만 `tools/ci_whitespace.sh`에 명시한 기존 원문 문항 파일을 제외한다.
- unittest의 패키지 폴더명 허용 범위를 Python 3.12·3.14와 맞추고, 연속 출력 시 파이프 수집을 대기 바이트 수로 제한해 종료 지연을 막았다. 판정용 메모리에는 경계 이전 stderr만 보관하며 비식별자 폴더·연속 출력·종료 경계 회귀 테스트를 추가했다.
- unittest 요약 뒤 stderr 진단 출력을 허용하고 Python 3.10 인코딩 및 Windows 비차단 파이프 호환성을 보완했다. PR 기준과 HEAD의 공통 조상이 없으면 전체 검사·빈 트리 공백 검사를 선택한다.
- README 에 KTUG 기반 Windows 한글 LaTeX 환경 설정·경로 규칙·번들 글꼴 확인·문제 해결 안내를 추가했다.
- `tools/build.py` 에 UnBatang·UnDotum·Baekmuk Batang(한자 대체 글꼴)·kotex 사전 검사와 경로 경고, `--skip-preflight` 옵션을 추가했다. `python tools/test_build.py` 로 사전 검사 동작을 검증한다.

### 변경
- `tlmgr search --file` 의 정규식 연산자인 `+` 도 실행 명령 대상에서 제외하고, 표준 LaTeX 로더 `RequirePackageWithOptions` 를 토큰 경계를 구분해 인식한다. 옵션 허용·유사 이름 제외와 실제 스타일의 기존 25개 파일 목록을 검증한다.
- 미등록 파일의 `tlmgr search` 실행 명령은 파일명이 `[A-Za-z0-9._-]+` 에 해당할 때만 표시한다. 그 외에는 파일명의 안전한 표현과 제공 패키지 조회 설명만 표시해 셸의 변수·명령 치환을 피한다. 공백·`$HOME`·백틱·괄호·한글 파일명의 회귀 테스트를 추가했다.
- 의존성을 TeX 토큰 단위로 읽어 제어 기호·주석·표시용 명령·옵션의 이스케이프된 중괄호를 구분한다. 누락 파일은 확인된 실제 TeX Live 패키지 설치 명령을, 미등록 파일은 안전한 파일명에 한해 실행 가능한 조회 명령을 안내한다. 실제 스타일의 25개 파일 순서와 오류 하위 테스트의 stderr 초기화를 검증한다.
- 한글 LaTeX 사전 검사가 모든 번들 글꼴(Latin Modern Roman 포함)과 스타일의 직접 패키지 의존성을 실행 시 파싱해 확인한다. 정상 설치는 kpsewhich 일괄 조회 한 번으로 검사하며, 필요하면 파일별 조회로 대체하고 호출당 10초 제한을 유지한다.
- 누락 파일별 TeX Live 설치 안내와 검사 파일 수를 출력하고, README 에 `kotex-utf` 및 전체 설치 해결책을 명시했다. 테스트는 검사 대상 함수를 공유하고 경로 경고 하위 테스트마다 stderr 를 초기화한다.

### 정정
- 문서(Markdown)의 범위 표기 `~` 를 "–" 로 바꿨다. GitHub 는 한 줄에 물결표가 두 개 있으면 그 사이를 취소선으로 표시하기 때문이다(예: `제26~29, 35~37회`).
- `tools/validate.py` 가 Markdown 본문(코드 스팬·코드 블록 제외)의 `~` 를 오류로 잡는다.

### 검증
- `tools/validate.py`: errors 0 / warnings 0
- CI 단위 테스트: Python 3.12·3.14 에서 통과(GitHub Actions 는 Python 3.12)

## [v0.0.0] - 2026-11-08

최초 릴리스. 첫 PR(data/initial-import)이다.

### 새 회차
- 감정평가사 제2차 시험 기출문제 제19회(2008)–제37회(2026)
  - 범위: 229개 문제 파일
  - 과목: 감정평가실무, 감정평가이론, 감정평가 및 보상법규
  - 원본: Q-Net 기출문제 게시판(cst00309). 원본(PDF/HWP 페이지 이미지)과 대조 교정을 마쳤다(`review=proofread-*`)

### 추가
- 문항 형식
  - 과목/회차/번호별 LaTeX 조각 파일
  - 공통 스타일 `latex/kapa-exam.sty`
  - 그림: TikZ 재작성(정확히 옮길 수 있는 경우), 나머지는 최적화한 이미지
- 도구 `tools/`
  - 수집: `pipeline/qnet_fetch.py`
  - 변환: kordoc·rhwp 기반 `pipeline/`
  - 원문 텍스트 대조: `pipeline/text_crosscheck.py`
  - 검증·현황표: `validate.py`
  - 빌드: `build.py`
- 문서
  - README, AGENTS, CLAUDE
  - `docs/STATUS.md`, `docs/SOURCES.md`
  - 작업 스킬 `skills/kapa-past-exam`
- 당시 문항 내용을 전 회차 공공누리 제1유형으로 안내했으나, 이 안내는 `[Unreleased]` 에서 정정·철회했다. 현재 회차별 조건(그림 포함)은 `NOTICE.md` 를 따른다. 저장소 고유 작업물의 당시 라이선스는 GPL-3.0-only 였다.

### 검수
- 사람 검수를 대신해 독립 에이전트가 원본 페이지 이미지와 새 조판 PDF 를 문제별로 대조했다(이슈 #4). 기준은 학생이 같은 정보를 읽어낼 수 있는지이며, 표현 차이는 동일로 본다(예: 표시 무늬, 줄바꿈).
  - 표본: 제26–37회 32개 문제. 검수 모델은 그 파일을 교정·수정하지 않은 모델이다.
  - 오류가 나온 회차는 감정평가실무 전 문제를 다시 대조했다(제26·28·30·31회와 표를 고친 제29회 2번, 제37회 1번, 22개 문제). 모두 통과했다.
- 고친 오류:
  - 페이지 폭을 넘어 오른쪽 열이 잘리던 감정평가실무 표(15개 파일, 제19–37회): 열 너비·줄바꿈·여백을 조정했다. 제28회 3번 표준지 표는 기호를 반복한 두 표로 나눴다. 내용 낱말·숫자 변화는 없다(전후 대조).
  - 제28회 1·2번의 m²·m³ 표기 깨짐 18곳(`\textsuperscript` 의 `\t` 가 탭 문자로 손상)을 고쳤다.
  - 제26회 4번 현황도와 제31회 4번 도면을 원본 그림으로 바꿨다. TikZ 재작성에서 증축부분 위치와 기존 도로 경계선이 원본과 달랐다.
- 조판 정비:
  - 표 앞 문단 구분 4곳
  - 가운뎃점 ㆍ/․ 이 쉼표(、)처럼 보이던 문제
  - 결과: 전 과목 빌드 57/57, Overfull 5pt 초과 0

[Unreleased]: https://github.com/kapanet-dev/kapa_edu_2/compare/v0.1.0...HEAD
[v0.1.0]: https://github.com/pacappkor/kapa_edu_2/compare/v0.0.0...v0.1.0
[v0.0.0]: https://github.com/pacappkor/kapa_edu_2/releases/tag/v0.0.0
