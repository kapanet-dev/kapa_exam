<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# 2차 감정평가 및 보상법규 검토 분류

제25~37회 공개 원문 52문항을 대상으로 한 독립 검토안이다. 동결 라벨과 배포 통계는 유지한다.
두 CSV는 첫 줄의 SPDX 주석을 건너뛰고 읽는다. classification.csv의 id로 labels/final과 결합한다. original은 당시 확정 주분류 ID이고 counted는 검토용 집계값이다.
문제당 counted만 한 번 센다. related는 | 로 구분한 검색용 관련 법률이며 출제 당시 적용 조문을 뜻하지 않는다.
특별법상 보상 요건·산정·재결 절차가 중심이면 기존 ID를 유지한다. 일반 행정법 쟁점이 중심이면 법률명으로 세분한다.
복합 설문은 배점과 직접 묻는 쟁점을 우선하고 동률이면 첫 핵심 물음을 따른다.

- [행정기본법 제15조](https://www.law.go.kr/LSW/lsInfoP.do?ancYnChk=0&chrClsCd=010202&efYd=20260319&lsiSeq=269955)와 [제36조](https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1024684271)는 35회 1번 물음 3의 재결 효력과 36회 2번 물음 2의 이의신청 후 불복기간을 찾는 관련 분류다. 독립 주분류로 확정한 문항은 없다.
- [행정절차법](https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1027220903)은 사전통지·이유제시·청문을 다룬다.
- 행정구제법은 [행정소송법](https://www.law.go.kr/법령/행정소송법)과 [행정심판법](https://www.law.go.kr/법령/행정심판법)으로 나눈다. 34회 2번은 물음 1의 취소심판을 집계하고 물음 2의 취소소송을 관련 분류로 둔다. 특별법상 이의신청만으로 심판을 부여하지 않는다.
- [국가배상법 제2조](https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1026745479) 관련 25회 3번과 31회 2번을 평가업무상 손해배상 및 적법한 수용에 따른 손실보상과 구분한다.

## 구법 대응

[국가법령정보센터 개정이유](https://law.go.kr/LSW/lsRvsRsnListP.do?chrClsCd=010202&lsId=009419&lsRvsGubun=all)에 따라 가격공시와 감정평가 업무를 구분했다.
crosswalk.csv의 topic_only는 신법의 같은 제도만 가리킨다. 구 조문·시행령 별표와의 일대일 대응이나 소급 적용을 뜻하지 않는다.
25회 2번과 27회 4번은 각각 공시·업무정지가 배경이며 집계 쟁점은 소의 이익 등이다.
27회 2번의 혼재 표기는 원문대로 보존하고 unresolved의 신법과 근거 링크는 비운다.

저장소 루트에서 `python -I -B -m unittest discover -s publishing/exam-topics/compensation-review`로 검사한다.
