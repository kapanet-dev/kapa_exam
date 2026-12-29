#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Validate the revised-edition ledger offline; no citation is fetched here."""

import argparse
import hashlib
import json
import os
import re
import runpy
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unicodedata import category, normalize
from urllib.parse import parse_qs, quote, urlsplit, urlunsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parents[1]
STATUSES = ("valid", "revised", "answer-changed", "obsolete", "unreviewed")
DEFAULT_STRICT_OBSOLETE = True
OBSOLETE_DIAGNOSTIC = "obsolete: 계약 보정 12 — 대체 문안으로 전환 필요"
CHOICES = {f"choice:{n}" for n in range(1, 6)}
EFFECTIVE_TYPES = {"statute", "rule", "standard"}
CHANGE_SOURCES = {
    "law-amendment": {"statute", "rule"},
    "precedent": {"case"},
    "institution": {"statute", "rule"},
    "ifrs": {"standard"},
    "terminology": {
        "reference",
        "statute",
        "case",
        "rule",
        "standard",
        "interpretation",
    },
    "clarification": {
        "reference",
        "statute",
        "case",
        "rule",
        "standard",
        "interpretation",
    },
    "original-error": {
        "reference",
        "statute",
        "case",
        "rule",
        "standard",
        "interpretation",
    },
}
EXAM_DATES_FILE = "exam-dates.json"
EXAM_DATES_SCHEMA = "exam-dates.schema.json"
CONFIG_FILES = {
    "basis-hosts.json",
    "ledger.schema.json",
    "reviewers.json",
    "subject-policy.json",
    EXAM_DATES_SCHEMA,
}
# Allow the optional local index output, but never consume it as an overlay input.
OVERLAY_FILES = CONFIG_FILES | {"README.md", "index.json", EXAM_DATES_FILE}
SOURCE_TYPES = {"statute", "case", "rule", "standard", "reference", "interpretation"}
ANSWER_CITATION_KINDS = {"law-amendment", "precedent", "ifrs", "original-error"}
CITATION_URL = re.compile(
    r"https://(?:[A-Za-z0-9:/?#\[\]@!$&'()*+,;=._~-]|%[0-9A-Fa-f]{2})+"
)
CITATION_IDENTIFIERS = {
    "statute": ("law_name", "article"),
    "case": ("court", "case_number"),
    "standard": ("standard_number", "paragraph"),
    "rule": ("agency", "notice_number"),
    "interpretation": ("agency", "case_number"),
    "reference": ("document_title", "section"),
}
CITATION_DATES = {
    "statute": "effective_on",
    "case": "decision_on",
    "standard": "effective_on",
    "rule": "effective_on",
    "interpretation": "reply_on",
    "reference": "published_on",
}
try:
    SEOUL = ZoneInfo("Asia/Seoul")
except ZoneInfoNotFoundError:
    # Windows without tzdata: present-day Korea observes UTC+09 year-round.
    SEOUL = timezone(timedelta(hours=9), "Asia/Seoul")
MAX_JSON_BYTES = 256 * 1024
MAX_JSON_DEPTH = 32
JSON_TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|[{}\[\]]', re.S)
ROSTER_ID = re.compile(
    r"(?:model:[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?|human:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)"
)
JUDGMENT_FIELDS = (
    "status",
    "as_of",
    "original_sha256",
    "context_sha256",
    "changes",
    "basis",
    "answer",
    "reviewers",
    "unreviewed_reason",
    "no_external_dependency",
    "no_external_dependency_reason",
    "theory_targets",
    "pending_amendments",
    "knowledge_ids",
    "open_points",
)
# The original corpus uses a plain-text note only after multi/all answers.
ANSWER_TAIL = re.compile(
    r"\s*(?:(?:\\answer\s*\{(?P<multi>[1-5](?:,[1-5])+)\}|(?P<all>\\answerall))"
    r"(?:\s*\\answernote\s*\{(?P<note>[^{}\\]*)\})?"
    r"|\\answer\s*\{(?P<single>[1-5])\}|\\answerunknown)\s*"
)
ANSWER_NOTE_FORBIDDEN = frozenset(r"\{}$#%^_~&")
QUESTION = re.compile(r"\\begin\{question\}\{([0-9]+)\}")
# Fragment structure, not a TeX interpreter or a sandbox.
FORBIDDEN = re.compile(
    r"\\(?:documentclass|usepackage|RequirePackage(?:WithOptions)?|input|include|import|subimport|"
    r"endinput|def|gdef|edef|xdef|let|(?:re)?newcommand|providecommand|(?:re)?newenvironment|"
    r"answer(?:all|unknown|note)?)\b|\\(?:begin|end)\{document\}"
)


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError(f"not a JSON value: {value}")


def parse_json(raw):
    if len(raw) > MAX_JSON_BYTES:
        raise ValueError(f"JSON exceeds {MAX_JSON_BYTES} bytes")
    try:
        text = raw.decode("utf-8")
        depth = 0
        for token in JSON_TOKEN.finditer(text):
            char = token[0][0]
            depth += (char in "{[") - (char in "}]")
            if depth > MAX_JSON_DEPTH:
                raise ValueError(f"JSON exceeds nesting depth {MAX_JSON_DEPTH}")
        value = json.loads(
            text, object_pairs_hook=_unique_keys, parse_constant=_reject_constant
        )
        canonical_json(
            value
        )  # Reject unpaired Unicode surrogates (including escaped ones).
        return value
    except UnicodeEncodeError as exc:
        raise ValueError("JSON contains unpaired Unicode surrogates") from exc
    except RecursionError as exc:
        raise ValueError(f"JSON exceeds nesting depth {MAX_JSON_DEPTH}") from exc


def read_json(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"{path.name}: expected a regular file, not a symlink")
    with path.open("rb") as stream:
        return parse_json(stream.read(MAX_JSON_BYTES + 1))


def canonical_json(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def context_sha256(round_dir):
    """Hash the exact bytes of 00.tex, the sole separately imported common fragment."""
    path = round_dir / "00.tex"
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("00.tex: expected a regular common fragment")
    return digest(path.read_bytes() if path.is_file() else b"")


def content_sha256(ledger, tex_bytes=None):
    """Hash canonical judgment JSON, a NUL, then exact revised TeX bytes (if any)."""
    payload = {key: ledger[key] for key in JUDGMENT_FIELDS if key in ledger}
    tex = (tex_bytes or b"").replace(bytes([13, 10]), bytes([10]))
    return digest(canonical_json(payload) + bytes([0]) + tex)


def _shape(value, rule, schema, field):
    """Evaluate the small JSON Schema subset used in ledger.schema.json."""
    if "$ref" in rule:
        _shape(value, schema["$defs"][rule["$ref"].split("/")[-1]], schema, field)
    for option in rule.get("allOf", ()):
        _shape(value, option, schema, field)
    if "if" in rule and _matches(value, rule["if"], schema):
        _shape(value, rule["then"], schema, field)
    if "not" in rule and _matches(value, rule["not"], schema):
        raise ValueError(f"{field}: forbidden form")
    if "anyOf" in rule and not any(
        _matches(value, option, schema) for option in rule["anyOf"]
    ):
        raise ValueError(f"{field}: does not match any allowed form")
    types = {
        "object": dict,
        "array": list,
        "string": str,
        "integer": int,
        "boolean": bool,
        "null": type(None),
    }
    if "type" in rule and type(value) is not types[rule["type"]]:
        raise ValueError(f"{field}: expected {rule['type']}")
    if "enum" in rule and not any(
        type(value) is type(x) and value == x for x in rule["enum"]
    ):
        raise ValueError(f"{field}: expected one of {rule['enum']}")
    if isinstance(value, dict):
        required = set(rule.get("required", ())) - value.keys()
        if required:
            raise ValueError(f"{field}: missing keys {', '.join(sorted(required))}")
        props = rule.get("properties", {})
        if rule.get("additionalProperties") is False and value.keys() - props.keys():
            extra = value.keys() - props.keys()
            raise ValueError(f"{field}: unknown keys {', '.join(sorted(extra))}")
        for key in props:
            if key in value:
                _shape(value[key], props[key], schema, f"{field}.{key}")
    if isinstance(value, list):
        if (
            not rule.get("minItems", 0)
            <= len(value)
            <= rule.get("maxItems", len(value))
        ):
            raise ValueError(f"{field}: wrong number of items")
        if rule.get("uniqueItems") and len({canonical_json(x) for x in value}) != len(
            value
        ):
            raise ValueError(f"{field}: duplicate items")
        if "contains" in rule and not any(
            _matches(item, rule["contains"], schema) for item in value
        ):
            raise ValueError(f"{field}: no item matches contains")
        if "items" in rule:
            for i, item in enumerate(value, 1):
                _shape(item, rule["items"], schema, f"{field}[{i}]")
    if isinstance(value, str):
        if (
            not rule.get("minLength", 0)
            <= len(value)
            <= rule.get("maxLength", len(value))
        ):
            raise ValueError(f"{field}: wrong text length")
        if "pattern" in rule and not re.search(rule["pattern"], value):
            raise ValueError(f"{field}: invalid format")
    if type(value) is int and not rule.get("minimum", value) <= value <= rule.get(
        "maximum", value
    ):
        raise ValueError(f"{field}: integer is out of range")


def _matches(value, rule, schema):
    try:
        _shape(value, rule, schema, "")
    except ValueError:
        return False
    return True


def digest(data):
    return hashlib.sha256(data).hexdigest()


def _date(value, field):
    try:
        dt = date.fromisoformat(value)
    except ValueError:
        dt = None
    if dt is None or dt.isoformat() != value:
        raise ValueError(f"{field}: expected a calendar date (YYYY-MM-DD)")
    return dt


def plain_host(host):
    return (
        isinstance(host, str)
        and len(host) <= 253
        and re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", host) is not None
        and all(
            1 <= len(label) <= 63
            and not label.startswith(("-", "xn--"))
            and not label.endswith("-")
            for label in host.split(".")
        )
    )


def normalize_url(url):
    """Percent-encode non-ASCII URL components without changing existing escapes."""
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in url):
        raise ValueError(
            "URL must not contain control characters or literal whitespace"
        )
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or not plain_host(parsed.hostname)
        or parsed.netloc.lower() != parsed.hostname
    ):
        raise ValueError("URL requires an explicit ASCII HTTPS host")
    return urlunsplit(
        (
            "https",
            parsed.hostname,
            quote(parsed.path, safe="/%:@!$&'()*+,;=-._~"),
            quote(parsed.query, safe="/%?:@!$&'()*+,;=-._~"),
            quote(parsed.fragment, safe="/%?:@!$&'()*+,;=-._~"),
        )
    )


