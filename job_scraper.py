"""Collect job postings from company job boards and keep the ones that match your keywords.

Edit scraped_websites.txt, keywords.txt and (optionally) locations.txt, then run:

    python job_scraper.py            scrape, save to output/, print the matches
    python job_scraper.py --new      same, but print only jobs not seen before
    python job_scraper.py --check    test every website without saving anything
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parent
URLS_FILE = ROOT / "scraped_websites.txt"
KEYWORDS_FILE = ROOT / "keywords.txt"
LOCATIONS_FILE = ROOT / "locations.txt"
OUTPUT_DIR = ROOT / "output"

TIMEOUT = 30
RESULT_FILES_TO_KEEP = 30
WORKDAY_PAGE_SIZE = 20  # Workday rejects anything larger
WORKDAY_MAX_PAGES = 5  # per keyword; results come back most relevant first
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


# --- Configuration files ---------------------------------------------------


def read_lines(path: Path) -> list[str]:
    """Return the non-empty, non-comment lines of a config file."""
    lines = (line.strip() for line in path.read_text(encoding="utf-8").splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def load_sites(path: Path) -> list[tuple[str | None, str]]:
    """Read 'URL' or 'Company Name | URL' lines, dropping repeated URLs."""
    sites: dict[str, str | None] = {}
    for line in read_lines(path):
        name, separator, url = line.rpartition("|")
        sites.setdefault(url.strip(), name.strip() if separator else None)
    return [(name or None, url) for url, name in sites.items()]


class Keywords:
    """Whole-word matching. '-term' excludes, 'term*' matches a prefix."""

    def __init__(self, lines: list[str]):
        self.include = [line for line in lines if not line.startswith("-")]
        self.exclude = [line[1:].strip() for line in lines if line.startswith("-")]
        self._include = [self._compile(term) for term in self.include]
        self._exclude = [self._compile(term) for term in self.exclude if term]

    @staticmethod
    def _compile(term: str) -> re.Pattern:
        # Whole words matter: as a substring, "GIS" also matches "Registration".
        ending = r"\w*" if term.endswith("*") else r"s?"
        return re.compile(rf"(?<!\w){re.escape(term.rstrip('*'))}{ending}(?!\w)", re.I)

    def matches(self, text: str) -> bool:
        if any(pattern.search(text) for pattern in self._exclude):
            return False
        return not self._include or any(p.search(text) for p in self._include)

    def search_terms(self) -> list[str]:
        """Terms for server-side search, minus those a broader term covers."""
        terms = [term.rstrip("*") for term in self.include]
        return [
            term
            for term in terms
            if not any(
                other.lower() != term.lower() and other.lower() in term.lower().split()
                for other in terms
            )
        ] or [""]


# --- Helpers ---------------------------------------------------------------


def make_session() -> requests.Session:
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    retry = Retry(
        total=2,
        backoff_factor=1,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET", "POST"),
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def get(session: requests.Session, url: str) -> requests.Response:
    response = session.get(url, timeout=TIMEOUT)
    response.raise_for_status()
    return response


def plain_text(markup: str | None) -> str:
    if not markup:
        return ""
    # Greenhouse escapes its HTML, so unescape before stripping the tags.
    text = BeautifulSoup(html.unescape(markup), "html.parser").get_text(" ")
    return " ".join(text.split())


def make_job(title, company, url, platform, location=None, salary=None,
             description="", posted_date=None) -> dict:
    return {
        "title": " ".join((title or "Unknown title").split()),
        "company": company,
        "location": location or "Not specified",
        "salary": salary or None,
        "description": description or "",
        "url": url,
        "posted_date": posted_date[:10] if posted_date else None,
        "platform": platform,
    }


def first_path_part(url: str) -> str:
    return urlparse(url).path.strip("/").split("/")[0]


def display_name(slug: str) -> str:
    return re.sub(r"[-_]+", " ", slug).strip().title()


def company_from_host(url: str) -> str:
    """https://jobs.example.com/ -> Example"""
    parts = (urlparse(url).hostname or "unknown").split(".")
    return display_name(parts[-2] if len(parts) > 1 else parts[0])


# --- Platforms -------------------------------------------------------------
# Each function takes (session, url, company, keywords) and returns job dicts.
# They raise on failure so the run can report which websites are broken.


