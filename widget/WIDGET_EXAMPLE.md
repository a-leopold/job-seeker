# Mac Widget Example

This is what the job scraper widget looks like in your Mac menubar:

## Menubar Display

```
💼 4 Jobs
```

When you have jobs matching your keywords, the number appears in your menubar.

## Dropdown Menu

Click on "💼 4 Jobs" to see the dropdown:

```
Last updated: 5m ago
Scraped at: 2026-02-28T20:34

---

🏢 Strava (4)
-- 📋 Senior Business Analyst
-- 📍 Strava SF
-- 📅 Posted: 2026-02-27
-----
-- 📋 Senior Product Manager II
-- 📍 Strava Berlin
-- 📅 Posted: 2025-12-09
-----
-- 📋 Senior Product Manager I, Map Platform
-- 📍 Strava Berlin
-- 📅 Posted: 2026-01-23
-----
-- 📋 Senior Technical Product Manager, Identity Management
-- 📍 Strava SF
-- 📅 Posted: 2026-01-05

---

🔄 Refresh Now
📁 Open Output Folder
⚙️ Edit Keywords
🌐 Edit Websites
▶️ Run Scraper Now
```

## Features

- **Clickable job titles** - Opens the job posting in your browser
- **Auto-refresh** - Updates every 5 minutes (configurable)
- **Quick actions** - Run scraper, edit config, view results
- **Visual indicators** - Icons for company, location, date
- **Grouped by company** - Easy to see which companies have openings

## Customization

### Change Refresh Rate

Rename the file to change how often it updates:

- `job-scraper.1m.py` - Every 1 minute (very frequent)
- `job-scraper.5m.py` - Every 5 minutes (default)
- `job-scraper.15m.py` - Every 15 minutes
- `job-scraper.30m.py` - Every 30 minutes
- `job-scraper.1h.py` - Every 1 hour
- `job-scraper.3h.py` - Every 3 hours

### Icons

You can customize the icons in the script:
- 💼 - Jobs icon
- 🏢 - Company icon
- 📋 - Job title icon
- 📍 - Location icon
- 📅 - Date icon
- 🔄 - Refresh icon
- ⚙️ - Settings icon

### Colors

SwiftBar supports text colors with `| color=#RRGGBB` syntax:
- `| color=#666666` - Gray text for secondary info
- `| color=#FF0000` - Red for errors
- `| color=#00AA00` - Green for success

## Screenshots

When running, you'll see:

1. **Menubar**: Clean, minimal display showing job count
2. **Dropdown**: Full details with all jobs, locations, dates
3. **Click-through**: One click to open any job posting
4. **Actions**: Quick buttons to manage your scraper

## Tips

- Keep the widget refresh rate reasonable (5-15 minutes) to avoid excessive CPU usage
- The widget reads the latest JSON file from `output/`
- If no jobs match, it will show "💼 0 Jobs"
- Click "Run Scraper Now" to manually trigger a scrape
- Use "Edit Keywords" to quickly update what jobs you're looking for

## Troubleshooting

**Widget shows "No Jobs":**
- Make sure the scraper has run at least once
- Check that `output/` directory has JSON files
- Verify the path in the widget script matches your setup

**Widget not updating:**
- Check SwiftBar is running
- Click "Refresh All" in SwiftBar menu
- Verify the script is executable: `ls -l widget/job-scraper.5m.py`

**Jobs not clickable:**
- Ensure URLs are valid in your JSON
- Check the `href=` syntax in the script output
