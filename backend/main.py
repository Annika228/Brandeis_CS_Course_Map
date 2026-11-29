"""Run the pipeline:  python main.py <command>

  scrape     fetch the offered courses + prerequisites from the registrar
  normalize  parse the prerequisite text
  review     approve / edit / skip each proposed change (decisions are saved)
  report     write the Markdown report
  build      create the approved map copy
  run        all pipeline steps, in order
"""
import argparse
import json

import build
import config
import mapdiff
import normalize
import report
import review


def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def cmd_scrape(args):
    import scraper                      # imported here so other commands don't need requests
    scraper.save_raw_json(scraper.scrape_all_courses(args.term))


def cmd_normalize(args):
    normalize.normalize_file()


def cmd_review(args):
    normalized = load_json(config.NORMALIZED_FILE)["courses"]
    map_courses = mapdiff.load_map_courses(config.MAP_HTML)
    proposals = mapdiff.build_proposals(normalized, map_courses)

    review.review_proposals(
        proposals,
        auto_approve_parsed=args.auto_approve_parsed,
    )



def cmd_report(args):
    raw = load_json(config.RAW_FILE)
    map_text = config.MAP_HTML.read_text(encoding="utf-8")
    text = report.build_report(
        raw,
        mapdiff.load_map_courses(config.MAP_HTML),
        mapdiff.load_current_offered(config.MAP_HTML),
        review.load_decisions(),
        has_offered_block=mapdiff.OFFERED_RE.search(map_text) is not None,
    )
    config.REPORT_FILE.write_text(text, encoding="utf-8")
    print(f"Wrote {config.REPORT_FILE}")


def cmd_build(args):
    raw = load_json(config.RAW_FILE)
    decisions = review.load_decisions()
    updated_map = build.build_map_html(
        config.MAP_HTML.read_text(encoding="utf-8"),
        raw,
        decisions,
    )
    if updated_map is not None:
        config.GENERATED_MAP_HTML.write_text(updated_map, encoding="utf-8")
        print(f"Wrote approved map changes to {config.GENERATED_MAP_HTML}")
    else:
        print(f"No approved changes; leaving {config.GENERATED_MAP_HTML} unchanged.")


def cmd_run(args):
    cmd_scrape(args)
    cmd_normalize(args)
    cmd_review(args)
    cmd_report(args)
    cmd_build(args)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    for name, func in [("scrape", cmd_scrape), ("normalize", cmd_normalize),
                       ("review", cmd_review), ("report", cmd_report),
                       ("build", cmd_build), ("run", cmd_run)]:
        p = sub.add_parser(name)
        p.set_defaults(func=func)
        if name in ("scrape", "run"):
            p.add_argument("--term", default=config.DEFAULT_TERM, help="registrar 'strm' code")
        if name in ("review", "run"):
            p.add_argument("--auto-approve-parsed", action="store_true",
                           help="approve cleanly parsed changes without asking")

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()