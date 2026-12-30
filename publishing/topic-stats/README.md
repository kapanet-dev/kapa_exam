<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# 주제 통계 생성기

로컬 HF 빌드의 `topic_stats`, `topic_stats_full`, `taxonomy` Parquet만 읽습니다. 원문은 읽지 않습니다. 두 통계 config의 중첩 회차 일치, 분류·합계·비중·범위를 검사한 후 `out/REPORT.md`, SVG, 소분류 행렬 CSV를 씁니다. 대분류(`area`)·소분류(`leaf`)의 표시 순서는 HF taxonomy config에 순서 열이 없어 SHA-256으로 고정된 분류표 릴리스(`publishing/exam-topics/releases/taxonomy-0.1.1.json`, `--taxonomy`로 변경 가능)에서 읽으며, HF config와 ID·영역·이름이 하나라도 다르면 실패합니다. 행렬은 대분류 순서 → 소분류 순서로 정렬되고, Markdown 표는 대분류를 묶음의 첫 행에만 보여 주며, 히트맵은 대분류 머리 행 아래에 소분류를 두는 2단 세로축이고, `<exam>-<subject>-topic-matrix.csv`는 모든 행에 `major`·`minor`와 순서 열(`major_order`, `minor_order`)을 가집니다(소계 행 없음). `release-v2/`·`release-v3/`는 게시된 v2·v3 릴리스의 동결 생성기·산출물이며 수정하지 않습니다(`release-v3/out/`에는 v3 provenance가 인용하는 행렬 CSV도 있음). Python 3.14 및 고정 PyArrow를 사용하며 SVG는 표준 라이브러리로 직접 생성합니다. 최초 패키지 설치에는 네트워크가 필요하지만 빌드·테스트는 오프라인으로 동작합니다.

HF Parquet 작성기는 PyArrow 24.0.0을 유지합니다. 현재 통계는 별도 환경의 PyArrow 26.0.1로 기존 Parquet을 읽습니다. v2·v3 재현에는 각 동결 디렉터리의 24.0.0을 사용합니다. CI는 모든 Dependabot pip 설정에서 주제 통계와 동결 디렉터리를 제외하는지 확인합니다. HF 작성기 PyArrow는 정기 버전 갱신 허용 목록에 넣지 않습니다. 보안 갱신을 차단하는 ignore 규칙은 추가하지 않습니다. CI는 HF requirements.txt에서 PyArrow와 PyYAML의 고정 버전만 추출해 설치합니다. 현재 통계 의존성을 수동으로 갱신할 때는 동일 입력으로 25개 산출물을 전부 대조하고 `STATS_GENERATOR_SHA256`과 생성기 기록을 함께 갱신합니다. 양 시험의 next provenance에 이 해시가 들어가므로 이전 후보의 검증 결과를 재사용하지 않습니다.

kapa_exam 저장소 루트에서 실행합니다. `build_stats.py`는 HF 빌드 provenance에 해시가 고정되어 있어 수정하지 않으므로, 기본 `--source`(`publishing/hf-exam`)에는 빌드가 없습니다. 먼저 `publishing/hf-exam/BUILD.md`대로 빌드한 디렉터리를 `--source`로, 새 디렉터리를 `--out`으로 주고, 결과를 검토 고정본 `publishing/topic-stats/out/`과 해시로 비교합니다. 아래 테스트는 같은 빌드의 집계 파일을 재사용합니다.

```powershell
$scratch = Join-Path ([IO.Path]::GetTempPath()) ('stats-' + [guid]::NewGuid().ToString('N').Substring(0,8))
py -3.14 -m venv "$scratch/venv"
if ($LASTEXITCODE) { throw 'venv creation failed' }
$python = "$scratch/venv/Scripts/python.exe"
& $python -m pip --isolated install -r publishing/hf-exam/requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
& $python -I -B publishing/hf-exam/build_exam.py --release v2 --private-labels "<private exam-topics directory>" --out-1st "$scratch/build/output-1st" --out-2nd "$scratch/build/output-2nd"
if ($LASTEXITCODE) { throw 'Exam build failed' }
py -3.14 -m venv "$scratch/stats-env"
if ($LASTEXITCODE) { throw 'Stats venv creation failed' }
$statsPython = "$scratch/stats-env/Scripts/python.exe"
& $statsPython -I -m pip --isolated install -r publishing/topic-stats/requirements.txt
if ($LASTEXITCODE) { throw 'Stats dependency installation failed' }
& $statsPython -I -B publishing/topic-stats/build_stats.py --source "$scratch/build" --out "$scratch/stats"
if ($LASTEXITCODE) { throw 'Build failed' }
& $python -I -B -m unittest discover -s publishing/hf-exam -p test_stats_pins.py
if ($LASTEXITCODE) { throw 'Pin checks failed' }
& $statsPython -I -B -c "import sys, pathlib, unittest; sys.path.insert(0, 'publishing/topic-stats'); import build_stats, test_build_stats; build_stats.SOURCE = pathlib.Path(sys.argv.pop()); unittest.main(module=test_build_stats)" "$scratch/build"
if ($LASTEXITCODE) { throw 'Stats tests failed' }
if ($LASTEXITCODE) { throw 'Tests failed' }
```

