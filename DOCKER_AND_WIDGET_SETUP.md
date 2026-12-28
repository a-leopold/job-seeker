# Run it in Docker

Docker is optional. It is useful on a machine that is always on. On a laptop,
`./run_scraper.sh` with a [schedule](SCHEDULING.md) is simpler.

```bash
TZ=America/Denver docker compose up -d --build
```

This scrapes once, then every day at 9 AM in the time zone you give (UTC if you leave
it out). To avoid typing the time zone each time, put `TZ=America/Denver` in a file
named `.env`. Results appear in `output/`, where the [widget](WIDGET_EXAMPLE.md) finds them.

| Command | What it does |
| --- | --- |
| `docker compose logs -f` | Show the output of each run |
| `docker compose exec job-scraper python job_scraper.py` | Scrape now |
| `docker compose restart` | Restart, which also scrapes |
| `docker compose down` | Stop |

To change the schedule, edit `CRON_SCHEDULE` in `docker-compose.yml` and run
`docker compose up -d`.

If an edited text file does not seem to take effect, run `docker compose restart`.
Some editors replace the file, which breaks the link to the container.

To rank jobs in Docker, create `profile.txt` and add this line under `volumes` in
`docker-compose.yml`: `- ./profile.txt:/app/profile.txt:ro`
