"""Human approval through one editable text file.
Decisions are saved and unchanged proposals are never reviewed twice.
"""

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

import config


# ---------------------------------------------------------
# SAVED DECISIONS
# ---------------------------------------------------------

def load_decisions():
    if config.DECISIONS_FILE.exists():
        return json.loads(config.DECISIONS_FILE.read_text(encoding="utf-8"))
    return {}


def save_decisions(decisions):
    config.DECISIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
    config.DECISIONS_FILE.write_text(
        json.dumps(decisions, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def decision_key(p):
    return f"{p['kind']}:{p['course_id']}"


def fingerprint(p):
    """Changes whenever scraped text or the map's current state changes."""
    payload = json.dumps(
        [p["raw"], p["suggested"], p["current"], p["name"]],
        sort_keys=True,
    )
    return hashlib.sha1(payload.encode()).hexdigest()[:12]


def parse_id_list(text):
    text = text.strip()

    if not text:
        return None

    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1].strip()

    if not text:
        return []

    items = [item.strip().strip("'\"").lower()
             for item in text.split(",")]

    if any(not re.fullmatch(r"[a-zA-Z0-9._-]+", item) for item in items):
        raise ValueError("Invalid course ID list.")

    return items


def record(decisions, p, decision, pand, por, fields=None):
    fields = fields or {}
    tags = []
    if decision == "approved":
        tags = parse_id_list(fields.get("tags", "[]")) or []

    decisions[decision_key(p)] = {
        "decision": decision,
        "fingerprint": fingerprint(p),
        "kind": p["kind"],
        "course_id": p["course_id"],
        "source_html_id": p["html_id"],
        "html_id": fields.get("id", p["html_id"]),
        "code": fields.get("code", p["course_id"]),
        "name": fields.get("name", p["name"]),
        "description": p["description"],
        "desc": fields.get("desc", p["description"] or ""),
        "tags": tags,
        "raw": p["raw"],
        "extras": p["extras"],
        "current": p["current"],
        "pAnd": pand,
        "pOr": por,
        "track": fields.get("track", ""),
        "core": fields.get("core", ""),
        "entry": fields.get("entry", "").lower(),
        "note": fields.get("note", ""),
    }

    save_decisions(decisions)


# ---------------------------------------------------------
# REVIEW FILE GENERATION
# ---------------------------------------------------------

FIELDS = (
    "name",
    "code",
    "id",
    "desc",
    "pAnd",
    "pOr",
    "tags",
    "entry",
    "track",
    "core",
    "note",
)


def format_list(values):
    if values is None:
        return ""
    return "[" + ", ".join(values) + "]"


def generate_review_file(pending):
    suggestions = []

    for index, p in enumerate(pending, start=1):
        label = (
            "NEW COURSE"
            if p["kind"] == "new_course"
            else "PREREQ CHANGE"
        )

        suggestions.append(
            f"[{index}/{len(pending)}] {label}: "
            f"{p['course_id']} - {p['name']}"
        )
        suggestions.append("")

        if p["raw"]:
            suggestions.append(f"Registrar says: {p['raw']}")

        suggestions.append(f"Parser status: {p['parser_status']}")

        if p["current"] is not None:
            suggestions.append(
                f"Map has now: pAnd={p['current']['pAnd']} "
                f"pOr={p['current']['pOr']}"
            )

        if p["suggested"] is not None:
            suggestions.append(
                f"Parser suggests: "
                f"pAnd={p['suggested']['pAnd']} "
                f"pOr={p['suggested']['pOr']}"
            )
        else:
            suggestions.append("Parser suggests: Could not parse prerequisites.")

        if p["extras"]:
            suggestions.append(f"Not on the map: {p['extras']}")

        suggestions.append("")

        suggested = p["suggested"] or {}

        values = {
            "name": p["name"],
            "code": p["course_id"],
            "id": p["html_id"],
            "desc": p["description"] or "",
            "pAnd": format_list(suggested.get("pAnd")),
            "pOr": format_list(suggested.get("pOr")),
            "tags": "[]",
            "entry": "false",
            "track": "",
            "core": "",
            "note": ", ".join(p["extras"]),
        }

        for field in FIELDS:
            suggestions.append(f"{field}: {values[field]}")

        suggestions.extend(["", "", "-" * 65, ""])

    config.REVIEW_FILE.parent.mkdir(parents=True, exist_ok=True)
    template = config.REVIEW_TEMPLATE_FILE.read_text(encoding="utf-8")
    if "{{count}}" not in template or "{{suggestions}}" not in template:
        raise ValueError(
            f"Review template must contain {{count}} and {{suggestions}}: "
            f"{config.REVIEW_TEMPLATE_FILE}"
        )
    review_text = template.replace("{{count}}", str(len(pending))).replace(
        "{{suggestions}}", "\n".join(suggestions)
    )
    config.REVIEW_FILE.write_text(review_text, encoding="utf-8")


# ---------------------------------------------------------
# OPEN REVIEW FILE
# ---------------------------------------------------------

def open_review_file():
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR")

    if shutil.which("code"):
        command = ["code", "--wait"]
    elif editor:
        command = shlex.split(editor)
    elif sys.platform == "win32":
        command = ["notepad"]
    elif sys.platform == "darwin":
        command = ["open", "-W"]
    else:
        command = ["xdg-open"]

    print(f"\nOpening review file: {config.REVIEW_FILE}")
    print("Edit the suggestions, save the file, and return here.")

    subprocess.run(
        command + [str(config.REVIEW_FILE)],
        check=True,
    )


# ---------------------------------------------------------
# READ AND VALIDATE REVIEW FILE
# ---------------------------------------------------------

HEADER_RE = re.compile(
    r"^\[(\d+)/(\d+)\] (NEW COURSE|PREREQ CHANGE): (.+)$"
)


def load_review_file():
    text = config.REVIEW_FILE.read_text(encoding="utf-8")
    proposals = []
    current = None

    for line in text.splitlines():
        header = HEADER_RE.match(line.strip())

        if header:
            if current:
                proposals.append(current)

            current = {
                "header": header.group(0),
                "fields": {},
            }
            continue

        if current and ":" in line:
            key, value = line.split(":", 1)
            key = key.strip()

            if key in FIELDS:
                current["fields"][key] = value.strip()

    if current:
        proposals.append(current)

    return proposals


def validate_review(reviewed, pending):
    errors = []
    seen = set()

    for item in reviewed:
        fields = item["fields"]
        heading = item["header"]
        match = HEADER_RE.match(heading)
        if not match:
            errors.append(f"Invalid suggestion header: {heading}")
            continue

        index = int(match.group(1))
        total = int(match.group(2))
        if total != len(pending) or not 1 <= index <= len(pending):
            errors.append(
                f"{heading}: suggestion number must match the generated review file."
            )
            continue
        if index in seen:
            errors.append(f"{heading}: duplicate suggestion.")
            continue
        seen.add(index)

        proposal = pending[index - 1]
        expected_kind = (
            "NEW COURSE" if proposal["kind"] == "new_course"
            else "PREREQ CHANGE"
        )
        if (
            match.group(3) != expected_kind
            or not match.group(4).startswith(f"{proposal['course_id']} - ")
        ):
            errors.append(f"{heading}: suggestion heading was changed.")
            continue

        for field in FIELDS:
            if field not in fields:
                errors.append(
                    f"[{index}] {heading}: Missing field '{field}'."
                )

        if any(field not in fields for field in FIELDS):
            continue

        for field in ("name", "code", "id"):
            if not fields[field]:
                errors.append(
                    f"[{index}] {heading}: '{field}' cannot be blank."
                )

        if heading.startswith("[") and "NEW COURSE" in heading:
            if fields["track"] not in (
                "theory", "sw_hci", "ai_ml", "comp_ling", "systems"
            ):
                errors.append(
                    f"[{index}] {heading}: new courses need a valid track."
                )
            if fields["entry"].lower() not in ("true", "false"):
                errors.append(
                    f"[{index}] {heading}: new courses need entry true or false."
                )
            if fields["core"] not in ("", "both", "bs"):
                errors.append(
                    f"[{index}] {heading}: core must be blank, 'both', or 'bs'."
                )

        for field in ("pAnd", "pOr"):
            try:
                parsed = parse_id_list(fields[field])
                if parsed is None:
                    errors.append(
                        f"[{index}] {heading}: "
                        f"'{field}' must be filled in. "
                        "Use [] if there are no prerequisites."
                    )
            except ValueError as exc:
                errors.append(
                    f"[{index}] {heading}: {field}: {exc}"
                )

        try:
            parse_id_list(fields["tags"])
        except ValueError as exc:
            errors.append(f"[{index}] {heading}: tags: {exc}")

        if fields["entry"] and fields["entry"].lower() not in (
            "true", "false"
        ):
            errors.append(
                f"[{index}] {heading}: "
                "entry must be true, false, or blank."
            )

    return errors


# ---------------------------------------------------------
# MAIN REVIEW PROCESS
# ---------------------------------------------------------

def review_proposals(proposals, auto_approve_parsed=False):
    decisions = load_decisions()

    pending = [
        p for p in proposals
        if decisions.get(decision_key(p), {}).get("fingerprint")
        != fingerprint(p)
    ]
    pending.sort(key=lambda p: (
        p["kind"] != "new_course",
        p["course_id"].casefold(),
    ))

    print(
        f"\n{len(proposals)} Suggestions, "
        f"{len(pending)} need a decision."
    )

    if not pending:
        print("Nothing to review.")
        return decisions

    # Preserve existing auto-approval functionality.
    if auto_approve_parsed:
        remaining = []

        for p in pending:
            suggested = p["suggested"]

            if (
                p["kind"] == "prereq_change"
                and suggested is not None
                and p["parser_status"] != "needs_review"
            ):
                record(
                    decisions,
                    p,
                    "approved",
                    suggested["pAnd"],
                    suggested["pOr"],
                )
                print(f"Auto-approved: {p['course_id']}")
            else:
                remaining.append(p)

        pending = remaining

    if not pending:
        print("\nAll suggestions have been processed.")
        return decisions

    generate_review_file(pending)

    while True:
        try:
            open_review_file()
        except (subprocess.CalledProcessError, FileNotFoundError) as exc:
            raise RuntimeError(
                f"Could not open the review file at {config.REVIEW_FILE}. "
                "Install/configure a GUI editor or set VISUAL."
            ) from exc

        input("\nPress Enter to validate and continue...")

        try:
            reviewed = load_review_file()
            errors = validate_review(reviewed, pending)
        except (OSError, UnicodeError) as exc:
            raise RuntimeError(
                f"Could not read the review file at {config.REVIEW_FILE}."
            ) from exc

        if errors:
            print("\n" + "=" * 60)
            print("REVIEW VALIDATION FAILED")
            print("=" * 60)

            for error in errors:
                print(f"  [ERROR] {error}")

            print("\nNo file-based decisions have been saved.")
            input("Press Enter to reopen the review file...")
            continue

        # Only save after the entire review has passed validation.
        reviewed_by_index = {
            int(HEADER_RE.match(item["header"]).group(1)): item
            for item in reviewed
        }
        for index, p in enumerate(pending, start=1):
            item = reviewed_by_index.get(index)
            if item is None:
                record(decisions, p, "skipped", [], [])
                continue

            fields = item["fields"]
            pand = parse_id_list(fields["pAnd"])
            por = parse_id_list(fields["pOr"])

            record(
                decisions,
                p,
                "approved",
                pand,
                por,
                fields,
            )

        break

    approved = sum(
        d["decision"] == "approved"
        for d in decisions.values()
    )

    print(f"\nReview complete. {approved} approved decisions on file.")

    return decisions