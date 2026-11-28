import re
import json

from pathlib import Path
from prerequisite_parser import (
    normalize_text,
    parse_prerequisites,
)

BASE_DIR = Path(__file__).resolve().parent

RAW_FILE = BASE_DIR / "data" / "cs_courses_raw.json"

OUTPUT_FILE = BASE_DIR / "data" / "cs_courses_normalized.json"

def main():

    with open(RAW_FILE, "r", encoding="utf-8") as file:
        raw_courses = json.load(file)

    normalized = normalize_all_courses(raw_courses)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(normalized, file, indent=4, ensure_ascii=False)

    print(f"Normalized {len(normalized)} courses.")


if __name__ == "__main__":
    main()


def normalize_course(course, known_courses):

    course_id = normalize_course_id(
        course.get("course_id")
    )

    course_name = normalize_text(
        course.get("course_name")
    )

    prerequisites_raw = normalize_text(
        course.get("prerequisites_raw")
    )

    prerequisites = parse_prerequisites(
        prerequisites_raw
    )

    if prerequisites is None:
        status = "no_prerequisites"

    elif prerequisites.get("op") == "UNPARSED":
        status = "needs_review"

    else:
        status = "parsed"

    references = get_referenced_courses(
        prerequisites
    )

    missing_references = [
        reference
        for reference in references
        if reference not in known_courses
    ]

    return {
        "course_id": course_id,
        "course_name": course_name,
        "prerequisites_raw": prerequisites_raw,
        "prerequisites": prerequisites,
        "parser_status": status,
        "unmatched_course_references": missing_references
    }


def normalize_all_courses(courses):

    known_courses = {
        normalize_course_id(course["course_id"])
        for course in courses
        if course.get("course_id")
    }

    results = []

    for course in courses:

        normalized = normalize_course(
            course,
            known_courses
        )

        results.append(normalized)

    return results


def normalize_course_id(course_id):

    if not course_id:
        return None

    course_id = normalize_text(course_id)

    return re.sub(
        r"\s+",
        " ",
        course_id.upper()
    )


def get_referenced_courses(expression):

    if not isinstance(expression, dict):
        return []

    operation = expression.get("op")

    if operation == "COURSE":
        return [expression["id"]]

    if operation in ("AND", "OR"):

        results = []

        for item in expression.get("items", []):
            results.extend(
                get_referenced_courses(item)
            )

        return results

    return []
