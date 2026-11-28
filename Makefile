.PHONY: all scrape normalize test refresh clean

# Process existing data
all: normalize test

# Retrieve latest catalog
scrape:
	cd backend/scraper && python scraper.py

# Reprocess existing catalog
normalize:
	cd backend/scraper && python normalize.py

# Run tests
test:
	python -m pytest tests/ -v

# Update source data and process it
refresh: scrape normalize test

# Remove generated normalized data
clean:
	rm -f backend/data/cs_courses_normalized.json