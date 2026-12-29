# 제1차 시험 개정판 대장

원본 문항과 `answers/answers.csv` 는 당시 시험을 보존합니다. 이 디렉터리에는 문항별 개정 대장과 그 형식이 있습니다. 영어는 대상이 아닙니다.

## 원본과 개정 문항의 기준 시점

관리자 결정(2026-12-10): 문항을 보여 주는 모든 곳(README·조판 PDF·이슈 초안·게시 데이터셋)에 다음 기준을 밝힙니다.

- **원본 문항**은 출제 당시의 문구와 공식 정답을 그대로 보존하며, 현행 법령·판례·기준과 다를 수 있습니다.
- **개정 문항**은 개정 시점(대장의 기준일 `as_of`)의 최신 법령·판례·기준에 따라 수정했으며, 그 이후의 변경은 반영되지 않았을 수 있습니다.
- `valid` 대장의 문항은 기준일 현재 원문·원정답이 그대로 유효하다고 판단한 것입니다. 대장이 없거나 `unreviewed` 인 문항은 현행 기준으로 검토하지 않은 출제 당시의 원문·원정답입니다.

조판 표시: 원본 조판(`tools/build.py`)은 회차 제목 아래에 원본 문항 안내를 넣습니다. 개정판 조판(`tools/build_revised.py --revised`·`--preview`, 문제지 `--noanswers` 포함)은 회차 제목 아래에 기준 시점 안내를 넣고, 문항마다 `개정(기준일 YYYY-MM-DD)`, `원문 유지(기준일 YYYY-MM-DD 현재 원문·원정답 유효)` 또는 `현행 기준 미검토 — 기출 원문·원정답` 표시를 붙입니다. 이슈 초안(`tools/revised_issue.py`)은 `기준 시점` 항목에 같은 내용을 적습니다.

