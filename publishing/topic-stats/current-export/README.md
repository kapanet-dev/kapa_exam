<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# 현행 통계 공통 번들

`first.csv`와 `second_topics.csv` 끝의 여섯 열은 공식 자료의 목차를 참고한 편집 분류입니다.
`authority`는 법령·기준명, `part`·`chapter`·`section`은 목차 위치, `source_url`은 참고 링크, `basis`는 대응 근거나 보류 사유입니다.
법령 링크는 조회 시점의 본문을 가리키며 시험 당시 적용 조문이나 공식 출제 분류를 뜻하지 않습니다.
실무기준은 국토교통부고시 제2023-522호를 참고했고 K-IFRS의 chapter는 기준서 번호입니다.
대응이 불명확하면 해당 위치를 비워 둡니다. 기존 major와 minor를 그대로 사용하세요.

`toc.csv`의 (subject, major, topic)을 출력의 (subject, major, minor)와 정확히 대조합니다. 중복 키와 사용되지 않는 입력은 오류입니다. 입력이 없는 주제는 여섯 칸을 모두 비웁니다. 집계가 끝난 뒤에만 붙이며 기존 식별자와 행 순서를 유지합니다.

저장소 루트에서 새 디렉터리에 생성한다. 검증은 네트워크나 게시 권한을 사용하지 않는다.

```sh
python -I -B publishing/topic-stats/current-export/export.py --build ../current-stats
python -I -B publishing/topic-stats/current-export/export.py --verify ../current-stats
python -I -B -m unittest discover -s publishing/topic-stats/current-export
```

1차·2차 HF와 허브는 같은 생성기 커밋을 고정하고 동일한 번들을 검증한다. manifest.json 전체가 해당 커밋의 expected.txt의 헤더 다음 JSON과 일치해야 한다. source_commit은 세 재분류 자료가 함께 있는 입력 커밋이다. 소비자는 서로 다른 판본을 섞거나 누락분을 과거 표에서 보충하지 않는다. 입력 갱신 시 세 생성기의 재현 결과와 분류·회차 합계 차이를 검토하고 입력 SHA와 잠금을 함께 갱신한다.

- first.csv는 5과목 소분류별 문항 수다. 부동산학원론은 27회부터, 나머지는 19회부터다. 민법과 부동산관계법규는 current-first의 현행 분류를 사용한다.
- valuation.csv는 실무·이론 대분류별 대문항과 소문항 수다. 19~24회는 대문항 집계만 제공한다. 빈칸은 값 없음, 0은 집계 결과다. 미배분은 영역이 섞인 공동배점만 기록한다.
- law.csv는 보상법규 제도별 대문항과 소문항 집계다. 스키마 2부터 current-law/points.csv의 25~37회 확인 배점 1,300점을 known_points에 담는다. 행정법 일반은 행정기본법과 구분하며 혼합미배분은 0점이다. 기타·대응 보류 행에는 빈도만 남긴다. 19~24회 배점은 제공하지 않는다. 대문항과 소문항은 합산하지 않는다.
- 25~37회 2차 세 과목은 과목별 매회 100점이며 확인 3,900점, 미배분 0점이다.
- categories.csv는 대분류 또는 제도별 전체 기간 합계다. 1차는 major_id를 사용한다. totals.csv는 과목·회차별 합계다. 두 표 모두 지표별로 분리한다. manifest에 기록된 모든 CSV의 원바이트 SHA-256을 비교한다.

- admin_topics.csv는 UTF-8이며 첫 줄 SPDX 주석 다음에 law,category,topic,criterion 열이 온다. 세부주제 조회 전용이며 law.csv와 일대다 결합 후 합산하지 않는다.

## 스키마 4 · 2차 세부 통계

- group_points.csv는 자식별 점수가 없는 원문 공동배점만 기록한다. SPDX 다음 열 순서는 `subject,round,group_id,child_ids,points,source,source_line,allocation,major,minor`이다. child_ids는 전체 자식 ID를 |로 연결한다. source는 저장소 상대 경로, source_line은 1부터 세는 배점 행이다.
- 자식의 영역과 주제가 모두 같으면 topic으로 주제와 영역에 각 한 번, 영역만 같으면 area로 영역에 한 번 반영하고 minor를 비운다. 영역이 섞이면 unallocated로 두 분류를 비운다. 부모와 자식 모두 배점이 있으면 합계를 대조하고 자식만 센다. 일부 자식에만 점수가 있으면 생성을 중단한다.
- 과목·회차별 개별 점수 합에 topic을 더하면 주제 합, 여기에 area를 더하면 영역 합, 다시 unallocated를 더하면 100점이다. 현행 CSV 9개와 manifest.json을 함께 검증한다. HF 카드에서 모든 지표가 0 또는 빈칸인 영역은 생략한다.

- second_items.csv는 25~37회의 문항별 편집 분류다. id가 원문과 연결되며 unit으로 대문항과 소문항을 구분한다. major는 현행 영역, minor는 여러 회차에서 비교할 주제, detail은 해당 물음의 세부 쟁점이다. 대문항의 점수는 소문항과 중복되므로 비워 둔다.
- second_topics.csv는 영역·주제·회차별 집계다. 대문항은 19~37회, 소문항과 확인 배점은 25~37회만 제공한다. 19~24회는 공개 행렬에서 대문항 소분류만 가져와 현행 영역으로 연결한다. 개별 문항과 연결하거나 소문항 빈도로 환산하지 않는다. 당시 묶인 물건 유형은 별도 근거 없이 나누지 않는다.
- 집계에서 빠진 조합은 제공 기간 안에서 0이다. 개별 점수 합계 3,890점에 실무 33회 2번 물음 3의 공동배점 10점을 한 번 더하면 주제 합계 3,900점이다. 세부 표와 영역별 표는 같은 문항을 서로 다른 수준에서 집계하므로 합산하지 않는다.

## 법률별 분류와 영역 합계

민법은 민사특별법 영역에서 집합건물법·부동산실명법·가등기담보법을 구분한다. 단순한 법명 언급보다 문항에서 정답을 결정하는 쟁점을 우선한다.
감정평가관계법규의 도시정비법/소규모주택정비법은 한 영역으로 집계한다. 적용 법령과 목차는 세부 주제의 authority와 source_url에서 구분한다.
2차에서는 도시개발사업의 환지와 정비사업의 종전·종후자산 평가를 구분한다. 청산금이라는 단어 하나로 사업 유형을 판정하지 않는다.