def allowed_url(url, hosts):
    try:
        if not url.isascii() or any(
            c.isspace() or ord(c) < 32 or ord(c) == 127 or c in '\\<>"`' for c in url
        ):
            return False
        parsed = urlsplit(url)
        host = parsed.hostname
        if (
            parsed.scheme != "https"
            or not plain_host(host)
            or parsed.netloc.lower() != host
        ):
            return False
        if hosts is not None:
            return host in hosts
        # Without an allowlist, also exclude numeric final labels that browsers
        # interpret as IPv4, including shortened, octal and hexadecimal forms.
        return not re.fullmatch(r"[0-9]+|0x[0-9a-f]*", host.rsplit(".", 1)[-1])
    except ValueError:
        return False


def _check_quote_hash(item):
    if digest(item["quote"].encode("utf-8")) != item["quote_sha256"]:
        raise ValueError("quote_sha256 mismatch (exact UTF-8 text)")


def _quote_has_date(text, exam_date):
    # A complete ISO date supplies its own year and needs no trailing unit check.
    if re.search(rf"(?<![\d제]){exam_date.isoformat()}(?!\d)", text):
        return True
    # The year may appear in a heading. The month and day must form one
    # expression, with at most one line break (for adjacent table cells).
    if not re.search(rf"(?<!\d){exam_date.year:04d}(?!\d)", text):
        return False
    month, day = (
        f"0?{n}" if n < 10 else str(n) for n in (exam_date.month, exam_date.day)
    )
    text = "\n".join(text.splitlines())
    horizontal = r"[^\S\n]*"
    gap = rf"{horizontal}(?:\n{horizontal})?"
    numeric = rf"{month}\.{gap}{day}\.?|{month}/{day}"
    boundary = r"(?=$|[\s~∼,()]|부터|까지|에|은|는|이|가|로|자)"
    korean = rf"{month}{horizontal}월{gap}{day}{horizontal}일"
    # 부터 is an allowed particle, not the counter 부.
    no_unit = r"(?!\s*(?:점|호|[%％]|부(?!터)|명|개|원|배|회|차|년|학점|시간|분|초))"
    return (
        re.search(rf"(?<![\d제])(?:(?:{numeric}){boundary}|{korean}){no_unit}", text)
        is not None
    )


def _has_visible_text(value):
    # Hangul fillers and blank Braille count as Letter or Symbol, but are invisible.
    blanks = {0x115F, 0x1160, 0x2800, 0x3164, 0xFFA0}
    return any(category(c)[0] in "LNPS" and ord(c) not in blanks for c in value)


def _check_registry_text(value, field=""):
    """Check string values after the registry schema has checked their shape."""
    if isinstance(value, str):
        if not _has_visible_text(value):
            raise ValueError(f"{field}: requires a visible character")
    elif isinstance(value, dict):
        for key, item in value.items():
            _check_registry_text(item, f"{field}.{key}" if field else key)
    elif isinstance(value, list):
        for i, item in enumerate(value, 1):
            _check_registry_text(item, f"{field}[{i}]")


def load_exam_dates(overlay, host_map, roster, *, default_bound=False):
    """Read and validate the round registry, independently of ledger basis."""
    schema = read_json(overlay / EXAM_DATES_SCHEMA)
    data = read_json(overlay / EXAM_DATES_FILE)
    _shape(data, schema, schema, "exam-dates")
    registered = {}
    official_hosts = set(host_map["rule"]) | set(host_map["exam_notice"])
    today = datetime.now(SEOUL).date()
    for entry in data["rounds"]:
        rnd = entry["round"]
        try:
            if rnd in registered:
                raise ValueError("duplicate round")
            _check_registry_text(entry)
            exam_date = _date(entry["first_exam_date"], "first_exam_date")
            if exam_date > today:
                raise ValueError("first_exam_date is in the future (Asia/Seoul)")
            notice = entry["notice"]
            notice_date = (
                _date(notice["date"], "notice.date") if "date" in notice else None
            )
            if notice_date is not None and notice_date > exam_date:
                raise ValueError("notice.date must be on or before first_exam_date")
            ids = _reviewer_ids(entry["verified_by"], "verified_by", roster)
            authors = sum(role == "author" for role, _ in ids)
            if default_bound and (
                authors != 1 or not any(role == "independent" for role, _ in ids)
            ):
                raise ValueError(
                    "verified_by: default-bound tree requires exactly one author and a different independent reviewer"
                )
            if authors == 0:
                raise ValueError("verified_by: requires at least one author")
            hosts = official_hosts if entry["source_kind"] == "official" else None
            for i, source in enumerate(entry["sources"], 1):
                try:
                    if not allowed_url(source["url"], hosts):
                        raise ValueError(
                            "url: use an allowed primary-source HTTPS host"
                            if hosts is not None
                            else "url: use an explicit HTTPS hostname (no userinfo, port or IP literal)"
                        )
                    retrieved = _date(source["retrieved_at"], "retrieved_at")
                    if retrieved > today:
                        raise ValueError("retrieved_at is in the future (Asia/Seoul)")
                    if notice_date is not None and retrieved < notice_date:
                        raise ValueError("retrieved_at precedes notice.date")
                    _check_quote_hash(source)
                    if not _quote_has_date(source["quote"], exam_date):
                        raise ValueError(
                            "quote must contain the year, month and day of first_exam_date (month and day must form a date expression)"
                        )
                except ValueError as exc:
                    raise ValueError(f"sources[{i}]: {exc}") from exc
            registered[rnd] = entry
        except ValueError as exc:
            raise ValueError(f"round {rnd}: {exc}") from exc
    return registered


def _reviewer_ids(people, field, roster):
    ids = {(person["role"], person["id"]) for person in people}
    if any(identifier not in roster for _, identifier in ids):
        raise ValueError(
            f"{field}: unknown or noncanonical reviewer ID (see reviewers.json)"
        )
    if len(people) != len(ids) or len({i for _, i in ids}) != len(ids):
        raise ValueError(f"{field}: roles must have different, unique identities")
    return ids


def _reviewers(people, field, roster, *, required=True):
    ids = _reviewer_ids(people, field, roster)
    authors = sum(role == "author" for role, _ in ids)
    if authors != 1:
        raise ValueError(f"{field}: requires exactly one author")
    if required and not any(role == "independent" for role, _ in ids):
        raise ValueError(
            f"{field}: requires a different independent reviewer from proposed onward"
        )
    return ids


