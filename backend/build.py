"""Build an updated HTML course map from approved review decisions."""
import re

from mapdiff import norm_id


def js_str(text):
    return (text or "").replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n")


def js_list(ids):
    return "[" + ",".join(f"'{i}'" for i in ids) + "]"


def course_line(d):
    note = d.get("note") or d["raw"] or "No prerequisites listed."
    if d["extras"] and not d.get("note"):
        note += f"  [not on map: {', '.join(d['extras'])}]"

    entry = "true" if d.get("entry") == "true" else "false"
    return (
        f"  {{id:'{d['html_id']}', code:'{js_str(d.get('code', d['course_id']))}', "
        f"name:'{js_str(d['name'])}', track:'{js_str(d.get('track', ''))}', "
        f"pAnd:{js_list(d['pAnd'])}, pOr:{js_list(d['pOr'])}, "
        f"core:'{js_str(d.get('core', ''))}', "
        f"entry:{entry}, note:'{js_str(note)}', "
        f"desc:'{js_str(d.get('desc') or d['description'])}', "
        f"tags:{js_list(d.get('tags', []))}}},"
    )


def offered_block(ids):
    rows = [ids[i:i + 5] for i in range(0, len(ids), 5)]
    body = "\n".join("  " + ",".join(f'"{c}"' for c in row) + "," for row in rows)
    return f"const OFFERED = new Set([\n{body}\n].map(s => s.replace(/\\s+/g,'').toUpperCase()));"


BASE_LEVEL_COURSES = {
    "10a", "12b", "13a", "21a", "29a", "108a",
}
SECTION_RANKS = {
    "No prerequisites": 0,
    "Requires level-0 courses": 0,
    "Requires level-1 courses": 1,
    "Requires level-2 courses": 2,
    "Graduate-level courses": 3,
}
SECTION_MARKER_RE = re.compile(
    r"(?m)^[ \t]*//[^\n]*("
    r"No prerequisites|Requires level-[012] courses|Graduate-level courses"
    r")[^\n]*$"
)
COURSE_LINE_RE = re.compile(
    r"(?m)^[ \t]*\{id:'(?P<id>[^']+)'[^\n]*\},?[ \t]*$"
)


def _course_sections(course_body):
    markers = list(SECTION_MARKER_RE.finditer(course_body))
    sections = []
    for index, marker in enumerate(markers):
        start = marker.end()
        if course_body.startswith("\r\n", start):
            start += 2
        elif course_body.startswith("\n", start):
            start += 1
        end = markers[index + 1].start() if index + 1 < len(markers) else len(course_body)
        sections.append((marker.group(1), start, end))
    return sections


def _existing_course_ranks(course_body):
    ranks = {}
    for section, start, end in _course_sections(course_body):
        rank = SECTION_RANKS[section]
        for match in COURSE_LINE_RE.finditer(course_body, start, end):
            ranks[match.group("id").lower()] = rank
    return ranks


def _numeric_course_key(course_id):
    match = re.match(r"(\d+)(.*)", course_id.lower())
    if not match:
        return (float("inf"), course_id.casefold())
    return (int(match.group(1)), match.group(2))


def _new_course_section(decision, existing_ranks, new_courses, rank_cache, visiting):
    course_id = decision["html_id"].lower()
    if re.fullmatch(r"2\d{2}[a-z]?", course_id):
        rank_cache[course_id] = 3
        return "Graduate-level courses", 3
    if course_id in rank_cache:
        rank = rank_cache[course_id]
        return _section_for_rank(rank), rank
    if course_id in visiting:
        return "Requires level-1 courses", 1

    prerequisite_ids = {
        prerequisite.lower()
        for prerequisite in decision["pAnd"] + decision["pOr"]
    }
    extras = decision.get("extras", [])
    if not prerequisite_ids and not extras:
        rank_cache[course_id] = 0
        return "No prerequisites", 0
    if prerequisite_ids.issubset(BASE_LEVEL_COURSES) and not extras:
        rank_cache[course_id] = 0
        return "Requires level-0 courses", 0

    visiting.add(course_id)
    prerequisite_ranks = []
    for prerequisite in prerequisite_ids:
        if prerequisite in BASE_LEVEL_COURSES:
            prerequisite_ranks.append(-1)
        elif prerequisite in new_courses:
            _, prerequisite_rank = _new_course_section(
                new_courses[prerequisite],
                existing_ranks,
                new_courses,
                rank_cache,
                visiting,
            )
            prerequisite_ranks.append(prerequisite_rank)
        else:
            prerequisite_ranks.append(existing_ranks.get(prerequisite, 0))
    if extras:
        prerequisite_ranks.append(0)
    visiting.remove(course_id)

    rank = min(max(prerequisite_ranks, default=-1) + 1, 2)
    rank_cache[course_id] = rank
    return _section_for_rank(rank), rank


def _section_for_rank(rank):
    return {
        0: "Requires level-0 courses",
        1: "Requires level-1 courses",
        2: "Requires level-2 courses",
    }.get(rank, "Graduate-level courses")


