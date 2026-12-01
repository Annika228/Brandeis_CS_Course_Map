# Brandeis_CS_Courses

The Brandeis Course Map is extremely helpful for students to visualize the courses they want to take, and what is needed for their major or minor, as well as what courses are needed for any prerequisites they are interested in. Since it is easy to accidentally miss adding courses to the Brandeis Course Map, I created an automated tool which scrapes the Brandeis course catalog to extract the course information, provides it for human review, updates the HTML and creates a summary of it.

In short, it
* Allows for adding new courses to be an easier process with less manual intervention
    * Scrapes the course catalog 
    * Creates a list of the courses offered and their prerequisites for manual review
    * Once approved, it creates the changes to course_map.html
    * Writes a summary `suggusted_changes.md`

## Usage

Run commands from the repository root. Install the Python packages in `requirements.txt` first. The full pipeline is:

```sh
make run
```

This runs the following stages in order:

1. `make scrape` downloads the term's course listings and prerequisites.
2. `make normalize` parses prerequisite text.
3. `make review` opens `backend/data/review.txt` in an editor. Save and close it to continue; keep a suggestion to approve it or remove its entire block to skip it.
4. `make report` writes `backend/data/suggested_changes.md`.
5. `make build` creates `map/course_map.html` with the approved changes. It uses `map/original/currentCourseMap.html` as the baseline and leaves that source file unchanged.

 To view the changes from the original HTML to the generated fixes side by side in VS Code, run:

```sh
code --diff map/original/currentCourseMap.html map/course_map.html
```

You can run each stage separately with the corresponding `make` target. Run `make test` to execute the test suite. The review stage requires a GUI editor, or a terminal editor configured with `VISUAL` or `EDITOR`.

### Updating For a New Semester
To update it for future semesters, the files that need to be changs are:
* `backend/config.py`'s "NOTE UPDATE THESE" section
* `map/original/currentCourseMap.html` to be the current course map

## Suggusted Feature
While I was working on this project, I created a suggusted feature that:

* Creates a highlighted options feature for courses offered next semester
    * This is helpful because students are often confused about what courses are offered (which can only be seen through the course catalog or Workday) and how it fits into the wider scope of the computer science curriculum 

In this repository, `map/suggusted_feature_course_map.html` provides the suggusted feature of having a button to highlight the currently offered courses next semester. 

## Map files
- `map/original/currentCourseMap.html` is the automation pipeline's baseline. The build leaves it unchanged.
- `map/course_map.html` is generated from approved review decisions.
- `map/suggusted_feature_course_map.html` is a separate prototype containing an Offered toggle. It is not currently used as the build baseline, so that UI feature is not included in `course_map.html` yet.
