# Brandeis CS Courses

This project combines an interactive COSI course map with a Python workflow that fetches course offerings and prerequisites, prepares proposed map changes for human review, and generates an updated HTML map.

## Run the workflow

From the repository root, install the packages listed in `requirements.txt`, then run:

```sh
make run
```

The pipeline runs these stages in order:

1. `make scrape` fetches the courses offered for the configured term.
2. `make normalize` parses prerequisite text.
3. `make review` opens `backend/data/review.txt`. Save and close the editor to continue. Suggestions left in the file are approved; remove a suggestion's entire block to skip it.
4. `make report` writes `backend/data/suggested_changes.md`.
5. `make build` writes the approved map to `map/course_map.html`.

The review step needs an editor. 

You can run a stage by itself with its matching `make` target. `make all` is an alias for the full pipeline, and `make test` runs the test suite.

To compare the generated map with its baseline in VS Code:

```sh
code --diff map/original/currentCourseMap.html map/course_map.html
```

## Map files

- `map/original/currentCourseMap.html` is the automation pipeline's baseline. The build leaves it unchanged.
- `map/course_map.html` is generated from approved review decisions.
- `map/suggusted_feature_course_map.html` is a separate prototype containing an Offered toggle. It is not currently used as the build baseline, so that UI feature is not included in `course_map.html` yet.

## Updating for a new term

Check `DEFAULT_TERM` and `SUBJECT` in `backend/config.py` and update them when needed. Review the baseline map before running the pipeline for a new term.
