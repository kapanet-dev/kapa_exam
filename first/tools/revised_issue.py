#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Render a proposal or draft queue locally; never post issues."""

import argparse
from difflib import unified_diff
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
KINDS = {
    "law-amendment": "법령개정",
    "precedent": "판례변경",
    "institution": "제도",
    "ifrs": "IFRS",
    "terminology": "용어",
    "clarification": "문구명확화",
    "original-error": "원출제 오류 정정",
}
TARGETS = {
    "stem": "문두",
    "answer": "정답",
    "question": "문항 전체",
    **{f"choice:{n}": f"보기 {n}" for n in range(1, 6)},
}


def _fenced(text, lang=""):
    fence = "`" * max(3, 1 + max((len(s) for s in re.findall(r"`+", text)), default=0))
    return f"{fence}{lang}\n{text.rstrip()}\n{fence}"


def _body(text):
    lines = [line for line in text.splitlines() if not line.lstrip().startswith("%")]
    fragment = "\n".join(lines)
    return fragment.partition(r"\end{question}")[0].rstrip() + "\n" + r"\end{question}"


def _readable(fragment):
    body = re.sub(
        r"\\begin\{question\}\{\d+\}|\\end\{question\}|\\(?:begin|end)\{choices\}",
        "",
        fragment,
    )
    for i, marker in enumerate("①②③④⑤"):
        body = body.replace(r"\item", marker, 1)
    body = re.sub(r"\\(?:textbf|textit|uline)\{([^{}]+)\}", r"\1", body)
    # Do not guess at tables, math, figures, nested boxes or custom macros.
    if re.search(r"[\\${}&]", body):
        return ""
    return _fenced(
        "\n".join(line.strip() for line in body.splitlines() if line.strip()), "text"
    )


def _fragment_lines(fragment):
    plain = _readable(fragment)
    return ([plain, ""] if plain else []) + [_fenced(fragment, "latex")]


def _evidence_lines(item):
    kind = item["type"]
    if kind == "statute":
        fields = (
            ("법령", "law_name"),
            ("조문", "article"),
            ("공포번호", "promulgation_number"),
            ("공포일", "promulgated_on"),
            ("시행일", "effective_on"),
            ("MST", "mst"),
            ("영구 URL", "permalink"),
            ("법령 자료 ID", "laws_id"),
        )
    elif kind == "case":
        fields = (
            ("법원", "court"),
            ("선고일", "decision_on"),
            ("사건번호", "case_number"),
            ("전원합의체", "en_banc"),
            ("기존 판례 변경", "overrules"),
        )
    elif kind == "rule":
        fields = (
            ("기관", "agency"),
            ("고시 번호", "notice_number"),
            ("시행일", "effective_on"),
        )
    elif kind == "interpretation":
        fields = (
            ("기관", "agency"),
            ("안건번호", "case_number"),
            ("회신일", "reply_on"),
        )
    elif kind == "reference":
        fields = (
            ("기관", "agency"),
            ("문서", "document_title"),
            ("절·용어", "section"),
            ("발행·개정일", "published_on"),
        )
    else:
        label = (
            "재무보고를 위한 개념체계"
            if item.get("standard_number") == "CF"
            else "K-IFRS"
        )
        fields = (
            (label, "standard_number"),
            ("문단", "paragraph"),
            ("개정 연도", "amendment_year"),
            ("시행일", "effective_on"),
        )
    values = [f"{label}: {item[key]}" for label, key in fields if key in item]
    lines = [f"- {kind}", "", _fenced("\n".join(values), "text"), ""]
    if item.get("verified") == "memory":
        return lines + ["- 미확인 탐색 단서 — 인용 근거 아님"]
    url = item["source_url"]  # Host and scheme checked by the shared ledger validator.
    if re.fullmatch(r'https://[^\s<>"`\\]+', url, re.ASCII):
        lines.append(f"- 원문: <{url}> (조회일 `{item['retrieved_at']}`)")
    else:
        lines.extend(["- 원문 URL 형식 확인 필요", "", _fenced(url, "text"), ""])
    lines.extend(
        [
            "",
            _fenced(
                "원문 확인: " + ", ".join(p["id"] for p in item["verified_by"]), "text"
            ),
        ]
    )
    if item.get("knowledge_ids"):
        lines.extend(
            ["", _fenced("자료 ID:\n" + "\n".join(item["knowledge_ids"]), "text")]
        )
    lines.extend(["", _fenced(item["quote"], "text"), ""])
    return lines


