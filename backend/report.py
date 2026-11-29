"""Build a Markdown change report from approved review decisions."""

from build import course_line, js_list, offered_block
from mapdiff import norm_id


def build_report(raw, map_courses, current_offered, decisions, has_offered_block=True):

    new_ids = sorted({norm_id(c["course_id"]) for c in raw["courses"]})
    added = sorted(set(new_ids) - set(current_offered))
    removed = sorted(set(current_offered) - set(new_ids))
    on_map_not_offered = sorted(
        m["code"] for m in map_courses.values() if norm_id(m["code"]) not in set(new_ids)
    )

    approved = [d for d in decisions.values() if d["decision"] == "approved"]
    new_courses = sorted(
        (d for d in approved if d["kind"] == "new_course"),
        key=lambda d: d["course_id"].casefold(),
    )
    changes = sorted(
        (d for d in approved if d["kind"] == "prereq_change"),
        key=lambda d: d["course_id"].casefold(),
    )

    out = [
        f"# Suggested map changes - term {raw['term']}, scraped {raw['scraped_at']}",
        "",
        "These changes apply to `currentCourseMap.html`.",
        "",
        f"- {len(new_ids)} courses offered this term",
        f"- On the map but not offered this term: {len(on_map_not_offered)}",
        "",
    ]

    if has_offered_block:
        out += [
            f"- Newly offered since the map's current list: {', '.join(added) or 'none'}",
            f"- No longer offered: {', '.join(removed) or 'none'}",
            "",
            "## 1. Replace the OFFERED block",
            "In the map HTML, replace the whole `const OFFERED = ...` statement with:",
            "",
            "```javascript",
            offered_block(new_ids),
            "```",
            "",
        ]
    else:
        out += [
            "- The source map has no `OFFERED` block; no offered-list edit will be applied.",
            "",
        ]

    new_courses_section = 2 if has_offered_block else 1
    out.append(
        f"## {new_courses_section}. New courses to add to the COURSES array"
    )

    if new_courses:
        out += [
            "These approved entries will be added to the generated map. Check each "
            "`desc:` because the scraper guesses the description.",
            "",
            "```javascript",
            *[course_line(d) for d in new_courses],
            "```",
        ]
    else:
        out.append("None approved.")

    out += [
        "",
        f"## {new_courses_section + 1}. Prerequisite edits for courses already on the map",
    ]

    if changes:
        for d in changes:
            out += [
                f"- **{d['course_id']}** (registrar: \"{d['raw'] or 'none'}\")",
                f"  - was: `pAnd:{js_list(d['current']['pAnd'])}, pOr:{js_list(d['current']['pOr'])}`",
                f"  - now: `pAnd:{js_list(d['pAnd'])}, pOr:{js_list(d['pOr'])}`",
            ]
            if d["extras"]:
                out.append(f"  - also mention in `note:`: {', '.join(d['extras'])}")
    else:
        out.append("None approved.")

    return "\n".join(out) + "\n"


