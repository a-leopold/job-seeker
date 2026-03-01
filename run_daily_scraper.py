"""
Daily Job Scraper Runner
This script is designed to be run on a schedule (cron/Task Scheduler)
"""

import os
import sys
from datetime import datetime
from job_scraper import JobScraperManager


def run_daily_scrape():
    """Run the daily job scraping process"""
    print(f"Starting daily job scrape at {datetime.now()}")
    print("=" * 60)

    # Initialize manager
    manager = JobScraperManager(
        urls_file='scraped_websites.txt',
        keywords_file='keywords.txt'
    )

    # Scrape all jobs
    jobs = manager.scrape_all()

    # Save results with date-stamped filename
    if jobs:
        timestamp = datetime.now().strftime("%Y%m%d")
        output_file = f"jobs_{timestamp}.json"
        manager.save_to_json(jobs, output_file)

        print(f"\n✓ Successfully scraped {len(jobs)} matching jobs")
        print(f"✓ Results saved to: {output_file}")

        return True
    else:
        print("\n✗ No matching jobs found")
        return False


def main():
    """Main entry point"""
    try:
        success = run_daily_scrape()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n✗ Error during scraping: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
