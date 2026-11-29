import re


def normalize_text(text):

    if not text:
        return None

    text = text.replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text)

    return text.strip()

COURSE_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])"
    r"(?:(?P<dept>[A-Z]{2,5})\s*)?"
    r"(?P<number>\d{1,3}[A-Za-z])"
    r"(?![A-Za-z0-9])"
)


def extract_course_codes(text):

    if not text:
        return []

    courses = []
    last_department = None

    for match in COURSE_PATTERN.finditer(text):

        department = match.group("dept")
        number = match.group("number")

        if department:
            last_department = department.upper()

        elif last_department is None:
            continue

        course_id = f"{last_department} {number.upper()}"

        if course_id not in courses:
            courses.append(course_id)

    return courses


def course_node(course_id):

    return {
        "op": "COURSE",
        "id": course_id
    }


def other_node(description):

    return {
        "op": "OTHER",
        "description": description
    }


def logical_node(operation, items):

    flattened = []

    for item in items:

        if item.get("op") == operation:
            flattened.extend(item["items"])

        else:
            flattened.append(item)

    if len(flattened) == 1:
        return flattened[0]

    return {
        "op": operation,
        "items": flattened
    }


def unparsed_node(text):

    return {
        "op": "UNPARSED",
        "raw": text
    }


def parse_prerequisites(text):

    text = normalize_text(text)

    if not text:
        return None

    lower_text = text.lower()

    courses = extract_course_codes(text)

    if not courses:
        return unparsed_node(text)

    # Handle "at least one of" and "one of the following"

    alternatives_match = re.search(
        r"(?:at least one of|one of the following)\s*:?",
        lower_text
    )

    if alternatives_match:

        prefix = text[:alternatives_match.start()]

        prefix_courses = extract_course_codes(prefix)

        alternative_text = text[alternatives_match.end():]

        alternative_courses = extract_course_codes(
            alternative_text
        )

        alternatives = [
            course_node(course)
            for course in alternative_courses
        ]

        if "equivalent knowledge" in lower_text:
            alternatives.append(
                other_node("Equivalent knowledge")
            )

        if not alternatives:
            return unparsed_node(text)

        or_expression = logical_node("OR", alternatives)

        if prefix_courses:

            items = [
                course_node(course)
                for course in prefix_courses
            ]

            items.append(or_expression)

            return logical_node("AND", items)

        return or_expression

    # Detect non-course conditions

    non_course_phrases = [
        "permission of the instructor",
        "permission of instructor",
        "graduate standing",
        "advanced undergraduate standing",
        "working knowledge",
        "concurrent enrollment",
        "placement by examination",
        "placement exam",
        "equivalent knowledge",
        "permission",
    ]

    has_non_course = any(
        phrase in lower_text
        for phrase in non_course_phrases
    )

    has_and = bool(
        re.search(r"\band\b|\bplus\b", lower_text)
    )

    has_or = bool(
        re.search(r"\bor\b", lower_text)
    )

    # Mixed logic is not safely interpreted yet

    if has_and and has_or:
        return unparsed_node(text)

    if has_non_course:
        return unparsed_node(text)

    nodes = [
        course_node(course)
        for course in courses
    ]

    if has_and:
        return logical_node("AND", nodes)

    if has_or:
        return logical_node("OR", nodes)

    if len(nodes) == 1:
        return nodes[0]

    return unparsed_node(text)