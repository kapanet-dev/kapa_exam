# kapa_exam/second — 감정평가사 제2차 시험 기출문제 (LaTeX)

> **비공식 프로젝트입니다.** 한국산업인력공단(Q-Net), 국토교통부, 한국감정평가사협회와 무관하며, 이들 기관의 승인·후원을 받지 않았습니다. 공식 정답·법령 해석·감정평가 결과를 보증하지 않으니 중요한 판단은 원문과 공식 자료로 확인하세요.
>
> *Unofficial project — not affiliated with or endorsed by HRDK (Q-Net), the Ministry of Land, Infrastructure and Transport (MOLIT), or the Korea Association of Property Appraisers.*

이 문서는 [kapa_exam](https://github.com/kapanet-dev/kapa_exam)의 `second/` 디렉터리 안내입니다. 이 자료의 편집 정본은 kapa_exam이며, 자료는 구 저장소 kapa_edu_2에서 옮겨 왔고 구 저장소는 삭제되었습니다(구 경로 대응: [legacy-map.json](../shared/provenance/legacy-map.json)). 저장소 전체 안내는 [루트 README](../README.md)를 보세요. 이 문서의 명령은 별도 언급이 없으면 `second/` 디렉터리에서 실행합니다.

Q-Net(한국산업인력공단)에 공개된 **감정평가사 제2차 시험** 기출문제를 과목별·회차별·문제별 LaTeX 조각 파일로
정리한 저장소입니다. 2차 시험은 논술형이므로 공식 정답이 공개되지 않으며, 이 저장소에도 정답·해설은 없습니다.

- 범위: 제19회(2008) – 제37회(2026), 19개 회차 × 3과목(교시)
- 처리 현황: [`docs/STATUS.md`](docs/STATUS.md) (자동 생성) · 출처 목록: [`docs/SOURCES.md`](docs/SOURCES.md)
- 작업 절차: [`AGENTS.md`](AGENTS.md) · skill 초안: [`skills/kapa-past-exam/SKILL.md`](../skills/kapa-past-exam/SKILL.md)

> ℹ️ 229개 문제 모두 원본(시험지 PDF/HWP 페이지 이미지)과 대조 교정을 마쳤습니다(`review=proofread-*`). 교정은 AI 에이전트가 수행했으며
> 사람의 표본 검수는 아직입니다.

## 바로 공부하기

1. 빌드 없이 GitHub에서 [감정평가실무 제19회](appraisal_practice/19/)를 열고 [공통 유의사항](appraisal_practice/19/00.tex)과 [문제 1](appraisal_practice/19/01.tex)을 차례로 읽습니다. 파일은 LaTeX 원문입니다. 공통 유의사항은 과목·회차마다 확인하세요.
2. 배점은 문제 본문과 파일 상단의 `points` 메타데이터에서 확인합니다. **공식 정답은 제공되지 않으며**, 이 저장소에도 정답·해설이 없습니다.
3. **모든 문제는 원본입니다.** 출제 당시의 문구를 그대로 보존하며, 현행 법령·판례·기준과 다를 수 있습니다. 2차 시험에는 개정판(현행화) 대장이 없으며, 조판 PDF의 회차 제목 아래에도 이 안내가 인쇄됩니다. 1차의 원본·개정 기준은 [원본과 개정 문항의 기준 시점](../first/revised/README.md#원본과-개정-문항의-기준-시점)을 보세요.
4. 파일 상단 `%% source:`의 게시글 번호와 파일명을 [출처 목록](docs/SOURCES.md)에서 찾아 Q-Net 원본 시험지와 대조하세요. 변환 오류가 있을 수 있습니다. 오류는 문제 경로와 근거를 적어 [kapa_exam Issues](https://github.com/kapanet-dev/kapa_exam/issues)에 제보해 주세요.

## 자료 출처와 이용 조건
- 기출문제: Q-Net 감정평가사 › 기출문제 내려받기 <https://www.q-net.or.kr/cst003.do?id=cst00309&gSite=L&gId=60>
- 게시글 번호(artlSeq)·첨부파일명·SHA-256: `docs/SOURCES.md`, 각 파일의 `%% source:` 줄.
- **이용 조건**: 시험 문항 내용(그림 PNG 포함)의 출처는 한국산업인력공단, Q-Net 입니다. 제25–37회(2014–2026)는 Q-Net 공지(artlSeq=5259147)의 **공공누리 제1유형(출처표시)** 개방 범위입니다. 제19–24회(2008–2013)는 같은 공지의 범위 밖이며 별도 재이용 허락을 확인하지 못했습니다. 관리자가 원자료에 이용 허락을 부여하지 않으며, 재이용 전 권리자 확인이 필요합니다. 저장소 고유의 변환·조판 코드·도구·문서만 **[AGPL-3.0-only](../LICENSE)** 입니다. 자세한 범위와 그림의 권리는 [`NOTICE.md`](../NOTICE.md) 를 확인하세요.
- **공개 정책**: 이 저장소는 공개 저장소입니다. 자격증명·토큰·비밀번호는 절대 커밋하지 않습니다. 보안 제보는 [`SECURITY.md`](../SECURITY.md) 를 따릅니다.
- **비공식 자료·무보증**: 이 저장소는 Q-Net 공식 서비스가 아닙니다. 현재 정답·해설은 없으며, 이 저장소와 관련해 제공되는 답안·해설이 있다면 비공식 자료입니다. 변환된 문항과 답안·해설의 정확성·완전성을 보증하지 않으며, 공식 시험지와 공지를 확인해야 합니다.
- 원본 시험지(PDF/HWP)는 저장소에 넣지 않습니다.

## 디렉터리 구조와 과목 대응

```text
<subject>/<round>/NN.tex      문제 파일 (NN = 시험지의 【문제 NN】 번호)
<subject>/<round>/00.tex      문제 1 앞에 인쇄된 공통 유의사항(있을 때). 표지의 수험자 유의사항·안내문은 제외
<subject>/<round>/figures/    그림 (NN-k.png) — TikZ 로 재현하지 못한 그림만(사진·지적도 등)
../shared/latex/kapa-exam.sty    공통 스타일 (1차와 공유)
tools/build.py                과목·회차별 묶음 PDF 빌드 / 컴파일 검증 (본체는 ../shared/tools/build.py, 이 파일은 second/ 기준 실행 래퍼)
tools/validate.py             구조 검증 + docs/STATUS.md 생성
tools/optimize_figures.py     남은 PNG 그림 용량 최적화
tools/pipeline/               수집·변환 스크립트 (gen2.py, mdtex.py)
subjects.json                 폴더명 ↔ 과목명 대응표
```

| 폴더 | 과목 | 교시 |
|---|---|---|
| `appraisal_practice` | 감정평가실무 | 1교시 |
| `appraisal_theory` | 감정평가이론 | 2교시 |
| `compensation_law` | 감정평가 및 보상법규 | 3교시 |

## 문제 파일 규칙

```latex
%% kapa: exam=2 round=37 year=2026 period=2 subject=appraisal_theory subject_ko=감정평가이론 seq=1 number=1 points=40
%% source: Q-Net 감정평가사 기출문제 (cst00309) artlSeq=5268128 file=raw/1008/5268128/…(2교시_감정평가이론).pdf
%% conversion: kordoc 4.24.51 -> tools/gen2.py (auto); review=pending; flags=none
\begin{longquestion}{【문제 1】}
… (40점) \par
\medskip\noindent 물음 1) … (20점) \par
\end{longquestion}
```

- 한 파일 = 시험지의 【문제 N】 하나(하위 물음·자료·표·그림 포함). 배점은 본문 그대로, 메타데이터 `points` 에도 기록.
- 프리앰블 없는 조각 파일입니다. 다른 문서에 넣을 때는 `\usepackage{kapa-exam}` 후
  `\subimport{<subject>/<round>/}{NN.tex}` (그림 경로가 상대경로이므로 `\subimport` 사용).
- 표는 `tabular`(병합 칸 `\multirow`/`\multicolumn`), 테두리 상자(참조 조문 등)는 `framedtext`, 그림은 `\qfigure`.
- `review` 값: `pending`(자동 변환) / `proofread-<검토자>`(원본 이미지 대조 교정 완료). flags 의미는 AGENTS.md.

### 그림
- 그래프·도식·단순 도면은 문항 파일 안에 **TikZ/pgfplots** 로 재현합니다(라벨·눈금·선 모양을 원본과 동일하게, 원본 대조 후 `flags` 에 `tikz`).
- 정확한 재현이 어려운 그림만 `figures/NN-k.png` 로 두고 `\qfigure` 로 넣으며, `python tools/optimize_figures.py` 로 용량을 줄입니다. SVG 는 XeLaTeX 에서 직접 쓸 수 없어 사용하지 않습니다.

## Codespaces

Codespaces에서 Python 3.12 환경을 사용할 수 있습니다. CI는 별도 Python 의존성을 설치하지 않습니다.
전체 LaTeX PDF 빌드에는 TeX Live를 별도로 설치해야 합니다.
자격 증명은 제공되지 않습니다.

## 개발 환경 (한글 LaTeX)

원문 파일만 읽을 때는 Git만 있으면 됩니다. PDF 조판에는 Python 3.10 이상과 TeX Live 2024 이상 전체 설치가 필요합니다.

### 도구 준비

Windows PowerShell (설치했다면 새 터미널을 여세요):

```powershell
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { winget install --exact --id Git.Git --source winget --accept-package-agreements --accept-source-agreements }
```

macOS (Homebrew가 없으면 [공식 설치 안내](https://brew.sh/)를 먼저 따르세요):

```bash
brew install git
```

Ubuntu·Debian (sudo가 물으면 로그인 암호 입력):

```bash
sudo apt-get update && sudo apt-get install -y git
```

### 전용 복제본 열기

아래부터 같은 터미널을 사용하세요. 이미 복제했다면 기존 파일을 그대로 사용합니다. 다른 저장소이면 중단하세요.

Windows PowerShell:

```powershell
$repo = Join-Path $env:USERPROFILE 'KAPA-local/kapa_exam'
$url = 'https://github.com/kapanet-dev/kapa_exam.git'
if (-not (Test-Path -LiteralPath $repo)) { git clone --depth 1 $url $repo }
if ((git -C $repo remote get-url origin) -ne $url) { throw 'Unexpected checkout' }
Set-Location -LiteralPath (Join-Path $repo 'second')
```

macOS·Linux (bash/zsh):

```bash
repo="$HOME/KAPA-local/kapa_exam"
url='https://github.com/kapanet-dev/kapa_exam.git'
mkdir -p "$HOME/KAPA-local" && { test -d "$repo" || git clone --depth 1 "$url" "$repo"; } && test "$(git -C "$repo" remote get-url origin)" = "$url" && cd "$repo/second"
```

문항 원문 확인 (37회 1번):

Windows PowerShell:

```powershell
Get-Content -Encoding utf8 appraisal_practice/37/01.tex
```

macOS·Linux (bash/zsh):

```bash
cat appraisal_practice/37/01.tex
```

### Windows 설치

[TeX Live 공식 설치기](https://tug.org/texlive/acquire-netinstall.html)의 전체 설치에는 수 GB와 시간이 필요합니다. 기존 전체 설치가 있으면 건너뜁니다. 새 PowerShell에서 버전을 확인하세요.

```powershell
if (-not (Get-Command python -ErrorAction SilentlyContinue) -or -not (python -c "import sys; print(int(sys.version_info >= (3,10)))" | Where-Object { $_ -eq '1' })) { winget install --exact --id Python.Python.3.12 --source winget --accept-package-agreements --accept-source-agreements }
if (-not (Get-Command xelatex -ErrorAction SilentlyContinue)) {
  $stage = New-Item -Type Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))
  Invoke-WebRequest -UseBasicParsing https://mirror.ctan.org/systems/texlive/tlnet/install-tl.zip -OutFile "$stage/tl.zip"
  Expand-Archive "$stage/tl.zip" "$stage/tl"
  & (Get-ChildItem "$stage/tl" -Recurse -Filter install-tl-windows.bat | Select-Object -First 1).FullName -no-interaction
}
```

macOS (MacTeX 전체판):

```bash
brew install python && brew install --cask mactex
export PATH="/Library/TeX/texbin:$PATH"
```

Ubuntu·Debian (TeX Live 2024 이상을 제공하는 배포판):

```bash
sudo apt-get update && sudo apt-get install -y python3 texlive-full
```

버전과 필수 패키지를 확인합니다. XeTeX 버전과 `kotex.sty` 경로가 나와야 합니다. 빌드 도구가 UnBatang·UnDotum·Baekmuk Batang·Latin Modern Roman과 나머지 스타일도 확인합니다.

Windows PowerShell:

```powershell
python --version
xelatex --version
kpsewhich kotex.sty
```

macOS·Linux (bash/zsh):

```bash
python3 --version
xelatex --version
kpsewhich kotex.sty
```

## 빌드 및 검토

37회 한 과목만 조판합니다. 끝에 `1/1 documents compiled`가 나오면 아래 경로의 PDF를 열어 원본 시험지와 대조하세요. 전체 회차가 필요하면 과목 인자 없이 실행합니다.

Windows PowerShell:

```powershell
Set-Location (Join-Path $env:USERPROFILE "KAPA-local/kapa_exam/second")
python tools/build.py appraisal_practice/37
if ($LASTEXITCODE -ne 0) { throw "PDF build failed" }
Get-Item build/appraisal_practice_37.pdf
```

macOS·Linux (bash/zsh):

```bash
cd "$HOME/KAPA-local/kapa_exam/second" && python3 tools/build.py appraisal_practice/37 && ls -lh build/appraisal_practice_37.pdf
```

### 사용 중지

도구를 닫고 아래를 실행하면 이 안내 전용 복제본이 `.saved`로 이동합니다. 원고·생성물은 보존합니다. 백업 이름이 이미 있으면 덮어쓰지 않습니다. 완전히 제거하려면 보존할 변경이 없는지 확인한 뒤 파일 관리자에서 이 `.saved` 폴더만 휴지통으로 옮기세요. 공유 도구는 제거하지 않습니다.

Windows PowerShell:

```powershell
Set-Location $env:USERPROFILE
$repo = Join-Path $env:USERPROFILE 'KAPA-local/kapa_exam'
if ((Test-Path -LiteralPath $repo) -and -not (Test-Path -LiteralPath "$repo.saved")) { Move-Item -LiteralPath $repo -Destination "$repo.saved" }
```

macOS·Linux (bash/zsh):

```bash
cd "$HOME" && repo="$HOME/KAPA-local/kapa_exam"
if [ -d "$repo" ] && [ ! -e "$repo.saved" ]; then mv "$repo" "$repo.saved"; fi
```

## CI

GitHub Actions 는 PR, `main` 푸시, 수동 실행에서 Python 3.12 로 다음을 검사합니다. 워크플로는 kapa_exam 루트의 [`ci.yml`](../.github/workflows/ci.yml)이며, `second/`용 작업(`second`)이 아래 검사를 `second/`에서 실행합니다.

- `python tools/validate.py --write-status`: 구조·배점 경고와 Markdown 본문 범위 표기 검사
- 생성한 `docs/STATUS.md` · `docs/status.json` 이 커밋된 내용과 같은지 확인
- `tools/**/test_*.py` 표준 unittest 탐색 및 패키지 구조·요약 기반 완료 확인(`tools/test_build.py` 포함)
- `python -m py_compile tools/build.py`: 빌드 도구의 Python 구문 검사
- PR 기준 커밋과의 `git diff --check`: 변경 줄 공백 오류 검사

한 작업 안에서 변경 경로에 따라 검사를 선택하고 실행 요약에 표시합니다. Markdown 만 바뀌면
본문 검사를 포함한 구조 검증·현황표 확인만 실행하고, 문항 변경은 구조 검증·현황표 확인을,
`shared/latex/` 변경은 빌드 도구 구문 검사를 실행합니다. `tools/` · 워크플로·분류 불명 경로 변경,
PR 은 존재하는 기준 SHA, 일반 푸시는 조상인 `before` 를 사용합니다. 강제 푸시는 공통 조상을 사용하되 전체 검사합니다.
수동 실행·기준 누락·공통 조상 없음·변경 조회 실패도 전체 검사합니다. 공백 검사는 같은 기준을 사용하며 기준이 없으면 빈 트리, 수동 실행에 부모가 있으면 `HEAD^`, 부모 없는 HEAD 는 항상 빈 트리와 비교합니다.

외부 시험 자료 다운로드·비밀값·TeX 설치는 사용하지 않습니다. 빌드 도구에는 TeX 없는 생성 모드가 없어
PDF 컴파일·실제 글꼴 검사·원본 대조는 로컬 검토 절차로 남깁니다.

### 표준 테스트 탐색과 위협 모델

`second/` 디렉터리에서 `python -I -B tools/ci_tests_supervise.py` 를 실행한다.
감독 실행기는 먼저 `python -I -B tools/ci_layout_check.py` 로 구조만 검사한다.
이 검사는 tools 코드를 import하지 않으며, `tools/**/test_*.py` 파일이 없거나
테스트 파일명이 unittest의 파일명 정규식에 맞지 않으면 실패한다.
패키지 폴더명은 Python 3.12·3.14의 표준 탐색처럼 식별자·예약어 여부를 검사하지 않는다
(`class`, `my-pkg`, `123abc`도 허용).
테스트 폴더에서 `tools/` 까지의 각 폴더에는 `__init__.py` 파일이 있어야 한다.

그다음 `second/` 디렉터리에서 다음 **표준 명령을 그대로** 별도 프로세스로 실행한다.

```sh
python -I -B -m unittest discover -s tools -t . -p "test_*.py" -v
```

Python 3.12·3.14에서 `-I` 와 함께 사용해도 unittest의 `-t .` 가 `second/` 디렉터리를
검색 경로에 추가하므로 tools 패키지를 탐색한다. 별도 로더, import 도달 관찰자,
import 캐시 조작, 완료 표지 없이 표준 unittest의 import·load_tests·skip 동작을 따른다.
테스트는 패키지 import 또는 테스트 파일 자체의 최소한의 형제 경로 설정을 사용한다.
`-B` 는 바이트코드 생성을 막으며 CI는 `PYTHONDONTWRITEBYTECODE=1` 도 설정한다.

stdout·stderr는 그대로 출력하되 판정에 필요한 경계 이전 stderr만 메모리에 보관한다.
성공하려면 종료 코드가 0이고, 외부 테스트 프로세스 종료 직후 이미 버퍼에 있는 stderr를
비차단으로 수집해 경계를 기록한다. 각 수집은 시작 시 대기 중인 바이트 수로 제한하여
계속 출력하는 하위 프로세스도 잠금을 무한히 점유하지 못하며 종료 후 10초 대기를 지킨다.
경계 이전 stderr의 마지막 `Ran N tests` 요약과 그 직후 비어 있지 않은 줄의 `OK` 또는
`OK (...)` 가 모두 있어야 한다. 이후 하위 프로세스 출력은 표시하되 판정에서는 제외한다.
N은 1 이상이어야 하며, 0이면 OK 줄에
`skipped=K` (K ≥ 1)가 있어야 한다. `os._exit(0)` 같은 우발적 조기 종료로 요약이
없거나, 빈 실행·실패 종료·마지막 OK 누락이면 원인을 표시하고 실패한다.

테스트 파일과 패키지 초기화 코드는 PR에서 검토하는 **신뢰된 코드**이며 임의의 코드를
실행할 수 있다. 이 검사는 패키지 구조와 출력 기반 완료 여부만 확인하는 것이지,
파일별 탐색 도달·모든 테스트의 실행을 증명하거나 샌드박스·악성 테스트 방어를 제공하지 않는다.
신뢰된 load_tests나 result.stop()의 동작도 표준 unittest에 맡긴다.
고의적인 출력 위조나 우회는 CI가 아니라 코드 리뷰에서 차단한다.

## 버전과 변경 이력

- 변경 내용: [CHANGELOG.md](CHANGELOG.md)
- 버전 규칙과 새 회차 추가 절차: [docs/RELEASING.md](docs/RELEASING.md)
  - 새 시험 회차를 추가하면 MINOR 를 올린다.
