#!/usr/bin/env python3
# <xbar.title>Job Seeker</xbar.title>
# <xbar.version>v2.0</xbar.version>
# <xbar.desc>Shows the latest matching jobs in the menu bar</xbar.desc>
# <xbar.dependencies>python3</xbar.dependencies>
"""SwiftBar plugin. Standard library only, so any python3 can run it."""

import json
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "output"
NEW_FOR = timedelta(days=2)
MAX_PER_MENU = 25
GRAY = "color=#808080"


def clean(text, limit=70):
    """SwiftBar treats '|' and line breaks as syntax, so keep them out of text."""
    text = " ".join(str(text).replace("|", "/").split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def time_ago(moment):
    minutes = int((datetime.now() - moment).total_seconds() // 60)
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{minutes}m ago"
    if minutes < 24 * 60:
        return f"{minutes // 60}h ago"
    return f"{minutes // (24 * 60)}d ago"


def is_new(job):
    first_seen = job.get("first_seen")
    return bool(first_seen) and datetime.now() - datetime.fromisoformat(first_seen) < NEW_FOR


def print_job(job):
    score = f"{job['score']}  " if "score" in job else ""
    print(f"-- {score}{clean(job.get('title', 'Unknown title'))} | href={job.get('url', '')}")
    details = [job.get("location"), job.get("salary"), job.get("posted_date")]
    print(f"-- {clean(', '.join(str(d) for d in details if d), 90)} | size=11 {GRAY}")


def print_menu(heading, jobs):
    print(f"{clean(heading)} ({len(jobs)})")
    for job in jobs[:MAX_PER_MENU]:
        print_job(job)
    if len(jobs) > MAX_PER_MENU:
        print(f"-- {len(jobs) - MAX_PER_MENU} more in the results folder | {GRAY}")


def print_results(data):
    jobs = data.get("jobs", [])
    new = [job for job in jobs if is_new(job)]
    title = f"{len(new)} new" if new else str(len(jobs))
    print(f"{title} | sfimage=briefcase")
    print("---")
    print(f"{len(jobs)} matching jobs, updated {time_ago(datetime.fromisoformat(data['scraped_at']))}")

    problems = [s for s in data.get("sources", []) if s.get("status") != "ok"]
    if problems:
        print(f"Websites needing attention: {len(problems)}")
        for source in problems:
            print(f"-- {clean(source['company'])}: {source['status']} | href={source['url']}")
    print("---")

    def with_company(group):
        return [{**job, "title": f"{job.get('company')}: {job.get('title')}"} for job in group]

    if any("score" in job for job in jobs):
        print_menu("Best Fit", with_company(jobs[:MAX_PER_MENU]))
    if new:
        print_menu("New", with_company(new))
    print("---")

    by_company = {}
    for job in jobs:
        by_company.setdefault(job.get("company", "Unknown"), []).append(job)
    for company, group in sorted(by_company.items()):
        print_menu(company, group)


def print_actions():
    print("---")
    print(f'Run Scraper Now | bash="{ROOT}/run_scraper.sh" terminal=true refresh=true')
    print("Refresh | refresh=true")
    print(f'Edit Keywords | bash=/usr/bin/open param1=-e param2="{ROOT}/keywords.txt" terminal=false')
    print(f'Edit Locations | bash=/usr/bin/open param1=-e param2="{ROOT}/locations.txt" terminal=false')
    print(f'Edit Websites | bash=/usr/bin/open param1=-e param2="{ROOT}/scraped_websites.txt" terminal=false')
    print(f'Open Results Folder | bash=/usr/bin/open param1="{OUTPUT_DIR}" terminal=false')


def main():
    files = sorted(OUTPUT_DIR.glob("jobs_*.json"), key=lambda path: path.stat().st_mtime)
    if not files:
        print("No jobs yet | sfimage=briefcase")
        print("---")
        print("Run the scraper to get started")
    else:
        try:
            data = json.loads(files[-1].read_text(encoding="utf-8"))
            print_results(data)
        except (OSError, ValueError, KeyError) as error:
            print("Error | sfimage=briefcase")
            print("---")
            print(f"Could not read {files[-1].name}: {clean(error)}")
    print_actions()


if __name__ == "__main__":
    main()
