#!/bin/bash
set -e

echo "Job Scraper Docker Container Starting..."
echo "=========================================="

# Default cron schedule (9 AM daily)
CRON_SCHEDULE=${CRON_SCHEDULE:-"0 9 * * *"}
RUN_ON_START=${RUN_ON_START:-"yes"}

echo "Cron schedule: $CRON_SCHEDULE"
echo "Run on start: $RUN_ON_START"

# Create cron job
echo "$CRON_SCHEDULE cd /app && /usr/local/bin/python /app/run_daily_scraper.py >> /var/log/cron.log 2>&1" > /etc/cron.d/job-scraper

# Give execution rights on the cron job
chmod 0644 /etc/cron.d/job-scraper

# Apply cron job
crontab /etc/cron.d/job-scraper

# Create log file
touch /var/log/cron.log

echo "Cron job installed successfully"
echo "=========================================="

# Run immediately if requested
if [ "$RUN_ON_START" = "yes" ]; then
    echo "Running initial scrape..."
    cd /app
    python run_daily_scraper.py
    echo "Initial scrape completed"
    echo "=========================================="
fi

# Start cron in foreground
echo "Starting cron daemon..."
echo "Container is ready. Scraper will run according to schedule: $CRON_SCHEDULE"
echo "Logs will be available in /var/log/cron.log"
echo "=========================================="

# Start cron and tail logs
cron && tail -f /var/log/cron.log
