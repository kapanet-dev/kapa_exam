# SPDX-License-Identifier: AGPL-3.0-only
"""Printed group scores are independent of leaf frequencies."""
import re


def groups(question, text):
    nodes = question["nodes"]
    missing = {n["id"] for n in nodes if n["kind"] == "leaf" and n["points"] is None}
    seen = set()
    result = []
    for node in nodes:
        key = node["id"]
        if key in seen:
            raise ValueError(key)
        seen.add(key)
        if node["kind"] != "group" or node["points"] is None:
            continue
        span = node["points_evidence"]
        start, end = span
        matches = list(re.finditer(r"(\d+)\s*점", text[start:end]))
        if (node["points_origin"] != "printed" or span not in node["demand_spans"]
                or not 0 <= start < end <= len(text) or len(matches) != 1
                or matches[0][1] != node["points"]):
            raise ValueError(key + " printed score")
        children = {n["id"] for n in nodes if n["parent_id"] == key}
        if len(children) >= 2 and children.isdisjoint(missing):
            if sum(int(n["points"]) for n in nodes if n["id"] in children) != int(node["points"]):
                raise ValueError(key + " child total")
            continue
        if len(children) < 2 or not children <= missing:
            raise ValueError(key + " overlapping scores")
        missing -= children
        line = text.count("\n", 0, start + matches[0].start()) + 1
        result.append((key, children, int(node["points"]), line))
    if missing:
        raise ValueError("missing score evidence")
    return result


def allocation(children, labels):
    area = common(children, {k: labels[k][0] for k in children})
    if area is None:
        return "unallocated", "", ""
    topic = common(children, {k: labels[k][1] for k in children})
    return ("topic", area, topic) if topic else ("area", area, "")


def common(children, labels):
    values = {labels[key] for key in children}
    return values.pop() if len(values) == 1 else None