`--source`로 `output-1st`와 `output-2nd`의 부모 디렉터리를, `--out`으로 출력 위치를 바꿀 수 있습니다. 보고서의 상대 SVG 링크는 파일들과 함께 유지해야 합니다. 동일 입력·실행환경에서 출력 바이트가 같습니다. 이 프로젝트는 비공식이며 Q-Net(한국산업인력공단)·국토교통부·한국감정평가사협회와 무관합니다. Unofficial; not affiliated with Q-Net (HRD Korea), MOLIT, or the Korea Association of Property Appraisers. 산출물 AGPL-3.0-only; 원자료에는 별도 조건이 적용됩니다.

## 구법 지적 문항의 현행 법령 체계별 통계

`build_cadastre_stats.py`는 제19–37회 감정평가관계법규 승인 라벨에 0.1.1 승인 오버레이를 적용한 다음, [통계 분류 revision 대장](../exam-topics/cadastre-statistics-revision.json)에 따라 집계합니다. 원래 주분류가 구법 지적인 32문항을 모두 공간정보관리법 대분류에 합산합니다. 29문항은 대응 소분류로 집계하고, 벌칙·손해배상 보장·구 기관 업무 문항 3개는 CSV의 `leaf`에 `구법 전용·현행 소분류 미대응`으로 표시합니다. 이 표시는 통계 전용이며 대장에 해당 3문항의 현행 소분류와 대응 조문은 비워 둡니다. 공간정보관리법 계열은 제19–37회에서 회차별 4문항, 총 76문항입니다. 합계와 비중의 분모는 매 회차 40문항입니다. CSV에서 빈 `leaf`는 대분류 소계입니다. 문항 수를 더할 때는 한 분류 수준만 사용합니다.

대장은 문항 ID, 원문의 법령명, 원문 SHA-256(LF 기준), 대응 조문과 판단 사유를 기록합니다. 제26회 원문은 제명 변경 전 명칭을 쓰므로 대장에도 그 표기를 남겼습니다. 법률 제12738호에 따른 새 제명은 2015년 6월 4일부터 시행됐습니다. [제명 변경 판본](https://www.law.go.kr/lsEfInfoP.do?lsiSeq=155005)

`statistics_mapping`은 원문·원정답·최종 승인 라벨을 보존한 집계용 revision입니다. 문항을 현행화하려면 [개정판 대장](../../first/revised/README.md)의 출제 당시·기준일 근거와 보기별 판단을 갖추고, 문안 변경 시 개정 TeX를 검토합니다. 통계 생성기는 그 개정판을 입력으로 읽지 않으므로 개정 전후 문항이 함께 집계되지 않습니다. 이 CSV는 기존 HF 공개판과 독립적으로 생성합니다.

```powershell
python -I -B publishing/topic-stats/build_cadastre_stats.py --check
python -I -B publishing/topic-stats/build_cadastre_stats.py --out appraisal-law-current-framework.csv
python -I -B -m unittest discover -s publishing/topic-stats -p test_build_cadastre_stats.py
```

허브 검증용으로 `python -I -B publishing/topic-stats/build_cadastre_stats.py --audit audit.csv`를 실행하면 승인 문항 ID별 한 행을 생성합니다. 원분류(`original_*`)와 집계 분류(`counted_*`)를 같은 행에 보존합니다. 구법 32건에만 통계 revision, 원법명, 대응 법명과 원문 해시를 기록합니다. 회차별로 `counted_area`와 `counted_leaf`를 묶어 행 수를 세면 `--out`의 소분류 수와 일치합니다. 미대응 표시는 통계용입니다. 원분류나 개정 문항을 추가 합산하지 않습니다.