def answer_change(ledger):
    return ledger["status"] == "answer-changed" or any(
        c["target"] == "answer" for c in ledger["changes"]
    )


def withdrawal(ledger, before):
    return (
        ledger["status"] == "valid"
        and before is not None
        and before.get("review_state") == "accepted"
        and before.get("status") != "valid"
        and before.get("issue") in ledger["issue_history"]
    )


def _posting_blocker(ledger, before):
    if ledger["status"] == "obsolete":
        return "obsolete: 계약 보정 12 — 대체 문안으로 전환 필요"
    if ledger["status"] == "unreviewed":
        return "unreviewed"
    if ledger["status"] == "valid" and not withdrawal(ledger, before):
        return "valid: no issue needed"
    if any(
        point.lstrip().startswith("독립 검토")
        for point in ledger.get("open_points", ())
    ):
        return "open_points: 독립 검토"
    authors = {p["id"] for p in ledger["reviewers"] if p["role"] == "author"}
    reviewers = {
        p["id"] for p in ledger["reviewers"] if p["role"] == "independent"
    } - authors
    if not reviewers:
        return "no independent reviewer"
    for item in ledger["basis"]:
        if any(link["role"] == "direct" for link in item["supports"]):
            reviewers.intersection_update(
                p["id"]
                for p in item.get("verified_by", ())
                if p["role"] == "independent"
            )
            if not reviewers:
                return "no common independent reviewer for direct basis"
    return None


def queue(ledgers, prior=None, *, include_blocked=False):
    prior = prior or {}

    def key(qid):
        subject, rnd, seq = qid.split("/")
        return int(rnd), not answer_change(ledgers[qid]), subject, int(seq)

    rows = []
    for qid in sorted(ledgers, key=key):
        ledger = ledgers[qid]
        if ledger["review_state"] != "draft":
            continue
        blocker = _posting_blocker(ledger, prior.get(qid))
        if blocker is not None and not include_blocked:
            continue
        row = {
            "id": qid,
            "status": ledger["status"],
            "answer_changed": answer_change(ledger),
        }
        if include_blocked:
            row.update(eligible=blocker is None, blocked_by=blocker)
        rows.append(row)
    return rows


def prior_editions(ledgers, base_ref, api):
    candidates = [
        qid
        for qid, entry in ledgers.items()
        if entry["status"] == "valid"
        and entry["review_state"] == "draft"
        and entry["issue_history"]
    ]
    if not candidates:
        return {}
    baseline = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", f"{base_ref}^{{commit}}"],
        cwd=ROOT,
        text=True,
        stderr=subprocess.DEVNULL,
    ).strip()
    ci_api = runpy.run_path(str(Path(__file__).with_name("ci_changes.py")))
    return {
        qid: ci_api["_baseline_ledger"](baseline, f"revised/{qid}.yaml", api, root=ROOT)
        for qid in candidates
    }


