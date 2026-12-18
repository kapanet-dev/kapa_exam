<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# 2차 감정평가 및 보상법규 제19~37회 현행 제도별 재집계

비공식 학습용 편집 통계다. 출제 당시 적용 법령이나 정답을 변경하지 않는다.

- questions.csv는 기존 out/2-compensation_law-topic-matrix.csv의 회차별 합계와 비교한다. 대문항의 대표 제도 또는 중심 쟁점을 한 번 센다. 복합 문제의 대표 주제는 review.txt에 직접 지정했다.
- subquestions.csv는 exam-topics/subq/inventory.json의 실제 leaf만 센다. 기존 소문항 법별 동결 집계가 없어 before는 분할 원수다. 두 표를 더하지 않는다.
- evidence.csv의 source와 lines는 저장소 기준 TeX 파일과 근거 문구의 1부터 시작하는 행 번호다. 대문항 정보는 각 물음에 반복된다. 공통 사실관계는 같은 파일에서 함께 읽는다.
- review.txt는 회차 뒤에 인쇄 순서대로 문항을 적는다. 각 항목은 콜론으로 코드열, 물음별 원문 단서, 대표 쟁점을 구분한다. 첫 코드는 대문항, 이후는 원문 순서의 소문항이다. 코드표는 build.py의 LAWS에 있다. 단서는 검증에만 쓰며 키워드로 자동 배정하지 않는다.

## 분류 판단

#46 검토안의 25~37회 분류와 원문을 대조했다. 구법을 인용한 제도는 현행 주제에 연결하고 물음에서 별도로 요구한 일반 행정쟁송은 소송·심판으로 나눴다. 보상금 증감 등 특별한 보상절차는 토지보상법에 포함한다.

- 19~24회는 aggregates.csv의 회차별 법률별 합계만 사용한다. 공개 자료에서는 이 구간의 개별 분류를 재현할 수 없다. 기존 대문항 통계와 구조 목록으로 회차별 총수만 검산한다.
- 25~37회만 review.txt와 evidence.csv에 포함한다. 25회 2번은 표준지 불복으로 가격공시법에, 27회 4번은 업무정지로 감정평가법에 연결한다. 두 문항의 소송 쟁점은 소문항에서 별도로 센다.
- 27회 2번 첫 물음은 토지보상법 이의신청(10점)으로 분류했다. 두 번째는 피고적격을 명시한다.
- 35-1 마지막 물음은 불가쟁력이 생긴 수용재결과 민사소송의 관계를 물어 [행정기본법 제15조](https://www.law.go.kr/LSW/lsInfoP.do?ancYnChk=0&chrClsCd=010202&efYd=20260319&lsiSeq=269955)의 처분 효력 주제로 연결했다. 법명 직접 출제 횟수와 구별한다. 36-2는 제소기간을 직접 물어 소송에만 산입한다.

저장소 루트에서 Python 표준 라이브러리로 재생성하고 검사한다.

```sh
python -I -B publishing/topic-stats/current-law/build.py
python -I -B -m unittest discover -s publishing/topic-stats/current-law
```

## 변경이력

- 25~37회 법규 소문항 배점표(points.csv)와 원문 대조표(points-evidence.csv)를 추가했다. before는 대문항 원문 총점, after는 법별 점수와 혼합미배분의 합이다. 회차마다 100점, 전체 1,300점이다.
- leaf_id로 evidence.csv와 연결한다. points만 합산한다. question_points는 검산용으로 반복된다. question_line과 points_line은 TeX 원문의 1부터 세는 행 번호다.
- printed 72건은 물음의 명시 점수, question_total 21건은 물음이 하나뿐인 원문의 명시 총점이다. 근거가 없거나 합계가 다르면 생성을 중단한다. 법별 구분은 기존 물음별 현행 주제 분류이며 공식 법별 채점기준을 뜻하지 않는다.
- 사용자 분류에 따라 30회 1번 물음 3은 행정법 일반(일) 중 행정행위 하자의 치유 15점으로 집계한다. 행정법 일반은 독립 영역이며 행정기본법 조문을 직접 물었다고 보지 않는다. 혼합미배분은 0점이다.
