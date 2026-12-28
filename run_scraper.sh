#!/bin/bash
# Run the scraper, setting up its Python environment first if needed.
# Any arguments are passed on, e.g. ./run_scraper.sh --new
set -e
cd "$(dirname "$0")"

[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -c "import bs4, requests" 2>/dev/null ||
    .venv/bin/python -m pip install --quiet -r requirements.txt

exec .venv/bin/python job_scraper.py "$@"
