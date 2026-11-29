import json
import re
import time
from datetime import date
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

import config

session = requests.Session()
session.headers["User-Agent"] = config.USER_AGENT

PREREQ_RE = re.compile(
    r"(?i:prerequisites?)\s*:\s*(.*?)(?:\.\s+(?=[A-Z])|\.?\s*$)"
)

# Paragraphs that are definitely not the description
NOT_DESCRIPTION = ("prerequisite", "usually offered", "cross-list", "corequisite")


def search_url(term, page=""):
    return (
        f"{config.REGISTRAR_BASE}search?"
        f"strm={term}&view=all&status=&subject={config.SUBJECT}&time=time"
        "&day=mon&day=tues&day=wed&day=thurs&day=fri"
        "&start_time=07%3A00%3A00&end_time=22%3A30%3A00"
        "&block=&keywords=&order=class&search=Search"
        f"&subsequent=1&page={page}"
    )


def get_soup(url):
    response = session.get(url, timeout=20)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


def parse_course_links(soup):
    """{course_id: detail_url} for every course link on one results page."""
    links = {}

    for link in soup.select("a.def"):
        course_id = link.get("name")
        match = re.search(r"popUp\(['\"]([^'\"]+)", link.get("href", ""))

        if course_id and match:
            links[course_id] = urljoin(config.REGISTRAR_BASE, match.group(1))

    return links


def scrape_course_links(term, max_pages=30):
    """FIX: the old version fetched only one page. This keeps going until a
    page adds nothing new. (Not tested against the live site.)"""
    found = {}

    for page in [""] + list(range(2, max_pages + 1)):
        soup = get_soup(search_url(term, page))
        new = {k: v for k, v in parse_course_links(soup).items() if k not in found}

        if not new:
            break

        found.update(new)
        time.sleep(config.REQUEST_DELAY_SECONDS)

    return [{"course_id": k, "detail_url": v} for k, v in found.items()]


def extract_prerequisites(text):
    match = PREREQ_RE.search(text)
    return match.group(1).strip() if match else None


def scrape_course_details(course):

    soup = get_soup(course["detail_url"])

    title_tag = soup.select_one("#coursepage h2")
    course_name = None

    if title_tag:
        title_text = title_tag.get_text(" ", strip=True)
        course_name = re.sub(
            r"^" + re.escape(course["course_id"]) + r"\s*[—–-]\s*",
            "",
            title_text
        ).strip()

    prerequisites_raw = None
    description_candidates = []

    for p in soup.select("#coursepage p"):
        text = p.get_text(" ", strip=True)

        found = extract_prerequisites(text)
        if found and prerequisites_raw is None:
            prerequisites_raw = found
            continue

        if text and not text.lower().startswith(NOT_DESCRIPTION):
            description_candidates.append(text)

    # Best guess: the longest remaining paragraph. Check this one by eye.
    description = max(description_candidates, key=len) if description_candidates else None

    return {
        "course_name": course_name,
        "prerequisites_raw": prerequisites_raw,
        "description": description,
    }


def scrape_all_courses(term=None):

    term = term or config.DEFAULT_TERM
    courses = scrape_course_links(term)

    print(f"Term {term}: found {len(courses)} courses.\n")

    results = []

    for index, course in enumerate(courses, start=1):

        record = {"course_id": course["course_id"]}

        try:
            record.update(scrape_course_details(course))
            print(f"[{index}/{len(courses)}] {record['course_id']}: {record['course_name']}")

        except requests.RequestException as e:
            # Keep the course anyway: it IS offered, even if its page failed.
            record.update({
                "course_name": None,
                "prerequisites_raw": None,
                "description": None,
                "scrape_error": str(e),
            })
            print(f"Error scraping {course['course_id']}: {e}")

        results.append(record)
        time.sleep(config.REQUEST_DELAY_SECONDS)

    return {
        "term": term,
        "scraped_at": date.today().isoformat(),
        "courses": results,
    }


def save_raw_json(data, path=None):
    path = path or config.RAW_FILE
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)

    print(f"Saved {len(data['courses'])} courses to {path}")


if __name__ == "__main__":
    save_raw_json(scrape_all_courses())