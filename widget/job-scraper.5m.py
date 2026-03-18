#!/usr/bin/env python3
# <xbar.title>Job Scraper Widget</xbar.title>
# <xbar.version>v1.0</xbar.version>
# <xbar.author>Job Seeker</xbar.author>
# <xbar.author.github>your-github</xbar.author.github>
# <xbar.desc>Displays latest scraped jobs in your menubar</xbar.desc>
# <xbar.dependencies>python3</xbar.dependencies>

import json
import os
from datetime import datetime
from pathlib import Path

# Path to your output directory
# Update this to match your actual path
OUTPUT_DIR = Path.home() / "Documents" / "GitHub" / "job-seeker" / "output"

def get_latest_jobs_file():
    """Find the most recent jobs JSON file"""
    try:
        json_files = list(OUTPUT_DIR.glob("jobs_*.json"))
        if not json_files:
            return None
        return max(json_files, key=lambda p: p.stat().st_mtime)
    except Exception as e:
        print(f"⚠️ Error finding files: {e}")
        return None

def format_time_ago(timestamp_str):
    """Format timestamp as relative time"""
    try:
        scraped_time = datetime.fromisoformat(timestamp_str)
        now = datetime.now()
        diff = now - scraped_time

        if diff.days > 0:
            return f"{diff.days}d ago"
        elif diff.seconds > 3600:
            hours = diff.seconds // 3600
            return f"{hours}h ago"
        elif diff.seconds > 60:
            minutes = diff.seconds // 60
            return f"{minutes}m ago"
        else:
            return "just now"
    except:
        return "unknown"

def main():
    latest_file = get_latest_jobs_file()

    if not latest_file:
        print("💼 No Jobs")
        print("---")
        print("No job data found")
        print("Run the scraper first | bash=/bin/bash param1=-c param2='cd ~/Documents/GitHub/job-seeker && python job_scraper.py' terminal=true")
        return

    try:
        with open(latest_file, 'r') as f:
            data = json.load(f)

        jobs = data.get('jobs', [])
        total_jobs = data.get('total_jobs', 0)
        scraped_at = data.get('scraped_at', '')
        time_ago = format_time_ago(scraped_at)

        # Menubar display
        if total_jobs == 0:
            print("💼 0 Jobs")
        elif total_jobs == 1:
            print("💼 1 Job")
        else:
            print(f"💼 {total_jobs} Jobs")

        print("---")

        # Dropdown menu
        print(f"Last updated: {time_ago}")
        print(f"Scraped at: {scraped_at[:16]}")
        print("---")

        if total_jobs == 0:
            print("No matching jobs found")
            print("Check your keywords.txt file")
        else:
            # Group jobs by company
            jobs_by_company = {}
            for job in jobs:
                company = job.get('company', 'Unknown')
                if company not in jobs_by_company:
                    jobs_by_company[company] = []
                jobs_by_company[company].append(job)

            # Display jobs grouped by company
            for company, company_jobs in jobs_by_company.items():
                print(f"🏢 {company} ({len(company_jobs)})")

                for job in company_jobs:
                    title = job.get('title', 'Unknown Title')
                    location = job.get('location', 'Unknown')
                    url = job.get('url', '')
                    posted = job.get('posted_date', '')

                    # Clean up title (remove extra whitespace)
                    title = ' '.join(title.split())

                    # Truncate long titles
                    if len(title) > 50:
                        title = title[:47] + "..."

                    # Job entry with clickable link
                    print(f"-- 📋 {title} | href={url}")
                    print(f"-- 📍 {location} | color=#666666")
                    if posted:
                        print(f"-- 📅 Posted: {posted} | color=#666666")
                    print("-----")

        print("---")
        print("🔄 Refresh Now | refresh=true")
        print("📁 Open Output Folder | bash=/usr/bin/open param1=/Users/arinleopold/Documents/GitHub/job-seeker/output terminal=false")
        print("⚙️ Edit Keywords | bash=/usr/bin/open param1=-e param2=/Users/arinleopold/Documents/GitHub/job-seeker/keywords.txt terminal=false")
        print("🌐 Edit Websites | bash=/usr/bin/open param1=-e param2=/Users/arinleopold/Documents/GitHub/job-seeker/scraped_websites.txt terminal=false")
        print("▶️ Run Scraper Now | bash=/bin/bash param1=-c param2='cd ~/Documents/GitHub/job-seeker && python job_scraper.py' terminal=true refresh=true")

    except json.JSONDecodeError as e:
        print("💼 Error")
        print("---")
        print(f"Failed to parse JSON: {e}")
    except Exception as e:
        print("💼 Error")
        print("---")
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