def scrape_greenhouse(session, url, company, keywords) -> list[dict]:
    query = parse_qs(urlparse(url).query)
    slug = query["for"][0] if "for" in query else first_path_part(url)
    api = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
    return [
        make_job(
            title=job.get("title"),
            company=company or job.get("company_name") or display_name(slug),
            url=job.get("absolute_url") or url,
            platform="Greenhouse",
            location=(job.get("location") or {}).get("name"),
            description=job.get("content"),
            posted_date=job.get("first_published") or job.get("updated_at"),
        )
        for job in get(session, api).json()["jobs"]
    ]


def lever_salary(salary: dict | None) -> str | None:
    if not salary or salary.get("min") is None or salary.get("max") is None:
        return None
    interval = (salary.get("interval") or "").replace("-", " ")
    parts = (f"{salary['min']:,} - {salary['max']:,}", salary.get("currency"), interval)
    return " ".join(part for part in parts if part)


def scrape_lever(session, url, company, keywords) -> list[dict]:
    slug = first_path_part(url)
    region = "api.eu.lever.co" if ".eu." in urlparse(url).netloc else "api.lever.co"
    jobs = []
    for job in get(session, f"https://{region}/v0/postings/{slug}?mode=json").json():
        created = job.get("createdAt")
        posted = datetime.fromtimestamp(created / 1000, timezone.utc).isoformat() if created else None
        jobs.append(make_job(
            title=job.get("text"),
            company=company or display_name(slug),
            url=job.get("hostedUrl") or url,
            platform="Lever",
            location=(job.get("categories") or {}).get("location"),
            salary=lever_salary(job.get("salaryRange")),
            description=job.get("description"),
            posted_date=posted,
        ))
    return jobs


def scrape_ashby(session, url, company, keywords) -> list[dict]:
    slug = first_path_part(url)
    api = f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true"
    return [
        make_job(
            title=job.get("title"),
            company=company or display_name(slug),
            url=job.get("jobUrl") or url,
            platform="Ashby",
            location=job.get("location"),
            salary=(job.get("compensation") or {}).get("compensationTierSummary"),
            description=job.get("descriptionHtml"),
            posted_date=job.get("publishedAt"),
        )
        for job in get(session, api).json()["jobs"]
        if job.get("isListed", True)
    ]


def workday_date(posted_on: str | None) -> str | None:
    """Turn 'Posted 4 Days Ago' into a date. 'Posted 30+ Days Ago' has none."""
    text = (posted_on or "").lower()
    match = re.search(r"(\d+) days? ago", text)
    if match:
        days = int(match.group(1))
    elif "yesterday" in text:
        days = 1
    elif "today" in text:
        days = 0
    else:
        return None
    return (datetime.now() - timedelta(days=days)).date().isoformat()


def scrape_workday(session, url, company, keywords) -> list[dict]:
    """Search Workday once per keyword, because these boards can list thousands."""
    host = urlparse(url).netloc
    tenant = host.split(".")[0]
    parts = [part for part in urlparse(url).path.split("/") if part]
    if parts and re.fullmatch(r"[a-z]{2}-[A-Z]{2}", parts[0]):
        parts = parts[1:]
    if not parts:
        raise ValueError("Workday URL needs a site name, e.g. .../ExternalCareers")
    site = parts[0]
    api = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"

    jobs = {}
    for term in keywords.search_terms():
        for page in range(WORKDAY_MAX_PAGES):
            response = session.post(api, timeout=TIMEOUT, json={
                "appliedFacets": {},
                "limit": WORKDAY_PAGE_SIZE,
                "offset": page * WORKDAY_PAGE_SIZE,
                "searchText": term,
            })
            response.raise_for_status()
            postings = response.json().get("jobPostings", [])
            for job in postings:
                path = job.get("externalPath")
                if path:
                    jobs[path] = make_job(
                        title=job.get("title"),
                        company=company or display_name(tenant),
                        url=f"https://{host}/{site}{path}",
                        platform="Workday",
                        location=job.get("locationsText"),
                        posted_date=workday_date(job.get("postedOn")),
                    )
            if len(postings) < WORKDAY_PAGE_SIZE:
                break
        else:
            limit = WORKDAY_MAX_PAGES * WORKDAY_PAGE_SIZE
            print(f"  note    {company or tenant}: read only the top {limit} results for '{term}'")
    return list(jobs.values())