def render(qid, ledger, original, revised, subject_name):
    subject, rnd, seq = qid.split("/")
    # Repository subject names are plain Korean; never put arbitrary text into a heading.
    title_subject = subject_name if re.fullmatch(r"[가-힣 ]+", subject_name) else "과목"
    identity = re.search(r"^%% kapa: .*\bnumber=(\d+)\b", original, re.M)
    number = identity[1] if identity else str(int(seq))
    api = runpy.run_path(str(Path(__file__).with_name("validate_revised.py")))
    official = api["official_answer"](original)
    old_answer = (
        "전원 정답"
        if official == "1|2|3|4|5"
        else official.replace("|", ",")
        if official != "?"
        else None
    )
    answer = ledger["answer"]
    new_answer = (
        "전원 정답"
        if answer == "1|2|3|4|5"
        else str(answer).replace("|", ", ")
        if answer is not None
        else "없음"
    )
    labels = [
        "개정",
        title_subject,
        *(KINDS[k] for k in KINDS if any(c["kind"] == k for c in ledger["changes"])),
    ]
    if answer_change(ledger):
        labels.append("정답변경")
    old_body = _body(original)
    lines = [
        f"# [개정] {title_subject} 제{rnd}회 {number}번",
        "",
        f"- 문항 ID: `{qid}`",
        f"- 출처: 한국산업인력공단 Q-Net, 제{rnd}회 {title_subject} {number}번",
        f"- 기준일: {ledger['as_of']}",
        f"- 기준 시점: 원문은 출제 당시의 문구·공식 정답을 그대로 보존합니다. 개정안은 기준일 {ledger['as_of']} "
        "현재의 최신 법령·판례·기준에 따르며, 그 이후의 변경은 반영되지 않았을 수 있습니다.",
        f"- 검토 상태: `{ledger['review_state']}`",
        f"- 개정 번호: {ledger['revision']}",
        f"- 내용 SHA-256: `{ledger['content_sha256']}`",
        "- 제안 라벨: " + ", ".join(labels),
    ]
    # The CLI renders only after load_overlay has confirmed the CSV match.
    if api["is_single_answer_revision"](ledger, subject, official):
        lines.append("- **단일 정답화(공식 처리 사유 미확인)**")
    if "issue" in ledger:
        lines.append(f"- 연결 이슈: `#{ledger['issue']}`")
    if ledger["issue_history"]:
        lines.append(
            "- 이전 이슈: "
            + ", ".join(f"`#{issue}`" for issue in ledger["issue_history"])
        )
    if subject_name != title_subject:
        lines.extend(["", _fenced(subject_name, "text")])
    lines += [
        "",
        "## 원문",
        "",
        *_fragment_lines(old_body),
        "",
        "## 개정안과 변경 표시",
        "",
    ]
    if revised is not None:
        new_body = _body(revised)
        lines += _fragment_lines(new_body)
        diff = "\n".join(
            unified_diff(
                old_body.splitlines(),
                new_body.splitlines(),
                "원문",
                "개정안",
                lineterm="",
            )
        )
        lines += ["", _fenced(diff, "diff")]
    else:
        lines.append(
            {
                "obsolete": "계약 보정 12 — 대체 문안으로 전환 필요. 전환 전에는 원문과 원정답으로 조판.",
                "answer-changed": "문두와 보기는 원문 유지.",
                "unreviewed": "개정안 미확정.",
                "valid": "개정 철회: 문두·보기·정답을 원문으로 복원.",
            }[ledger["status"]]
        )
    answer_line = (
        "- 개정 후 정답: 대체 문안에서 확정 예정"
        if ledger["status"] == "obsolete"
        else f"- 개정 후 정답: {new_answer}"
    )
    lines += [
        "",
        "## 정답과 변경 종류",
        "",
        f"- 원래 정답: {old_answer or '미확인'}",
        answer_line,
    ]
    for c in ledger["changes"]:
        target = c["target"]
        name = TARGETS.get(target, f"명제 {target.split(':', 1)[-1]}")
        lines.extend(
            [
                f"- {KINDS[c['kind']]} · **{name}**",
                "",
                _fenced(c["summary"], "text"),
                "",
            ]
        )
    lines.extend(["", "## 1차 출처와 원문 근거", ""])
    if theory := ledger.get("theory_targets"):
        lines.append(
            "- 외부 근거가 필요 없는 이론 대상: "
            + ", ".join(f"`{item['target']}`" for item in theory)
        )
        reasons = "\n".join(f"{item['target']}: {item['reason']}" for item in theory)
        lines.extend(["", _fenced(reasons, "text"), ""])
    if not ledger["basis"]:
        lines.append("- 확인한 근거 없음")
    for role in ("direct", "change-reason", "auxiliary", "historical"):
        links = [
            (i, link["target"])
            for i, item in enumerate(ledger["basis"], 1)
            if item.get("verified") != "memory"
            for link in item["supports"]
            if link["role"] == role
        ]
        if links:
            lines.extend([f"### 근거 역할: `{role}`", ""])
            lines.extend(f"- 근거 {i}: `{target}`" for i, target in links)
            lines.append("")
    for i, item in enumerate(ledger["basis"], 1):
        lines.extend([f"### 근거 {i}", "", *_evidence_lines(item)])
    citations = list(api["answer_citations"](ledger))
    if citations:
        lines.extend(["", "### 개정 근거 (답안 표기)", ""])
        for label, url in citations:
            lines.extend([_fenced(label, "text"), "", f"- 원문: <{url}>", ""])
    if ledger.get("knowledge_ids"):
        lines.extend(
            [
                "",
                _fenced("관련 자료 ID:\n" + "\n".join(ledger["knowledge_ids"]), "text"),
            ]
        )
    if ledger.get("no_external_dependency"):
        lines.extend(
            [
                "",
                "### 외부 근거 면제 사유",
                "",
                _fenced(ledger["no_external_dependency_reason"], "text"),
            ]
        )
    if ledger.get("pending_amendments"):
        lines.extend(["", "### 시행 예정(미반영)", ""])
        for item in ledger["pending_amendments"]:
            lines.extend(_evidence_lines(item))
    lines.extend(["", "## 작성·독립 검토", ""])
    if ledger["reviewers"]:
        people = [
            f"{'작성' if p['role'] == 'author' else '독립 검토'}: {p['id']}"
            for p in ledger["reviewers"]
        ]
        lines.append(_fenced("\n".join(people), "text"))
    if not ledger["reviewers"]:
        lines.append("- 기록 없음")
    lines.extend(["", "## 확인할 쟁점", ""])
    points = (
        [ledger["unreviewed_reason"]] if "unreviewed_reason" in ledger else []
    ) + ledger.get("open_points", [])
    for point in points:
        lines.extend([_fenced(point, "text"), ""])
    if not points:
        lines.append("- 없음")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="?")
    parser.add_argument("--queue", action="store_true")
    parser.add_argument(
        "--all",
        action="store_true",
        help="with --queue, include blocked drafts and explain why",
    )
    parser.add_argument(
        "--base-ref",
        default="refs/heads/main",
        help="local comparison ref for withdrawals",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.queue == bool(args.question):
        parser.error("provide either a question ID or --queue")
    if args.all and not args.queue:
        parser.error("--all requires --queue")
    api = runpy.run_path(str(Path(__file__).with_name("validate_revised.py")))
    ledgers, errors = api["load_overlay"](ROOT)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    selected = (
        ledgers
        if args.queue
        else {qid: entry for qid, entry in ledgers.items() if qid == args.question}
    )
    try:
        prior = prior_editions(selected, args.base_ref, api)
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        print(f"cannot read withdrawal comparison base: {exc}", file=sys.stderr)
        return 1
    if args.queue:
        text = (
            json.dumps(
                queue(ledgers, prior, include_blocked=args.all),
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        )
    else:
        qid = args.question
        ledger = selected.get(qid)
        if ledger is None or (
            ledger["status"] == "valid"
            and not (ledger.get("issue") or withdrawal(ledger, prior.get(qid)))
        ):
            parser.error(
                "question has no proposal ledger (ordinary valid assessments do not get issues)"
            )
        orig = (ROOT / f"{qid}.tex").read_text(encoding="utf-8")
        revised = (
            (ROOT / f"revised/{qid}.tex").read_text(encoding="utf-8")
            if ledger["status"] == "revised"
            else None
        )
        subjects = {
            s["folder"]: s["name_ko"]
            for s in api["read_json"](ROOT / "subjects.json")["subjects"]
        }
        text = render(qid, ledger, orig, revised, subjects[qid.split("/")[0]])
    if args.output:
        args.output.write_bytes(text.encode("utf-8"))
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
