
import json
import re
import time
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

OUTPUT_DIR = BASE_DIR / "data"
RAW_FILE = OUTPUT_DIR / "cs_courses_raw.json"


BASE_URL = "https://registrar-prod.unet.brandeis.edu/registrar/schedule/"

CS_CATALOG_URL = (
    "https://registrar-prod.unet.brandeis.edu/registrar/schedule/search?"
    "strm=1271&view=all&status=&subject=1400&time=time"
    "&day=mon&day=tues&day=wed&day=thurs&day=fri"
    "&start_time=07%3A00%3A00&end_time=22%3A30%3A00"
    "&block=&keywords=&order=class&search=Search"
    "&subsequent=1&page="
)


session = requests.Session()


def scrape_course_links(catalog_url):

    response = session.get(catalog_url, timeout=20)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    courses = []

    for link in soup.select("a.def"):

        course_id = link.get("name")
        href = link.get("href", "")

        match = re.search(
            r"popUp\(['\"]([^'\"]+)",
            href
        )

        if not match or not course_id:
            continue

        detail_url = urljoin(BASE_URL, match.group(1))

        courses.append({
            "course_id": course_id,
            "detail_url": detail_url
        })

    return courses


def scrape_course_details(course):

    response = session.get(
        course["detail_url"],
        timeout=20
    )

    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    # Course name
    title_tag = soup.select_one("#coursepage h2")

    course_name = None

    if title_tag:

        title_text = title_tag.get_text(" ", strip=True)

        course_name = re.sub(
            r"^" + re.escape(course["course_id"]) + r"\s*[—–-]\s*",
            "",
            title_text
        ).strip()

    # Original prerequisite text
    prerequisites_raw = None

    for p in soup.select("#coursepage p"):

        text = p.get_text(" ", strip=True)

        match = re.search(
            r"Prerequisites?\s*:\s*(.*?)(?:\.|$)",
            text,
            re.IGNORECASE
        )

        if match:
            prerequisites_raw = match.group(1).strip()
            break

    return {
        "course_name": course_name,
        "course_id": course["course_id"],
        "prerequisites_raw": prerequisites_raw
    }


def scrape_all_courses():

    courses = scrape_course_links(CS_CATALOG_URL)

    results = []

    print(f"Found {len(courses)} courses.\n")

    for index, course in enumerate(courses, start=1):

        try:

            details = scrape_course_details(course)

            results.append(details)

            print(
                f"[{index}/{len(courses)}] "
                f"{details['course_id']}: "
                f"{details['course_name']}"
            )

            time.sleep(0.5)

        except requests.RequestException as e:

            print(f"Error scraping {course['course_id']}: {e}")

    return results

def save_raw_json(results):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(RAW_FILE, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=4, ensure_ascii=False)

    print(f"Saved {len(results)} courses to {RAW_FILE}")

if __name__ == "__main__":
    results = scrape_all_courses()
    save_raw_json(results, RAW_FILE)