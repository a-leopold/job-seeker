#!/bin/bash
# Run the scraper every day on a Mac.
# Usage: ./schedule.sh install [HOUR] | run | status | remove
set -e
cd "$(dirname "$0")"

LABEL=local.job-seeker
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG="$HOME/Library/Logs/job-seeker.log"
DOMAIN="gui/$(id -u)"

case "${1:-}" in
install)
    HOUR=${2:-9}
    if ! [[ "$HOUR" =~ ^([0-9]|1[0-9]|2[0-3])$ ]]; then
        echo "HOUR must be a number from 0 to 23" >&2
        exit 1
    fi
    mkdir -p "$(dirname "$PLIST")"
    rm -f "$PLIST"
    plutil -create xml1 "$PLIST"
    plutil -insert Label -string "$LABEL" "$PLIST"
    plutil -insert ProgramArguments -json '["/bin/bash"]' "$PLIST"
    plutil -insert ProgramArguments.1 -string "$PWD/run_scraper.sh" "$PLIST"
    plutil -insert ProgramArguments.2 -string "--new" "$PLIST"
    plutil -insert StartCalendarInterval -json "{\"Hour\": $HOUR, \"Minute\": 0}" "$PLIST"
    plutil -insert StandardOutPath -string "$LOG" "$PLIST"
    plutil -insert StandardErrorPath -string "$LOG" "$PLIST"
    launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    launchctl bootstrap "$DOMAIN" "$PLIST"
    echo "Scheduled every day at $HOUR:00. Log: $LOG"
    ;;
run)
    launchctl kickstart "$DOMAIN/$LABEL"
    echo "Started. Log: $LOG"
    ;;
status)
    launchctl print "$DOMAIN/$LABEL" 2>/dev/null | grep -E "^[[:space:]](state =|last exit code)|\"Hour\"" ||
        echo "Not scheduled"
    ;;
remove)
    launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    rm -f "$PLIST"
    echo "Schedule removed"
    ;;
*)
    echo "Usage: ./schedule.sh install [HOUR] | run | status | remove"
    exit 1
    ;;
esac
