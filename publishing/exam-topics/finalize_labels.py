# SPDX-License-Identifier: AGPL-3.0-only
"""Regenerate final labels from paired comparisons and independent adjudications."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

VERSION = "0.1.0"
SHA = "2b46f1fe944c487c296225dfe45dcf201e60ed20b730e054766feea3dd79400b"
COMMITS = {
    "1": "b82ed982e5dc6f01a3bd65553846e4bd5516e329",
    "2": "1cdd53d0fc4b5f3c7b8c156c1c54dcaf895ce5cd",
}
STAGE2 = {"appraisal_practice", "appraisal_theory", "compensation_law"}
SUBJECTS = {
    "economics",
    "civil_law",
    "accounting",
    "real_estate",
    "appraisal_law",
    "appraisal_practice",
    "appraisal_theory",
    "compensation_law",
}


def load(path):
    def unique(pairs):
        d = dict(pairs)
        if len(d) != len(pairs):
            raise ValueError(f"duplicate JSON key in {path}")
        return d

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def index(rows):
    d = {}
    for r in rows:
        q = r["id"]
        if not isinstance(q, str) or not q or q in d:
            raise ValueError(f"invalid or duplicate id: {q}")
        d[q] = r
    return d


def ident(s):
    if (
        not isinstance(s, str)
        or not s.startswith("model:")
        or not s[6:].strip()
        or s != s.strip()
    ):
        raise ValueError(f"invalid model identity: {s!r}")
    return s


def sources(root):
    # Release pins are served from kapa_exam first/ second/ (publishing/release_compat.py proves
    # the subtrees equal the pinned ones). Only the subject roots are listed.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from release_compat import ReleaseView

    view = ReleaseView()
    result = {}
    for stage, commit in COMMITS.items():
        roots = sorted(s for s in SUBJECTS if (s in STAGE2) == (stage == "2"))
        for p in sorted(view.snapshot(commit, roots).blobs):
            parts = p.split("/")
            if (
                len(parts) == 3
                and parts[1].isdigit()
                and parts[2].endswith(".tex")
                and parts[2][:-4].isdigit()
                and int(parts[2][:-4]) != 0
            ):
                subject, rnd, filename = parts
                if subject not in SUBJECTS or (subject in STAGE2) != (stage == "2"):
                    continue
                result.setdefault(subject, set()).add(
                    f"{subject}/{rnd}/{filename[:-4]}"
                )
    return result


def run(root):
    root = Path(root)
    taxpath = root / "releases/taxonomy-0.1.0.json"
    if hashlib.sha256(taxpath.read_bytes()).hexdigest() != SHA:
        raise ValueError("taxonomy hash mismatch")
    tax = load(taxpath)
    leaves = {}
    for s in tax["subjects"]:
        for a in s["areas"]:
            for t in a["topics"]:
                if t["id"] in leaves:
                    raise ValueError("duplicate taxonomy leaf")
                if t.get("status", "active") == "active":
                    leaves[t["id"]] = s["id"]
    source = sources(root)
    labels = root / "labels"
    out = labels / "final"
    outputs = {}
    stats = {
        s: {
            "final": 0,
            "pending": 0,
            "gap": 0,
            "missing": [],
            "gaps": [],
            "unresolved_secondaries": [],
        }
        for s in source
    }
    seen = set()
    for path in sorted((labels / "compare").glob("*/*.json")):
        subject, rnd = path.parent.name, path.stem
        stage = "2" if subject in STAGE2 else "1"
        c = load(path)
        a = load(labels / "accepted" / subject / path.name)
        b = load(labels / "blind" / subject / path.name)
        p = load(labels / "proposed" / subject / path.name)
        for doc in (c, a, b, p):
            if (
                doc.get("taxonomy_sha256") != SHA
                or doc.get("subject") != subject
                or str(doc.get("round")) != rnd
                or doc.get("source_commit") != COMMITS[stage]
            ):
                raise ValueError(f"invalid input metadata: {path}")
        comp, acc = (index(x["rows"]) for x in (c, a))
        blind, prop = (
            index(x["rows"] + x.get("gaps", []) + x.get("unresolved", []))
            for x in (b, p)
        )
        gap_ids = {
            r["id"]
            for x in (b, p)
            for key in ("gaps", "unresolved")
            for r in x.get(key, [])
        }
        if not (comp.keys() == acc.keys() == blind.keys() == prop.keys()):
            raise ValueError(f"input question set mismatch: {path}")
        adjpath = labels / "adjudicated" / subject / path.name
        adjdoc = load(adjpath) if adjpath.exists() else None
        if adjdoc and adjdoc.get("taxonomy_sha256") != SHA:
            raise ValueError(f"adjudication taxonomy mismatch: {adjpath}")
        adj = index(adjdoc["rows"]) if adjdoc else {}
        adjowners = {q: adjdoc for q in adj}
        coipath = labels / "adjudicated" / subject / (path.stem + ".coi.json")
        coidoc = load(coipath) if coipath.exists() else None
        if coidoc:
            if coidoc.get("taxonomy_sha256") != SHA:
                raise ValueError(f"adjudication taxonomy mismatch: {coipath}")
            coi = index(coidoc["rows"])
            if adj.keys() & coi.keys():
                raise ValueError(f"duplicate main and COI adjudication: {coipath}")
            if adjdoc and ident(coidoc.get("adjudicator")) == ident(
                adjdoc.get("adjudicator")
            ):
                raise ValueError(f"COI adjudicator matches main adjudicator: {coipath}")
            adj.update(coi)
            adjowners.update({q: coidoc for q in coi})
        if not adj.keys() <= comp.keys():
            raise ValueError(f"unknown adjudication id: {adjpath}")
        rows = []
        stat = stats.setdefault(
            subject,
            {
                "final": 0,
                "pending": 0,
                "gap": 0,
                "missing": [],
                "gaps": [],
                "unresolved_secondaries": [],
            },
        )
        for q, cr in sorted(comp.items()):
            if q not in source.get(subject, set()) or q in seen:
                raise ValueError(f"unknown or duplicate source id: {q}")
            seen.add(q)
            left, right, ar = prop[q], blind[q], acc[q]
            if (
                cr["proposed"] != left
                or cr["blind"] != right
                or cr["classification"] != ar["classification"]
            ):
                raise ValueError(f"stale comparison: {q}")
            printed = left.get("printed")
            if (
                printed is not None
                and right.get("printed") is not None
                and printed != right.get("printed")
            ):
                raise ValueError(f"printed mismatch: {q}")
            cls = cr["classification"]
            gap = q in gap_ids or any(
                r.get("state") == "gap"
                or not r.get("primary")
                or r.get("primary") == "gap"
                for r in (left, right)
            )
            base = {
                "id": q,
                "printed": printed,
                "primary": None,
                "secondary": [],
                "state": "pending",
                "taxonomy_version": VERSION,
                "taxonomy_sha256": SHA,
                "authors": [],
                "reviewers": [],
                "decision_path": [],
            }
            if gap:
                base["decision_path"] = ["gap"]
                stat["gap"] += 1
                stat["gaps"].append(
                    {"id": q, "reference": "minor-revision-candidates.md"}
                )
                rows.append(base)
                continue
            author = ident(left.get("proposer", p.get("labeler")))
            overlay = left.get("overlay_proposer", p.get("overlay_proposer"))
            authors = [author] + (
                [ident(overlay)] if overlay and overlay != author else []
            )
            reviewer = ident(b.get("labeler"))
            if reviewer in authors or cls == "invalid_reviewer":
                raise ValueError(f"non-independent blind reviewer: {q}")
            base["authors"] = [{"role": "author", "id": x} for x in authors]
            base["reviewers"] = [{"role": "independent", "id": reviewer}]
            decision = adj.get(q)
            if decision:
                adjudicator = ident(adjowners[q].get("adjudicator"))
                if adjudicator in authors or adjudicator == reviewer:
                    raise ValueError(f"non-independent adjudicator: {q}")
                base["reviewers"].append({"role": "adjudicator", "id": adjudicator})
            pending = []
            if cls in ("agree", "agree_primary_secondary_diff"):
                if (
                    ar.get("state") != "accepted"
                    or ar.get("primary") != left["primary"]
                    or left["primary"] != right["primary"]
                ):
                    raise ValueError(f"invalid accepted primary: {q}")
                ls, rs = set(left.get("secondary", [])), set(right.get("secondary", []))
                if (
                    set(ar["secondary"]) != ls & rs
                    or set(ar["secondary_pending"]) != ls ^ rs
                ):
                    raise ValueError(f"invalid accepted secondaries: {q}")
                primary, secondary = ar["primary"], list(ar["secondary"])
                pending = list(ar["secondary_pending"])
                if decision and decision.get("decision") != "hold":
                    if decision.get("primary") != primary or decision.get(
                        "decision"
                    ) not in ("proposed", "blind", "other:" + primary):
                        raise ValueError(f"invalid secondary adjudication: {q}")
                    accepted = decision["secondary_accepted"]
                    if not set(accepted) <= set(pending) | set(secondary):
                        raise ValueError(f"unproposed secondary adjudication: {q}")
                    secondary = sorted(set(secondary) | set(accepted))
                    pending = []
                base["decision_path"] = [
                    cls,
                    "secondary_adjudicated"
                    if decision and decision.get("decision") != "hold"
                    else "secondary_unresolved"
                    if pending
                    else "primary_agreement",
                ]
            elif cls == "disagree":
                if left["primary"] == right["primary"]:
                    raise ValueError(f"invalid disagreement: {q}")
                if not decision or decision.get("decision") == "hold":
                    base["decision_path"] = [
                        "disagree",
                        "hold" if decision else "missing_adjudication",
                    ]
                    stat["pending"] += 1
                    rows.append(base)
                    continue
                choice = decision.get("decision")
                primary = (
                    left["primary"]
                    if choice == "proposed"
                    else right["primary"]
                    if choice == "blind"
                    else choice[6:]
                    if isinstance(choice, str) and choice.startswith("other:")
                    else None
                )
                if not primary or primary != decision.get("primary"):
                    raise ValueError(f"invalid adjudication decision: {q}")
                secondary = decision["secondary_accepted"]
                base["decision_path"] = ["disagree", choice]
            else:
                raise ValueError(f"invalid classification {cls}: {q}")
            if pending:
                stat["unresolved_secondaries"].append(
                    {"id": q, "secondary": sorted(pending)}
                )
            if (
                not isinstance(secondary, list)
                or len(set(secondary)) != len(secondary)
                or primary in secondary
            ):
                raise ValueError(f"invalid secondary list: {q}")
            for leaf in [primary] + secondary:
                if leaves.get(leaf) != subject:
                    raise ValueError(f"invalid subject leaf {leaf}: {q}")
            base.update(primary=primary, secondary=sorted(secondary), state="accepted")
            stat["final"] += 1
            rows.append(base)
        outputs[out / subject / path.name] = {
            "subject": subject,
            "round": rnd,
            "source_commit": COMMITS[stage],
            "taxonomy_version": VERSION,
            "taxonomy_sha256": SHA,
            "rows": rows,
        }
    for subject, ids in source.items():
        stats[subject]["missing"] = sorted(ids - seen)
        stats[subject]["source_total"] = len(ids)
    summary = {"taxonomy_version": VERSION, "taxonomy_sha256": SHA, "subjects": stats}
    outputs[out / "summary.json"] = summary
    # Validate everything before changing any output, then prune obsolete generated rounds.
    for path in out.glob("*/*.json"):
        if path not in outputs:
            path.unlink()
    for path, data in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from private_inputs import require_complete

    try:
        require_complete(args.root)
        summary = run(args.root)
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        subprocess.CalledProcessError,
    ) as e:
        print(f"finalization failed: {e}", file=sys.stderr)
        return 1
    for subject, stat in summary["subjects"].items():
        print(
            subject,
            "final",
            stat["final"],
            "pending",
            stat["pending"],
            "gap",
            stat["gap"],
            "missing",
            len(stat["missing"]),
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
