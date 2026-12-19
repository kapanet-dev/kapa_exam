# SPDX-License-Identifier: AGPL-3.0-only
"""Build unreviewed proposed labels from coverage and pinned relabel ledgers."""

import hashlib
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
FROZEN = "2b46f1fe944c487c296225dfe45dcf201e60ed20b730e054766feea3dd79400b"
DRAFT5 = "8c232e94996ae002998567e9cd2f87203d62499fb18622bafd61e15915a17b03"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("duplicate JSON key")
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def leaf_index(tax):
    result = {}
    for subject in tax["subjects"]:
        for area in subject["areas"]:
            for leaf in area["topics"]:
                if leaf["id"] in result:
                    raise ValueError("duplicate leaf ID")
                result[leaf["id"]] = subject["id"]
    return result


def map_id(leaf, transitions):
    """Apply each semantic transition; ambiguous splits and retirements fail closed."""
    for operations in transitions:
        relevant = [op for op in operations if leaf in op["from"]]
        changed = [
            op for op in relevant if op["op"] in ("replace", "merge", "split", "retire")
        ]
        if len(changed) > 1:
            return None, f"conflicting semantic operations for {leaf}"
        if changed:
            op = changed[0]
            if len(op["to"]) != 1:
                return None, f"{op['op']} requires question-specific relabel: {leaf}"
            leaf = op["to"][0]
        for op in relevant:
            if op["op"] not in (
                "replace",
                "merge",
                "split",
                "retire",
                "rename",
                "move",
                "annotate",
            ):
                return None, f"unknown semantic operation {op['op']} for {leaf}"
    return leaf, None


def proposer(shard, subject, round_number):
    explicit = shard.get("labeler") or shard.get("author")
    if explicit:
        return explicit, None
    if subject in ("economics", "accounting") or (
        subject in ("civil_law", "real_estate") and shard.get("verified_full_source")
    ):
        model = "gpt-6.1-terra"
    elif subject in ("civil_law", "real_estate"):
        model = "gpt-6-luna"
    elif subject in ("appraisal_law", "compensation_law") or (
        subject == "appraisal_practice" and shard.get("verified_full_source")
    ):
        model = "gpt-6.2-astra"
    elif subject == "appraisal_theory":
        model = "deepseek-3.2" if round_number == 19 else "gpt-6.1-terra"
    else:
        return "unknown", "Proposer unavailable in shard and coverage provenance."
    return (
        "model:" + model,
        "Inferred from coverage/NOTES.md, shard verification provenance and dispatch records.",
    )


def prepare(root):
    raw = (root / "releases/taxonomy-0.1.0.json").read_bytes()
    if digest(raw) != FROZEN:
        raise ValueError("frozen taxonomy SHA-256 mismatch")
    tax = load(root / "releases/taxonomy-0.1.0.json")
    log = load(root / "taxonomy.changelog.json")
    versions = ["0.1.0-draft.5", "0.1.0-draft.6", "0.1.0-draft.7"]
    chain = []
    for a, b in zip(versions, versions[1:]):
        matches = [
            s
            for s in log["transitions"]
            if s["from_version"] == a and s["to_version"] == b
        ]
        if len(matches) != 1:
            raise ValueError("missing or duplicate taxonomy transition")
        chain.append(matches[0])
    if (
        chain[0]["from_sha256"] != DRAFT5
        or chain[0]["to_sha256"] != chain[1]["from_sha256"]
        or chain[1]["to_sha256"] != FROZEN
    ):
        raise ValueError("taxonomy transition hash chain mismatch")
    overlays = []
    ledgers = []
    for i, version in ((6, chain[0]["to_sha256"]), (7, FROZEN)):
        overlay = load(root / f"draft{i}-relabel.json")
        ledger = load(root / f"draft{i}-gap-resolution.json")
        for doc in (overlay, ledger):
            if (
                doc["taxonomy_sha256"] != version
                or doc["taxonomy_version"] != versions[i - 5]
            ):
                raise ValueError("overlay or ledger taxonomy pin mismatch")
        if set(overlay["assignments"]) != set(ledger["issues"]):
            raise ValueError("overlay and issue ledger differ")
        if i == 7:
            for doc, key, name in (
                (overlay, "base_relabel", "draft6-relabel.json"),
                (ledger, "base_resolution", "draft6-gap-resolution.json"),
            ):
                if doc[key] != {
                    "file": name,
                    "sha256": digest((root / name).read_bytes()),
                }:
                    raise ValueError("delta base pin mismatch")
        for q, row in overlay["assignments"].items():
            issue = ledger["issues"][q]
            if row["decision_id"] != issue["decision_id"]:
                raise ValueError("overlay decision mismatch: " + q)
        overlays.append(overlay)
        ledgers.append(ledger)
    return leaf_index(tax), [s["operations"] for s in chain], overlays, ledgers


