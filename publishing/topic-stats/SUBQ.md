<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# 2차 소문항 통계

저장소 루트에서 다음 명령을 실행한다. Python 표준 라이브러리만 사용한다.

```sh
python -I -B publishing/topic-stats/build_subq_stats.py
python -I -B -m unittest discover -s publishing/topic-stats -p test_build_subq_stats.py
python -I -B publishing/topic-stats/build_subq_stats.py --labels final.json --output stats.json
```

첫 명령은 동결 분할표에서 25~37회 과목별·회차별 및 과목 전체(all)의 out/subq-coverage.json을 다시 만든다.
156개 대문항의 323개 소문항 중 인쇄 배점 3,245점과 단독 물음 대문항 총점 645점을 확인했다.
실무 33회 두 물음의 10점은 나누지 않는다. missing_leaf_pct는 미표기 물음 수 / 전체 물음 수,
missing_point_pct는 미배정 점수 / 대문항 총점이다. 비율은 백분율로 소수 네 자리까지 표시한다.

마지막 명령은 승인 라벨을 별도로 준비한 경우에만 사용한다. 입력은 JSON 객체 323개의 배열이다.
각 객체에는 question_id, subquestion_id, source_sha256, segmentation_sha256(분할표와 동일),
taxonomy_version, taxonomy_sha256(0.1.1 릴리스 파일 원본 기준), state(accepted, adjudicated 또는 approved),
primary(주제 ID), secondary(보조 ID 배열), points_attribution(single_topic 또는 mixed_unallocated)이 필요하다.
대문항 라벨을 상속하지 않는다. 누락·중복·보류·그룹 라벨이 있으면 출력을 중단한다.

topics는 대표로 출현한 주제만 담는다. frequency_pct는 대표 빈도 / 전체 소문항 수다.
혼합 논점도 대표 빈도에 한 번 포함한다. points_pct는 단일 논점 귀속 점수 / 대문항 총점이다.
보조 주제는 합산하지 않는다. assigned_pct는 전체 주제 귀속률이다.
대문항마다 total = assigned + mixed + unknown을 검산한 뒤 합산한다.
mixed는 배점이 확인된 혼합 논점이며 미표기 점수와 구분한다.
