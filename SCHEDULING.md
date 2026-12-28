# Run it every day

Use one of these. In each, replace `/path/to/job-seeker` with the real location.

## Mac or Linux: cron

Run `crontab -e` and add this line to scrape at 9 AM every day:

```
0 9 * * * /path/to/job-seeker/run_scraper.sh --new >> /path/to/job-seeker/output/cron.log 2>&1
```

Run the script by hand once first, so that the `output` folder exists.

- The computer must be awake at that time.
- On a Mac, if the project is in Documents, Desktop or Downloads, cron also needs access:
  System Settings > Privacy & Security > Full Disk Access, then add `/usr/sbin/cron`.

Other times: `0 8,20 * * *` is 8 AM and 8 PM, and `0 9 * * 1-5` is weekdays at 9 AM.

## Windows: Task Scheduler

Create a basic task with a daily trigger and the action "Start a program":

- Program: `C:\path\to\job-seeker\.venv\Scripts\python.exe`
- Arguments: `job_scraper.py --new`
- Start in: `C:\path\to\job-seeker`

## Docker

The container has its own schedule. See [DOCKER_AND_WIDGET_SETUP.md](DOCKER_AND_WIDGET_SETUP.md).
