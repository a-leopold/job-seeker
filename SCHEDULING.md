# Run it every day

Use one of these. In each, replace `/path/to/job-seeker` with the real location.

## Mac

```bash
./schedule.sh install       # every day at 9 AM
./schedule.sh install 7     # every day at 7 AM
./schedule.sh run           # run it now
./schedule.sh status
./schedule.sh remove
```

If the Mac is asleep at that time, the scrape runs when it wakes. Output goes to
`~/Library/Logs/job-seeker.log`. If the log says "Operation not permitted", macOS is
blocking access to the Documents folder: open System Settings > Privacy & Security >
Full Disk Access and add `/bin/bash`, or move the project out of Documents.

## Linux: cron

Run `crontab -e` and add this line to scrape at 9 AM every day:

```
0 9 * * * /path/to/job-seeker/run_scraper.sh --new >> /path/to/job-seeker/output/cron.log 2>&1
```

Run the script by hand once first, so that the `output` folder exists.

The computer must be on at that time.

Other times: `0 8,20 * * *` is 8 AM and 8 PM, and `0 9 * * 1-5` is weekdays at 9 AM.

## Windows: Task Scheduler

Create a basic task with a daily trigger and the action "Start a program":

- Program: `C:\path\to\job-seeker\.venv\Scripts\python.exe`
- Arguments: `job_scraper.py --new`
- Start in: `C:\path\to\job-seeker`

## Docker

The container has its own schedule. See [DOCKER_AND_WIDGET_SETUP.md](DOCKER_AND_WIDGET_SETUP.md).
