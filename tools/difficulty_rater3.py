# SPDX-License-Identifier: AGPL-3.0-only
"""Independent first-stage reading and reasoning workload estimate."""

import re


def score(subject: str, text: str) -> int:
    """Rate a TeX question from 1 (basic) to 4 (high workload)."""
    body = re.sub(r"(?m)(?<!\\)%.*$", "", text)
    body = re.split(r"\\begin\s*\{question\}\s*\{[^}]*\}", body)[-1]
    body = re.split(r"\\end\s*\{question\}|\\answer\b", body)[0]
    stem, _, options = body.partition(r"\begin{choices}")

    def clean(s):
        s = re.sub(r"\\begin\{tabular\}[^\n]*", "", s)
        s = re.sub(
            r"\\(?:begin|end|hspace|vspace|includegraphics)\*?"
            r"(?:\[[^]]*\])?\{[^}]*\}",
            "",
            s,
        )
        return re.sub(r"\\[a-zA-Z]+|[{}$&\\]", " ", s)

    stem = clean(stem)
    full = stem + " " + clean(options)
    # Reading time, with diminishing weight for very long alternatives.
    size = len(re.sub(r"\s", "", full))
    load = sum(size >= n for n in (105, 175, 240, 320, 420))
    load += int(len(re.sub(r"\s", "", stem)) >= 115)
    branches = len(
        re.findall(r"경우|때에는|다만|제외|한하여|없으면|이더라도|불구하고", full)
    )
    load += min(2, branches // 2)
    load += int(bool(re.search(r"모두|개수|몇 개|짝지|연결", stem)))
    load += int(len(re.findall(r"[ㄱ-ㅎ]\s*[.)]", stem)) >= 5)

    # Track parties and sequencing separately from generic legal wording.
    parties = set(
        re.findall(
            r"[甲乙丙丁戊己]|(?<![가-힣])[갑을병정](?=은|는|이|가|의|에게|과|와)", full
        )
    )
    if len(parties) >= 2:
        load += min(3, len(parties) - 1)
        load += int(bool(re.search(r"그 후|이후|먼저|다시|당시|순차|전매|제3자", stem)))
    if subject in ("civil_law", "appraisal_law", "real_estate"):
        limits = re.findall(r"\d+\s*(?:일|개월|년|분의|%|이상|이하|미만)", full)
        load += min(2, len(limits) // 3)

    # Only givens in the prompt contribute to computational burden.
    if subject in ("accounting", "economics", "real_estate"):
        data = re.sub(r"\(\d+\)|\d+[×xX]\d+년|\d+월\s*\d+일", " ", stem)
        numbers = re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", data)
        formula = bool(re.search(r"=|함수|탄력성|한계비용|현재가치|할인율", stem))
        if len(numbers) >= 2 or formula:
            load += 1 + sum(len(numbers) >= n for n in (3, 6, 10))
            load += int(formula)
            load += int(bool(re.search(r"각각|차이|변화|증감|세후|최대|최소", stem)))
            load += int(stem.count("○") >= 4)
    return 1 + sum(load >= threshold for threshold in (2, 4, 7))
