---
name: kapa-past-exam
description: 감정평가사 2차 기출문제를 Q-Net 에서 수집해 문항별 LaTeX 로 변환하고 원본과 대조·검증하는 절차. 새 회차 추가, 기존 문항 교정, 처리 현황 갱신 작업에 사용한다.
---

# kapa-past-exam (초안)

## 언제 쓰나
- 새 회차 기출문제가 Q-Net 에 올라왔을 때
- 자동 변환(`review=pending`) 문항을 원본과 대조해 교정할 때

## 입력
- 대상: 2차 시험, 회차, (선택) 과목·문항 범위
- 저장소: `kapanet-dev/kapa_exam`(1차 `first/`, 2차 `second/`; 구 `kapa_edu_1`·`kapa_edu_2`에서 옮겨 왔으며 구 저장소는 삭제됨). 공개 저장소이므로 자격증명은 절대 커밋하지 않음

## 절차
1. **사전 확인**
   - 승인된 작업 범위에서 저장소 공개 정책과 기본 브랜치·열린 PR·이슈·라벨을 확인한다. 비공개 상태를 전제로 하지 않으며, 공개 여부를 임의로 변경하지 않는다.
   - `NOTICE.md` 의 회차별 이용 조건을 확인한다. 2차 제19–24회는 별도 재이용 허락 미확인 상태이며, Q-Net 공지의 2014년 이후 개방을 소급 적용하지 않는다.
   - `docs/STATUS.md`, 관련 이슈를 읽고 중복 작업을 피한다.
   - 저장소는 한글·공백 없는 경로에 둔다(KTUG 권장). `tools/build.py` 의 한글 LaTeX 사전 검사로 글꼴·kotex 를 확인하며, 필요할 때만 `--skip-preflight` 로 생략한다(README 환경 안내 참고).
2. **수집** ([공용 수집기](../../shared/tools/pipeline/qnet_fetch.py), `python -I ../shared/tools/pipeline/qnet_fetch.py <작업폴더>`)
   - 공용 수집기는 기출과 정답 게시판을 함께 조회한다. 2차 작업에는 대상 회차의 기출 첨부만 사용한다.
   - 각 파일 SHA-256 을 기록하고 `docs/SOURCES.md` 에 추가. ZIP 은 별도 빈 폴더에 풀고 CP949 파일명 처리.
   - 다운로드 실패·형식 문제는 기록하고 가능한 범위의 작업을 계속한다.
3. **변환**
   - HWP → `npx kordoc x.hwp -o x.md`, 텍스트 PDF → `--no-tables`, 스캔 PDF → `--no-tables --ocr`(1차) / `--ocr`(2차).
   - 1차: `split1.py` → `gen1.py` (문항 분리·LaTeX 생성, flags 기록). 2차: `gen2.py` (【문제 N】 단위).
   - A/B형이 있으면 A형만.
4. **정답 범위** — 2차에는 공식 정답이 없으므로 정답·해설을 추가하지 않는다.
5. **원본 대조 교정** — AGENTS.md §3 규칙. 페이지 PNG(PDF 는 PyMuPDF, HWP 는 rhwp [`../shared/tools/pipeline/rhwp_pages.py`](../../shared/tools/pipeline/rhwp_pages.py))를 보며 문두·선택지·표·그림·공통 지문 확인,
   `review=proofread-<검토자>` 로 갱신. 판단 불가 항목은 `\reviewflag{}`.
   그림은 TikZ/pgfplots 재현을 우선하고(빌드 PDF 를 원본과 나란히 비교), 불가능한 것만 PNG + `tools/optimize_figures.py`.
6. **검증**
   - `python tools/validate.py --write-status` (문항 누락·번호 등 구조 검사)
   - `python tools/build.py <과목>/<회차>` (XeLaTeX 컴파일, 누락 글리프 확인)
   - 표본 PDF 를 원본과 나란히 육안 대조.
7. **이슈·라벨**: 해결 못 한 항목은 기존 이슈 검색 후 보완 또는 신규 등록(회차·과목·문항·출처·상황·확인·조치).
   라벨: `parse-error`, `missing-item`, `answer-check`, `figure-check`, `table-check`, `needs-review`, `license`.
8. **반영**: 작업 브랜치 → 커밋 → PR(범위·출처·검증 결과·미완료·관련 이슈 `Refs #N`, 라벨 `data:collection` 등).
   해결하지 않은 이슈에 `Closes` 를 쓰지 않는다.
9. **정리**: 업로드·검토 확인 후 내려받은 원본·임시 파일 삭제(복구에 필요한 매니페스트·해시는 저장소에 보존).

## 산출물 체크리스트
- [ ] 과목·회차 폴더에 01–40(1차) / 문제 수만큼(2차) 파일, `00.tex`(공통 지시문) 해당 시 포함
- [ ] 모든 문항 파일에 `%% kapa:` · `%% source:` · `%% conversion:` 줄
- [ ] 컴파일 성공, validate 오류 0
- [ ] STATUS.md · SOURCES.md 갱신, 이슈·PR 연결
