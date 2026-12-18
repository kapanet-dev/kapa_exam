<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# 현행 통계 공통 번들

저장소 루트에서 새 디렉터리에 생성한다. 검증은 네트워크나 게시 권한을 사용하지 않는다.

```sh
python -I -B publishing/topic-stats/current-export/export.py --build ../current-stats
python -I -B publishing/topic-stats/current-export/export.py --verify ../current-stats
python -I -B -m unittest discover -s publishing/topic-stats/current-export
```

1차·2차 HF와 허브는 같은 생성기 커밋을 고정하고 동일한 번들을 검증한다. manifest.json 전체가 해당 커밋의 expected.txt의 헤더 다음 JSON과 일치해야 한다. source_commit은 세 재분류 자료가 함께 있는 입력 커밋이다. 소비자는 서로 다른 판본을 섞거나 누락분을 과거 표에서 보충하지 않는다. 입력 갱신 시 세 생성기의 재현 결과와 분류·회차 합계 차이를 검토하고 입력 SHA와 잠금을 함께 갱신한다.

- first.csv는 5과목 소분류별 문항 수다. 부동산학원론은 27회부터, 나머지는 19회부터다. 부동산관계법규는 current-first로 전량 교체한다.
- valuation.csv는 실무·이론 대분류별 대문항과 소문항 수다. 19~24회는 대문항 집계만 제공한다. 빈칸은 값 없음, 0은 집계 결과다. 실무 33회 미배분 10점은 확인 배점과 분리한다.
- law.csv는 보상법규 제도별 대문항과 소문항 집계다. 스키마 2부터 current-law/points.csv의 25~37회 확인 배점 1,300점을 known_points에 담는다. 행정법 일반은 행정기본법과 구분하며 혼합미배분은 0점이다. 기타·대응 보류 행에는 빈도만 남긴다. 19~24회 배점은 제공하지 않는다. 대문항과 소문항은 합산하지 않는다.
- 25~37회 2차 세 과목은 과목별 매회 100점이며 확인 3,890점과 미배분 10점을 합해 3,900점이다.
- categories.csv는 대분류 또는 제도별 전체 기간 합계다. 1차는 major_id를 사용한다. totals.csv는 과목·회차별 합계다. 두 표 모두 지표별로 분리한다. manifest에 기록된 모든 CSV의 원바이트 SHA-256을 비교한다.

- admin_topics.csv는 UTF-8이며 첫 줄 SPDX 주석 다음에 law,category,topic,criterion 열이 온다. 세부주제 조회 전용이며 law.csv와 일대다 결합 후 합산하지 않는다.

## 스키마 3 · 2차 세부 통계

- second_items.csv는 25~37회의 문항별 편집 분류다. id가 원문과 연결되며 unit으로 대문항과 소문항을 구분한다. major는 현행 영역, minor는 여러 회차에서 비교할 주제, detail은 해당 물음의 세부 쟁점이다. 대문항의 점수는 소문항과 중복되므로 비워 둔다.
- second_topics.csv는 영역·주제·회차별 집계다. 대문항은 19~37회, 소문항과 확인 배점은 25~37회만 제공한다. 19~24회는 공개 행렬에서 대문항 소분류만 가져와 현행 영역으로 연결한다. 개별 문항과 연결하거나 소문항 빈도로 환산하지 않는다. 당시 묶인 물건 유형은 별도 근거 없이 나누지 않는다.
- 집계에서 빠진 조합은 제공 기간 안에서 0이다. 소문항별 배점이 미기재된 33회 실무 10점은 미배분 합계에서만 확인한다. 세부 표와 영역별 표는 같은 문항을 서로 다른 수준에서 집계하므로 합산하지 않는다.
