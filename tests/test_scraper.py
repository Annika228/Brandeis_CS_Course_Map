from bs4 import BeautifulSoup

from scraper import extract_prerequisites, parse_course_links


def test_prereq_stops_at_end_of_sentence():
    assert extract_prerequisites("Prerequisites: COSI 12b. Usually offered every year.") == "COSI 12b"


def test_prereq_keeps_commas_and_trailing_period_removed():
    text = "Prerequisites: COSI 114a, plus at least one of LING 160b, MATH 10a, or equivalent knowledge."
    assert extract_prerequisites(text).endswith("equivalent knowledge")


def test_no_prereq_paragraph():
    assert extract_prerequisites("An introduction to things.") is None


def test_links_parse():
    # Synthetic HTML shaped like the selectors in the original scraper
    html = '<a class="def" name="COSI 12B" href="javascript:popUp(\'course?id=1\')">x</a>'
    links = parse_course_links(BeautifulSoup(html, "html.parser"))
    assert list(links) == ["COSI 12B"] and links["COSI 12B"].endswith("course?id=1")