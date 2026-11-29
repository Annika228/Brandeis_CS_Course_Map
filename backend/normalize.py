import json
import re

import config
from prerequisite_parser import normalize_text, parse_prerequisites


def normalize_course_id(course_id):

    if not course_id:
        return None

    course_id = normalize_text(course_id)

    return re.sub(r"\s+", " ", course_id.upper())


def get_referenced_courses(expression):

    if not isinstance(expression, dict):
        return []

    operation = expression.get("op")

    if operation == "COURSE":
        return [expression["id"]]

    if operation in ("AND", "OR"):

        results = []

        for item in expression.get("items", []):
            results.extend(get_referenced_courses(item))

        return results

    return []


def normalize_course(course, known_courses):

    course_id = normalize_course_id(course.get("course_id"))
    course_name = normalize_text(course.get("course_name"))
    prerequisites_raw = normalize_text(course.get("prerequisites_raw"))

    prerequisites = parse_prerequisites(prerequisites_raw)

    if prerequisites is None:
        status = "no_prerequisites"

    elif prerequisites.get("op") == "UNPARSED":
        status = "needs_review"

    else:
        status = "parsed"

    references = get_referenced_courses(prerequisites)

    # NOTE: "known" means offered THIS term. A prerequisite showing up here is
    # normal (it just isn't offered this term), not an error.
    not_offered_this_term = [
        reference for reference in references
        if reference not in known_courses
    ]

    return {
        "course_id": course_id,
        "course_name": course_name,
        "description": normalize_text(course.get("description")),
        "prerequisites_raw": prerequisites_raw,
        "prerequisites": prerequisites,
        "parser_status": status,
        "unmatched_course_references": not_offered_this_term,
    }


def normalize_all_courses(courses):

    known_courses = {
        normalize_course_id(course["course_id"])
        for course in courses
        if course.get("course_id")
    }

    return [normalize_course(course, known_courses) for course in courses]


def normalize_file():
    """Read the raw scrape, write the normalized version."""

    with open(config.RAW_FILE, "r", encoding="utf-8") as file:
        raw = json.load(file)

    normalized = {
        "term": raw["term"],
        "scraped_at": raw["scraped_at"],
        "courses": normalize_all_courses(raw["courses"]),
    }

    config.NORMALIZED_FILE.parent.mkdir(parents=True, exist_ok=True)

    with open(config.NORMALIZED_FILE, "w", encoding="utf-8") as file:
        json.dump(normalized, file, indent=4, ensure_ascii=False)

    courses = normalized["courses"]
    print(f"Normalized {len(courses)} courses.")
    for status in ("parsed", "needs_review", "no_prerequisites"):
        print(f"  {status}: {sum(c['parser_status'] == status for c in courses)}")

    return normalized

if __name__ == "__main__":
    normalize_file()