BOARD_LINK = re.compile(
    r"https?://(?:"
    r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board(?:/js)?\?for=[\w-]+|(?!embed)[\w-]+)"
    r"|jobs(?:\.eu)?\.lever\.co/[\w.-]+"
    r"|jobs\.ashbyhq\.com/[\w.-]+"
    r"|[\w-]+\.wd\d+\.myworkdayjobs\.com/(?:[a-z]{2}-[A-Z]{2}/)?[\w-]+"
    r")"
)
# A posting's last path part has a digit or 3+ words; "/careers/early-careers" is navigation.
JOB_LINK = re.compile(
    r"/(?:jobs?|careers?|positions?|openings?|vacanc(?:y|ies))/(?:[^/]+/)*"
    r"(?:[^/]*\d[^/]*|[^/-]+(?:-[^/-]+){2,})/?$",
    re.I,
)


def scrape_generic(session, url, company, keywords) -> list[dict]:
    """Handle any other careers page: hosted board, Next.js data, then links."""
    response = get(session, url)
    page_url = response.url

    board = BOARD_LINK.search(html.unescape(response.text))
    if board:
        board_url = board.group(0)
        return PLATFORMS[detect_platform(board_url)](
            session, board_url, company or company_from_host(url), keywords
        )

    company = company or company_from_host(url)
    soup = BeautifulSoup(response.content, "html.parser")
    return next_data_jobs(soup, url, company) or linked_jobs(soup, page_url, company)


def next_data_jobs(soup: BeautifulSoup, url: str, company: str) -> list[dict]:
    script = soup.find("script", id="__NEXT_DATA__")
    if not script or not script.string:
        return []
    props = json.loads(script.string).get("props", {}).get("pageProps", {})
    postings = props.get("list") or props.get("jobs") or props.get("jobPostings") or []
    jobs = []
    for job in postings if isinstance(postings, list) else []:
        title = isinstance(job, dict) and (job.get("jobTitle") or job.get("title"))
        if not title or job.get("visible") is False:
            continue
        offices = job.get("officeLocations") or []
        location = offices[0].get("title") if offices else job.get("location")
        jobs.append(make_job(
            title=title,
            company=company,
            url=urljoin(url, f"/positions/{job['id']}") if job.get("id") else url,
            platform="Web page",
            location=location if isinstance(location, str) else None,
        ))
    return jobs


def linked_jobs(soup: BeautifulSoup, page_url: str, company: str) -> list[dict]:
    jobs = {}
    for link in soup.find_all("a", href=True):
        job_url = urljoin(page_url, link["href"])
        title = link.get_text(" ", strip=True)
        if JOB_LINK.search(urlparse(job_url).path) and 5 < len(title) < 120:
            row = link.find_parent(["tr", "li"])
            place = row and row.find(class_=re.compile("location", re.I))
            location = place.get_text(" ", strip=True) if place else None
            jobs.setdefault(job_url, make_job(title, company, job_url, "Web page", location))
    return list(jobs.values())


PLATFORMS = {
    "greenhouse": scrape_greenhouse,
    "lever": scrape_lever,
    "ashby": scrape_ashby,
    "workday": scrape_workday,
    "generic": scrape_generic,
}


def detect_platform(url: str) -> str:
    host = urlparse(url).netloc.lower()
    for domain, platform in (
        ("greenhouse.io", "greenhouse"),
        ("lever.co", "lever"),
        ("ashbyhq.com", "ashby"),
        ("myworkdayjobs.com", "workday"),
    ):
        if host == domain or host.endswith("." + domain):
            return platform
    return "generic"


# --- Running and saving ----------------------------------------------------


def location_allowed(location: str, locations: Keywords) -> bool:
    """Keep jobs whose location is unknown or only says '3 Locations'."""
    vague = location == "Not specified" or re.fullmatch(r"\d+ Locations", location)
    return bool(vague) or locations.matches(location)


def scrape_site(site: tuple[str | None, str], keywords: Keywords, locations: Keywords) -> tuple[dict, list[dict]]:
    """Scrape one website. Returns its status and its matching jobs."""
    company, url = site
    source = {"company": company or url, "url": url, "status": "ok", "found": 0, "matched": 0}
    try:
        with make_session() as session:
            jobs = PLATFORMS[detect_platform(url)](session, url, company, keywords)
    except Exception as error:  # one broken website must not stop the others
        source.update(status="error", error=f"{type(error).__name__}: {error}")
        return source, []
    matched = [
        job for job in jobs
        if keywords.matches(job["title"]) and location_allowed(job["location"], locations)
    ]
    for job in matched:
        job["description"] = plain_text(job["description"])
    source.update(found=len(jobs), matched=len(matched), status="ok" if jobs else "empty")
    return source, matched