# 사건별 부호문자의 부여에 관한 예규(재일 2003-1) 제2조 및 별표:
# https://www.law.go.kr/admRulLsInfoP.do?admRulSeq=2200000109303
# https://www.law.go.kr/LSW/flDownload.do?flSeq=170567729&bylClsCd=200201
# Only infer defaults for listed appeal/re-appeal codes. Criminal final
# appeals (도) can end in a decision; other uncertain codes also need case_form.
JUDGMENT_CASE_CODES = frozenset(("다", "두", "후", "므"))
DECISION_CASE_CODES = frozenset(("마", "무", "모", "흐", "스"))
CASE_NUMBER = re.compile(
    r"(?:\([가-힣]+\))?[0-9]{2,4}(?P<code>[가-힣]+)[0-9]+(?:\([가-힣]+\))?"
)


def _case_form(item, number):
    if "case_form" in item:
        return item["case_form"]  # Explicit form was checked against the ledger schema.
    # A joined case can abbreviate subsequent numbers after the first full ID.
    inferred = set()
    for index, part in enumerate(number.split(",")):
        part = part.strip()
        if index and re.fullmatch(r"[0-9]+(?:\([가-힣]+\))?", part):
            continue
        match = CASE_NUMBER.fullmatch(part)
        code = match["code"] if match else None
        if code in JUDGMENT_CASE_CODES:
            inferred.add("판결")
        elif code in DECISION_CASE_CODES:
            inferred.add("결정")
        else:
            raise ValueError(
                f"citation: cannot infer case_form from case_number: {number}"
            )
    if len(inferred) != 1:
        raise ValueError(f"citation: conflicting case codes in case_number: {number}")
    return inferred.pop()


def _citation_parts(item):
    """Build the shared plain citation and URL from explicitly supported source shapes."""
    kind = item["type"]
    fields = CITATION_IDENTIFIERS.get(kind)
    if fields is None:
        raise ValueError("citation: unsupported source type")

    def field(key):
        value = item.get(key)
        if not isinstance(value, str) or not _has_visible_text(value):
            raise ValueError(f"citation: {key} requires a visible character")
        cleaned = " ".join(value.split())
        if any(category(char) in {"Cc", "Cs"} for char in cleaned):
            raise ValueError(
                f"citation: {key} contains a control character or surrogate"
            )
        return cleaned

    first, second = map(field, fields)
    date_key = CITATION_DATES[kind]
    day = _date(field(date_key), date_key)
    identifier = f"{first} {second}"
    if kind == "statute":
        date_label = (
            f"시행 {day.isoformat()}"
            if item.get("effective_on_basis") == "provision"
            else f"{day.isoformat()} 시행 판본 기준"
        )
        text = f"{identifier} — {date_label}"
    elif kind == "case":
        form = _case_form(item, second)
        bench = " 전원합의체" if item.get("en_banc") else ""
        text = (
            f"{first} {day.year}. {day.month}. {day.day}. 선고 {second}{bench} {form}"
        )
    elif kind == "standard":
        name = "재무보고를 위한 개념체계" if first == "CF" else f"K-IFRS 제{first}호"
        identifier = text = f"{name} 문단 {second}"
    elif kind == "rule":
        text = f"{first} {second} — 시행 {day.isoformat()}"
    elif kind == "interpretation":
        text = f"{first} {second} — 회신 {day.isoformat()}"
    else:  # reference: title, section, and date (e.g. a then-current economics source).
        text = f"{field('agency')} {first} {second} — 발행 {day.isoformat()}"
    url = item.get("source_url")
    if not isinstance(url, str) or not CITATION_URL.fullmatch(url):
        raise ValueError("citation: source_url must be an encoded HTTPS URL")
    return identifier, text, url


def evidence_citation(item):
    """Build the shared printable citation and URL."""
    _, text, url = _citation_parts(item)
    return text, url


def answer_citations(data):
    """Yield the direct change citations in basis order, once per basis item."""
    if data["status"] not in {"revised", "answer-changed"}:
        return
    targets = {
        f"change:{i}"
        for i, change in enumerate(data["changes"], 1)
        if change["kind"] in ANSWER_CITATION_KINDS
    }
    for item in data.get("basis", ()):
        if any(
            link["role"] == "direct" and link["target"] in targets
            for link in item["supports"]
        ):
            yield evidence_citation(item)


def _original_error_cutoff(text, exam_date):
    if exam_date is not None:
        return exam_date
    year = re.search(r"^%% kapa: [^\n]*\byear=([0-9]{4})(?= |$)", text, re.MULTILINE)
    if year is None or int(year[1]) == 0:
        raise ValueError(
            "original-error requires a registered exam date or original exam year"
        )
    return date(int(year[1]), 12, 31)


def _original_error_source(item, cutoff, points):
    kind = item["type"]
    dates = [_date(item[CITATION_DATES[kind]], CITATION_DATES[kind])]
    if "promulgated_on" in item:
        dates.append(_date(item["promulgated_on"], "promulgated_on"))
    if max(dates) > cutoff:
        return False
    identifier, citation, _ = _citation_parts(item)

    # Require a complete citation or identifier. A longer article, paragraph,
    # or case number (e.g. 문단 6.1 vs 문단 6) does not identify this source.
    def clean(value):
        return normalize("NFC", " ".join(value.split()))

    alternatives = "|".join(re.escape(clean(value)) for value in (citation, identifier))
    pattern = re.compile(
        r"(?<!\w)(?:" + alternatives + r")(?!\d|\.\d|\([0-9A-Za-z가-힣]|의\d)"
    )
    for point in points:
        head, sep, description = clean(point).partition(" — ")
        if (
            sep
            and "".join(head.split()) in {"원출제오류정정", "출제당시근거"}
            and pattern.search(description)
        ):
            return True
    return False


def _evidence(
    item,
    host_map,
    status,
    reviewers,
    roster,
    as_of,
    *,
    subject=None,
    pending=False,
    independent=False,
):
    kind = item["type"]
    if (
        kind == "standard"
        and item.get("standard_number") == "CF"
        and subject != "accounting"
    ):
        raise ValueError("standard_number CF is allowed only in accounting ledgers")
    effective = None
    published_dates = []
    if kind in EFFECTIVE_TYPES:
        effective = _date(item["effective_on"], "effective_on")
        if not pending:
            published_dates.append(effective)
            if kind != "statute" and "promulgated_on" in item:
                announced = _date(item["promulgated_on"], "promulgated_on")
                if announced > min(effective, as_of):
                    raise ValueError(
                        "promulgated_on must be on or before effective_on and as_of"
                    )
                published_dates.append(announced)
    if kind == "statute":
        promulgated = _date(item["promulgated_on"], "promulgated_on")
        published_dates.append(promulgated)
        if promulgated > as_of:
            raise ValueError("statute was not promulgated as of as_of")
        # Some legal provisions have retroactive effect; do not infer that
        # promulgation always precedes effective_on.
        if "permalink" in item and not allowed_url(item["permalink"], host_map[kind]):
            raise ValueError("permalink: statute must use a primary-source HTTPS host")
    date_key = {
        "case": "decision_on",
        "reference": "published_on",
        "interpretation": "reply_on",
    }.get(kind)
    if date_key:
        event = _date(item[date_key], date_key)
        published_dates.append(event)
        if event > as_of:
            raise ValueError(f"{date_key} is later than as_of")
    if pending:
        if effective is None or effective <= as_of or item["supports"]:
            raise ValueError(
                "pending_amendments requires later effective_on and empty supports"
            )
        if kind != "statute":
            if "promulgated_on" not in item:
                raise ValueError(
                    "pending_amendments requires promulgated_on (official announcement date)"
                )
            announced = _date(item["promulgated_on"], "promulgated_on")
            if announced > as_of:
                raise ValueError("pending amendment was not announced as of as_of")
            published_dates.append(announced)
    elif effective is not None and effective > as_of:
        raise ValueError(
            "effective_on later than as_of: use pending_amendments, not basis"
        )
    if item.get("verified") == "memory":
        if status != "unreviewed" or pending:
            raise ValueError("verified: memory is allowed only in unreviewed basis")
        return False
    if not allowed_url(item["source_url"], host_map[kind]):
        raise ValueError(f"source_url: use an allowed {kind} primary-source HTTPS host")
    retrieved = _date(item["retrieved_at"], "retrieved_at")
    if retrieved > datetime.now(SEOUL).date():
        raise ValueError("retrieved_at is in the future (Asia/Seoul)")
    if published_dates and retrieved < max(published_dates):
        raise ValueError(
            "retrieved_at precedes the decision, publication, or effective date"
        )
    if not _has_visible_text(item["quote"]):
        raise ValueError("quote: requires a visible character")
    _check_quote_hash(item)
    cited = _reviewers(item["verified_by"], "verified_by", roster, required=independent)
    if not cited <= reviewers:
        raise ValueError(
            "verified_by must use the same role and identities as reviewers"
        )
    return True


