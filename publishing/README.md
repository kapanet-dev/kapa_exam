<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# publishing/

> **비공식 프로젝트입니다.** 한국산업인력공단(Q-Net), 국토교통부, 한국감정평가사협회와 무관하며, 이들 기관의 승인·후원을 받지 않았습니다. 공식 정답·법령 해석·감정평가 결과를 보증하지 않으니 중요한 판단은 원문과 공식 자료로 확인하세요.
>
> *Unofficial project — not affiliated with or endorsed by HRDK (Q-Net), the Ministry of Land, Infrastructure and Transport (MOLIT), or the Korea Association of Property Appraisers.*

주제 분류, 통계, Hugging Face 데이터셋 게시 도구입니다. 이행 2단계에서 `_orchestrator`에서 옮겼고, 원본 경로·SHA-256은 [publishing-origin.json](../shared/provenance/publishing-origin.json)에 있습니다.

| 경로 | 내용 |
|---|---|
| `exam-topics/` | 주제 분류표(`releases/`, `history/`, `taxonomy.*.json`), 라벨 단계별 기록(`labels/`, 승인본 `labels/final`·`labels/final-0.1.1`), 재생·검증 도구(`replay.py`, `finalize_labels.py`, `compare_labels.py`, `build_proposed_labels.py`, `check_sample.py`)와 테스트, 수락 기록이 인용하는 검토 근거, 동결 분할기 `subq/` |
| `hf-exam/` | HF 데이터셋 빌더 `build_exam.py`, 재현·로드 검사 `verify_exam.py`, 다음 릴리스 카드 템플릿, 마지막 공개판(v3)·직전 공개판(v2) 카드 동결본 `release-v3/`·`release-v2/`, 업로드 도구 `hf_exam_upload.py`(비밀값 없음, 토큰은 `HF_TOKEN` 또는 `--token-file`; 중단 후 같은 명령으로 재실행하면 이미 반영된 자기 커밋을 메타데이터로 확인해 다시 커밋하지 않고 검증만 함, 오프라인 테스트 `test_hf_exam_upload.py`), 실행 절차 [BUILD.md](hf-exam/BUILD.md) |
| `topic-stats/` | 통계 생성기 `build_stats.py`(HF provenance에 해시 고정)와 테스트, 검토 고정 산출물 `out/`(대분류·소분류 행렬 포함), 게시된 v2·v3의 동결 생성기·산출물 `release-v2/`·`release-v3/` |
| `private_inputs.py` | 비공개 입력(2차 제19–24회 문항별 라벨) 검증·병합, 없거나 다르면 실패 |
| `release_compat.py` | kapa_exam `first/`·`second/`의 바이트가 승인 라벨·마지막 공개판이 인용하는 구 고정 커밋(ID)과 같음을 기록된 OID로 오프라인 증명하며 제공 |

빌더는 kapa_exam 커밋 하나에서 시험 원문을 읽습니다. `--release v3`는 마지막 공개판(HF `4917790`·`6bc2f1b`, kapa_exam `fdbc173`에서 빌드)과 바이트가 같은 HF 파일을 그 고정 커밋에서 만들고 `shared/provenance/release-v3.json`의 공개판 SHA-256과 오프라인 대조합니다. `--release v2`는 직전 공개판(HF `b07e9da`·`3e4fec0`, kapa_exam `d055672`)을 같은 방식으로 `shared/provenance/release-v2.json`과 대조해 재현합니다. 대체된 v1(`gate3.json`)은 더 이상 재현하지 않습니다. `--release next`는 다음 릴리스용으로, 카드와 `provenance.json`이 `kapanet-dev/kapa_exam` 커밋과 `first/`·`second/` 경로를 인용합니다. 구 저장소 kapa_edu_1·kapa_edu_2는 삭제되었고 빌드·검증에 필요하지 않습니다(구 경로 대응: `shared/provenance/legacy-map.json`). 2차 제19–24회는 전수 집계만 공개하므로, 그 회차의 문항별 ID·라벨이 든 파일 135개는 이 저장소에 없고 `--private-labels <dir>`로만 받습니다(`shared/manifest.json` `publishing.private_inputs`에 SHA-256 고정, `private_inputs.py`). `exam-topics/test_public_scope.py`가 이 범위를 검사합니다. 관문 3 결과: [GATE3.md](../shared/provenance/GATE3.md). 이 디렉터리의 파일은 `.gitattributes`에서 `-text`로 두어 해시 고정 CRLF 파일을 그대로 보존합니다. 업로드는 오케스트레이터 승인 절차로만 합니다.

