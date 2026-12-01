.PHONY: all scrape normalize review report build run test clean

# 1. Fetch offered courses + prerequisites from the registrar
scrape:
	cd backend && python main.py scrape

# 2. Parse the prerequisite text
normalize:
	cd backend && python main.py normalize

# 3. Approve / edit / skip each proposed change (decisions are remembered)
review:
	cd backend && python main.py review

# 4. Write the Markdown report
report:
	cd backend && python main.py report

# 5. Build map/course_map.html from approved changes
build:
	cd backend && python main.py build

# All pipeline steps, in order
run:
	cd backend && python main.py run

# Docker's default command uses this alias for the full pipeline.
all: run

test:
	python -m pytest tests/ -v

# Remove generated files (keeps your saved review decisions)
clean:
	rm -f backend/data/cs_courses_normalized.json backend/data/suggested_changes.md