def _without_comments(text, *, keep_offsets=False):
    # Match escaped characters before comments, including a literal \%.
    # The answer parser also needs offsets back into the unmodified note text.
    return re.sub(
        r"(\\[^\n])|(%[^\n]*)(\n|$)",
        lambda m: m[1] or (" " * len(m[2]) + m[3] if keep_offsets else ""),
        text,
    )


TEX_TOKEN = re.compile(
    r"\\(begin|end)\{([^{}]+)\}|\\item(?![A-Za-z@])|\\(?:[A-Za-z@]+|[^\n])|[{}①②③④⑤]"
)


def _tokens_with_scope(text):
    stack = []
    for m in TEX_TOKEN.finditer(text):
        token = m[0]
        before = tuple(stack)
        if m[1] == "begin":
            stack.append(("env", m[2], m.start()))
        elif token == "{":
            stack.append(("group", None, m.start()))
        elif token == "}" or m[1] == "end":
            expected = ("group", None) if token == "}" else ("env", m[2])
            if not stack or stack[-1][:2] != expected:
                raise ValueError("unbalanced TeX choice/box structure")
            stack.pop()
        yield m, before, tuple(stack)
    if stack:
        raise ValueError("unbalanced TeX choice/box structure")


def _text_key(text):
    # Ignore line wrapping and indentation, but preserve paragraph boundaries.
    return tuple(" ".join(p.split()) for p in re.split(r"\n[ \t\n]*\n", text.strip()))


STATEMENT_CHARS = "ㄱ-ㅎ가나다라마바사아자차카타파하"
STATEMENT_MARK = re.compile(
    rf"(?m)(?:^|(?<=[{{}}&])|(?<=\\quad)|(?<=\\qquad)|(?<=\\hfill)|(?<=\\par)|(?<=\\\\))"
    rf"[ \t]*(?:([ㄱ-ㅎ])[.．)]|\(([{STATEMENT_CHARS}])\))[ \t]*"
)
STATEMENT_TOKENS = re.compile(TEX_TOKEN.pattern + r"|&")
CHOICE_LABEL = re.compile(r"[ㄱ-ㅎ]|\([가나다라마바사아자차카타파하]\)")
CHOICE_SEPARATOR = re.compile(r"(?:[\s,.()·ㆍ\-–>→$○×OX]|\\(?:bigcirc|times))+")
TABLE_SCOPE = {"tabular", "tabularx", "array", "longtable"}
TABLE_LAYOUT = re.compile(
    r"\\(?:tabularnewline|hline|toprule|midrule|bottomrule)\b|"
    r"\\(?:cline|cmidrule)\{[^{}]*\}|\\\\(?:\[[^\]]*\])?"
)


TABLE_ROW_END = re.compile(r"\\\\|\\tabularnewline\b")


def _table_options(values, boundaries):
    options, rows, row = {}, [], []
    for n, text in enumerate(values, 1):
        key = f"choice:{n}"
        cells = [
            " ".join(_text_key(cell))
            for cell in re.split(r"(?<!\\)&", TABLE_LAYOUT.sub("", text))
        ]
        next_on_row = n < len(values) and not TABLE_ROW_END.search(text)
        opens = len(cells) > 1 and not cells[0]
        if opens:
            cells.pop(0)  # Separator after the number, not an empty answer cell.
        closes = next_on_row and len(cells) > 1 and not cells[-1]
        if closes:
            cells.pop()  # Separator before the next number on the same row.
        if boundaries is not None:
            boundaries[key] = (opens, closes)
        options[key] = tuple(cells)
        row.append(key)
        if not next_on_row:
            rows.append(row)
            row = []
    # An incomplete final row may end in unused whole option slots. Only
    # remove those slots, never blanks inside an option's own columns.
    width = max(map(len, rows))
    if len(rows[-1]) < width:
        key = rows[-1][-1]
        cells = options[key]
        sample = next(r for r in rows if len(r) == width)
        padding = sum(1 + len(options[missing]) for missing in sample[len(rows[-1]) :])
        if len(cells) > padding and not any(cells[-padding:]):
            options[key] = cells[:-padding]
    return options


def _label_parts(stem, combination):
    statements = {}

    def split_piece(body):
        marks = [
            mark
            for mark in STATEMENT_MARK.finditer(body)
            if combination
            or not body[body.rfind("\n", 0, mark.start()) + 1 : mark.start()].strip()
        ]
        retained, cursor = [], 0
        for i, mark in enumerate(marks):
            limit = marks[i + 1].start() if i + 1 < len(marks) else len(body)
            end = limit
            stack = []
            for token in STATEMENT_TOKENS.finditer(body, mark.end(), limit):
                value = token[0]
                if not stack and (
                    value
                    in {
                        "}",
                        r"\\",
                        r"\tabularnewline",
                        r"\par",
                        r"\quad",
                        r"\qquad",
                        r"\hfill",
                    }
                    or token[1] == "end"
                    or (value == "&" and not body[token.end() : limit].strip())
                ):
                    end = token.start()
                    break
                if value == "{" or token[1] == "begin":
                    stack.append(value)
                elif value == "}" or token[1] == "end":
                    stack.pop()
            label = f"statement:{mark[1] or mark[2]}"
            if label in statements:
                raise ValueError("ambiguous repeated statement label")
            statements[label] = _text_key(body[mark.end() : end])
            retained.append(body[cursor : mark.end()])
            cursor = end
        return "".join(retained) + body[cursor:]

    return {
        "stem": tuple(_text_key(split_piece(piece)) for piece in stem),
        **statements,
    }


def _statement_targets(parts):
    return {target for target in parts if target.startswith("statement:")}


def _choice_label_targets(parts):
    labels = set()
    for key in CHOICES:
        choice = " ".join(parts[key])
        marks = CHOICE_LABEL.findall(choice)
        if not marks or CHOICE_SEPARATOR.sub("", CHOICE_LABEL.sub("", choice)):
            return set()
        labels.update(f"statement:{mark.strip('()')}" for mark in marks)
    return labels


def _judged_targets(parts):
    used = _choice_label_targets(parts)
    if not used:
        return CHOICES
    statements = _statement_targets(parts)
    missing = used - {label for label in statements if any(parts[label])}
    if missing:
        raise ValueError(
            f"cannot parse label-only choices: missing statement text for {', '.join(sorted(missing))}"
        )
    return statements


def _parts(text, boundaries=None):
    table_rows = False
    question = QUESTION.search(text)
    if not question:
        raise ValueError("missing question environment")
    before, body = (
        text[: question.start()],
        text[question.end() :].partition(r"\end{question}")[0],
    )
    tokens = list(_tokens_with_scope(body))
    choices = [(m, a, b) for m, a, b in tokens if m[2] == "choices"]
    if choices:
        if (
            len(choices) != 2
            or choices[0][0][1] != "begin"
            or choices[1][0][1] != "end"
        ):
            raise ValueError("expected one choices environment")
        start, _, scope = choices[0]
        end = choices[1][0]
        selected = [
            m
            for m, a, _ in tokens
            if a == scope
            and m[0] == r"\item"
            and not body[m.end() :].lstrip().startswith("[]")
        ]
        if len(selected) != 5:
            raise ValueError(
                "revised TeX needs one choices environment with five items"
            )
        stem = (
            before + body[: start.start()],
            body[start.end() : selected[0].start()],
            body[end.end() :],
        )
        values = [
            body[m.end() : n.start()] for m, n in zip(selected, [*selected[1:], end])
        ]
    else:
        selected = [(m, a) for m, a, _ in tokens if m[0] in "①②③④⑤"]
        if "".join(m[0] for m, _ in selected) != "①②③④⑤":
            raise ValueError("expected five unambiguous inline choices in order")
        # If each marker is inside its own panel, its entire panel belongs to
        # that choice, including the TikZ/table code before the marker node.
        scope_ends = {a[-1]: m.end() for m, a, b in tokens if len(a) > len(b)}
        panels = []
        for _, scope in selected:
            panel = next(
                (
                    entry
                    for entry in scope
                    if entry[0] == "env"
                    and sum(entry in other for _, other in selected) == 1
                ),
                None,
            )
            panels.append(panel)
        if all(panels):
            values = [
                body[panel[2] : m.start()] + body[m.end() : scope_ends[panel]]
                for (m, _), panel in zip(selected, panels)
            ]
            gaps = [before + body[: panels[0][2]]]
            gaps.extend(
                body[scope_ends[left] : right[2]]
                for left, right in zip(panels, panels[1:])
            )
            gaps.append(body[scope_ends[panels[-1]] :])
            options = {
                f"choice:{i}": _text_key(piece) for i, piece in enumerate(values, 1)
            }
            return _label_parts(gaps, bool(_choice_label_targets(options))) | options
        if any(panels):
            raise ValueError("mixed inline choice panel structure")
        first, scope = selected[0]
        # Any enclosing table/box opened before choice 1 belongs to the stem.
        # Its closing tags (and text after it) must not be attributed to choice 5.
        last = selected[-1][0]
        tail = next(
            (
                m.start()
                for m, a, b in tokens
                if m.start() > last.start() and (set(a) - set(b)).intersection(scope)
            ),
            len(body),
        )
        stem = (before + body[: first.start()], "", body[tail:])
        values = [
            body[m.end() : n.start()] for (m, _), (n, _) in zip(selected, selected[1:])
        ]
        values.append(body[last.end() : tail])
        table_rows = any(
            entry[0] == "env" and entry[1] in TABLE_SCOPE for entry in scope
        )
    options = (
        _table_options(values, boundaries)
        if table_rows
        else {f"choice:{i}": _text_key(piece) for i, piece in enumerate(values, 1)}
    )
    return _label_parts(stem, bool(_choice_label_targets(options))) | options


