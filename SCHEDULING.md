# Scheduling the Job Scraper

This guide explains how to set up the job scraper to run automatically once per day.

## Prerequisites

1. Ensure you have Python installed and dependencies installed:
   ```bash
   pip install -r requirements.txt
   ```

2. Make sure your configuration files are set up:
   - `src/scraped_websites.txt` - Contains URLs to scrape (one per line)
   - `keywords.txt` - Contains keywords for filtering job titles (one per line)

## Option 1: macOS/Linux (cron)

### Setup Instructions

1. Open your terminal and edit your crontab:
   ```bash
   crontab -e
   ```

2. Add the following line to run the scraper daily at 9 AM:
   ```cron
   0 9 * * * cd /Users/arinleopold/Documents/GitHub/job-seeker && /Users/arinleopold/Documents/GitHub/job-seeker/.venv/bin/python run_daily_scraper.py >> logs/scraper.log 2>&1
   ```

   **Important:** Replace the paths above with your actual paths:
   - `/Users/arinleopold/Documents/GitHub/job-seeker` - your project directory
   - `/Users/arinleopold/Documents/GitHub/job-seeker/.venv/bin/python` - your Python interpreter path

3. Create a logs directory to store output:
   ```bash
   mkdir -p logs
   ```

4. Save and exit the crontab editor (in vim: press `Esc`, then type `:wq` and press Enter)

### Verify Cron Job

To verify your cron job is set up:
```bash
crontab -l
```

### Cron Schedule Examples

- Daily at 9 AM: `0 9 * * *`
- Daily at 6 PM: `0 18 * * *`
- Every 12 hours: `0 */12 * * *`
- Every weekday at 9 AM: `0 9 * * 1-5`

### View Logs

To check the scraper output:
```bash
tail -f logs/scraper.log
```

## Option 2: Windows (Task Scheduler)

### Setup Instructions

1. Open Task Scheduler (search for "Task Scheduler" in Start menu)

2. Click "Create Basic Task" in the right panel

3. Follow the wizard:
   - **Name:** Daily Job Scraper
   - **Description:** Scrapes job boards daily for matching positions
   - **Trigger:** Daily
   - **Time:** Set your preferred time (e.g., 9:00 AM)
   - **Action:** Start a program

4. Configure the action:
   - **Program/script:**
     ```
     C:\Users\YourUsername\Documents\GitHub\job-seeker\.venv\Scripts\python.exe
     ```
   - **Add arguments:**
     ```
     run_daily_scraper.py
     ```
   - **Start in:**
     ```
     C:\Users\YourUsername\Documents\GitHub\job-seeker
     ```

5. Check "Open the Properties dialog" and click Finish

6. In Properties, under "General" tab:
   - Check "Run whether user is logged on or not"
   - Check "Run with highest privileges"

7. Click OK and enter your Windows password if prompted

### Verify Task

Right-click your task and select "Run" to test it immediately.

## Option 3: Python Scheduler (Cross-platform)

If you prefer a Python-based solution that works on all platforms:

### Create a scheduler script:

```python
# scheduler_service.py
import schedule
import time
from run_daily_scraper import run_daily_scrape

# Schedule the job to run daily at 9 AM
schedule.every().day.at("09:00").do(run_daily_scrape)

print("Job scraper scheduler started...")
print("Will run daily at 9:00 AM")
print("Press Ctrl+C to stop")

while True:
    schedule.run_pending()
    time.sleep(60)  # Check every minute
```

### Install the schedule package:
```bash
pip install schedule
```

### Run the scheduler:
```bash
python scheduler_service.py
```

**Note:** This requires keeping the Python process running. For production use, consider running this as a system service or using cron/Task Scheduler instead.

## Testing Your Setup

Before scheduling, test the scraper manually:

```bash
python run_daily_scraper.py
```

This will run the scraper immediately and show you any errors.

## Output Files

The scraper creates JSON files named with the date:
- `jobs_20260228.json` - Jobs found on Feb 28, 2026
- `jobs_20260301.json` - Jobs found on Mar 1, 2026
- etc.

Each file contains:
- Timestamp of when it was scraped
- Keywords used for filtering
- Total number of jobs
- Detailed job information (title, company, location, salary, URL, etc.)

## Troubleshooting

### Cron job not running?

1. Check cron service is running:
   ```bash
   sudo service cron status  # Linux
   launchctl list | grep cron  # macOS
   ```

2. Check system logs:
   ```bash
   grep CRON /var/log/syslog  # Linux
   log show --predicate 'process == "cron"' --last 1h  # macOS
   ```

3. Make sure paths are absolute (not relative)

4. Verify Python interpreter path:
   ```bash
   which python
   ```

### No results found?

1. Check that `src/scraped_websites.txt` has valid URLs
2. Verify `keywords.txt` has keywords (or it will return all jobs)
3. Run manually to see detailed error messages:
   ```bash
   python job_scraper.py
   ```

### Permission errors?

Make sure the script has execute permissions:
```bash
chmod +x run_daily_scraper.py
```

## Email Notifications (Optional)

To receive email notifications with results, you can modify `run_daily_scraper.py` to send emails using Python's `smtplib` or a service like SendGrid.

Would you like help setting up email notifications?