def _insert_course(course_body, section_name, course_line):
    sections = _course_sections(course_body)
    section = next(
        (item for item in sections if item[0] == section_name),
        None,
    )
    if section is None:
        raise ValueError(f"Could not find the {section_name} section in the course map.")

    _, start, end = section
    entries = list(COURSE_LINE_RE.finditer(course_body, start, end))
    new_id_match = re.search(r"\bid:'([^']+)'", course_line)
    if not new_id_match:
        raise ValueError("Could not read the new course ID.")
    new_key = _numeric_course_key(new_id_match.group(1))

    for entry in entries:
        if _numeric_course_key(entry.group("id")) > new_key:
            position = entry.start()
            return course_body[:position] + course_line + "\n" + course_body[position:]

    if entries:
        position = entries[-1].end()
        return course_body[:position] + "\n" + course_line + course_body[position:]

    return course_body[:start] + course_line + "\n" + course_body[start:]


def build_map_html(source, raw, decisions):
    """Apply approved course edits and the current offered list to a map copy."""
    approved = [d for d in decisions.values() if d["decision"] == "approved"]
    if not approved:
        return None

    text = source
    course_array = re.search(
        r"(const COURSES = \[)(.*?)(\n\];)", text, re.S
    )
    if not course_array:
        raise ValueError("Could not find the COURSES array in the source map.")

    body = course_array.group(2)
    new_courses = {}

    for decision in approved:
        original_id = decision.get("source_html_id", decision["html_id"])
        html_id = re.escape(original_id)
        line_pattern = re.compile(
            rf"(?m)^(?P<line>\s*\{{\s*id:\s*'{html_id}'\s*,[^\n]*\}}),?"
        )
        match = line_pattern.search(body)

        if decision["kind"] == "new_course":
            if match:
                raise ValueError(
                    f"New course {decision['course_id']} already exists in the source map."
                )
            new_courses[decision["html_id"].lower()] = decision
            continue

        if not match:
            raise ValueError(
                f"Could not find {decision['course_id']} in the source map."
            )

        line = match.group("line")
        for field in ("name", "code", "track", "core", "note"):
            value = decision.get(field, "")
            if value:
                pattern = re.compile(
                    rf"(\b{field}:\s*)'(?:\\.|[^'\\])*'"
                )
                line, count = pattern.subn(
                    lambda m, text=value: m.group(1) + f"'{js_str(text)}'",
                    line,
                    count=1,
                )
                if count != 1:
                    raise ValueError(
                        f"Could not update {field} for {decision['course_id']}."
                    )

        if decision.get("entry") in ("true", "false"):
            line, count = re.subn(
                r"(\bentry:\s*)(?:true|false)",
                lambda m: m.group(1) + decision["entry"],
                line,
                count=1,
            )
            if count != 1:
                raise ValueError(
                    f"Could not update entry for {decision['course_id']}."
                )

        if decision["html_id"] != original_id:
            line, count = re.subn(
                r"(\bid:\s*)'[^']+'",
                lambda m: m.group(1) + f"'{js_str(decision['html_id'])}'",
                line,
                count=1,
            )
            if count != 1:
                raise ValueError(f"Could not update id for {decision['course_id']}.")

        for field in ("pAnd", "pOr"):
            pattern = re.compile(rf"(\b{field}:\s*)\[[^\]]*\]")
            line, count = pattern.subn(
                lambda m, values=decision[field]: m.group(1) + js_list(values),
                line,
                count=1,
            )
            if count != 1:
                raise ValueError(
                    f"Could not update {field} for {decision['course_id']}."
                )

        body = body[:match.start("line")] + line + body[match.end("line"):]

    existing_ranks = _existing_course_ranks(body)
    rank_cache = {}
    grouped_courses = {}
    for decision in new_courses.values():
        section, _ = _new_course_section(
            decision,
            existing_ranks,
            new_courses,
            rank_cache,
            set(),
        )
        grouped_courses.setdefault(section, []).append(decision)

    for section, courses in grouped_courses.items():
        for decision in sorted(
            courses,
            key=lambda item: _numeric_course_key(item["html_id"]),
        ):
            body = _insert_course(body, section, course_line(decision))

    text = (
        text[:course_array.start(2)]
        + body
        + text[course_array.end(2):]
    )

    offered_match = re.search(
        r"const OFFERED = new Set\(\[(.*?)\]\.map", text, re.S
    )
    if not offered_match:
        if re.search(r"\bconst\s+OFFERED\b", text):
            raise ValueError("Could not parse the OFFERED set in the source map.")
        return text
    offered_start = offered_match.start()
    offered_end = text.find("));", offered_match.end())
    if offered_start < 0 or offered_end < 0:
        raise ValueError("Could not find the end of the OFFERED set in the source map.")
    offered_end += len("));")

    offered = sorted({norm_id(course["course_id"]) for course in raw["courses"]})
    text = (
        text[:offered_start]
        + offered_block(offered)
        + text[offered_end:]
    )
    return text