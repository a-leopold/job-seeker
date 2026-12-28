# Job Seeker

Checks the job boards of companies you care about, keeps the postings that match
your keywords, and tells you which ones are new. Results are saved as JSON and can
be shown in the Mac menu bar.

## Quick start

You need Python 3.9 or newer.

```bash
git clone https://github.com/a-leopold/job-seeker.git
cd job-seeker
./run_scraper.sh
```

The first run sets up its own Python environment. After that:

| Command | What it does |
| --- | --- |
| `./run_scraper.sh` | Scrape, save, and print every match |
| `./run_scraper.sh --new` | Print only jobs you have not seen before |
| `./run_scraper.sh --top 20` | Print only the first 20 |
| `./run_scraper.sh --check` | Test every website without saving anything |

On Windows, create a virtual environment, run `pip install -r requirements.txt`,
then use `python job_scraper.py` with the same options.

## Choose what to look for

These files take one entry per line. Lines starting with `#` are ignored.

**`scraped_websites.txt`** lists where to look, as `URL` or `Company Name | URL`:

```
Strava | https://jobs.ashbyhq.com/strava
```

**`keywords.txt`** lists job title keywords. A job is kept if any of them is in its title:

- `GIS` matches the whole word, so not "Logistics"
- `Analy*` matches Analyst and Analytics
- `-Intern` drops any title containing Intern
- `!clearance` drops jobs whose posting requires a security clearance. Jobs that only
  prefer one are kept, and so are Public Trust and citizenship requirements

**`locations.txt`** is optional and uses the same rules on the job's location. Jobs
with no stated location, or only "3 Locations", are always kept. The line `!usa` keeps only
jobs in the United States, plus those that say "Remote" without naming a country.

**`profile.txt`** is optional and ranks jobs from 0 to 100 by how well they fit you. Copy
`profile.example.txt` to `profile.txt` and list your target titles and skills with weights.
Git ignores the file, so it stays on your computer.

## Supported job boards

| Board | URL to use |
| --- | --- |
| Greenhouse | `https://boards.greenhouse.io/company` |
| Lever | `https://jobs.lever.co/company` |
| Ashby | `https://jobs.ashbyhq.com/company` |
| Workday | `https://company.wd1.myworkdayjobs.com/SiteName` |
| iCIMS | `https://careers-company.icims.com/jobs/search` |
| Other careers pages | Any URL; results vary |

To find the right URL, open a job on the company's careers page and look at where the
Apply button goes. For other pages, the scraper looks for a link to one of these boards,
then for links that look like job postings. It cannot read pages that build their list
in the browser.

Workday boards can be very large, so only the 100 most relevant results per keyword are
read. The run says so when that limit is reached.

When a list has no descriptions, the scraper opens each matching job once and remembers
it in `output/details.json`, so the first run is slower than later ones.

## Results

Each run writes `output/jobs_<date>_<time>.json`, and the latest 30 are kept:

```json
{
  "scraped_at": "2026-12-27T09:00:00",
  "total_jobs": 1,
  "new_jobs": 1,
  "keywords_used": ["Analyst"],
  "sources": [
    {"company": "Strava", "url": "https://jobs.ashbyhq.com/strava", "status": "ok", "found": 30, "matched": 1}
  ],
  "jobs": [
    {
      "title": "Senior Product Analyst",
      "company": "Strava",
      "location": "Strava SF",
      "salary": "$176K - $187K",
      "description": "...",
      "url": "https://jobs.ashbyhq.com/...",
      "posted_date": "2026-12-15",
      "platform": "Ashby",
      "first_seen": "2026-12-27T09:00:00",
      "score": 70,
      "matched_skills": ["Python", "SQL"]
    }
  ]
}
```

`output/seen.json` remembers which jobs you have seen. Delete it to start over.

## Troubleshooting

- **FAILED or EMPTY next to a website:** the company probably moved its job board.
  Find the new URL as described above.
- **Too many results:** add `-term` lines to `keywords.txt`, or use `locations.txt`.
- **Too few results:** remove keywords. With none, every job is kept.

## More

- [Menu bar widget](WIDGET_EXAMPLE.md)
- [Run it every day](SCHEDULING.md)
- [Run it in Docker](DOCKER_AND_WIDGET_SETUP.md)

To run the tests: `pip install pytest`, then `python -m pytest`.

This is a personal project. Follow each website's terms of service.
