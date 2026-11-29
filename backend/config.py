"""One place for every path and setting, so the scripts can't disagree."""

from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = BACKEND_DIR / "data"

RAW_FILE = DATA_DIR / "cs_courses_raw.json"
NORMALIZED_FILE = DATA_DIR / "cs_courses_normalized.json"
DECISIONS_FILE = DATA_DIR / "review_decisions.json"
REVIEW_FILE = DATA_DIR / "review.txt"
REVIEW_TEMPLATE_FILE = BACKEND_DIR.parent / "template.txt"
REPORT_FILE = DATA_DIR / "suggested_changes.md"
GENERATED_MAP_HTML = BACKEND_DIR.parent / "map" / "course_map.html"

# The original map stays unchanged; approved output is written separately.
MAP_HTML = BACKEND_DIR.parent / "map" / "original" / "currentCourseMap.html"
REGISTRAR_BASE = "https://registrar-prod.unet.brandeis.edu/registrar/schedule/"

# NOTE UPDATE THESE
DEFAULT_TERM = "1271"   # the 'strm' value in the registrar URL. This is the semester
SUBJECT = "1400"        # COSI

# Scraper info
USER_AGENT = "course-map-class-project"
REQUEST_DELAY_SECONDS = 1.0
