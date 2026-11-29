import builtins
import json

import config
import build
import mapdiff
import normalize
import report
import review

MAP_HTML = """
const COURSES = [
  // No prerequisites
  {id:'12b',  code:'COSI 12b',  name:'Advanced Programming in Java', track:'theory', pAnd:[], pOr:[], core:'both', entry:false, note:'No prerequisites.', desc:'x', tags:[]},
  // Requires level-0 courses
  {id:'21a',  code:'COSI 21a',  name:'Data Structures', track:'theory', pAnd:['12b'], pOr:[], core:'both', entry:false, note:'COSI 12b', desc:'x', tags:[]},
  {id:'130a', code:'COSI 130a', name:'Theory of Computation', track:'theory', pAnd:['29a'], pOr:[], core:'bs', entry:false, note:'', desc:'x', tags:[]},
  // Requires level-1 courses
  {id:'135b', code:'COSI 135b', name:'Computational Semantics', track:'comp_ling', pAnd:['121b'], pOr:['10a','12b'], core:'', entry:false, note:'', desc:'x', tags:[]},
  // Requires level-2 courses
  // Graduate-level courses
];
const OFFERED = new Set([
  "COSI 12B","COSI 21A","COSI 999A",
].map(s => s.replace(/\\s+/g,'').toUpperCase()));
"""

RAW = {
    "term": "TEST", "scraped_at": "2026-11-28",
    "courses": [
        {"course_id": "COSI 12B", "course_name": "Advanced Programming in Java",
         "prerequisites_raw": "COSI 10a or successful completion of the COSI online placement exam", "description": "d"},
        {"course_id": "COSI 21A", "course_name": "Data Structures", "prerequisites_raw": "COSI 12b", "description": "d"},
        {"course_id": "COSI 130A", "course_name": "Theory of Computation", "prerequisites_raw": "COSI 21a", "description": "d"},
        {"course_id": "COSI 104A", "course_name": "Intro to ML", "prerequisites_raw": "COSI 12b", "description": "It's about ML"},
        {"course_id": "COSI 109A", "course_name": "Gen AI", "prerequisites_raw": "COSI 10a, 12b, or 13a", "description": "d"},
        {"course_id": "MATH 15A", "course_name": "Linear Algebra", "prerequisites_raw": None, "description": None},
    ],
}


def setup(tmp_path, monkeypatch):
    html = tmp_path / "map.html"
    html.write_text(MAP_HTML, encoding="utf-8")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DECISIONS_FILE", tmp_path / "decisions.json")
    monkeypatch.setattr(config, "REVIEW_FILE", tmp_path / "review.txt")
    monkeypatch.setattr(config, "GENERATED_MAP_HTML", tmp_path / "course_map.html")
    monkeypatch.setattr(config, "MAP_HTML", html)
    return html


def test_configured_map_file_exists():
    assert config.MAP_HTML.is_file()
    assert mapdiff.load_map_courses(config.MAP_HTML)


def test_load_map(tmp_path, monkeypatch):
    html = setup(tmp_path, monkeypatch)
    courses = mapdiff.load_map_courses(html)
    assert set(courses) == {"12b", "21a", "135b", "130a"}
    assert courses["135b"]["pOr"] == ["10a", "12b"]
    assert mapdiff.load_current_offered(html) == ["COSI 12B", "COSI 21A", "COSI 999A"]


def test_flatten():
    f = mapdiff.flatten_expression
    assert f(None) == ([], [], [])
    assert f({"op": "COURSE", "id": "COSI 21A"}) == (["21a"], [], [])
    assert f({"op": "OR", "items": [{"op": "COURSE", "id": "COSI 10A"}, {"op": "COURSE", "id": "COSI 12B"}]}) == ([], ["10a", "12b"], [])
    assert f({"op": "UNPARSED", "raw": "x"}) is None
    # non-COSI prerequisites go to extras, not the graph
    assert f({"op": "COURSE", "id": "MATH 15A"}) == ([], [], ["MATH 15A"])


