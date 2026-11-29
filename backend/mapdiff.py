"""Reads your map HTML and works out what should change in it."""
import re
from pathlib import Path

# One course line in the COURSES array. Tolerates whitespace/newlines.
COURSE_RE = re.compile(
    r"\{\s*id:\s*'([^']+)'\s*,\s*code:\s*'([^']+)'.*?"
    r"pAnd:\s*\[([^\]]*)\]\s*,\s*pOr:\s*\[([^\]]*)\]",
    re.S,
)
OFFERED_RE = re.compile(r"const OFFERED = new Set\(\[(.*?)\]\.map", re.S)


def _quoted(text):
    return re.findall(r"['\"]([^'\"]+)['\"]", text)


def norm_id(course_id):
    """'COSI  104a' -> 'COSI 104A' (same form the scraper produces)."""
    return re.sub(r"\s+", " ", course_id.strip().upper())


def load_map_courses(html_path):
    text = Path(html_path).read_text(encoding="utf-8")
    courses = {}

    for m in COURSE_RE.finditer(text):
        courses[m.group(1)] = {
            "id": m.group(1),
            "code": m.group(2),
            "pAnd": _quoted(m.group(3)),
            "pOr": _quoted(m.group(4)),
        }

    return courses


def load_current_offered(html_path):
    text = Path(html_path).read_text(encoding="utf-8")
    m = OFFERED_RE.search(text)
    return [norm_id(c) for c in _quoted(m.group(1))] if m else []


def to_html_id(course_id):
    """'COSI 21A' -> '21a'. Other departments aren't on the map -> None."""
    dept, _, number = course_id.partition(" ")
    return number.lower() if dept == "COSI" else None


def _place(node, bucket, extras):
    kind = node["op"]

    if kind == "COURSE":
        html_id = to_html_id(node["id"])
        if html_id:
            bucket.append(html_id)
        else:
            extras.append(node["id"])      # e.g. MATH 10A: not a node on the map
        return True

    if kind == "OTHER":
        extras.append(node["description"])
        return True

    return False


def flatten_expression(expr):
    """Turn the parser's tree into the map's flat pAnd / pOr lists.

    Returns (pAnd, pOr, extras) or None if it can't be represented
    (unparsed text, nested logic, more than one OR group).
    """
    if expr is None:
        return [], [], []

    pand, por, extras = [], [], []
    op = expr["op"]

    if op in ("COURSE", "OTHER"):
        ok = _place(expr, pand, extras)

    elif op == "OR":
        ok = all(_place(n, por, extras) for n in expr["items"])

    elif op == "AND":
        ok = True
        for node in expr["items"]:
            if node["op"] == "OR":
                if por or not all(_place(n, por, extras) for n in node["items"]):
                    ok = False
                    break
            elif not _place(node, pand, extras):
                ok = False
                break
    else:
        return None

    return (pand, por, extras) if ok else None


def build_proposals(normalized_courses, map_courses):
    """New courses not on the map, and courses whose prerequisites differ."""
    proposals = []

    for c in normalized_courses:
        course_id = c["course_id"]
        html_id = to_html_id(course_id)

        if html_id is None:        # cross-listed from another department
            continue

        flat = flatten_expression(c["prerequisites"])
        suggested = {"pAnd": flat[0], "pOr": flat[1]} if flat else None

        proposal = {
            "course_id": course_id,
            "html_id": html_id,
            "name": c["course_name"],
            "description": c["description"],
            "raw": c["prerequisites_raw"],
            "parser_status": c["parser_status"],
            "suggested": suggested,
            "extras": flat[2] if flat else [],
        }

        if html_id not in map_courses:
            proposals.append({**proposal, "kind": "new_course", "current": None})
            continue

        current = {k: map_courses[html_id][k] for k in ("pAnd", "pOr")}

        differs = (
            suggested is None
            or set(suggested["pAnd"]) != set(current["pAnd"])
            or set(suggested["pOr"]) != set(current["pOr"])
        )

        if differs:
            proposals.append({**proposal, "kind": "prereq_change", "current": current})

    return proposals