*Original questions keep the wording and official answer as set at the exam and may differ from current law and standards. Revised questions follow the latest law, precedents and standards as of their revision date (the ledger's `as_of`); later changes may not be reflected.*

## 파일과 판단

- `revised/<과목>/<회차>/NN.yaml`: 과목 내 순번 `NN` 으로 식별합니다. [`ledger.schema.json`](ledger.schema.json) 의 YAML 1.2 JSON 부분집합만 허용합니다(UTF-8, 주석·별칭·중복 키 불가, 최대 256 KiB·중첩 32단계). CI 에서 별도 YAML 의존성을 설치하지 않습니다.
- `revised/<과목>/<회차>/NN.tex`: `status: revised` 일 때만 필수입니다. 원본의 `%% kapa:` 줄과 인쇄 번호를 그대로 두고 `%% revision: as_of=YYYY-MM-DD` 를 문항 앞에 한 번 넣습니다. `kapa-exam` 조각 형식을 유지하고 정답 매크로는 쓰지 않습니다. 기존 그림은 원본 회차 파일을 재사용합니다. 검증기는 문두·보기와 문두의 상자·표를 비교합니다. 주석·줄바꿈·들여쓰기는 내용 수정으로 보지 않으며, 지원하는 보기 구조를 판별할 수 없으면 검증을 중단합니다.
- `as_of` 는 판단 기준일, `original_sha256` 은 원본 `.tex` 바이트의 SHA-256 입니다. 원본 변경으로 해시가 달라지면 내용·정답·근거를 다시 검토합니다. `context_sha256` 은 조판 시 별도로 포함하는 같은 과목·회차의 `00.tex` 원시 바이트 SHA-256 입니다. 이 파일이 없으면 빈 바이트열의 SHA-256 을 사용합니다. 해시가 달라지면 공통 지시문까지 다시 검토하고 승인판의 새 `revision` 을 기록합니다.
- `status`: `valid` 는 문두·보기·정답 모두 그대로 유효(`changes: []`), `revised` 는 문두·보기 수정, `answer-changed` 는 정답만 변경, `unreviewed` 는 미확정(`unreviewed_reason` 필요)이며 원문·원정답을 유지합니다. `answer` 는 정수 1–5 입니다. 원래 공식 정답이 복수·전원이고 그대로 보존할 때만 `"2|5"` 또는 `"1|2|3|4|5"` 형식을 씁니다. `unreviewed` 의 `answer` 값은 `null` 입니다.
- `changes` 의 원소는 `kind`, `target`, `summary` 입니다. `target` 은 `stem`, `choice:1` 부터 `choice:5`, `statement:ㄱ` 또는 `statement:가` 와 같은 상자 속 명제, `answer`, `question` 중 하나입니다. 실제 문두·보기 차이와 선언 대상은 정확히 일치해야 합니다. `answer` 는 정답이 달라질 때 별도로 적고 `question` 은 과거 `obsolete` 대장의 호환용이며 현재 대장에는 쓰지 않습니다. [과목별 정책표](subject-policy.json)에 허용 상태와 변경 종류가 있습니다. 경제학원론의 일반 변경은 `revised` 상태의 `terminology`·`clarification` 만 허용하며, 원출제 오류에 한해 `original-error` 를 허용합니다. 경제학원론에서 `target: answer` 는 `original-error` 에만 허용합니다. 변경 없는 `valid`(철회 포함)·`unreviewed` 는 기록할 수 있습니다. `clarification` 은 기존의 모호함을 다듬되 진위·정답을 바꾸지 않는 것이 원칙입니다(아래 단일 정답화 예외 참조). 법령·판례 등이 실제로 바뀐 경우와 구분하며 단순 원문 오탈자는 고치지 않습니다.
- `reviewers` 는 `{ "role": "author" 또는 "independent", "id": "표준 ID" }` 배열입니다. [검토자 명단](reviewers.json)의 `model:<id>` 또는 `human:<GitHub 계정>` 만 사용합니다. 별칭·대소문자 변형은 허용하지 않습니다. 작성자는 1명입니다. `draft` 와 `unreviewed` 는 작성자만 기록할 수 있으며 `proposed` 부터 다른 독립 검토자 1명 이상이 필요합니다.

### 회차별 40문항 유지와 원출제 오류 정정

개정판은 과목·회차별로 40문항을 유지하며 문항을 빼지 않습니다. 기존 `obsolete` 대장은 다음 순서로 대체 문안을 검토하고 `revised` 로 전환합니다.

1. 같은 출제점에서 현행 기준에 맞게 최소 수정합니다.
2. 불가능하면 적절한 사실관계·가정·기준일을 보태 단일 정답을 확정합니다.
3. 그래도 불가능하면 같은 단원·같은 법령 범위 안에서 출제점을 바꾸어 보기를 교체하고 `open_points` 에 `출제점 변경` 을 기록합니다.

출제 당시 기준으로도 공식 정답이 원문에서 유일하게 도출되지 않으면 `original-error` 로 표시합니다. 전제나 문구를 고쳐 단일 정답(정수 1–5)을 만들고 문항별 이슈에서 채택 여부를 판단합니다. 문두·보기를 고치면 `revised`, 정답만 바꾸면 `answer-changed` 입니다. 원정답과 달라지면 `changes` 에 `target: answer` 를 적습니다. `open_points` 에는 `원출제 오류 정정 — 설명` 의 설명에 출제 당시 근거의 인용문 또는 식별자(예: `K-IFRS 제2113호 문단 6`)를 넣습니다. 표지만 적었다면 `출제 당시 근거 — 인용문 또는 식별자` 항목을 별도로 추가합니다. `original-error` 변경마다 이 방식으로 식별한 당시의 1차 근거를 `direct` 로 연결합니다. 검증기는 등록된 시험일 이후의 시행·공포·선고 등은 인정하지 않으며, 등록된 시험일이 없으면 원본 메타데이터의 시험 연도 이후를 배제합니다. 정확한 당시 적용 판본과 현행 정답의 근거는 독립 검토에서 확인합니다. 표지 항목은 문구만 쓰거나 ` — ` 뒤에 보이는 문자가 하나 이상인 설명을 덧붙입니다. 기존 1차 출처·직접 근거·시행일 요건은 그대로이며 `theory_targets` 로 면제할 수 없습니다.

`obsolete` 는 사용할 수 없습니다. 기본 검증은 `계약 보정 12 — 대체 문안으로 전환 필요` 오류를 냅니다. `--strict-obsolete` 는 기존 호출과의 호환을 위해 같은 동작으로 남겨 둡니다. 과거 대장을 점검할 때만 `--no-strict-obsolete` 로 경고 모드를 사용할 수 있습니다. 이 모드로 통과한 대장은 현행 조판이나 이슈 게시에 사용할 수 없습니다.

### 공식 전원·복수 정답의 단일 정답화

공식 처리 사유를 확인하지 못한 문항은 다음 조건을 모두 충족할 때만 `clarification` 으로 **단일 정답화**할 수 있습니다.

- `answers/answers.csv` 와 원본 정답 매크로에서 같은 복수·전원 정답이 확인되어야 합니다. 원본 문항과 정답표는 그대로 둡니다. 원본의 문항 환경 앞에는 주석·빈 줄만, 뒤에는 주석·빈 줄과 정답 표기 하나만 허용합니다. `\answer{…}` 의 번호는 1–5 중에서 중복 없이 오름차순으로 적습니다. 복수·전원 정답 뒤의 `\answernote{…}` 는 보이는 문자(L·N·P·S)가 하나 이상 있고 `\ { } $ # % ^ _ ~ &` 가 없는 일반 텍스트여야 합니다.
- `status: revised` 이며 `changes` 에 `clarification` 과 `target: answer` 가 있어야 합니다. 과목 정책이 허용하는 다른 변경 종류를 함께 기록할 수 있습니다.
- `open_points` 에 `공식 처리 사유 미확인` 과 `단일 정답화` 를 각각 별도 항목으로 넣습니다. 문구만 쓰거나 ` — ` 또는 ` - ` 뒤에 설명을 덧붙입니다. 설명에는 보이는 문자(문자·숫자·구두점·기호, 한글 채움 문자·빈 점자 제외)가 하나 이상 있어야 합니다. 예: `단일 정답화 — 문제별 이슈에서 채택 결정`.
- 개정 후 `answer` 는 정수 1–5 중 하나여야 합니다.

원본 공식 정답이 단일인 문항과 경제학원론에는 이 예외를 적용하지 않습니다. 정답이 달라지므로 `theory_targets` 는 쓸 수 없습니다. 이슈 초안에는 **단일 정답화(공식 처리 사유 미확인)** 표지가 붙습니다.

공식 처리 사유의 1차 자료를 찾지 못했더라도 바로 `unreviewed` 로 두지 않습니다. 현행 기준으로 문구를 고쳐 단일 정답이 되는 수정안을 내고, 문항별 이슈에서 채택 여부를 결정합니다. 최소 수정으로 단일 정답을 확정할 수 없으면 위 대체 문안 순서에 따라 전제를 추가하거나 출제점을 바꿉니다. 검토 자체를 완료하지 못한 경우에만 마지막 수단으로 `unreviewed` 를 사용하며 문항은 빼지 않습니다.

## 답안의 개정 근거

`revised`·`answer-changed` 의 `law-amendment`·`precedent`·`ifrs`·`original-error` 변경은 답안의 정답 아래에 **개정 근거**를 표시합니다. 변경에 직접 연결된 근거마다 법령명과 조문·시행일, 법원·선고일·사건번호, 기준서 번호와 문단 또는 행정규칙·해석의 기관·번호·일자를 원문 링크와 함께 표시합니다. 판례는 원문에서 확인한 `case_form` (`판결` 또는 `결정`) 을 우선 표시합니다. 값이 없을 때는 일부 상고·재항고 사건부호로 기본값을 추론하며, `도`·`카공` 처럼 두 형식이 공존하거나 판별이 불확실한 부호는 `case_form` 을 요구합니다. 문제지(`--noanswers`)에는 인용을 넣지 않으며, 이슈 초안은 같은 인용 표기를 사용합니다.

이 변경 종류의 각 `change:N` 에는 해당 유형의 `direct` 근거가 하나 이상 필요합니다(`law-amendment`: 법령·행정규칙, `precedent`: 판례, `ifrs`: 기준서, `original-error`: 위 출제 당시 근거). 각 직결 근거의 인용 필드와 URL은 답안에서 표시할 수 있어야 합니다. `auxiliary`·`change-reason`·`historical` 연결만으로는 이 요건을 충족하지 않습니다.

## 1차 출처와 근거

| `type` | 추가 필수 항목 |
|---|---|
| `statute` | 선택 필드 `effective_on_basis` (아래 설명). 필수: `law_name`, `article`(조·항·호), `promulgation_number`, `promulgated_on`, `effective_on`, `mst` 또는 `permalink` (`laws_id` 는 선택) |
| `case` | `court`, `decision_on`, `case_number`, `en_banc`, `overrules` (마지막 두 값은 불리언) |
| `rule` | `agency`, `notice_number`, `effective_on` |
| `standard` | `standard_number` (K-IFRS 네 자리 또는 회계학 대장의 `CF`), `paragraph`, `amendment_year`, `effective_on` |
| `interpretation` | `agency`, `case_number`(안건번호), `reply_on`(회신일) |
| `reference` | `agency`, `document_title`, `section`(절 또는 용어), `published_on`(발행일 또는 개정일) |

`statute` 의 `effective_on_basis` 는 `provision` 또는 `version` 입니다. 조항 문언의 시행일을 부칙과 같은 법령 계보의 연혁으로 확인한 경우에만 `provision` 을 기록하며, 답안과 이슈에는 `시행 YYYY-MM-DD` 로 표시합니다. `version` 또는 생략 시 `YYYY-MM-DD 시행 판본 기준` 으로 표시합니다. 이는 인용 표기의 구분이며 출제 당시 근거 등 날짜 검증 조건은 바꾸지 않습니다.

관리자 결정(2026-12-07): `effective_on` 은 판단을 결정하는 실질 규범의 시행일을 기록합니다. 법령에서 조항 시행일을 확인한 경우에는 위의 `provision` 기준을 적용하고, 판본 시행일만 확인한 경우의 `version` 표기는 그대로 구분합니다. 규범의 시행일은 확인되었으나 번역·자구만 바뀌어 현재 문언의 최초 적용일만 확인하지 못한 경우, 그 공백을 `open_points` 에 밝히면 독립 검토 수락을 막지 않습니다. 예를 들어 KASB 번역 개선이나 법령의 ‘가름→갈음’, ‘만’ 삭제가 실질 규범을 바꾸지 않은 경우입니다. 다만 판단을 결정한 문언보다 이후의 날짜를 기록하거나 규범 자체가 확인되지 않은 경우는 수락을 막습니다. 실질 변경이 없다는 점과 규범의 시행일은 독립 검토자가 확인합니다.

`CF` 는 「재무보고를 위한 개념체계」의 고정 식별자입니다. 회계학 대장에서만 허용하며 `paragraph` 에는 `2.11`, `SP1.1`, `QC12`, `OB2`, `BC3.27` 같은 문단 번호만 적습니다. 여러 문단은 쉼표·가운뎃점으로 나열하거나 `2.8–2.11` 처럼 범위로 적습니다. 개정 연도·시행일·출처 호스트·인용 한도(120자)는 기존 기준서와 동일하게 적용합니다. 다른 무번호 문서는 `standard` 로 등록할 수 없습니다.

- `basis` 에는 [`basis-hosts.json`](basis-hosts.json) 에 해당 유형으로 명시된 HTTPS `source_url`, `retrieved_at`(한국 날짜 미래일 불가; 선고일·시행일·공포일 등보다 앞설 수 없음), `quote`, 그 문자열의 UTF-8 `quote_sha256`, `supports`, `verified_by` 를 적습니다. 와일드카드·퓨니코드·포트·사용자정보를 허용하지 않습니다. 한글 경로 등 비 ASCII 문자는 `python tools/validate_revised.py --normalize-url HTTPS_URL` 로 인코딩합니다. 기준서 인용은 최소 범위로 한정하며 최대 120자입니다. 법령·판례에는 이 길이 제한을 적용하지 않습니다(저작권법 제7조).
- 검증기는 `basis` 와 `pending_amendments` 의 모든 발췌 및 시험일 등록부의 `sources[].quote` 에 보이는 문자(유니코드 L·N·P·S, 한글 채움 문자·빈 점자 제외)가 하나 이상 있는지 확인합니다.
- `supports` 원소는 `{"target":"change:1","role":"direct"}` 또는 `{"target":"choice:2","role":"direct"}` 처럼 씁니다. `direct` 는 판단 자체를 직접 뒷받침하고, `change-reason` 은 변경 이유, `auxiliary` 는 보조 근거, `historical` 은 출제 당시 근거입니다. `unreviewed` 가 아니면 모든 변경과 판단 대상 각각에 적어도 하나의 `direct` 를 연결합니다. 일반 문항의 판단 대상은 다섯 보기입니다. 보기들이 상자 속 표지의 조합이면 `statement:ㄱ`, `statement:나` 등 표지 하나씩 직접 근거를 연결하며, 보기 조합별 중복 연결은 필요 없습니다. 외부 근거 면제(`no_external_dependency: true` 와 `no_external_dependency_reason`)는 `valid` 또는 정답을 유지하는 `clarification`·`terminology` 에만 허용합니다. 용어 변경 자체의 근거는 여전히 필요합니다.
- 부동산학원론·회계학·경제학원론의 `valid`·`revised`·`unreviewed` 대장에서는 `theory_targets: [{"target":"choice:1","reason":"부의 외부효과에 관한 교과 이론만 적용함."}]` 으로 외부 근거가 필요 없는 대상을 명시할 수 있습니다. 일반형은 변경되지 않은 보기(`choice:1`–`choice:5`), 조합형은 변경되지 않은 개별 명제(`statement:<표지>`)만 해당합니다. 문두와 조합형의 보기 번호는 면제할 수 없습니다. 대상 중복, `changes` 의 대상 또는 `direct` 가 연결된 동일 대상, 문항 전체 면제와의 병용은 금지합니다. 모든 판단 대상이 외부 근거에 의존하지 않는 경우에는 기존 문항 전체 면제 요건을 충족할 때만 `no_external_dependency` 를 씁니다. 이론 대상만 일부 면제하더라도 모든 변경과 나머지 판단 대상의 직접 근거는 여전히 필요합니다. `changes` 에 `target: answer` 또는 `original-error` 가 있거나 대장의 정답이 원본에서 확인한 정답과 다르면, 빈 배열이라도 `theory_targets` 를 넣을 수 없습니다. 민법·감정평가관계법규와 `answer-changed`·`obsolete` 대장에도 이 필드를 넣을 수 없습니다. 정답이 그대로면 독립 검토자는 정답 보기까지 포함해 면제 대상이 교과 이론·산술만으로 판단되는지 확인합니다. 표의 분류값처럼 외부 기준에 의존하는 정답 보기는 면제하지 않습니다.
- 소관 부처가 발행한 `reference` 는 용어·분류·조사요령의 설명을 증명할 때만 `direct` 로 씁니다. 시행 중인 제도의 요건·수치를 주장할 때는 시행 중인 `rule` 또는 `statute` 가 필요합니다. `institution`·`law-amendment` 변경 자체의 근거 유형 요건도 그대로입니다(`institution`: `rule` 또는 `statute`, `law-amendment`: `statute`). 국토교통부 원문 호스트 `molit.go.kr`, `www.molit.go.kr` 은 두 유형(`reference`, `rule`) 목록에 명시돼 있습니다. 번호·시행일이 있는 고시·훈령 등은 `rule` 로 기록합니다. 번호 없는 연차 업무요령은 `document_title` 에 발행 연도(판본), `published_on` 에 발행일, `source_url` 에 개별 게시물 URL, `section` 에 첨부 원문의 쪽·절을 적습니다. 독립 검토자는 그 판본이 판단하는 시점(출제 당시 또는 `as_of`)에 적용되는지 확인합니다. 허용 호스트에 게시된 자료가 자동으로 1차 출처가 되는 것은 아닙니다.
- `verified` 생략 또는 `source` 는 원문 대조를 뜻합니다. `verified_by` 에는 직접 원문을 확인한 작성자와 별개의 독립 검토자를 같은 명단·역할로 적습니다. `draft` 는 작성자만으로 제출할 수 있습니다. `unreviewed` 의 `verified: "memory"` 는 원문 필드(원문 URL·조회일·발췌·해시·확인자)를 넣지 않는 탐색 단서이며 근거로 세지 않습니다.
- 기준일에 시행 중인 근거만 `basis` 에 둡니다. 시행 예정 법령·고시·기준서는 `pending_amendments` 에 이후 `effective_on`, 공포·공표일 `promulgated_on` 과 빈 `supports` 로 기록합니다. 조회일은 시행일보다 앞설 수 있으나 공포·공표일보다 앞설 수 없습니다. `knowledge_ids` 는 대장 또는 항목에 적을 수 있는 관련 `kapa_knowledge` 자료 ID 목록입니다.
- 검증기는 구조의 일관성과 근거의 존재·형식만 확인합니다. 법적 정확성, 실질적 정답 유일성, 출제 의도·난이도의 유지는 독립 검토자와 문항별 이슈 검토가 판단합니다. 독립 검토자가 원문과 기준일 현재 시행·추가 개정·판례 변경 여부를 직접 확인합니다. 네트워크가 허용될 때만 `python tools/revised_recheck.py --fetch [문항 ID]` 를 실행합니다. 같은 HTTPS 호스트에서만 리디렉션을 허용하며 전체 조회 기한은 60초입니다. 종료 코드: `0` 발췌 차이 없음, `1` 차이·조회 실패·기한 초과 또는 대장 검증 실패, `2` 명령행 사용 오류. PDF·동적 페이지는 수동 확인이 필요합니다.

보기 한 행이 두 분류값의 쌍으로 구성된 표 형식 문항(예: `real_estate/29/34`)은 표지의 조합만 나열하는 조합형으로 보지 않습니다. 각 행의 `choice:N` 에 근거를 연결합니다. 틀린 행에는 한 칸의 분류값을 배제하는 직접 근거를, 맞는 행에는 두 칸의 분류값을 각각 확정하는 직접 근거를 연결합니다.

### 독립 검토 전 오프라인 검사

검토 전후에는 `--summary`로 규칙별 합계를, `--summary-by-round`로 과목·회차·규칙별 발생 건수와 중복을 뺀 문항 수를 비교합니다. 문항 경로를 식별할 수 없는 진단은 `unknown`으로 집계합니다. 한 문항이 여러 규칙에 걸릴 수 있어 규칙별 문항 수를 합산하면 중복될 수 있습니다.

`python -I -B tools/validate_revised.py`는 아래 항목의 위치와 경고 수를 출력합니다. 기본 브랜치 대상 CI와 `--default-bound`는 비교 기준이 있을 때 **변경 내역에 추가·수정된 대장(`NN.yaml`)**에 한해서만 이 여섯 코드를 오류로 처리합니다. PR에서는 `CI_BASE`와 `CI_PR_HEAD`의 공통 조상부터 PR head까지 비교합니다. 변경되지 않은 대장이나 비교 기준이 없는 로컬 실행에서는 경고입니다. 반면 `quote_sha256` 불일치는 모든 모드에서 오류입니다. 원문 발췌를 확인한 뒤 그 문자열 그대로의 UTF-8 해시를 계산하세요.

| 코드 | 확인 방법과 수정 예 |
|---|---|
| RL001 | 날짜를 지정한 법령 DRF `lawService.do`는 `target=law` 대신 `target=eflaw`를 쓰고 인용 판본을 확인합니다. |
| RL002 | 법령 링크의 `efYd`는 한 번만 적고 `20240229`처럼 실제 달력 날짜 여덟 자리를 씁니다. |
| RL003 | `version` 또는 기준 생략 시 `effective_on`은 링크의 `efYd`와 같아야 합니다. 다르면 의도한 판본을 확인해 주소나 날짜를 고칩니다. |
| RL004 | `provision` 날짜는 링크 판본의 시행일과 같거나 이전이어야 합니다. 조항 연혁을 확인하며, 판본 날짜를 조항 날짜로 복사하지 않습니다. |
| RL005 | `article`은 단일 조·항·호·목 위치입니다. `제19의2호` → `제19호의2`, `제8조 1호` → `제8조제1호`. `31목`은 숫자를 임의로 분리하지 말고 원문에서 호·목을 확인합니다. `별표 3`, `별표 3 제2호나목`, `별표 1의2 비고 제1호`, `제64조 표 공장용지 행`(별표의 표도 동일), `제47조제1항 각 호 외의 부분`, `제3조제2호가목 1)` 또는 `가목(1)` 같은 세부 위치도 허용합니다. |
| RL006 | 다섯 명제를 조합하는 단일 정답 `valid` 문항의 `open_points`에서 `①○ ②○ ③× ④× ⑤×`처럼 여러 선택지 번호에 ○를 쓰지 않습니다. 명제의 참·거짓은 `ㄱ○ ㄴ○ ㄷ× ㄹ× ㅁ×`, 공식 선택지 번호는 `정답 ①`로 구분합니다. |

## 시험일 등록부

[`exam-dates.json`](exam-dates.json) 에 과목 공통인 회차별 제1차 시험 시행일을 기록합니다. [`exam-dates.schema.json`](exam-dates.schema.json) 을 따르는 strict JSON 입니다. 시험일이 등록된 회차에서 **출제 당시 판본은 시험일 현재 시행 중인 판본**입니다. 공고에 별도의 적용 법령 기준 문구가 있으면 그 문구를 따릅니다. 이는 대장의 현행 판단 기준일 `as_of` 와 별개입니다. 등록되지 않은 회차에서 시험일을 확정하지 못하면 `open_points` 에 `기준일 미확정` 을 남기고, 시험 전후 판본에 따라 판단이 달라질 때 두 판본을 비교합니다. 시험일이 등록되면 해당 대장을 다시 검토해 하나의 기준으로 정리합니다. 검증기는 등록된 회차에 이 문구가 남아 있으면 공백이나 유니코드 정규화(NFC) 차이와 관계없이 경고를 냅니다. 시험일은 한국 날짜 기준으로 오늘보다 미래일 수 없습니다.

- `official`: 전자관보·Q-Net·소관 부처의 공식 자료를 먼저 찾습니다. URL 은 [`basis-hosts.json`](basis-hosts.json) 의 `rule` 또는 등록부 전용 `exam_notice` 호스트에 해당해야 합니다. `notice` 에 기관·공고 번호·공고일을 가능하면 기록합니다. 적용 법령 기준 문구의 출처가 재게시본이라면 `note` 에 밝힙니다.
- `secondary-repost`: 공식 자료를 확보하지 못했을 때에만, 기관·공고 번호·공고일이 드러나는 재게시본을 **제1차 시험일과 같은 공고에 적힌 출제 적용 법령 기준 문구** 두 가지에만 사용합니다. `notice.agency`, `notice.number`, `notice.date` 가 모두 필요합니다. 출처 호스트 목록 제한은 없지만 HTTPS 를 써야 하며 사용자정보·포트·IP 리터럴은 허용하지 않습니다. 가능하면 다른 재게시본이나 공식 자료의 정황과 대조하고 `note` 에 남깁니다. 그 밖의 사실(법령·판례·제도 근거)은 계속 1차 출처만 사용하며, 재게시본으로 대장의 `basis` 를 채울 수 없습니다.
- `sources` 마다 URL 과 조회일, 시험일이 보이는 원문 발췌, 그 문자열의 UTF-8 SHA-256 을 기록합니다. `YYYY-MM-DD` 는 연도까지 시험일과 일치해야 하며, 뒤에 숫자가 바로 이어지지 않으면 줄바꿈 뒤 `시간:` 같은 문구가 와도 인정합니다. `07-05` 만으로는 인정하지 않습니다. `7.5`, `7. 5.(일)`, `7월 5일`, `7/5` 같은 표기는 발췌 어디든 시험 연도가 있고 월·일이 한 날짜 표현을 이룰 때 인정합니다. 점 표기와 한글 표기는 월과 일 사이 줄바꿈 한 번을 허용합니다. `제` 로 시작하는 번호는 날짜로 세지 않으며, ISO 형식이 아닌 날짜 표현 뒤의 `점`·`호` 같은 단위도 배제합니다. 이는 형식 확인일 뿐이므로 검토자는 출처에 직접 접속해 공고와 발췌가 일치하고 해당 날짜가 **제1차 시험일**인지 확인합니다. `note`, `notice.number` 등 등록부의 텍스트 값에는 보이는 문자가 하나 이상 있어야 합니다.
- `applicable_law_rule` 은 같은 공고의 적용 법령 기준 문구를 그대로 인용하거나, 확인한 문구가 없으면 `null` 로 둡니다.
- `verified_by` 는 `{"role": "author" 또는 "independent", "id": "표준 ID"}` 객체의 배열입니다. [`reviewers.json`](reviewers.json) 의 표준 ID 만 쓰며, 같은 ID 를 두 번 쓸 수 없습니다. 작업 브랜치에서는 작성자 1명 이상이 필요하고, 기본 브랜치 대상 검증(`--default-bound`)은 작성자 1명과 다른 ID 의 독립 검토자 1명 이상을 요구합니다. 등록부 변경은 문항 대장 변경과 분리합니다.

## 검토, 이슈 및 개정 번호

- `review_state`: `draft`, `proposed`, `accepted`. 작업 초안은 병합하지 않는 작업 브랜치(예: `draft/revisions-civil-law-19`)에 보관합니다. `unreviewed` 는 `draft` 전용입니다. 기본 브랜치 대상 PR 과 push 에서는 `accepted` 만 허용합니다. CODEOWNER 의 PR 병합이 승인입니다. 반려는 닫힌 이슈에 남기고 기존 승인판을 바꾸지 않습니다.
- 첫 판은 `revision: 1`, `issue_history: []` 입니다. 승인 대장은 삭제하지 않습니다. 내용 해시가 바뀌면 개정 번호를 정확히 1 올립니다. 기존 개정을 철회할 때는 `valid` 인 새 판과 새 이슈를 냅니다. 새 판 또는 직전 판이 `valid` 가 아니면 새 이슈를 사용합니다. 처음부터 `valid` 이거나 `valid` → `valid` 갱신이면 이슈가 없습니다. 앞 판의 이슈가 있으면 `issue_history` 에 추가합니다. PR 검사에는 중간 커밋이 아닌 병합 전후의 두 트리만 사용합니다.
- 한 PR 에 개정 대상 문항 하나만 담습니다. 같은 과목·회차의 `valid` 대장들은 묶을 수 있습니다. 대장 PR 에 원본·정답표, 정책 파일 또는 도구 변경을 섞지 않습니다.
- `content_sha256` 은 아래 판단 필드 중 **실제로 있는 키만** 골라 키 이름으로 정렬한 JSON(중첩 객체 포함, 배열 순서 유지, 공백 없는 `,`·`:` 구분, `ensure_ascii=False`, UTF-8, 끝 개행 없음)에 NUL 1바이트, 그리고 개정 `.tex` 의 CRLF 를 LF 로 바꾼 바이트(없으면 0바이트; 검증 대상 파일 자체에 CR 이 있으면 거부)를 이어 붙인 SHA-256 입니다. 판단 필드: `status`, `as_of`, `original_sha256`, `context_sha256`, `changes`, `basis`, `answer`, `reviewers`, `unreviewed_reason`, `no_external_dependency`, `no_external_dependency_reason`, `theory_targets`, `pending_amendments`, `knowledge_ids`, `open_points`. `theory_targets` 가 없는 기존 대장의 해시는 바뀌지 않습니다. 검토 상태·개정 번호·이슈 번호·이전 이슈 목록 자체는 해시에 넣지 않습니다. 해시는 승인이나 서명이 아니며 이슈 본문에서 검토할 내용을 식별합니다.

다음은 미확정 대장의 형식 예시입니다. 원본·내용 해시는 자리표시자이며 실제 문항 개정이 아닙니다.

```json
{
  "status": "unreviewed",
  "as_of": "2026-11-20",
  "original_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "context_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "content_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "revision": 1,
  "issue_history": [],
  "changes": [],
  "basis": [],
  "answer": null,
  "reviewers": [{"role": "author", "id": "model:gpt-6.2-astra"}],
  "unreviewed_reason": "기준일에 확인할 1차 출처를 아직 대조하지 못함.",
  "review_state": "draft"
}
```

## 공통 지시문 정정 절차

이미 승인된 대장이 있는 회차의 `00.tex` 를 정정할 때만 원본·대장 변경 분리의 예외를 적용합니다. 공통 지시문과 해당 과목·회차의 **기존 승인 대장 전체**를 기본 브랜치 대상 PR 하나에 함께 반영합니다. 어느 쪽도 먼저 병합하지 않습니다. 새 지시문으로 각 판단을 다시 검토한 뒤 `context_sha256`, `content_sha256` 을 갱신하고 `revision` 을 1 올립니다. 판 규칙에 따라 `issue`·`issue_history` 를 정리합니다. `as_of` 는 개정 조각의 기존 기준일 머리글을 바꾸지 않고도 갱신할 수 있을 때만 바꿉니다. 그 외 판단 필드, 문항 조각, 정답, 근거는 이 PR 에서 수정하지 않습니다. 지시문 정정 때문에 문항의 판단 자체를 바꿔야 하면 이 예외로 처리할 수 없으므로 관리자와 별도 검토합니다.

## 작업 명령

```sh
python tools/validate_revised.py --print-context-hash civil_law/25/04
python tools/validate_revised.py --print-hash civil_law/25/04
python tools/validate.py
python tools/validate_revised.py --default-bound
python tools/validate_revised.py
python -I -B tools/revised_index.py          # 로컬 역색인 생성
python -I -B tools/revised_index.py --check  # 메모리에서 생성·검증 (파일 불필요)
python tools/build_revised.py --revised --noanswers civil_law/25
python tools/build_revised.py --preview civil_law/25
python tools/revised_issue.py civil_law/25/04
python tools/revised_issue.py --queue
```

`--revised` 는 승인된 대장만 적용해 `build/revised_*.pdf` 에 조판합니다. `--preview` 는 `build/preview_*.pdf` 에 초안·제안을 **미승인 미리보기**로 표시합니다. `--noanswers` 는 별도 이름으로 정답을 숨깁니다. 모든 모드에 [기준 시점 표시](#원본과-개정-문항의-기준-시점)가 들어갑니다. `tools/build.py` 의 기본 원본 조판과 정답표의 문항·정답은 바뀌지 않으며, 원본 조판에는 원본 문항 안내만 더해집니다.

`revised/index.json` 은 대장 건수와 근거 역색인입니다(기억 기반·시행 예정 근거 제외; `basis` 는 직접 근거, `basis_by_role` 은 역할별 근거). 파일은 필요할 때 대장에서 생성하며 커밋하지 않습니다. `--check` 는 기존 파일을 읽거나 갱신하지 않고 메모리에서만 생성해 검증합니다. 이 파일이 없어도 조판과 이슈 초안 생성은 대장에서 직접 동작합니다.

`--queue` 는 게시할 수 있는 초안만 나열합니다. 작성자와 다른 독립 검토자 한 명이 대장과 직접 근거(`direct`) 전부를 확인했고, `open_points` 에 `독립 검토` 로 시작하는 미해결 항목이 없어야 합니다. `unreviewed` 와 일반 `valid` 초안은 제외하되, 이전 승인판이 `valid` 가 아닌 철회 초안은 같은 검토 조건을 충족하면 포함합니다(로컬 `main` 기준, 다른 기준은 `--base-ref`). `--queue --all` 은 모든 초안과 `eligible` 여부, 게시할 수 없을 때의 `blocked_by` 사유를 출력합니다. 실제 게시는 하지 않습니다.

### 대장 PR 검사

`first/` 디렉터리(구 `kapa_edu_1` 저장소 루트)에서 실행합니다. `valid` 묶음 PR 하나에는 한 과목·회차의 대장 YAML과 `changes/<slug>.md` 만 넣습니다. `revised` 상태의 개정은 문항별 PR로 분리하며 해당 TeX 조각을 추가합니다. CI는 역색인을 강제로 추가한 PR도 거부합니다.

```sh
python -I -B tools/validate.py
python -I -B tools/validate_revised.py --default-bound
python -I -B tools/revised_index.py --check
bash ../shared/tools/ci_tests.sh
python -I -B ../shared/tools/exam_layout.py --exam first --check-fragments
```

#### 개정 TeX가 있는 PR의 검토 순서

1. 문항마다 이슈와 PR을 하나씩 만들고 PR 본문에 `Closes #이슈번호`를 적습니다. 예를 들어 `revised/civil_law/25/04.yaml`과 같은 경로의 `04.tex`, `changes/<slug>.md`만 함께 제출합니다. 원문·그림·원정답은 그대로 둡니다.
2. 위 검사 후 `python tools/build_revised.py --preview civil_law/25`로 문항과 보기를 대조합니다. 독립 검토자는 기준일의 1차 출처와 시행일, 개정 후 정답의 유일성을 확인합니다. 미확인 항목은 사유와 함께 `unreviewed`로 남기고 병합을 보류합니다.
3. 아래 표와 CI 결과를 대조합니다. 검토를 마친 `accepted` 대장은 CODEOWNER가 병합해 승인합니다. 초안은 공개 대상에서 제외하고 승인된 판본만 후속 공개 검토에 넘깁니다.

| 변경 예시 | 일반 PR에서 1차 단위 테스트 선택 |
|---|---|
| 같은 과목·회차의 `valid` YAML 묶음과 변경 기록 | 대장 전용 판정에 성공하면 단위 테스트를 생략합니다. 대장과 이력 검증은 유지합니다. |
| 한 문항의 YAML과 개정 TeX, 변경 기록 | TeX가 포함되므로 단위 테스트를 실행합니다. |
| 여러 문항 중 하나라도 개정 TeX 포함 | PR 단위 검사에서 거부합니다. 개정 문항을 각각 분리합니다. |

[CI 판정 코드](../tools/ci_changes.py)의 `ledger_only`는 파일 경로만 봅니다. 대장 상태와 묶음 허용 여부는 `_check_pr_unit`에서 별도로 검사합니다. 전체 검사 모드에서는 대장 전용 PR도 단위 테스트를 실행합니다.

## 시범 JSON 옮기기 및 블라인드 풀이

자동 변환 대신 시범 자료를 원문과 대조해 옮깁니다. `number` 를 과목 내 파일 순번과 확인하고 `current_answer` 를 `answer` 에 넣습니다. `문두`·`보기 ③` 등은 `stem`·`choice:3` 으로 바꿉니다. 출처 필드 `statute`, `promulgation_date`, `enforcement_date`, `decision_date`, `overruled_prior_doctrine` 은 각각 `law_name`, `promulgated_on`, `effective_on`, `decision_on`, `overrules` 로 옮깁니다. `note` 는 검토자용 `open_points`, 부족한 근거는 `unreviewed_reason` 으로 기록합니다. 번호가 있거나 `전체` 라고 쓰인 근거를 일괄 `direct` 로 바꾸지 않습니다. 각 선택지와 변경별로 역할을 판정하고 직접 근거가 부족하면 `unreviewed` 로 남깁니다.

독립 검토자는 `python tools/revised_blind.py civil_law/25/04 --revised` (원문은 `--original`) 출력만 먼저 받아 다섯 보기와 정답을 고정합니다. 두 모드 모두 해당 회차의 원문 `00.tex`가 있으면 공통 지시문을 문항 앞에 출력합니다. 도구는 정답·정답 비고·검토 주석과 문항 뒤 내용을 제거하며 대장을 읽지 않습니다. 풀이 기록을 고정한 뒤 작성자 답 및 근거와 대조합니다.