def scrape_all(sites, keywords: Keywords, locations: Keywords) -> tuple[list[dict], list[dict]]:
    sources, jobs = [], {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for source, matched in pool.map(lambda site: scrape_site(site, keywords, locations), sites):
            sources.append(source)
            print(describe_source(source), flush=True)
            for job in matched:
                jobs.setdefault(job["url"], job)
    return sources, list(jobs.values())


def describe_source(source: dict) -> str:
    if source["status"] == "error":
        return f"  FAILED  {source['company']}: {source['error']}"
    if source["status"] == "empty":
        return f"  EMPTY   {source['company']}: no jobs found, check {source['url']}"
    return f"  ok      {source['company']}: {source['matched']} matching of {source['found']} read"


def write_json(path: Path, data) -> None:
    """Write through a temporary file so the widget never reads half a file."""
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, path)


def mark_first_seen(jobs: list[dict], seen_file: Path, now: str) -> list[dict]:
    """Stamp each job with when it first appeared. Returns the new ones."""
    seen = json.loads(seen_file.read_text(encoding="utf-8")) if seen_file.exists() else {}
    new = [job for job in jobs if job["url"] not in seen]
    for job in jobs:
        job["first_seen"] = seen.setdefault(job["url"], now)
    write_json(seen_file, seen)
    return new


def save(jobs, sources, keywords: Keywords, output_dir: Path) -> tuple[Path, list[dict]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    stamp = now.isoformat(timespec="seconds")
    new = mark_first_seen(jobs, output_dir / "seen.json", stamp)
    jobs.sort(key=lambda job: (job["first_seen"], job["posted_date"] or ""), reverse=True)

    path = output_dir / f"jobs_{now:%Y%m%d_%H%M%S}.json"
    write_json(path, {
        "scraped_at": stamp,
        "total_jobs": len(jobs),
        "new_jobs": len(new),
        "keywords_used": keywords.include,
        "sources": sources,
        "jobs": jobs,
    })
    for old in sorted(output_dir.glob("jobs_*.json"))[:-RESULT_FILES_TO_KEEP]:
        old.unlink()
    return path, new


def print_jobs(jobs: list[dict]) -> None:
    by_company: dict[str, list[dict]] = {}
    for job in jobs:
        by_company.setdefault(job["company"], []).append(job)
    for company, group in sorted(by_company.items()):
        print(f"\n{company} ({len(group)})")
        for job in group:
            details = [job["location"], job["salary"], job["posted_date"]]
            print(f"  {job['title']}")
            print(f"    {' | '.join(detail for detail in details if detail)}")
            print(f"    {job['url']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Find matching jobs on company job boards.")
    parser.add_argument("--new", action="store_true", help="print only jobs not seen before")
    parser.add_argument("--check", action="store_true", help="test every website, save nothing")
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR, help="results folder")
    args = parser.parse_args(argv)

    try:
        sites = load_sites(URLS_FILE)
        keywords = Keywords(read_lines(KEYWORDS_FILE))
        locations = Keywords(read_lines(LOCATIONS_FILE) if LOCATIONS_FILE.exists() else [])
    except FileNotFoundError as error:
        print(f"Missing configuration file: {error.filename}", file=sys.stderr)
        return 1
    if not sites:
        print(f"No websites listed in {URLS_FILE}", file=sys.stderr)
        return 1

    print(f"Checking {len(sites)} websites")
    sources, jobs = scrape_all(sites, keywords, locations)
    problems = [source for source in sources if source["status"] != "ok"]

    if not args.check:
        path, new = save(jobs, sources, keywords, args.output)
        print_jobs(new if args.new else jobs)
        print(f"\n{len(jobs)} matching jobs, {len(new)} new. Saved to {path}")
    if problems:
        print(f"{len(problems)} of {len(sites)} websites need attention (listed above)")
    return 1 if len(problems) == len(sites) else 0


if __name__ == "__main__":
    sys.exit(main())
