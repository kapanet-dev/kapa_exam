<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# 주제 통계 생성기

로컬 HF 빌드의 `topic_stats`, `topic_stats_full`, `taxonomy` Parquet만 읽습니다. 원문은 읽지 않습니다. 두 통계 config의 중첩 회차 일치, 분류·합계·비중·범위를 검사한 후 `out/REPORT.md`와 SVG를 씁니다. Python 3.14 및 고정 PyArrow를 사용하며 SVG는 표준 라이브러리로 직접 생성합니다. 최초 패키지 설치에는 네트워크가 필요하지만 빌드·테스트는 오프라인으로 동작합니다.

kapa_exam 저장소 루트에서 실행합니다. `build_stats.py`는 HF 빌드 provenance에 해시가 고정되어 있어 수정하지 않으므로, 기본 `--source`(`publishing/hf-exam`)에는 빌드가 없습니다. 먼저 `publishing/hf-exam/BUILD.md`대로 빌드한 디렉터리를 `--source`로, 새 디렉터리를 `--out`으로 주고, 결과를 검토 고정본 `publishing/topic-stats/out/`과 해시로 비교합니다. 테스트는 빌드가 없으면 현재 커밋에서 임시로 빌드합니다.

```powershell
$scratch = Join-Path ([IO.Path]::GetTempPath()) ('stats-' + [guid]::NewGuid().ToString('N').Substring(0,8))
py -3.14 -m venv "$scratch/venv"
if ($LASTEXITCODE) { throw 'venv creation failed' }
$python = "$scratch/venv/Scripts/python.exe"
& $python -m pip --isolated install -r publishing/hf-exam/requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
& $python -I -B publishing/hf-exam/build_exam.py --release v2 --private-labels "<private exam-topics directory>" --out-1st "$scratch/build/output-1st" --out-2nd "$scratch/build/output-2nd"
if ($LASTEXITCODE) { throw 'Exam build failed' }
& $python -B publishing/topic-stats/build_stats.py --source "$scratch/build" --out "$scratch/stats"
if ($LASTEXITCODE) { throw 'Build failed' }
& $python -B publishing/topic-stats/test_build_stats.py -v
if ($LASTEXITCODE) { throw 'Tests failed' }
```

`--source`로 `output-1st`와 `output-2nd`의 부모 디렉터리를, `--out`으로 출력 위치를 바꿀 수 있습니다. 보고서의 상대 SVG 링크는 파일들과 함께 유지해야 합니다. 동일 입력·실행환경에서 출력 바이트가 같습니다. 이 프로젝트는 비공식이며 Q-Net(한국산업인력공단)·국토교통부·한국감정평가사협회와 무관합니다. Unofficial; not affiliated with Q-Net (HRD Korea), MOLIT, or the Korea Association of Property Appraisers. 산출물 AGPL-3.0-only; 원자료에는 별도 조건이 적용됩니다.