def test_full_pipeline(tmp_path, monkeypatch):
    html = setup(tmp_path, monkeypatch)
    normalized = normalize.normalize_all_courses(RAW["courses"])
    proposals = mapdiff.build_proposals(normalized, mapdiff.load_map_courses(html))
    kinds = {(p["kind"], p["course_id"]) for p in proposals}

    assert ("new_course", "COSI 104A") in kinds          # not on the map
    assert ("new_course", "COSI 109A") in kinds
    assert ("prereq_change", "COSI 12B") in kinds        # unparsable -> asks you
    assert ("prereq_change", "COSI 130A") in kinds       # map says 29a, registrar says 21a
    assert not any(p["course_id"] == "COSI 21A" for p in proposals)   # unchanged -> silent
    assert not any(p["course_id"] == "MATH 15A" for p in proposals)   # other dept -> ignored

    def approve_review_file():
        lines = config.REVIEW_FILE.read_text(encoding="utf-8").splitlines()
        in_new_course = False
        for index, line in enumerate(lines):
            if line.startswith("[") and "NEW COURSE:" in line:
                in_new_course = True
            elif line.startswith("[") and "PREREQ CHANGE:" in line:
                in_new_course = False
            if line in ("pAnd: ", "pOr: "):
                lines[index] = line + "[]"
            elif in_new_course and line == "track: ":
                lines[index] = "track: ai_ml"
            elif in_new_course and line == "entry: ":
                lines[index] = "entry: false"
            elif in_new_course and line == "tags: []":
                lines[index] = "tags: ['dl', 'sn']"
        config.REVIEW_FILE.write_text("\n".join(lines), encoding="utf-8")

    monkeypatch.setattr(review, "open_review_file", approve_review_file)
    monkeypatch.setattr(builtins, "input", lambda *_: "")
    decisions = review.review_proposals(proposals)
    assert (tmp_path / "decisions.json").exists()
    review_text = config.REVIEW_FILE.read_text(encoding="utf-8")
    assert review_text.startswith(
        "# Course map review"
    )
    assert "decision:" not in review_text
    headers = [
        line for line in review_text.splitlines()
        if line.startswith("[") and (" NEW COURSE:" in line or " PREREQ CHANGE:" in line)
    ]
    assert [
        "NEW COURSE" if " NEW COURSE:" in line else "PREREQ CHANGE"
        for line in headers
    ] == ["NEW COURSE", "NEW COURSE", "PREREQ CHANGE", "PREREQ CHANGE"]
    assert [
        line.split(": ", 1)[1].split(" - ", 1)[0] for line in headers
    ] == [
        "COSI 104A", "COSI 109A", "COSI 12B", "COSI 130A"
    ]
    first_header = review_text.splitlines().index(headers[0])
    form_fields = [
        line.split(":", 1)[0]
        for line in review_text.splitlines()[first_header + 1:]
        if ":" in line and line.split(":", 1)[0] in review.FIELDS
    ][:len(review.FIELDS)]
    assert form_fields == list(review.FIELDS)

    # running again asks nothing: decisions are remembered
    def boom(*_):
        raise AssertionError("asked again")
    monkeypatch.setattr(review, "open_review_file", boom)
    review.review_proposals(proposals)

    text = report.build_report(
        RAW, mapdiff.load_map_courses(html), mapdiff.load_current_offered(html), decisions
    )
    assert '"COSI 104A"' in text and '"MATH 15A"' in text
    assert "Newly offered since the map's current list: COSI 104A, COSI 109A, COSI 130A, MATH 15A" in text
    assert "No longer offered: COSI 999A" in text
    assert "track:'ai_ml'" in text
    assert "It\\'s about ML" in text                      # apostrophes escaped for JS
    assert "{id:'109a'" in text and "pOr:['10a','12b','13a']" in text
    assert "tags:['dl','sn']" in text

    updated_map = build.build_map_html(MAP_HTML, RAW, decisions)
    assert updated_map is not None
    assert "{id:'104a'" in updated_map
    assert "entry:false" in updated_map and "entry:False" not in updated_map
    assert "id:'130a'" in updated_map and "pAnd:['21a']" in updated_map
    assert '"COSI 109A"' in updated_map
    assert build.build_map_html(MAP_HTML, RAW, {}) is None

    source_without_offered = MAP_HTML.split("const OFFERED = new Set([", 1)[0]
    updated_without_offered = build.build_map_html(
        source_without_offered, RAW, decisions
    )
    assert updated_without_offered is not None
    assert "{id:'104a'" in updated_without_offered
    assert "const OFFERED" not in updated_without_offered

    report_without_offered = report.build_report(
        RAW,
        mapdiff.load_map_courses(html),
        mapdiff.load_current_offered(html),
        decisions,
        has_offered_block=False,
    )
    assert "The source map has no `OFFERED` block" in report_without_offered
    assert "Replace the OFFERED block" not in report_without_offered