def build_shard(shard, subject, round_text, leaves, transitions, overlays, ledgers):
    if shard["subject"] != subject or shard["taxonomy_sha256"] != DRAFT5:
        raise ValueError("shard subject or taxonomy mismatch")
    stage = (
        "2"
        if subject in ("appraisal_practice", "appraisal_theory", "compensation_law")
        else "1"
    )
    full_source = overlays[0]["source_revisions"][stage]
    if not full_source.startswith(shard["source_commit"]):
        raise ValueError("shard source revision mismatch")
    model, note = proposer(shard, subject, int(round_text))
    entries = {}
    for kind in ("rows", "gaps"):
        for row in shard[kind]:
            q = row["id"]
            if not q.startswith(f"{subject}/{round_text}/") or q in entries:
                raise ValueError("invalid or duplicate question ID: " + q)
            entries[q] = (kind, row)
    conflicts = {r["id"] for r in shard.get("conflicts", [])}
    output, unresolved = [], []
    for q, (kind, row) in entries.items():
        key = f"edu/{stage}/{q}"
        selected = None
        for overlay in overlays:
            if key in overlay["assignments"]:
                selected = (overlay, overlay["assignments"][key])
        base = {
            "id": q,
            "printed": row.get("printed"),
            "proposer": model,
            "state": "proposed",
        }
        if note:
            base["provenance_note"] = note
        errors = []
        if selected:
            overlay, assignment = selected
            if (
                base["printed"] is not None
                and base["printed"] != assignment["printed_number"]
            ):
                raise ValueError("printed number mismatch: " + q)
            base["printed"] = assignment["printed_number"]
            primary, secondary = assignment["primary"], assignment["secondary"]
            # Draft.6 overlay is already in draft.6 coordinates.
            use = transitions[1:] if overlay is overlays[0] else []
            base["overlay_proposer"] = overlay["author"]
            base["decision_id"] = assignment["decision_id"]
            base["original_sha256"] = assignment["original_sha256"]
            issue = ledgers[overlays.index(overlay)]["issues"][key]
            reason = issue["rationale"]
        else:
            primary, secondary = row.get("leaf"), row.get("secondary", [])
            use = transitions
            reason = row.get("reason", "")
            if kind == "gaps":
                errors.append("coverage gap has no relabel overlay")
            if q in conflicts:
                errors.append("coverage conflict has no relabel overlay")
        mapped = []
        for role, value in [("primary", primary)] + [
            ("secondary", v) for v in secondary
        ]:
            if not value:
                errors.append(f"missing {role}")
                continue
            target, error = map_id(value, use)
            if error:
                errors.append(error)
            elif leaves.get(target) != subject:
                errors.append(f"{role} is not an active same-subject leaf: {target}")
            else:
                mapped.append((role, target))
        if len({v for _, v in mapped}) != len(mapped):
            errors.append("duplicate mapped leaf")
        if errors:
            unresolved.append(
                {
                    **base,
                    "reason": "; ".join(errors),
                    "coverage_kind": kind,
                    "source_primary": primary,
                    "source_secondary": secondary,
                }
            )
        else:
            output.append(
                {
                    **base,
                    "primary": next(v for role, v in mapped if role == "primary"),
                    "secondary": [v for role, v in mapped if role == "secondary"],
                    "confidence": "low",
                    "reason": reason,
                }
            )
    for q in conflicts - entries.keys():
        raise ValueError("conflict references absent question: " + q)
    return {
        "taxonomy_version": "0.1.0",
        "taxonomy_sha256": FROZEN,
        "source_commit": full_source,
        "subject": subject,
        "round": round_text,
        "labeler": "coverage-derived",
        "rows": output,
        "gaps": [],
        "unresolved": unresolved,
    }


def build(root=HERE):
    leaves, transitions, overlays, ledgers = prepare(root)
    counts = Counter()
    seen = set()
    unresolved = []
    for path in sorted((root / "coverage").glob("*/*.json")):
        subject, round_text = path.parent.name, path.stem
        if not round_text.isdecimal():
            continue
        shard = load(path)
        result = build_shard(
            shard, subject, round_text, leaves, transitions, overlays, ledgers
        )
        for row in result["rows"] + result["unresolved"]:
            seen.add(
                (
                    "2"
                    if subject
                    in ("appraisal_practice", "appraisal_theory", "compensation_law")
                    else "1",
                    row["id"],
                )
            )
        dest = root / "labels/proposed" / subject / path.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        counts[subject] += len(result["rows"])
        unresolved.extend((r["id"], r["reason"]) for r in result["unresolved"])
    for overlay in overlays:
        for key in overlay["assignments"]:
            parts = key.split("/", 2)
            if (parts[1], parts[2]) not in seen:
                raise ValueError("overlay references absent question: " + key)
    return counts, unresolved


if __name__ == "__main__":
    import sys

    sys.path.insert(0, str(HERE.parent))
    from private_inputs import require_complete

    require_complete(
        HERE
    )  # writes labels/proposed for every round: needs the private inputs
    counts, unresolved = build()
    for subject, count in sorted(counts.items()):
        print(f"{subject}: {count}")
    print(f"unresolved: {len(unresolved)}")
    for q, reason in unresolved:
        print(f"{q}: {reason}")
