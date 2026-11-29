from prerequisite_parser import extract_course_codes, parse_prerequisites


def test_or_word_is_not_a_department():
    # Before the fix this returned a bogus "OR 13A"
    assert extract_course_codes("COSI 10a, 12b, or 13a") == ["COSI 10A", "COSI 12B", "COSI 13A"]


def test_department_carries_forward():
    assert extract_course_codes("MATH 10a, 10b, 15a") == ["MATH 10A", "MATH 10B", "MATH 15A"]


def test_single_course():
    assert parse_prerequisites("COSI 12b") == {"op": "COURSE", "id": "COSI 12B"}


def test_and():
    assert parse_prerequisites("COSI 21a and COSI 29a")["op"] == "AND"


def test_or_list():
    result = parse_prerequisites("COSI 10a, 12b, or 13a")
    assert result["op"] == "OR" and len(result["items"]) == 3


def test_no_prerequisites():
    assert parse_prerequisites(None) is None


def test_non_course_conditions_need_review():
    text = "COSI 21a, COSI 109a, or COSI 114a, and graduate or advanced undergraduate standing"
    assert parse_prerequisites(text)["op"] == "UNPARSED"


def test_at_least_one_of():
    result = parse_prerequisites("At least one of the following: COSI 115b, COSI 123a, or COSI 165b")
    assert result["op"] == "OR" and len(result["items"]) == 3