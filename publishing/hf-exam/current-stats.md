<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# 두 시험의 HF 배포 후보 검증

Python 3.12 이상에서 저장소 루트를 기준으로 실행한다. v3는 각 HF 저장소의 아래 리비전에서 받은 공개 산출물만 output-1st, output-2nd에 둔다. Git 작업 폴더나 캐시를 넣지 않는다.

- [1차](https://huggingface.co/datasets/kapanet-dev/kapa-exam-1st/tree/491779036a96755e532bc79ce7b72263db93cf8d)
- [2차](https://huggingface.co/datasets/kapanet-dev/kapa-exam-2nd/tree/6bc2f1b5353e09b7096c30261b9db53a95cbad41)

[공통 번들](../topic-stats/current-export/README.md)의 생성기 판본은 [current_stats.py](current_stats.py)의 `GENERATOR`, 입력 판본은 [검증 목록](../topic-stats/current-export/expected.txt)의 `source_commit`에서 확인한다.

입력 변경을 먼저 커밋하고 그 SHA로 SOURCE와 expected.txt를 갱신한다. 이 두 파일을 커밋한 뒤 그 커밋을 GENERATOR로 고정하고 manifest.json의 SHA-256을 MANIFEST에 반영한다. 잠근 커밋은 재작성하지 않는다. 허브도 같은 생성기와 manifest 해시를 함께 갱신한다. 얕은 복제에서 검증할 때는 두 커밋을 먼저 git fetch origin <SHA>로 가져온다.

```sh
python -I -B publishing/topic-stats/current-export/export.py --verify ../current
python -I -B publishing/hf-exam/current_stats.py ../v3 ../current --build ../pair
python -I -B publishing/hf-exam/current_stats.py ../v3 ../current --verify ../pair
EXAM_V3=../v3 EXAM_CURRENT=../current HF_HUB_OFFLINE=1 python -I -B tools/test_current_stats.py
```

마지막 시험은 datasets가 필요하다. `verify_exam.py`는 문항과 평가 이력을 포함하는 next와 동결판을 검증한다. 여기서 실행하는 `current_stats.py`는 동결판에 현행 통계를 결합하므로 난이도 열을 추가한 전체 문항 배포에 단독으로 사용하지 않는다. 새 검사는 양쪽 원본 provenance와 공통 manifest 자체의 고정 해시부터 확인하고 전체 후보를 다시 계산한다. 입력이나 출력의 추가 파일, 링크, 판본 혼합은 허용하지 않는다.

각 output-*의 내용이 해당 HF 저장소 루트에 대응한다. pair 자체를 한 저장소에 넣지 않는다. v3/에는 원본 카드와 원본 해시 기록을 보관하며 그 기록의 경로는 원래 저장소 루트 기준이다. 기존 data/와 stats/ 파일은 그대로 둔다. 루트 provenance.json은 새 카드와 보관본, 공통 번들까지 포함하며 current_stats에 별도 출처를 남긴다. 게시 기능은 없다.
