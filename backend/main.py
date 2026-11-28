
import json
from pathlib import Path

from scraper import (
    scrape_all_courses,
    save_raw_json
)

from normalize import normalize_all_courses


BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"

RAW_FILE = DATA_DIR / "cs_courses_raw.json"

NORMALIZED_FILE = DATA_DIR / "cs_courses_normalized.json"


def save_json(data, filename):

    filename.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(filename, "w", encoding="utf-8") as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False
        )

    print(f"Saved to: {filename}")


def main():

    # STEP 1: Scrape
    raw_courses = scrape_all_courses()

    save_raw_json(raw_courses, RAW_FILE)

    # STEP 2: Normalize and parse
    normalized_courses = normalize_all_courses(
        raw_courses
    )

    save_json(
        normalized_courses,
        NORMALIZED_FILE
    )

    # STEP 3: Summary
    print("\n========== PIPELINE SUMMARY ==========")

    print("Total courses:", len(normalized_courses))

    print(
        "Parsed:",
        sum(c["parser_status"] == "parsed"
            for c in normalized_courses)
    )

    print(
        "Needs review:",
        sum(c["parser_status"] == "needs_review"
            for c in normalized_courses)
    )

    print(
        "No prerequisites:",
        sum(c["parser_status"] == "no_prerequisites"
            for c in normalized_courses)
    )


if __name__ == "__main__":
    main()
