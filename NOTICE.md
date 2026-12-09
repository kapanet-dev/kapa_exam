<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# 이용 조건 및 출처표시 (NOTICE)

이 저장소(`kapa_exam`)는 감정평가사 제1차·제2차 시험 기출문제 자료의 통합 저장소입니다. 아래 내용은 [kapa_edu_1](https://github.com/kapanet-dev/kapa_edu_1/blob/main/NOTICE.md)과 [kapa_edu_2](https://github.com/kapanet-dev/kapa_edu_2/blob/main/NOTICE.md)의 NOTICE를 병합한 것입니다. 두 구 NOTICE의 저작권자 표기(pacappkor)는 현재 관리 계정인 kapanet-dev로 정정했습니다. 1차 자료는 `first/`, 2차 자료는 `second/`, 공통 도구·스타일은 `shared/`에 있습니다.

## 원자료의 출처

- 1차: 한국산업인력공단, Q-Net 감정평가사 자격별 자료실의 기출문제와 최종 정답
  - 기출문제: https://www.q-net.or.kr/cst003.do?id=cst00309&gSite=L&gId=60
  - 최종 정답: https://www.q-net.or.kr/cst003.do?id=cst00310&gSite=L&gId=60
- 2차: 한국산업인력공단, Q-Net 감정평가사 기출문제 게시판 (위 기출문제 주소). 공식 모범답안은 공개되지 않으며 정답·해설이 없습니다.
- 이 저장소의 자료를 이용·재배포할 때는 위 출처(한국산업인력공단, Q-Net)를 함께 표시해 주세요. 출처표시 자체가 별도 이용허락을 뜻하지는 않습니다.
- 공개된 자료라는 사실과 재이용 허락은 구분해야 합니다.

## 원자료의 회차별 이용 조건과 근거

한국산업인력공단 공지 「전문자격 기출문제 공공누리 적용 알림」(Q-Net 기출문제 게시판, artlSeq=5259147 첨부)은 다음과 같이 밝힙니다.

> 본 저작물(기출문제, 최종정답)은 '한국산업인력공단'에서 '(2014년 자료부터)' 공공누리 제1유형으로 개방

| 원자료 범위 | 확인된 근거와 이용 조건 |
|---|---|
| 제25–37회(2014–2026) 시험 문항·1차 최종 정답의 내용 | 위 Q-Net 공지에 따른 공공누리 제1유형(출처표시: 한국산업인력공단, Q-Net). 조건 원문: <https://www.kogl.or.kr/info/licenseType1.do> |
| 제19–24회(2008–2013) 시험 문항·1차 정답의 내용 | 공식 Q-Net 공개 자료이나 위 공지의 개방 범위 밖입니다. 이 저장소는 별도 이용허락이나 공공누리 적용을 주장하지 않으며, 재이용·재배포 전 권리자에게 별도로 확인해야 합니다. |

- 위 공지의 인용은 2차 시험 공식 정답이 있다는 뜻이 아닙니다.
- 저장소 관리자는 원자료에 새로운 이용 허락을 부여할 권한이 없으며, 저장소 공개 여부와 원자료의 이용허락 범위는 별개입니다.
- 시험 그림과 PNG도 해당 회차의 원자료이며 AGPL 그림으로 취급하지 않습니다. 별도 권리표시가 있는 제3자 그림은 그 표시와 권리를 추가로 확인해야 합니다.
- 게시글 번호·첨부파일명·SHA-256 같은 회차별 출처 기록은 [first/docs/SOURCES.md](first/docs/SOURCES.md)·[second/docs/SOURCES.md](second/docs/SOURCES.md)와 각 문항의 `%% source:` 줄에 있습니다.

## 저장소 고유 부분: GNU Affero General Public License v3.0

이 저장소가 더한 독자적인 작업물 중 권리를 보유한 부분에는 **[GNU Affero General Public License v3.0](LICENSE)(AGPL-3.0-only)** 을 적용합니다.
- 문항의 LaTeX 변환·조판 코드와 `shared/latex/` 스타일
- 도구: 수집·변환·검증·빌드·게시 코드
- 저장소의 구성: 폴더 체계, 메타데이터 형식
- 문서: README, AGENTS, docs, skills

위 목록에 포함되더라도 원자료에서 가져온 문장·수치·그림 내용·정답에는 원자료의 조건이 따릅니다. AGPL은 원자료의 이용 조건을 바꾸거나 추가 권리를 부여하지 않습니다. 저장소 고유 부분을 복제·수정해 배포하려면 AGPL-3.0-only 조건을 따르고, 같은 라이선스 적용·소스 공개·이 고지 유지가 필요합니다.

```text
kapa_exam — 감정평가사 1차·2차 시험 자료 저장소 (저장소 고유 작업물)
Copyright (C) 2026 kapanet-dev
This program is free software: you can redistribute it and/or modify it under the terms of the
GNU Affero General Public License as published by the Free Software Foundation, version 3.
This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even
the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero General Public
License for more details. You should have received a copy of the GNU Affero General Public License along with
this program. If not, see <https://www.gnu.org/licenses/>.
```
