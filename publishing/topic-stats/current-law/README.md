<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# 2차 감정평가 및 보상법규 제19~37회 현행 제도별 재집계

비공식 학습용 편집 통계다. 출제 당시 적용 법령이나 정답을 변경하지 않는다.

- questions.csv는 기존 out/2-compensation_law-topic-matrix.csv의 회차별 합계와 비교한다. 대문항의 대표 제도 또는 중심 쟁점을 한 번 센다. 복합 문제의 대표 주제는 review.txt에 직접 지정했다.
- subquestions.csv는 exam-topics/subq/inventory.json의 실제 leaf만 센다. 기존 소문항 법별 동결 집계가 없어 before는 분할 원수다. 두 표를 더하지 않는다.
- evidence.csv의 source와 lines는 저장소 기준 TeX 파일과 근거 문구의 1부터 시작하는 행 번호다. 대문항 정보는 각 물음에 반복된다. 공통 사실관계는 같은 파일에서 함께 읽는다.
- review.txt는 회차 뒤에 인쇄 순서대로 문항을 적는다. 각 항목은 콜론으로 코드열, 물음별 원문 단서, 대표 쟁점을 구분한다. 첫 코드는 대문항, 이후는 원문 순서의 소문항이다. 코드표는 build.py의 LAWS에 있다. 단서는 검증에만 쓰며 키워드로 자동 배정하지 않는다.

## 분류 판단

#46 검토안의 25~37회 분류와 원문을 대조하고 초기 6개 회차도 포함했다. 구법을 인용한 제도는 현행 주제에 연결하고 물음에서 별도로 요구한 일반 행정쟁송은 소송·심판으로 나눴다. 보상금 증감 등 특별한 보상절차는 토지보상법에 포함한다.

- 기존 old-price 3건은 19-2 산정지가 검증, 21-2 개별지가 불복, 25-2 표준지 불복으로 모두 [가격공시법](https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1026726183)에 귀속한다. 25-2의 두 물음은 원고적격과 참가·판결효라 소송으로 센다.
- 20-3 제재기준, 21-3 평가업자 제재, 23-3 설립인가 취소, 24-3과 27-4 업무정지는 [감정평가법](https://law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1025468135) 제도에 연결한다. 개별 제재요건의 동일성은 전제하지 않는다.
- 27-2는 본문의 토지수용법과 제시 조문 법명이 달라 첫 물음의 조문 대응은 보류했다. 두 번째는 각하재결의 피고적격을 명시한다. 기타에는 21-3 제재 일반론, 22-1 위헌 구제, 22-3 대집행, 24-1 녹지 지정, 30-1 하자 치유도 포함한다.
- 35-1 마지막 물음은 불가쟁력이 생긴 수용재결과 민사소송의 관계를 물어 [행정기본법 제15조](https://www.law.go.kr/LSW/lsInfoP.do?ancYnChk=0&chrClsCd=010202&efYd=20260319&lsiSeq=269955)의 처분 효력 주제로 연결했다. 법명 직접 출제 횟수와 구별한다. 36-2는 제소기간을 직접 물어 소송에만 산입한다.

저장소 루트에서 Python 표준 라이브러리로 재생성하고 검사한다.

```sh
python -I -B publishing/topic-stats/current-law/build.py
python -I -B -m unittest discover -s publishing/topic-stats/current-law
```
