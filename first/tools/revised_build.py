# SPDX-License-Identifier: AGPL-3.0-only
"""Resolve and render a round's overlay without invoking XeLaTeX."""

import runpy
from pathlib import Path


def _line(text):
    return r"\par\noindent{\small " + text + r"}\par\nopagebreak"


# Owner rule (2026-12-10); canonical wording: revised/README.md "원본과 개정 문항의 기준 시점".
REVISED_NOTICE = (
    "개정판: 개정 문항은 문항마다 표시한 기준일 현재의 최신 법령·판례·기준에 따라 수정했으며, "
    "그 이후의 변경은 반영되지 않았을 수 있습니다. 「원문 유지」 문항은 기준일 현재 원문·원정답이 "
    "그대로 유효하다고 판단한 문항이고, 「현행 기준 미검토」 문항은 출제 당시의 원문·원정답입니다."
)
PREVIEW_NOTICE = " 미승인 미리보기에는 검토가 끝나지 않은 초안·제안이 포함됩니다."


def _import(relative):
    return r"\subimport{../%s/}{%s}" % (relative.parent.as_posix(), relative.name)


def _answer(answer):
    if isinstance(answer, int):
        return rf"\answer{{{answer}}}"
    if answer == "1|2|3|4|5":
        return "\\answerall\n\\answernote{전원 정답(개정판 대장)}"
    entries = answer.split("|")
    return (
        r"\answer{%s}" % ",".join(entries)
        + "\n"
        + r"\answernote{복수 정답(개정판 대장: %s)}" % ", ".join(entries)
    )


def resolve_round(root, rd, ledgers, *, preview=False):
    """Return (relative fragment, applied ledger) pairs in original order."""
    for path in sorted(rd.glob("[0-9][0-9].tex")):
        original = path.relative_to(root)
        entry = ledgers.get(original.with_suffix("").as_posix())
        allowed = {"accepted", "draft", "proposed"} if preview else {"accepted"}
        if entry and entry["review_state"] not in allowed:
            entry = None
        yield original, entry


TEX_TEXT_ESCAPES = str.maketrans(
    {
        "\\": r"\textbackslash{}",
        "{": r"\{",
        "}": r"\}",
        "%": r"\%",
        "$": r"\$",
        "&": r"\&",
        "#": r"\#",
        "_": r"\_",
        "^": r"\textasciicircum{}",
        "~": r"\textasciitilde{}",
    }
)


def revised_wrapper(root, rd, noanswers, name, ledgers, *, preview=False):
    title = "미승인 미리보기" if preview else "개정판"
    has_citations = False
    answer_citations = (
        None
        if noanswers
        else runpy.run_path(str(Path(__file__).with_name("validate_revised.py")))[
            "answer_citations"
        ]
    )
    body = [
        r"\section*{제%s회 감정평가사 시험 — %s (%s)}" % (rd.name, name, title),
        r"\noindent{\small "
        + REVISED_NOTICE
        + (PREVIEW_NOTICE if preview else "")
        + r"}\par\medskip",
    ]
    for original, entry in resolve_round(root, rd, ledgers, preview=preview):
        if original.stem == "00":
            body.append(_import(original))
            continue
        if not entry or entry["status"] == "unreviewed":
            note = " (미승인 미리보기)" if entry else ""
            body.extend(
                [_line("현행 기준 미검토 — 기출 원문·원정답" + note), _import(original)]
            )
            continue
        status = entry["status"]
        day = entry["as_of"]
        mark = " (미승인 미리보기)" if entry["review_state"] != "accepted" else ""
        if status == "obsolete":
            body.extend(
                [
                    _line(f"대체 문안 전환 필요 — 기출 원문·원정답{mark}"),
                    _import(original),
                ]
            )
            continue
        if status in {"revised", "answer-changed"}:
            targets = {c["target"] for c in entry["changes"]}
            statements = [
                (key, f"명제 {key.split(':', 1)[1]}")
                for key in sorted(targets)
                if key.startswith("statement:")
            ]
            labels = [
                ("stem", "문두"),
                *statements,
                *((f"choice:{i}", f"보기 {i}") for i in range(1, 6)),
                ("answer", "정답"),
            ]
            changes = ", ".join(label for key, label in labels if key in targets)
            body.append(
                _line(
                    r"\textbf{개정(기준일 %s)} — 원본 대비 변경: %s%s"
                    % (day, changes, mark)
                )
            )
        else:
            body.append(_line(f"원문 유지(기준일 {day} 현재 원문·원정답 유효){mark}"))
        if status == "revised":
            # Shared figures remain in the original round; no duplicate assets in the overlay.
            body.extend(
                [
                    r"\begingroup",
                    r"\graphicspath{{../%s/}}" % original.parent.as_posix(),
                    _import(Path("revised") / original),
                    r"\endgroup",
                ]
            )
        else:
            # Keep the official fragment untouched but suppress its answer before rendering the ledger's.
            body.extend(
                [
                    r"\begingroup\renewcommand{\answer}[1]{}\renewcommand{\answerall}{}"
                    r"\renewcommand{\answerunknown}{}\renewcommand{\answernote}[1]{}",
                    _import(original),
                    r"\endgroup",
                ]
            )
        body.append(_answer(entry["answer"]))
        citations = list(answer_citations(entry)) if answer_citations else []
        if citations:
            has_citations = True
            body.extend([r"\ifkapashowanswers", _line(r"\textbf{개정 근거}")])
            for label, url in citations:
                body.append(
                    r"\noindent{\small "
                    + label.translate(TEX_TEXT_ESCAPES)
                    + r" — \url{"
                    + url
                    + r"}}\par"
                )
            body.append(r"\fi")
    return (
        "\\documentclass[10pt,a4paper]{article}\n"
        "\\usepackage[margin=18mm]{geometry}\n"
        "\\usepackage%s{kapa-exam}\n"
        "%s\\begin{document}\n%s\n\\end{document}\n"
    ) % (
        "[noanswers]" if noanswers else "",
        "\\usepackage{hyperref}\n" if has_citations else "",
        "\n".join(body),
    )


def load_for_build(root):
    load_overlay = runpy.run_path(str(root / "tools" / "validate_revised.py"))[
        "load_overlay"
    ]
    return load_overlay(root)
