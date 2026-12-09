<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# publishing/

> **비공식 프로젝트입니다.** 한국산업인력공단(Q-Net), 국토교통부, 한국감정평가사협회와 무관하며, 이들 기관의 승인·후원을 받지 않았습니다. 공식 정답·법령 해석·감정평가 결과를 보증하지 않으니 중요한 판단은 원문과 공식 자료로 확인하세요.
>
> *Unofficial project — not affiliated with or endorsed by HRDK (Q-Net), the Ministry of Land, Infrastructure and Transport (MOLIT), or the Korea Association of Property Appraisers.*

주제 분류, 통계, Hugging Face 데이터셋 게시 도구입니다. 이행 2단계에서 `_orchestrator`에서 옮겼고, 원본 경로·SHA-256은 [publishing-origin.json](../shared/provenance/publishing-origin.json)에 있습니다.

| 경로 | 내용 |
|---|---|
| `exam-topics/` | 주제 분류표(`releases/`, `history/`, `taxonomy.*.json`), 라벨 단계별 기록(`labels/`, 승인본 `labels/final`·`labels/final-0.1.1`), 재생·검증 도구(`replay.py`, `finalize_labels.py`, `compare_labels.py`, `build_proposed_labels.py`, `check_sample.py`)와 테스트, 수락 기록이 인용하는 검토 근거, 동결 분할기 `subq/` |
| `hf-exam/` | HF 데이터셋 빌더 `build_exam.py`, 재현·로드 검사 `verify_exam.py`, 카드 템플릿, 업로드 도구 `hf_exam_upload.py`(비밀값 없음, 토큰은 `HF_TOKEN` 또는 `--token-file`), 실행 절차 [BUILD.md](hf-exam/BUILD.md) |
| `topic-stats/` | 통계 생성기 `build_stats.py`(HF provenance에 해시 고정)와 테스트, 검토 고정 산출물 `out/` |
| `private_inputs.py` | 비공개 입력(2차 제19–24회 문항별 라벨) 검증·병합, 없거나 다르면 실패 |
| `release_compat.py` | kapa_exam `first/`·`second/`에서 HF 공개판이 인용하는 구 고정 커밋 보기를 증명하며 제공(release-compatibility 모드) |

빌더는 kapa_exam 커밋 하나에서 시험 원문을 읽고, 공개판과 바이트가 같은 HF 파일을 만듭니다. 2차 제19–24회는 전수 집계만 공개하므로, 그 회차의 문항별 ID·라벨이 든 파일 135개는 이 저장소에 없고 `--private-labels <dir>`로만 받습니다(`shared/manifest.json` `publishing.private_inputs`에 SHA-256 고정, `private_inputs.py`). `exam-topics/test_public_scope.py`가 이 범위를 검사합니다. 관문 3 결과: [GATE3.md](../shared/provenance/GATE3.md). 이 디렉터리의 파일은 `.gitattributes`에서 `-text`로 두어 해시 고정 CRLF 파일을 그대로 보존합니다. 업로드는 오케스트레이터 승인 절차로만 합니다.

_English:_ Topic taxonomy, label records, statistics and Hugging Face publishing tools moved from `_orchestrator` in migration step 2. The builder reads one kapa_exam commit and reproduces the published HF files byte-for-byte (release-compatibility mode); see `shared/provenance/GATE3.md`. No credentials are stored here.