def _distinct_choices(old, new):
    ordered = sorted(CHOICES)
    for i, key in enumerate(ordered):
        for other in ordered[i + 1 :]:
            if new[key] == new[other] and not (old[key] == old[other] == new[key]):
                raise ValueError(
                    f"{key} and {other} have identical normalized text (new duplicate)"
                )


def _fragment(original, revised, as_of):
    header = re.findall(r"^%% kapa: .*$", original, re.M)
    if len(header) != 1 or re.findall(r"^%% kapa: .*$", revised, re.M) != header:
        raise ValueError(
            "revised TeX must preserve exactly the original %% kapa: identity"
        )
    if re.findall(r"^%% revision:.*$", revised, re.M) != [
        f"%% revision: as_of={as_of}"
    ]:
        raise ValueError(f"revised TeX needs one %% revision: as_of={as_of} header")
    preamble = revised.split("\\begin{question}", 1)[0]
    if any(
        line not in preamble.splitlines()
        for line in (header[0], f"%% revision: as_of={as_of}")
    ):
        raise ValueError("%% kapa: and %% revision: must precede the question")
    old = _without_comments(original)
    new = _without_comments(revised)
    # The corpus contains local formatting only. Permit unchanged exact lines
    # before the five options, never a new definition or a package/input command.
    formatting = re.compile(
        r"\\renewcommand\{\\arraystretch\}\{[0-9.]+\}|^[ \t]*\\def\\bx#[^\n]*$", re.M
    )
    leading = re.compile(r"\\begin\{choices\}|①")
    old_prefix, new_prefix = (
        leading.split(original, maxsplit=1)[0],
        leading.split(revised, maxsplit=1)[0],
    )
    if formatting.findall(new_prefix) != formatting.findall(old_prefix):
        raise ValueError(
            "leading local formatting definitions must match the original bytes"
        )
    # A matching local definition is exempt only when it is actually leading.
    cutoff = leading.search(new)
    prefix_end = cutoff.start() if cutoff else len(new)
    if FORBIDDEN.search(formatting.sub("", new[:prefix_end]) + new[prefix_end:]):
        raise ValueError(
            "revised TeX uses a preamble, input, definition or answer macro; use a kapa-exam fragment"
        )
    nums = list(QUESTION.finditer(new))
    end = r"\end{question}"
    if (
        len(nums) != 1
        or [m[1] for m in nums] != QUESTION.findall(old)
        or new.count(end) != 1
        or not new.rstrip().endswith(end)
    ):
        raise ValueError(
            "revised TeX must use one question environment with the original printed number"
        )
    old_boundaries, new_boundaries = {}, {}
    old_parts, new_parts = _parts(old, old_boundaries), _parts(new, new_boundaries)
    _distinct_choices(old_parts, new_parts)
    actual = {
        target
        for target in old_parts.keys() | new_parts.keys()
        if old_parts.get(target) != new_parts.get(target)
        or old_boundaries.get(target) != new_boundaries.get(target)
    }
    if not actual:
        raise ValueError("revised TeX has no content change from original")
    return actual


def official_answer(text):
    """Read an original fragment: comments/blanks, one question, one answer tail."""
    # In the corpus the question is preceded only by metadata comment lines.
    masked = _without_comments(text, keep_offsets=True)
    if not QUESTION.match(masked.lstrip()):
        raise ValueError("원본 정답 불명확: 문항 앞에는 주석과 빈 줄만 허용합니다")
    try:
        end = next(
            (
                token.end()
                for token, _, after in _tokens_with_scope(masked)
                if token[0] == r"\end{question}" and not after
            ),
            None,
        )
    except ValueError as exc:
        raise ValueError("원본 정답 불명확: 문항 환경이 올바르지 않습니다") from exc
    match = ANSWER_TAIL.fullmatch(masked, end) if end is not None else None
    if match is None:
        raise ValueError(
            "원본 정답 불명확: 문항 뒤에 허용된 정답 꼬리 하나가 필요합니다"
        )
    if match["note"] is not None:
        # Check the raw argument: masking comments must not hide a literal %.
        note = text[slice(*match.span("note"))]
        if ANSWER_NOTE_FORBIDDEN.intersection(note) or not any(
            category(c)[0] in "LNPS" for c in note
        ):
            raise ValueError(
                "원본 정답 불명확: 정답 설명은 TeX 특수문자 없는 일반 텍스트여야 합니다"
            )
    if match["multi"]:
        options = match["multi"].split(",")
        if options != sorted(set(options)):
            raise ValueError(
                "원본 정답 불명확: 정답 번호는 중복 없이 오름차순이어야 합니다"
            )
        return "|".join(options)
    if match["all"]:
        return "1|2|3|4|5"
    return match["single"] or "?"


SINGLE_ANSWER_MARKERS = {"공식처리사유미확인", "단일정답화"}


def _open_point_marker(point, separators=r" [—-] "):
    head, *explanation = re.split(separators, " ".join(point.split()), maxsplit=1)
    if explanation and not _has_visible_text(explanation[0]):
        return None
    return normalize("NFC", "".join(head.split()))


def is_single_answer_revision(data, subject, official):
    """Identify the exception from the ledger and macro; validation also checks the CSV."""
    options = official.split("|")
    changes = data["changes"]
    return (
        data["status"] == "revised"
        and subject != "economics"
        and len(options) > 1
        and options == sorted(set(options))
        and any(c["kind"] == "clarification" for c in changes)
        and any(c["target"] == "answer" for c in changes)
        and type(data["answer"]) is int
        and 1 <= data["answer"] <= 5
        and SINGLE_ANSWER_MARKERS
        <= {_open_point_marker(p) for p in data.get("open_points", ())}
    )


def _csv_answer(original, text, subject):
    root = original.parents[2]
    csv_path = root / "answers" / "answers.csv"
    if csv_path.parent.is_symlink() or csv_path.is_symlink() or not csv_path.is_file():
        return None
    api = runpy.run_path(str(Path(__file__).with_name("validate.py")))
    meta = api["META"].search(text)
    if not meta:
        return None
    fields = api["kv"](meta[1])
    rnd, seq = int(original.parent.name), int(original.stem)
    if (int(fields["round"]), int(fields["seq"])) != (rnd, seq):
        return None
    # load_answers uses module ROOT. Bind it in this private runpy namespace so
    # alternate overlay roots read their own table without mutating a shared module.
    load_answers = api["load_answers"]
    load_answers.__globals__["ROOT"] = root
    rows = load_answers().get((rnd, int(fields["period"])), [])
    # A wholly untyped answer table (e.g. rounds 36–37) serves the source
    # fragments even though those fragments keep the conventional form=A header.
    if any(row["form"] != "-" for row in rows):
        rows = [row for row in rows if row["form"] == fields["form"]]
    subjects = read_json(root / "subjects.json")["subjects"]
    aliases = {
        re.sub(r"\s", "", name)
        for s in subjects
        if s["folder"] == subject
        for name in s["aliases"]
    }
    block = next(
        (
            i // 40
            for i in range(0, len(rows), 40)
            if re.sub(r"\s", "", rows[i]["subject"]) in aliases
        ),
        None,
    )
    row = api["expected_answer"](rows, block, seq) if block is not None else None
    if row is None:
        return None
    # The printed CSV number can restart at 1 per subject, independently of TeX.
    number = int(row["number"])
    if (
        re.sub(r"\s", "", row["subject"]) not in aliases
        or number < 1
        or (number - 1) % 40 + 1 != seq
    ):
        return None
    return row["answer"]