def test_removing_review_block_skips_proposal(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    proposal = {
        "kind": "prereq_change",
        "course_id": "COSI 21A",
        "html_id": "21a",
        "name": "Data Structures",
        "description": "Description",
        "raw": "COSI 12b",
        "extras": [],
        "current": {"pAnd": [], "pOr": []},
        "suggested": {"pAnd": ["12b"], "pOr": []},
        "parser_status": "parsed",
    }

    def remove_suggestion():
        text = config.REVIEW_FILE.read_text(encoding="utf-8")
        config.REVIEW_FILE.write_text(
            text.split("[1/1] PREREQ CHANGE:", 1)[0],
            encoding="utf-8",
        )

    monkeypatch.setattr(review, "open_review_file", remove_suggestion)
    monkeypatch.setattr(builtins, "input", lambda *_: "")
    decisions = review.review_proposals([proposal])

    assert decisions[review.decision_key(proposal)]["decision"] == "skipped"


def test_build_inserts_new_courses_into_prerequisite_sections():
    source = """const COURSES = [
// No prerequisites
{id:'10a', pAnd:[], pOr:[]},
{id:'108a', pAnd:[], pOr:[]},
// Requires level-0 courses
{id:'101a', pAnd:['12b'], pOr:[]},
{id:'104a', pAnd:['12b'], pOr:[]},
{id:'114a', pAnd:['12b'], pOr:[]},
// Requires level-1 courses
{id:'115b', pAnd:['114a'], pOr:[]},
{id:'123a', pAnd:['104a'], pOr:[]},
// Requires level-2 courses
{id:'165b', pAnd:['123a'], pOr:[]},
// Graduate-level courses
{id:'212b', pAnd:['115b'], pOr:[]},
];
"""

    def new_course(html_id, p_and=None):
        return {
            "decision": "approved",
            "kind": "new_course",
            "course_id": f"COSI {html_id.upper()}",
            "html_id": html_id,
            "code": f"COSI {html_id}",
            "name": html_id,
            "description": "Description",
            "raw": "",
            "extras": [],
            "pAnd": p_and or [],
            "pOr": [],
            "track": "theory",
            "core": "",
            "entry": "false",
            "note": "",
            "tags": [],
        }

    decisions = {
        "no-prereqs": new_course("50a"),
        "level-0": new_course("110a", ["12b", "21a"]),
        "level-1": new_course("120a", ["104a"]),
        "level-2": new_course("150a", ["115b"]),
        "graduate": new_course("212a", ["104a"]),
    }

    result = build.build_map_html(source, {"courses": []}, decisions)
    assert result is not None
    no_prereqs = result.index("// No prerequisites")
    level_0 = result.index("// Requires level-0 courses")
    level_1 = result.index("// Requires level-1 courses")
    level_2 = result.index("// Requires level-2 courses")
    graduate = result.index("// Graduate-level courses")
    assert no_prereqs < result.index("{id:'50a'") < level_0
    assert level_0 < result.index("{id:'110a'") < level_1
    assert level_1 < result.index("{id:'120a'") < level_2
    assert level_2 < result.index("{id:'150a'") < graduate
    assert graduate < result.index("{id:'212a'")
    assert result.index("{id:'50a'") < result.index("{id:'108a'")
    assert result.index("{id:'104a'") < result.index("{id:'110a'") < result.index("{id:'114a'")
    assert result.index("{id:'115b'") < result.index("{id:'120a'") < result.index("{id:'123a'")
    assert result.index("{id:'150a'") < result.index("{id:'165b'")
    assert result.index("{id:'212a'") < result.index("{id:'212b'")