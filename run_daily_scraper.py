"""Kept so existing schedules keep working. Same as running job_scraper.py."""

import sys

from job_scraper import main

if __name__ == "__main__":
    sys.exit(main())
