# Menu bar widget

Shows your matching jobs in the Mac menu bar, using [SwiftBar](https://github.com/swiftbar/SwiftBar).

## Set up

1. Install SwiftBar: `brew install swiftbar`
2. Open it and choose this project's `widget` folder as the plugin folder.
3. Run `./run_scraper.sh` once so there is something to show.

Keep other files out of `widget/`, because SwiftBar tries to run everything in it.

## What it shows

The menu bar shows the number of jobs first seen in the last two days, or the total if
none are new. The menu looks like this:

```
12 matching jobs, updated 5m ago
Websites needing attention: 1
---
Best Fit (12)
New (3)
---
AllTrails (4)
Strava (4)
...
---
Run Scraper Now
Refresh
Edit Keywords
Edit Locations
Edit Websites
Open Results Folder
```

Each company opens a list of up to 25 jobs. Click one to open the posting.
Best Fit and the scores appear only if you have a `profile.txt`; see the [README](README.md).

## Change how often it refreshes

The `5m` in `job-scraper.5m.py` means every five minutes. Rename the file to change it,
for example `job-scraper.1h.py`. This rereads saved results; it does not scrape.
To scrape automatically, see [SCHEDULING.md](SCHEDULING.md).
