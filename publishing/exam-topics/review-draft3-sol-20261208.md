# draft.3 독립 재심사 — gpt-6.2-sol, 2026-12-08

대상: `taxonomy.draft.json` SHA-256 `187bc55224908d031585c4e2b4f5fb36de07f0f3bcefde65a750aa687556205c`

결정: **REQUEST_CHANGES** — 0.1.0 동결 및 운영 라벨링 보류.

## 1. 동결 차단: 변경 이력이 독립 재생되지 않음

- history 3개 SHA 일치, 2→3 124 op(annotate 87, add 17, split 13, move 4, rename·replace·merge 각 1) 전후 ID·부모·경로·깊이 일치. 새 ID 49, 제거 16 = `retired_ids`.
- 그러나 `old_nodes`/`new_nodes`에 ID·부모·표시 경로만 있어 `scope_note`/설명 본문, `scope_kind`, `historical_terms`, 별칭, 새 말단 본문, 스키마 1→2, 삽입 위치를 op에서 복원할 수 없다(예: `economics-factor` annotate의 보상적 임금격차 문구). 목표 스냅샷에서 값을 빌린 해시 일치는 독립 재생 증거가 아니다. 1→2에서도 `accounting-financial`·`accounting-managerial`의 `scope_note` 추가가 op에 없다.
- **수정:** 기존 원바이트와 의미 op는 보존하고, 별도의 완전한 결정적 패치(JSON Pointer 기반 순서 있는 값 포함 patch + 정규 UTF-8/LF 직렬화) 또는 바이트 delta를 기록. 1→2에도 누락 값 보충. CI는 목적본을 읽지 않고 이전 바이트+패치로 재생 후 해시 비교, 의미 op의 ID·부모·은퇴 집합 별도 대조. 서로 다른 작성/검토 모델 검사는 실행 게이트로 구현.

## 2. 동결 차단: 새 표본 미배정 9건

표본: `kapa_edu_1@b82ed982` 제27·33회 5과목 각 40문항, `kapa_edu_2@1cdd53d0` 제30·35회 3과목 각 4대문항. 1차 391/400, 2차 24/24.

| 과목·인쇄번호 | 미배정과 수정안 |
|---|---|
| 민법 27/33 | 집합건물 구분소유·전유/공용부분·대지사용권·관리단 → 물권법에 `구분소유와 집합건물` 말단, 1차 법규의 구분건물 등기와 구별 |
| 부동산 27/85, 33/108 | 에스크로 제도 → `거래안전·에스크로` 말단, 소유 영역 하나로 결정 |
| 부동산 27/98, 27/111 | 조달형태(지분·메자닌·부채), WACC → 금융에 `자본조달 방식·자본비용` 말단; WACC를 할인율 입력으로만 쓰는 문항과 구별 |
| 1차 법규 27/13 | 국토계획법 타인 토지 출입·일시사용·손실보상 → 계획 집행·조사 권한 말단 명시 또는 신설 |
| 1차 법규 27/21, 33/23 | 국유 지식재산 사용허가·대부·사용료·개작 특례 → 국유재산 영역에 명시(동산채권담보법 IP 담보와 별개) |
| 1차 법규 27/37 | 구 도시정비법 `주거환경관리사업` → 역사 범위 옛 정비사업 유형 말단, 현행 사업명 별칭으로 흡수 금지; `renewal-plan`이 일반 유형·지정 행위제한(27/38·33/37)을 포함하는지 명시 |

경계 명시 필요(배정 가능): 경제 27/54·33/48 시장구조 비교 동점 규칙; 27/68–69 `production`; 27/70·33/61 `gdp`; 33/66 `open-income`; 33/58 `trade`(not tariff); 27/65·33/76 `ad-as`. 민법 27/09 `declaration`; 27/17 `period`/`invalid`; 33/22 `real-right`(vindication으로 흡수 금지). 부동산 27/99·102 NOI/환원 vs 투자지표; 27/104 `cost`; 27/108·33/99·102 순수 화폐시간가치를 `discount`에 포함 명시; 33/101; 33/119 `asset-method`; 33/111 `tax-shift`에 사중손실 포함 명시. 1차 법규 27/04 `zoning`(역사 태그 없음); 27/34·33/34 `register`; 33/27 공개공지 `lot`. 회계 27/52 `ratios`; 27/65 `provision`+`ppe`; 27/68·33/51 `cash-flow`; 33/59 `income-tax`; 33/68 `impairment`.

2차 대표 배정(1–4번):

| 과목 | 제30회 | 제35회 |
|---|---|---|
| 실무 | enterprise, comp-land, feasibility, comparison | land-standard, income, renewal, enterprise |
| 이론 | other-methods, types, types, disclosure | cost, asset, advisory, formation |
| 보상법규 | remedies, appeal, indirect, entry | repurchase, remedies, sanctions, duty |

실무 30/4 첫 물음 우선(`income` 보조), 35/2 `income`(review와 구별). 이론 35/2 `asset`, 35/4 ESG·친환경 인증은 `formation`에 명시. 보상 30/1·30/2·35/2·35/3은 배점·공통 요구·선행 물음 순서의 대표 규칙 + 독립 보조.

## 3. 회귀 확인

draft.2 변경목록은 대부분 반영. 35/61은 `gdp` 대표/`price-index` 보조로 고정. `purpose-app`은 목적 간 비교만인지 목적별 조회인지 명문화(전면 재분할은 불요). 동일 구 통합법명 역사 검색은 1차 세 말단 후보 집합 반환.

## 4. 경제 37회 파일럿

40/40 검증, 대표 40/보조 11. 같은 "독립 논점만 보조" 기준으로 **58 externality, 68 is-lm, 73 phillips, 76 solow, 77 surplus** 보조 삭제 권고(유지 시 다른 문항에도 적용할 판정 기준 제시). 43 indifference, 47, 52 inequality 보조는 적합.

다음 후보: 재생 패치·9건 커버리지·경계·파일럿 보완 후 같은 표본 재대조, 새 SHA에 대해 독립 심사.
