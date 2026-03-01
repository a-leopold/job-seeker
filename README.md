# Job Seeker - Multi-Platform Job Board Scraper

A Python-based job scraper that automatically searches multiple job boards for positions matching your keywords. Supports Greenhouse, Lever, AshbyHQ, and generic job board platforms.

## Features

- **Multi-platform support**: Scrapes from Greenhouse, Lever, AshbyHQ, and generic job boards
- **Keyword filtering**: Filter jobs by keywords in the title (ANY match)
- **Detailed extraction**: Extracts title, company, location, salary (when available), description, and URL
- **JSON output**: Results saved in structured JSON format
- **Scheduled runs**: Can be configured to run daily automatically
- **Smart scraping**: Uses APIs when available, falls back to HTML scraping
- **🐳 Docker support**: Run in a container with automated scheduling
- **💻 Mac menubar widget**: Display results in your menubar with SwiftBar

## Quick Start: Docker + Mac Widget (Recommended)

The easiest way to use this tool is with Docker and the Mac menubar widget:

1. **Start the Docker scraper:**
   ```bash
   docker-compose up -d
   ```

2. **Install SwiftBar for the menubar widget:**
   ```bash
   brew install swiftbar
   ```

3. **Set up the widget:**
   ```bash
   chmod +x widget/job-scraper.5m.py
   ```
   Then point SwiftBar to the `widget/` folder.

4. **See jobs in your menubar!** 💼

👉 **Full guide:** See [DOCKER_AND_WIDGET_SETUP.md](DOCKER_AND_WIDGET_SETUP.md) for complete Docker and widget setup instructions.

## Installation (Manual Setup)

1. Clone the repository:
   ```bash
   cd /path/to/job-seeker
   ```

2. Create a virtual environment (recommended):
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Configuration

### 1. Add Job Board URLs

Edit `scraped_websites.txt` and add one URL per line:

```
https://boards.greenhouse.io/company1
https://jobs.lever.co/company2
https://jobs.ashbyhq.com/company3
```

**Finding Job Board URLs:**
- Go to a company's careers page
- Look for their jobs listing page
- Supported platforms include:
  - Greenhouse: `*.greenhouse.io`
  - Lever: `jobs.lever.co/*`
  - AshbyHQ: `jobs.ashbyhq.com/*`
  - Other generic job boards

### 2. Add Keywords

Edit `keywords.txt` and add one keyword per line:

```
Data Analyst
Business Analyst
Product Manager
Software Engineer
Marketing Manager
```

**How keyword matching works:**
- Matches if ANY keyword appears in the job title
- Case-insensitive matching
- Example: "Data" matches "Data Analyst", "Senior Data Engineer", etc.

## Usage

### Run Once

To run the scraper immediately:

```bash
python job_scraper.py
```

This will:
1. Read URLs from `src/scraped_websites.txt`
2. Scrape each job board
3. Filter results by keywords from `keywords.txt`
4. Save results to `jobs_YYYYMMDD_HHMMSS.json`

### Daily Scheduled Run

To run the scraper daily automatically:

```bash
python run_daily_scraper.py
```

For automated scheduling (cron, Task Scheduler), see [SCHEDULING.md](SCHEDULING.md) for detailed setup instructions.

## Output Format

Results are saved as JSON files with the following structure:

```json
{
  "scraped_at": "2026-02-28T09:00:00",
  "total_jobs": 15,
  "keywords_used": ["Data Analyst", "Product Manager"],
  "jobs": [
    {
      "title": "Senior Data Analyst",
      "company": "TechCorp",
      "location": "San Francisco, CA",
      "salary": "$120k - $150k",
      "description": "We are looking for...",
      "url": "https://boards.greenhouse.io/techcorp/jobs/123456",
      "posted_date": "2026-02-25T10:00:00",
      "platform": "Greenhouse"
    }
  ]
}
```

## Project Structure

```
job-seeker/
├── job_scraper.py                # Main scraper with all platform logic
├── run_daily_scraper.py          # Daily runner script for scheduling
├── keywords.txt                  # Your job title keywords
├── scraped_websites.txt          # URLs to scrape
├── requirements.txt              # Python dependencies
├── Dockerfile                    # Docker image definition
├── docker-compose.yml            # Docker orchestration
├── docker-entrypoint.sh          # Container startup script
├── output/                       # JSON results directory
│   └── jobs_*.json              # Generated job data
├── widget/
│   └── job-scraper.5m.py        # Mac menubar widget (SwiftBar)
├── README.md                    # This file
├── SCHEDULING.md                # Scheduling setup guide (cron/Task Scheduler)
└── DOCKER_AND_WIDGET_SETUP.md   # Docker + widget setup guide
```

## Supported Platforms

### Greenhouse
- API-based scraping when available
- Extracts: title, company, location, description, URL
- Example: `https://boards.greenhouse.io/company`

### Lever
- API-based scraping when available
- Extracts: title, company, location, salary (if provided), description, URL
- Example: `https://jobs.lever.co/company`

### AshbyHQ
- API-based scraping when available
- Extracts: title, company, location, compensation, description, URL
- Example: `https://jobs.ashbyhq.com/company`

### Generic
- HTML scraping for unknown platforms
- Extracts: title, company, URL
- Works with most career pages

## Troubleshooting

### No jobs found?
1. Check that URLs in `src/scraped_websites.txt` are valid
2. Verify keywords in `keywords.txt` are correct
3. Try running without keywords (empty file) to see all jobs
4. Check if the job board requires authentication

### Scraping errors?
1. Some sites may have rate limiting - the scraper includes delays
2. Some sites may block automated access - use responsibly
3. Check error messages in the console output

### Want to scrape a specific company?
1. Go to their careers page
2. Find the jobs listing URL
3. Add it to `src/scraped_websites.txt`
4. Run the scraper

## Best Practices

1. **Be respectful**: The scraper includes delays between requests. Don't increase frequency.
2. **Keep URLs updated**: Remove old/invalid URLs from your list
3. **Refine keywords**: Start broad, then narrow down based on results
4. **Check regularly**: Run daily to catch new postings early
5. **Review manually**: Always review the actual job posting before applying

## Future Enhancements

Potential features to add:
- Email notifications with daily summaries
- Duplicate detection across platforms
- Track which jobs you've already seen
- Export to CSV/Excel format
- Web UI for managing URLs and keywords
- Integration with job application tracking

## License

This is a personal project for job searching. Use responsibly and in accordance with each website's terms of service.

## Contributing

This is a personal tool, but feel free to fork and customize for your needs!

## Questions?

Check the [SCHEDULING.md](SCHEDULING.md) file for detailed scheduling setup, or review the code comments in `job_scraper.py` for implementation details.