# Spaces may separate citation units, but not split a number. A Unicode range
# [가-하] would also admit thousands of syllables that aren't 목 labels.
_CLAUSE_N = r"[1-9][0-9]*"
_CLAUSE_BASE = rf"제{_CLAUSE_N}조(?:의{_CLAUSE_N})?(?: *제{_CLAUSE_N}항)?"
_HO = rf"제{_CLAUSE_N}호(?:의{_CLAUSE_N})?"
_SUBPOINT = rf"(?: *(?:\({_CLAUSE_N}\)|{_CLAUSE_N}\)))?"
_MOK = "가나다라마바사아자차카타파하거너더러머버서어저처커터퍼허"
_ARTICLE = rf"{_CLAUSE_BASE}(?: *{_HO})?(?: *[{_MOK}]목{_SUBPOINT})?(?: *{_SUBPOINT})?(?: +행)?(?: *본문(?: +및 +단서)?)?"
_ANNEX = rf"별표 +{_CLAUSE_N}(?:의{_CLAUSE_N})?(?: +비고)?(?: +{_HO}(?: *[{_MOK}]목{_SUBPOINT})?(?: +행)?)?"
_SUPPLEMENT = rf"부칙(?: *\([^)]*\))? +{_ARTICLE}"
_FORM = rf"별지 +제{_CLAUSE_N}호서식(?: *\([^)]*\))?(?: +(?:앞면|뒷면) +{_ARTICLE})?"
_ROW_NAME = r"[가-힣A-Za-z0-9·ㆍ]+(?: +[가-힣A-Za-z0-9·ㆍ]+)*"
_TABLE = rf" +표(?: +{_ROW_NAME} +행| *\({_ROW_NAME} +행\)| +제{_CLAUSE_N}행)?"
ARTICLE_LABEL = re.compile(
    rf"(?:{_ARTICLE}|{_ANNEX})(?:{_TABLE})?|{_CLAUSE_BASE} *각 호 외의 부분|{_SUPPLEMENT}|{_FORM}"
)
CHOICE_VERDICTS = re.compile(r"\s+".join(c + r"\s*([○×])" for c in "①②③④⑤"))


def _link_findings(item, url):
    parsed = urlsplit(url)
    if parsed.hostname not in {"law.go.kr", "www.law.go.kr"}:
        return
    query = parse_qs(parsed.query, keep_blank_values=True)
    if "efYd" not in query:
        return  # An MST, promulgation date or retrieval date is not a version date.
    statute = item["type"] == "statute"
    targets = query.get("target", [])
    if (
        parsed.path == "/DRF/lawService.do"
        and (statute or "law" in targets)
        and targets != ["eflaw"]
    ):
        yield "RL001 use target=eflaw for a dated DRF statute link (efYd)"
    if not statute:
        return
    values = query["efYd"]
    if len(values) != 1 or not re.fullmatch("[0-9]{8}", values[0]):
        yield "RL002 expected one efYd calendar date (YYYYMMDD)"
        return
    raw = values[0]
    try:
        edition = date(int(raw[:4]), int(raw[4:6]), int(raw[6:]))
    except ValueError:
        yield "RL002 efYd is not a calendar date (YYYYMMDD)"
        return
    effective = _date(item["effective_on"], "effective_on")
    if item.get("effective_on_basis", "version") == "version":
        if effective != edition:
            yield f"RL003 version effective_on {effective} must equal linked efYd {edition}"
    elif effective > edition:
        yield f"RL004 provision effective_on {effective} must not be later than linked efYd {edition}"


def review_findings(data, judged):
    """Yield independent offline findings for a schema-checked ledger and its judged TeX targets."""
    for group in ("basis", "pending_amendments"):
        for i, item in enumerate(data.get(group, ()), 1):
            field = f"{group}[{i}]"
            if item["type"] == "statute" and not ARTICLE_LABEL.fullmatch(
                item["article"]
            ):
                yield (
                    f"{field}.article: RL005 unsupported clause or annex label {item['article']!r}; "
                    "use e.g. 제2조제19호의2 or 별표 3 제2호나목 (see revised/README.md)"
                )
            for key in ("source_url", "permalink"):
                if key in item:
                    for finding in _link_findings(item, item[key]):
                        yield f"{field}.{key}: {finding}"
    # A lone circled answer is legitimate. Only flag an ordered, complete
    # truth table with multiple circles for a single-answer combination of five
    # propositions. Don't interpret narrative or compare across changed TeX.
    if (
        data["status"] == "valid"
        and type(data["answer"]) is int
        and judged == {f"statement:{c}" for c in "ㄱㄴㄷㄹㅁ"}
    ):
        for i, point in enumerate(data.get("open_points", ()), 1):
            if any(m.groups().count("○") > 1 for m in CHOICE_VERDICTS.finditer(point)):
                yield f"open_points[{i}]: RL006 mark proposition verdicts ㄱ–ㅁ, not answer numbers ①–⑤"


