# SPDX-License-Identifier: AGPL-3.0-only
"""Independent ordinal estimate of the knowledge and discrimination required."""

import re


def score(subject: str, text: str) -> int:
    """Return 1 (basic recall) through 4 (complex application)."""
    body = re.sub(r"(?<!\\)%[^\n]*", "", text)
    body = re.split(r"\\end\{question\}|\\answer\b", body)[0]
    body = re.sub(r"\\begin\{question\}\s*\{[^}]*\}", "", body)
    body = re.sub(r"\([^()]*다툼이[^()]*\)", "", body)
    body = re.sub(
        r"\\begin\{tikzpicture\}.*?\\end\{tikzpicture\}", " 그림 ", body, flags=re.S
    )
    stem, *options = re.split(r"\\item\b", body)
    # Combination choices encode labels. Judge the underlying propositions.
    statements = re.split(r"[ㄱ-ㅎ]\s*[.)]", stem)
    if len(statements) >= 4:
        options = statements[1:]
    compact = re.sub(r"\s+", "", body)

    def distinct(pattern):
        return len(set(re.findall(pattern, compact)))

    def hits(pattern):
        return sum(bool(re.search(pattern, re.sub(r"\s+", "", opt))) for opt in options)

    points = 2 * int(bool(re.search("모두고|모두선택|몇개|개수|바르게연결", compact)))
    points += int(bool(re.search("옳지않|아닌것|틀린것|적절하지않", compact)))
    points += int(hits("경우|때에는|하면|라면|한하여|더라도|에도불구") >= 3)
    points += min(
        2, distinct("예외|다만|반드시|항상|불구하고|한하여|제외|원칙적으로|특약")
    )
    points += int(hits("않|없다|아니|못한다") >= 2)
    points += int(sum(len(re.findall("[가-힣]", x)) >= 38 for x in options) >= 3)

    if subject == "civil_law":
        parties = distinct("[甲乙丙丁戊己]")
        points += min(4, max(0, parties - 1))
        points += min(
            3, distinct("선의|악의|과실|제3자|대항|추인|소급|입증|증명|무효|취소")
        )
        points += 2 * bool(
            distinct(
                "법정지상권|명의신탁|표현대리|무권대리|취득시효|공동저당|변제자대위|유치권|가등기담보|점유개정"
            )
        )
        points += int(distinct("당시|이후|이전|경료|매각|경매|양도|전득") >= 2)
    elif subject == "appraisal_law":
        points += min(
            2,
            max(0, distinct("장관|도지사|시장|군수|구청장|위원회|등록관청|시행자") - 1),
        )
        points += min(3, distinct(r"\d+(?:일|개월|년|분의|퍼센트|만[원㎡]|미터)"))
        points += min(2, distinct("허가|인가|승인|신고|협의|동의|고시|공고|심의") // 2)
        points += 2 * bool(
            distinct(
                "의제|직권|부기등기|부기로|말소|과태료|이행강제금|관리처분|환지|수용|재결|판례"
            )
        )
        points += int(hits("할수있|하여야|해야한다") >= 3)
    elif subject == "accounting":
        points += min(
            4,
            2
            * distinct(
                "전환사채|유효이자|이연법인세|리스|손상|재평가|우발|수행의무|현재가치|기타포괄손익|정부보조금|매각예정|상각후원가"
            ),
        )
        amounts = len(re.findall(r"￦|₩|[0-9]원|\\%", stem.replace(" ", "")))
        points += sum(amounts >= n for n in (2, 4, 7))
        points += int(distinct(r"20[xX×]\d") >= 2)
        points += min(
            2,
            distinct(
                "공정가치|장부금액|취득원가|순실현가능가치|감가상각|잔존가치|내용연수|당기손익"
            ),
        )
        points += int("tabular" in stem)
    elif subject == "economics":
        points += int("세후" in compact and "인플레이션" in compact)
        points += 2 * distinct(
            "세후|이자율평가설|생산함수|총수요|총공급|한계저감비용|화폐수량설|그림"
        )
        points += min(
            3,
            distinct(
                "대체탄력성|한계생산|피셔|균형|최적|실업률|예상|기대|한계피해비용"
            ),
        )
        points += int(stem.count("=") >= 2) + int("각각" in stem)
    elif subject == "real_estate":
        points += min(
            4,
            2
            * distinct(
                "포락지|광업재단|수임제한|실무기준|중개계약|세분류|근거법률|수익환원|환원이율|저당상수|내부수익률"
            ),
        )
        points += min(
            3,
            distinct(
                "신고|등록|허가|의무|공시|중개대상물|실거래|평가방법|감정평가조건"
            ),
        )
        points += 2 * int(hits("법률|법」|법령") >= 3)
    else:
        raise ValueError(f"Unknown subject: {subject}")
    return 1 + sum(points >= threshold for threshold in (2, 5, 8))
