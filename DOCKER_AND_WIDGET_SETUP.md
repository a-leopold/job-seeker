# Docker + Mac Widget Setup Guide

This guide will help you run the job scraper in Docker and display results in a Mac menubar widget.

## Table of Contents
1. [Docker Setup](#docker-setup)
2. [Mac Widget Setup](#mac-widget-setup)
3. [Usage & Configuration](#usage--configuration)
4. [Troubleshooting](#troubleshooting)

---

## Docker Setup

### Prerequisites

1. Install Docker Desktop for Mac:
   ```bash
   # Download from: https://www.docker.com/products/docker-desktop
   # Or install via Homebrew:
   brew install --cask docker
   ```

2. Verify Docker is installed:
   ```bash
   docker --version
   docker-compose --version
   ```

### Quick Start with Docker

1. **Build and start the container:**
   ```bash
   cd /Users/arinleopold/Documents/GitHub/job-seeker
   docker-compose up -d
   ```

   This will:
   - Build the Docker image
   - Start the container in the background
   - Run the scraper immediately
   - Set up a cron job to run daily at 9 AM

2. **View logs:**
   ```bash
   docker-compose logs -f
   ```

3. **Check the output:**
   ```bash
   ls -lh output/
   ```

### Docker Configuration

Edit `docker-compose.yml` to customize:

```yaml
environment:
  # Change the schedule (cron format)
  - CRON_SCHEDULE=0 9 * * *    # Daily at 9 AM
  # - CRON_SCHEDULE=0 */6 * * * # Every 6 hours
  # - CRON_SCHEDULE=0 8,20 * * * # 8 AM and 8 PM daily

  # Run immediately when container starts
  - RUN_ON_START=yes
```

**Cron Schedule Format:**
```
* * * * *
│ │ │ │ │
│ │ │ │ └─ Day of week (0-7, Sunday=0 or 7)
│ │ │ └─── Month (1-12)
│ │ └───── Day of month (1-31)
│ └─────── Hour (0-23)
└───────── Minute (0-59)
```

**Examples:**
- `0 9 * * *` - Daily at 9:00 AM
- `0 */6 * * *` - Every 6 hours
- `0 8,20 * * *` - 8 AM and 8 PM every day
- `0 9 * * 1-5` - 9 AM on weekdays only

### Docker Commands

```bash
# Start the container
docker-compose up -d

# Stop the container
docker-compose down

# Rebuild after code changes
docker-compose up -d --build

# View logs
docker-compose logs -f

# Run scraper manually (without waiting for schedule)
docker-compose exec job-scraper python run_daily_scraper.py

# Access container shell
docker-compose exec job-scraper /bin/bash

# Restart the container
docker-compose restart
```

### Updating Keywords or Websites

When you update `keywords.txt` or `scraped_websites.txt`, you don't need to rebuild:

```bash
# Just restart the container to pick up changes
docker-compose restart
```

The files are mounted as volumes, so changes are immediately available.

---

## Mac Widget Setup

We'll use **SwiftBar** (formerly BitBar) to display job results in your Mac menubar.

### Option 1: SwiftBar (Recommended)

**What is SwiftBar?**
SwiftBar lets you put the output of any script in your macOS menu bar. Perfect for displaying job data!

#### Installation

1. **Install SwiftBar:**
   ```bash
   brew install swiftbar
   ```

   Or download from: https://github.com/swiftbar/SwiftBar/releases

2. **Launch SwiftBar:**
   - Open SwiftBar from Applications
   - It will ask you to select a plugin folder
   - Choose: `/Users/arinleopold/Documents/GitHub/job-seeker/widget`

3. **Make the widget script executable:**
   ```bash
   chmod +x ~/Documents/GitHub/job-seeker/widget/job-scraper.5m.py
   ```

4. **Refresh SwiftBar:**
   - Click the SwiftBar icon in your menubar
   - Select "Refresh All"

5. **You should now see:** 💼 X Jobs in your menubar!

#### Widget Features

The widget displays:
- **Menubar:** Number of matching jobs (e.g., "💼 4 Jobs")
- **Dropdown menu:**
  - Last update time
  - Jobs grouped by company
  - Clickable links to job postings
  - Location and posted date for each job
  - Quick actions: refresh, open files, run scraper

**Widget refreshes every 5 minutes** (indicated by `.5m.` in filename)

To change refresh interval, rename the file:
- `job-scraper.1m.py` - Every 1 minute
- `job-scraper.5m.py` - Every 5 minutes
- `job-scraper.30m.py` - Every 30 minutes
- `job-scraper.1h.py` - Every 1 hour

### Option 2: Übersicht (Alternative)

If you want a desktop widget instead of menubar:

1. Install Übersicht: `brew install --cask ubersicht`
2. Create a widget using the same JSON reading logic
3. Style it with HTML/CSS

### Option 3: Native macOS Widget (macOS 14+)

For macOS Sonoma and later, you can create a native widget, but it requires Swift/Xcode development.

---

## Usage & Configuration

### Complete Workflow

1. **Docker scrapes jobs automatically:**
   - Container runs on schedule (default: 9 AM daily)
   - Saves results to `output/jobs_YYYYMMDD_HHMMSS.json`

2. **Widget displays results:**
   - Reads latest JSON file from `output/`
   - Updates every 5 minutes
   - Shows job count in menubar
   - Dropdown shows full job details with clickable links

3. **You click on jobs you're interested in:**
   - Click any job in the widget to open the application page

### File Structure

```
job-seeker/
├── Dockerfile                      # Docker image definition
├── docker-compose.yml              # Docker orchestration
├── docker-entrypoint.sh            # Container startup script
├── job_scraper.py                  # Main scraper
├── run_daily_scraper.py           # Daily runner
├── keywords.txt                    # Your keywords
├── scraped_websites.txt           # URLs to scrape
├── output/                         # JSON results (shared with Docker)
│   └── jobs_20260228_203412.json
└── widget/
    └── job-scraper.5m.py          # SwiftBar widget script
```

### Customization

**Change what jobs to scrape:**
```bash
# Edit keywords
nano keywords.txt

# Edit websites
nano scraped_websites.txt

# Restart Docker to apply changes
docker-compose restart
```

**Change scraping schedule:**
```bash
# Edit docker-compose.yml
nano docker-compose.yml

# Update CRON_SCHEDULE environment variable
# Then restart:
docker-compose restart
```

**Change widget refresh rate:**
```bash
# Rename the widget file
cd widget/
mv job-scraper.5m.py job-scraper.1h.py  # Change to 1 hour

# Refresh SwiftBar
```

---

## Troubleshooting

### Docker Issues

**Container won't start:**
```bash
# Check logs
docker-compose logs

# Rebuild from scratch
docker-compose down
docker-compose build --no-cache
docker-compose up -d
```

**No output files:**
```bash
# Check if scraper is running
docker-compose exec job-scraper ps aux | grep python

# Run manually
docker-compose exec job-scraper python run_daily_scraper.py

# Check output directory permissions
ls -la output/
```

**Scraper errors:**
```bash
# View detailed logs
docker-compose logs -f job-scraper

# Check if websites are accessible
docker-compose exec job-scraper curl -I https://jobs.ashbyhq.com/strava
```

### Widget Issues

**Widget not showing in menubar:**
- Make sure SwiftBar is running
- Check that the script is executable: `chmod +x widget/job-scraper.5m.py`
- Verify the plugin folder path in SwiftBar preferences
- Click SwiftBar icon → "Refresh All"

**Widget shows "No Jobs":**
- Check if output files exist: `ls -la output/`
- Run scraper manually: `python job_scraper.py`
- Verify the OUTPUT_DIR path in the widget script matches your setup

**Widget shows error:**
- Check SwiftBar logs: SwiftBar icon → "Open Plugin Folder"
- Make sure Python 3 is in your PATH: `which python3`
- Test the script directly: `python3 widget/job-scraper.5m.py`

**Jobs not clickable:**
- Make sure URLs in your JSON are valid
- Check that jobs have the 'url' field populated

### Performance Issues

**Container using too much CPU/memory:**
```bash
# Check resource usage
docker stats job-scraper

# Reduce scraping frequency in docker-compose.yml
# Change CRON_SCHEDULE to less frequent runs
```

**Widget slow to update:**
- Increase refresh interval (rename to `.1h.py` instead of `.5m.py`)
- Optimize JSON parsing in widget script

---

## Advanced Configuration

### Running Multiple Scrapers

You can run multiple instances with different configs:

```bash
# Create separate folders
mkdir job-seeker-tech job-seeker-marketing

# Copy configs
cp -r job-seeker/* job-seeker-tech/
cp -r job-seeker/* job-seeker-marketing/

# Edit keywords.txt in each folder
# Update docker-compose.yml with different container names
# Start both containers
```

### Email Notifications

Add email notifications when new jobs are found:

```python
# Add to job_scraper.py
import smtplib
from email.message import EmailMessage

def send_email_notification(jobs):
    msg = EmailMessage()
    msg['Subject'] = f'New Jobs Found: {len(jobs)}'
    msg['From'] = 'your-email@gmail.com'
    msg['To'] = 'your-email@gmail.com'

    # Create email body
    body = "New jobs found:\n\n"
    for job in jobs:
        body += f"- {job['title']} at {job['company']}\n"
        body += f"  {job['url']}\n\n"

    msg.set_content(body)

    # Send via Gmail (requires app password)
    with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
        smtp.login('your-email@gmail.com', 'your-app-password')
        smtp.send_message(msg)
```

### Integrate with Notion/Airtable

Export results to Notion or Airtable for better tracking:

```python
# Install: pip install notion-client
from notion_client import Client

notion = Client(auth="your-secret-token")

for job in jobs:
    notion.pages.create(
        parent={"database_id": "your-database-id"},
        properties={
            "Title": {"title": [{"text": {"content": job['title']}}]},
            "Company": {"rich_text": [{"text": {"content": job['company']}}]},
            "URL": {"url": job['url']}
        }
    )
```

---

## Summary

**To get started:**

1. Run Docker: `docker-compose up -d`
2. Install SwiftBar: `brew install swiftbar`
3. Point SwiftBar to the `widget/` folder
4. Make widget executable: `chmod +x widget/job-scraper.5m.py`
5. Enjoy automated job tracking in your menubar! 💼

**Daily workflow:**
- Docker scrapes automatically (9 AM default)
- Widget updates every 5 minutes
- Click jobs in menubar to apply
- Update keywords/websites as needed

Questions? Check the main [README.md](README.md) or [SCHEDULING.md](SCHEDULING.md) for more details.