def _validate(data, config, subject, original, revised_path, *, exam_date=None):
    schema, host_map, roster, policy = config
    _shape(data, schema, schema, "ledger")
    status = data["status"]
    as_of = _date(data["as_of"], "as_of")
    raw = original.read_bytes()
    if digest(raw) != data["original_sha256"]:
        raise ValueError(
            "original_sha256 mismatch: 원본이 바뀌었습니다. 근거·개정 내용·정답을 재검토하세요"
        )
    if context_sha256(original.parent) != data["context_sha256"]:
        raise ValueError(
            "context_sha256 mismatch: 회차 공통 지시문이 바뀌었습니다. 재검토하고 새 판을 기록하세요"
        )
    text = raw.decode("utf-8").replace("\r\n", "\n")
    state = data["review_state"]
    if (status == "revised") != bool(revised_path):
        raise ValueError("NN.tex is required if and only if status is revised")
    revised_bytes = revised_path.read_bytes() if revised_path else None
    if revised_bytes is not None and bytes([13]) in revised_bytes:
        raise ValueError("revised TeX must use LF only (CR is forbidden)")
    changes = data["changes"]
    targets = {change["target"] for change in changes}
    allowed = policy[subject]
    if any(c["kind"] not in allowed.get(status, ()) for c in changes):
        raise ValueError(
            f"{subject}: status or change kind not allowed by subject-policy.json"
        )
    if subject == "economics" and any(
        c["target"] == "answer" and c["kind"] != "original-error" for c in changes
    ):
        raise ValueError(
            "economics: only original-error permits an answer target; other kinds: answer target is outside scope"
        )
    answer = data["answer"]
    original_error_cutoff = None
    if any(c["kind"] == "original-error" for c in changes):
        if not any(
            _open_point_marker(point, r" — ") == "원출제오류정정"
            for point in data.get("open_points", ())
        ):
            raise ValueError(
                "original-error requires an open_points marker: 원출제 오류 정정"
            )
        if type(answer) is not int:
            raise ValueError("original-error requires a single answer")
        if "theory_targets" in data:
            raise ValueError("theory_targets is forbidden with original-error")
        original_error_cutoff = _original_error_cutoff(text, exam_date)
    assessed_text = text
    if revised_bytes is not None:
        assessed_text = revised_bytes.decode("utf-8")
        actual = _fragment(text, assessed_text, data["as_of"])
        declared = targets - {"answer"}
        if actual != declared:
            raise ValueError(
                f"TeX change targets disagree: actual {sorted(actual)}; declared {sorted(declared)}"
            )
    if status == "valid" and changes:
        raise ValueError(
            "valid permits no changes, not even terminology; use revised for text edits"
        )
    if status == "revised" and (
        not targets - {"answer", "question"} or "question" in targets
    ):
        raise ValueError(
            "revised requires a stem, choice or statement target, not a whole-question target"
        )
    if status == "answer-changed" and targets != {"answer"}:
        raise ValueError("answer-changed requires answer-only targets")
    if status == "obsolete" and targets != {"question"}:
        raise ValueError("obsolete requires a whole-question target")
    official = official_answer(text)
    if status in {"unreviewed", "obsolete"}:
        if answer is not None:
            raise ValueError(f"{status}: answer must be null")
    else:
        if answer is None:
            raise ValueError(f"{status}: requires an explicit answer")
        if isinstance(answer, str) and answer.split("|") != sorted(
            set(answer.split("|"))
        ):
            raise ValueError(
                "answer: multiple options must be distinct and in ascending order"
            )
        if "theory_targets" in data and official != "?" and str(answer) != official:
            raise ValueError(
                "theory_targets is forbidden when answer differs from the official answer"
            )
        if isinstance(answer, str) and answer != official:
            raise ValueError("answer: a new multiple/all-correct answer is not allowed")
        if (
            any(c["kind"] == "clarification" for c in changes)
            and str(answer) != official
        ):
            if not is_single_answer_revision(data, subject, official):
                raise ValueError("clarification must preserve the official answer")
            if _csv_answer(original, text, subject) != official:
                raise ValueError(
                    "clarification must preserve the official answer unless the original multi/all answer matches answers/answers.csv"
                )
        if status == "valid" and str(answer) != official:
            raise ValueError(
                "valid answer must match the original; use answer-changed for a different answer"
            )
        if status == "answer-changed" and str(answer) == official:
            raise ValueError("answer-changed answer must differ from the original")
        if status == "revised" and (str(answer) != official) != ("answer" in targets):
            raise ValueError(
                "revised: declare an answer target if and only if the answer differs from the original"
            )
    if data.get("no_external_dependency") and not (
        status == "valid"
        or (
            status == "revised"
            and str(answer) == official
            and all(c["kind"] in {"clarification", "terminology"} for c in changes)
        )
    ):
        raise ValueError(
            "no_external_dependency requires valid or answer-preserving clarification/terminology only"
        )
    if (status == "unreviewed") != ("unreviewed_reason" in data):
        raise ValueError("unreviewed_reason is required only for unreviewed")
    independent = state in {"proposed", "accepted"}
    reviewers = _reviewers(data["reviewers"], "reviewers", roster, required=independent)
    prior = data["issue_history"]
    if len(prior) >= data["revision"] or data.get("issue") in prior:
        raise ValueError(
            "issue_history cannot exceed the number of earlier revisions or contain the current issue"
        )
    parts = _parts(_without_comments(assessed_text))
    statements = _statement_targets(parts)
    judged = _judged_targets(parts)
    theory = set()
    if "theory_targets" in data:
        if not allowed["allow_theory_targets"]:
            raise ValueError(
                f"{subject}: theory_targets not allowed by subject-policy.json"
            )
        entries = data["theory_targets"]
        theory = {item["target"] for item in entries}
        if len(theory) != len(entries):
            raise ValueError("theory_targets: duplicate target")
        if outside := theory - judged:
            raise ValueError(
                f"theory_targets: not a judgment target: {', '.join(sorted(outside))}"
            )
        if theory == judged:
            raise ValueError(
                "theory_targets cannot waive every judgment target; use no_external_dependency if eligible"
            )
        if changed := theory & targets:
            raise ValueError(
                f"theory_targets: changed target requires direct basis: {', '.join(sorted(changed))}"
            )
    supported = set()
    change_kinds = {
        f"change:{i}": change["kind"] for i, change in enumerate(changes, 1)
    }
    change_ids = set(change_kinds)
    for i, item in enumerate(data["basis"], 1):
        try:
            refs = {link["target"] for link in item["supports"]}
            direct = {
                link["target"] for link in item["supports"] if link["role"] == "direct"
            }
            if refs - change_ids - CHOICES - statements:
                raise ValueError(
                    "supports refers to a nonexistent change, choice or statement"
                )
            if overlap := direct & theory:
                raise ValueError(
                    f"theory_targets conflicts with direct basis: {', '.join(sorted(overlap))}"
                )
            if _evidence(
                item,
                host_map,
                status,
                reviewers,
                roster,
                as_of,
                subject=subject,
                independent=independent,
            ):
                supported.update(direct & judged)
                for ref in sorted(direct & change_ids):
                    kind = change_kinds[ref]
                    if (
                        status in {"revised", "answer-changed"}
                        and kind in ANSWER_CITATION_KINDS
                    ):
                        evidence_citation(item)
                    if item["type"] not in CHANGE_SOURCES[kind]:
                        continue
                    if kind == "original-error" and not _original_error_source(
                        item, original_error_cutoff, data["open_points"]
                    ):
                        continue
                    supported.add(ref)
        except ValueError as exc:
            raise ValueError(f"basis[{i}]: {exc}") from exc
    for i, item in enumerate(data.get("pending_amendments", ()), 1):
        try:
            _evidence(
                item,
                host_map,
                status,
                reviewers,
                roster,
                as_of,
                subject=subject,
                pending=True,
                independent=independent,
            )
        except ValueError as exc:
            raise ValueError(f"pending_amendments[{i}]: {exc}") from exc
    if status != "unreviewed":
        if data.get("no_external_dependency"):
            required = {
                ref for ref in change_ids if change_kinds[ref] != "clarification"
            }
        else:
            # Waive only judgment targets, never a change (including an answer change).
            required = change_ids | (judged - theory)
        if missing := required - supported:
            original_errors = sorted(
                ref for ref in missing if change_kinds.get(ref) == "original-error"
            )
            if original_errors:
                raise ValueError(
                    "original-error: requires direct basis from the exam date/year identified in "
                    "open_points (출제 당시 근거 — …): " + ", ".join(original_errors)
                )
            raise ValueError(f"basis supports missing: {', '.join(sorted(missing))}")
    if content_sha256(data, revised_bytes) != data["content_sha256"]:
        raise ValueError(
            "content_sha256 mismatch: re-review the judgment and regenerate the hash"
        )
    return list(review_findings(data, judged))


def load_config(root):
    overlay = root / "revised"
    schema = read_json(overlay / "ledger.schema.json")
    host_map = read_json(overlay / "basis-hosts.json")
    roster = read_json(overlay / "reviewers.json")
    policy = read_json(overlay / "subject-policy.json")
    subjects = {s["folder"] for s in read_json(root / "subjects.json")["subjects"]} - {
        "english"
    }
    if (
        not isinstance(host_map, dict)
        or host_map.keys() != SOURCE_TYPES | {"exam_notice"}
        or any(
            not isinstance(hosts, list) or not hosts or not all(map(plain_host, hosts))
            for hosts in host_map.values()
        )
    ):
        raise ValueError(
            "basis-hosts.json: every type needs explicit ASCII hostnames (no wildcard/punycode)"
        )
    if (
        not isinstance(roster, list)
        or not all(isinstance(i, str) and ROSTER_ID.fullmatch(i) for i in roster)
        or len(roster) != len(set(roster))
    ):
        raise ValueError(
            "reviewers.json: expected distinct canonical model: or human: IDs"
        )
    policy_fields = set(STATUSES) | {"allow_theory_targets"}
    if (
        not isinstance(policy, dict)
        or policy.keys() != subjects
        or any(
            not isinstance(table, dict)
            or type(table.get("allow_theory_targets")) is not bool
            or table.keys() - policy_fields
            or not table.keys() & set(STATUSES)
            or any(
                not isinstance(kinds, list)
                or any(k not in CHANGE_SOURCES for k in kinds)
                for status, kinds in table.items()
                if status in STATUSES
            )
            for table in policy.values()
        )
    ):
        raise ValueError(
            "subject-policy.json: invalid subject/status/kind matrix or allow_theory_targets flag"
        )
    if not isinstance(schema, dict):
        raise ValueError("ledger.schema.json: expected a schema object")
    return subjects, (schema, host_map, set(roster), policy)


def _review_diff_paths(root):
    """CLI counterpart of ci_changes' selection: PR merge base vs actual PR head, not merge checkout."""
    event = os.environ.get("CI_EVENT", "")
    if event == "push":
        base = os.environ.get("CI_BEFORE")
        head, separator = "HEAD", ".."
    elif event in ("", "pull_request"):
        base = os.environ.get("CI_BASE")
        head, separator = os.environ.get("CI_PR_HEAD") or "HEAD", "..."
    else:
        return ()
    if not base or not base.strip("0"):
        return ()
    # --relative: names relative to root (the exam directory in kapa_exam), as load_overlay expects.
    paths = subprocess.check_output(
        [
            "git",
            "diff",
            "--no-renames",
            "--diff-filter=AM",
            "--name-only",
            "-z",
            "--relative",
            "--end-of-options",
            base + separator + head,
            "--",
            "revised",
        ],
        cwd=root,
    )
    return paths.decode("utf-8").split("\0") if paths else ()


