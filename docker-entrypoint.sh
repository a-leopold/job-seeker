#!/bin/bash
set -e

CRON_SCHEDULE=${CRON_SCHEDULE:-"0 9 * * *"}
RUN_ON_START=${RUN_ON_START:-yes}
TZ=${TZ:-UTC}

# cron reads the system time zone, not the TZ variable
ln -sf "/usr/share/zoneinfo/$TZ" /etc/localtime

# Send output to the container's own log so "docker compose logs" shows it
echo "$CRON_SCHEDULE cd /app && /usr/local/bin/python job_scraper.py --new > /proc/1/fd/1 2>&1" | crontab -
echo "Scheduled: $CRON_SCHEDULE ($TZ)"

if [ "$RUN_ON_START" = "yes" ]; then
    # A failed scrape must not stop the container, or Docker restarts it forever
    python job_scraper.py --new || echo "Initial scrape failed; the schedule is still active"
fi

exec cron -f
