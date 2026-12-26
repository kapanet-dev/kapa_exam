# SPDX-License-Identifier: AGPL-3.0-only
"""Estimate solution workload from first-stage question TeX."""

import re


def score(subject: str, text: str) -> int:
    """Return 1 (recall), 2 (application), 3 (combined), or 4 (multi-stage)."""
    body = re.split(r"\\begin\{question\}\s*\{[^}]*\}", text, maxsplit=1)[-1]
    body = body.split(r"\end{question}")[0]
    body = re.sub(r"(?<!\\)%[^\n]*|\\(?:answer|label)\{[^}]*\}", "", body)
    body = re.sub(
        r"\\begin\{tabular\}.*?(?=\n)|\\(?:begin|end)\{[^}]*\}(?<!\{choices\})",
        "",
        body,
    )
    stem, _, options = body.partition(r"\begin{choices}")
    stem = re.sub(r"\d+(?:\.\d+)?(?:em|pt|cm|mm)\b", "", stem)
    stem = re.sub(r"20[×Xx]\d+년?", " 연도 ", stem)
    stem = re.sub(r"\d+(?:\.\d+)?\\(?:line|text)width|제\d+조(?:제\d+항)?", "", stem)
    compact = re.sub(r"\s+", "", stem)
    legal = subject in {"civil_law", "appraisal_law"}

    # Count independent propositions and conditional branches. Alternatives
    # are parallel, so discount repeated conditions across different choices.
    clauses = r"경우|때에는|때부터|라면|한경우|한때|하더라도|한경우에만|원칙적으로|하거나|또는|에도불구하고|인때|하여야|받아야|더라도|한하여|한한다|다만|제외|불구하고|하지않으면|아니하면|이내|이상|미만|이하|전까지"
    branches = len(re.findall(clauses, compact))
    tests = [
        len(re.findall(clauses, re.sub(r"\s+", "", x)))
        for x in options.split(r"\item")[1:]
    ]
    points = min(4, branches) + min(3, (sum(tests) + 1) // 2)
    points += int(max(tests, default=0) >= 3)
    labels = len(set(re.findall(r"[ㄱ-ㅎ](?=\.)|[㉠-㉭]", compact)))
    if labels >= 3 or re.search(r"모두고른|모두선택|몇개|옳은것끼리", compact):
        points += 2 + int(labels >= 4)
    points += int(bool(re.search(r"각각|순서대로|바르게연결|차이액", compact)))

    if legal:
        actors = len(
            set(re.findall(r"[甲乙丙丁戊己庚]|[갑을병정](?=은|는|이|가|의|에게)", stem))
        )
        events = re.findall(
            r"체결|매도|양도|이전등기|설정|인도|취소|추인|철회|해제|상속|압류|경매|변제|완성|취득|전매|사망",
            compact,
        )
        if actors >= 2 or len(events) >= 2:
            points += min(3, actors) + min(4, len(events))
        points += int(bool(re.search(r"이후|이전에|그후|선의|악의|과실", compact)))
    else:
        # Only givens in the stem count as numerical inputs.
        values = len(re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", stem))
        equations = compact.count("=")
        if values or equations:
            points += sum(values >= n for n in (1, 3, 5, 8, 12))
            points += min(3, equations)
            points += int(bool(re.search(r"얼마|금액|계산|구하|몇|률은|율은", compact)))
            stages = (
                r"감가상각|상각비",
                r"재평가|손상",
                r"현재가치|할인율",
                r"유효이자|복리",
                r"배부|환산량",
                r"기초|기말",
                r"균형|탄력성",
                r"피셔방정식|화폐수량설",
                r"건폐율|용적률",
            )
            points += min(3, sum(bool(re.search(p, compact)) for p in stages))
            points += int(compact.count("연도") >= 2)
    return 1 + sum(points >= threshold for threshold in (2, 4, 7))