def load_overlay(
    root=ROOT,
    *,
    default_bound=False,
    warnings=None,
    review_paths=(),
    strict_obsolete=DEFAULT_STRICT_OBSOLETE,
):
    """Return (ledgers, errors); append nonfatal diagnostics to warnings if supplied."""
    overlay = root / "revised"
    if not overlay.exists() and not overlay.is_symlink():
        return {}, []
    if overlay.is_symlink() or not overlay.is_dir():
        return {}, ["revised: expected a real directory"]
    try:
        subjects, config = load_config(root)
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        return {}, [f"revised: cannot load configuration: {exc}"]
    errors, ledgers = [], {}
    changed = set(review_paths) if default_bound else set()
    try:
        _, host_map, roster, _ = config
        exam_dates = load_exam_dates(
            overlay, host_map, roster, default_bound=default_bound
        )
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        errors.append(f"revised/{EXAM_DATES_FILE}: {exc}")
        exam_dates = {}
    registered_rounds = {str(rnd) for rnd in exam_dates}
    for subject in sorted(overlay.iterdir()):
        if (
            not subject.is_symlink()
            and subject.is_file()
            and subject.name in OVERLAY_FILES
        ):
            continue
        if subject.is_symlink() or not subject.is_dir() or subject.name not in subjects:
            errors.append(
                f"revised/{subject.name}: unsupported subject or overlay entry (english excluded)"
            )
            continue
        for rnd in sorted(subject.iterdir()):
            key = f"{subject.name}/{rnd.name}"
            if (
                rnd.is_symlink()
                or not rnd.is_dir()
                or not re.fullmatch(r"[1-9][0-9]*", rnd.name)
            ):
                errors.append(f"revised/{key}: expected a round directory")
                continue
            registered = warnings is not None and rnd.name in registered_rounds
            files = {}
            for path in sorted(rnd.iterdir()):
                if (
                    path.is_symlink()
                    or not path.is_file()
                    or not re.fullmatch(
                        r"(?:0[1-9]|[1-3][0-9]|40)\.(?:yaml|tex)", path.name
                    )
                ):
                    errors.append(
                        f"revised/{key}/{path.name}: unexpected overlay entry"
                    )
                else:
                    files.setdefault(path.stem, {})[path.suffix] = path
            for seq, variants in sorted(files.items()):
                qid = f"{key}/{seq}"
                original = root / f"{qid}.tex"
                ledger = variants.get(".yaml")
                try:
                    if not ledger:
                        raise ValueError("orphan TeX: missing NN.yaml ledger")
                    if original.is_symlink() or not original.is_file():
                        raise ValueError(
                            "original question does not exist as a regular file"
                        )
                    data = read_json(ledger)
                    registered_entry = exam_dates.get(int(rnd.name))
                    exam_date = (
                        date.fromisoformat(registered_entry["first_exam_date"])
                        if registered_entry
                        else None
                    )
                    findings = _validate(
                        data,
                        config,
                        subject.name,
                        original,
                        variants.get(".tex"),
                        exam_date=exam_date,
                    )
                    enforce = f"revised/{qid}.yaml" in changed
                    diagnostics = errors if enforce else warnings
                    if diagnostics is not None:
                        diagnostics.extend(
                            f"revised/{qid}: {finding}" for finding in findings
                        )
                    if default_bound and data["review_state"] != "accepted":
                        raise ValueError(
                            "default-bound tree requires review_state: accepted"
                        )
                    if enforce and findings:
                        continue
                    if data["status"] == "obsolete":
                        if strict_obsolete:
                            raise ValueError(OBSOLETE_DIAGNOSTIC)
                        if warnings is not None:
                            warnings.append(f"revised/{qid}: {OBSOLETE_DIAGNOSTIC}")
                    ledgers[qid] = data
                    if registered and any(
                        "기준일미확정" in normalize("NFC", "".join(point.split()))
                        for point in data.get("open_points", ())
                    ):
                        warnings.append(
                            f'revised/{qid}: 시험일 등록 회차의 open_points에 "기준일 미확정"이 남아 있습니다'
                        )
                except (
                    OSError,
                    ValueError,
                    KeyError,
                    TypeError,
                    RecursionError,
                ) as exc:
                    errors.append(f"revised/{qid}: {exc}")
    issues = {}
    for qid, ledger in ledgers.items():
        for issue in [
            *ledger["issue_history"],
            *([ledger["issue"]] if "issue" in ledger else []),
        ]:
            if issue in issues:
                errors.append(
                    f"revised/{qid}: issue #{issue} already belongs to {issues[issue]}"
                )
            issues[issue] = qid
    return ledgers, errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--default-bound", action="store_true")
    parser.add_argument(
        "--strict-obsolete",
        action=argparse.BooleanOptionalAction,
        default=DEFAULT_STRICT_OBSOLETE,
        help="reject obsolete ledgers (default); use --no-strict-obsolete only to inspect historical ledgers",
    )
    hashes = parser.add_mutually_exclusive_group()
    hashes.add_argument(
        "--print-hash",
        metavar="SUBJECT/ROUND/NN",
        help="print content_sha256 for a draft ledger",
    )
    hashes.add_argument(
        "--print-context-hash",
        metavar="SUBJECT/ROUND/NN",
        help="print context_sha256 from the original round",
    )
    parser.add_argument("--normalize-url", metavar="HTTPS_URL")
    hashes.add_argument(
        "--summary", action="store_true", help="only show totals and review rule counts"
    )
    hashes.add_argument(
        "--summary-by-round",
        action="store_true",
        help="group findings by subject, round and rule, counting distinct questions",
    )
    args = parser.parse_args(argv)
    if args.summary_by_round and args.normalize_url is not None:
        parser.error("--summary-by-round cannot normalize URLs")
    if args.summary and args.normalize_url is not None:
        parser.error("--summary cannot normalize URLs")
    sys.stdout.reconfigure(encoding="utf-8")
    if args.normalize_url:
        try:
            print(normalize_url(args.normalize_url))
        except ValueError as exc:
            parser.error(str(exc))
        return 0
    if args.print_hash or args.print_context_hash:
        qid = args.print_hash or args.print_context_hash
        if not re.fullmatch(r"[a-z_]+/[1-9][0-9]*/(?:0[1-9]|[1-3][0-9]|40)", qid):
            parser.error("expected SUBJECT/ROUND/NN")
        ledger = ROOT / f"revised/{qid}.yaml"
        tex = ledger.with_suffix(".tex")
        try:
            if args.print_context_hash:
                original = ROOT / f"{qid}.tex"
                if not original.is_file() or any(
                    p.is_symlink()
                    for p in (original, original.parent, original.parent.parent)
                ):
                    raise ValueError(
                        "expected an original question in a regular round directory"
                    )
                print(context_sha256(original.parent))
                return 0
            if any(
                p.is_symlink()
                for p in (ROOT / "revised", ledger.parent, ledger.parent.parent, tex)
            ):
                raise ValueError("overlay symlinks are not allowed")
            data = read_json(ledger)
            if not isinstance(data, dict):
                raise ValueError("expected a ledger object")
            print(content_sha256(data, tex.read_bytes() if tex.is_file() else None))
        except (OSError, ValueError) as exc:
            print(f"ERROR revised/{qid}: {exc}")
            return 1
        return 0
    warnings = []
    try:
        paths = _review_diff_paths(ROOT) if args.default_bound else ()
    except (OSError, subprocess.CalledProcessError, UnicodeError) as exc:
        parser.error(f"cannot determine changed ledgers from CI base/head: {exc}")
    entries, errors = load_overlay(
        ROOT,
        default_bound=args.default_bound,
        warnings=warnings,
        review_paths=paths,
        strict_obsolete=args.strict_obsolete,
    )
    if args.summary or args.summary_by_round:
        for level, messages in (("ERROR", errors), ("WARN", warnings)):
            counts = {}
            questions = {}
            for message in messages:
                match = re.match(
                    r"revised/[^:]+: (?:basis|pending_amendments|open_points)"
                    r"\[\d+\](?:\.\w+)?: (RL\d{3}) ",
                    message,
                )
                code = match[1] if match else "other"
                if args.summary_by_round:
                    item = re.match(
                        r"revised/(([a-z_]+/[1-9][0-9]*)/(?:0[1-9]|[1-3][0-9]|40)): ",
                        message,
                    )
                    if item:
                        code = f"{item[2]} {code}"
                        questions.setdefault(code, set()).add(item[1])
                    else:
                        code = f"unknown {code}"
                counts[code] = counts.get(code, 0) + 1
            for code in sorted(counts):
                suffix = (
                    f" (questions: {len(questions[code])})" if code in questions else ""
                )
                print(f"{level} {code}: {counts[code]}{suffix}")
    else:
        for error in errors:
            print(f"ERROR {error}")
        for warning in warnings:
            print(f"WARN {warning}")
    print(
        f"revised ledgers: {len(entries)}  errors: {len(errors)}  warnings: {len(warnings)}"
    )
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