### 동결 분할기 `exam-topics/subq/` (Q2b 승인 2026-12-15)

- 2차 3과목 제19–37회 원문을 소문항(물음) 노드로 나눈 구조 데이터입니다(주제 라벨 없음). 분할기 `segment.py` 1.0.10의 원문 핀 `1cdd53d0fc4b5f3c7b8c156c1c54dcaf895ce5cd`는 삭제된 구 kapa_edu_2의 커밋이라 이 저장소에는 없습니다. 분할기는 `release_compat.py` 보기로 그 핀의 세 과목 트리를 `second/`에서 읽으며, 읽기 전에 각 과목 트리 OID가 핀의 기록값과 같음을 증명합니다(`source_tree()`). 재생성: `python -I -B publishing/exam-topics/subq/segment.py --output <새 파일>`(기본 `--repo`는 이 저장소), 테스트: `python -I -B -m unittest discover -s publishing/exam-topics/subq -p test_segment.py`(CI `shared` 잡이 `subq/`·워크플로 변경 시 실행). `segment.py` SHA-256은 `shared/manifest.json` `publishing.producers`에 고정합니다.
- **기준선 고정**: `inventory.json`(SHA-256 `20fcdd80c1fc381f1fa2056d15ad63558be1f0e87f45b2ef659cc841d3aaeef5`)이 노드 맵의 첫 공개 기준선입니다. 이후 공개 ID 변경은 검토된 구→신 대응표(`old_ids → new_ids`: 유지·대체·분할·통합·폐기, 근거, 재라벨 범위)로만 하며, 같은 ID를 다른 요구에 재사용하지 않습니다. 라벨 단계에서 분할 결함이 나와도 같은 절차로만 고칩니다.
- **규모**: 스냅숏 286행(지시문 57 + 문항 229), 노드 471 = 잎 466(실무 185·이론 154·법규 127) + 그룹 5, 격리 0. 문항 총점 5,700 = 잎에 확인된 배점 5,630 + 미배정 70.
- **검토된 예외(공식)**: 실무 21/02 q1과 33/02 q3는 배점이 인쇄된 부모(그룹, 각 10점) 아래 무배점 자식 2개로 나눕니다. 33/02 q3의 자식 2개는 표기 없는 두 독립 요구를 해시 고정 문장 분할로 나눈 것입니다. 동결판에서는 그룹 점수 20점을 자식에 나누지 않고 미배정에 포함합니다. [현행 통계](topic-stats/current-export/README.md)는 25~37회만 배점을 집계하며 33회 공동배점은 영역과 주제에 한 번씩 반영합니다.
- **배점 미상**: 배점이 인쇄되지 않은 잎 10개는 `points=null`(`points_origin=not_stated`)이고, 미배정 70점은 동결판 통계·카드에서 "배점 미상"으로 따로 표시합니다. 균등 배분이나 총점 차감 역산은 하지 않습니다.

_English:_ Topic taxonomy, label records, statistics and Hugging Face publishing tools moved from `_orchestrator` in migration step 2. The builder reads one kapa_exam commit. `--release v3` reproduces the last published HF files (built from kapa_exam `fdbc173`) byte-for-byte and checks them against `shared/provenance/release-v3.json`; `--release v2` does the same for the previous release (`d055672`, `release-v2.json`) (the superseded v1 is only recorded in `gate3.json`); `--release next` cites `kapanet-dev/kapa_exam` for the next release. The removed kapa_edu_1/kapa_edu_2 repositories are not needed; see `publishing/hf-exam/BUILD.md`. No credentials are stored here.
