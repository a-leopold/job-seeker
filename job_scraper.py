"""Collect job postings from company job boards and keep the ones that match your keywords.

Edit scraped_websites.txt and keywords.txt, and optionally locations.txt and
profile.txt (see profile.example.txt), then run:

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
PROFILE_FILE = ROOT / "profile.txt"
OUTPUT_DIR = ROOT / "output"

TIMEOUT = 30
RESULT_FILES_TO_KEEP = 30
WORKDAY_PAGE_SIZE = 20  # Workday rejects anything larger
ICIMS_MAX_PAGES = 30
DETAIL_WORKERS = 4  # job pages fetched at once from one website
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
    """Whole-word matching. '-term' excludes, 'term*' matches a prefix.

    The line '!clearance' drops jobs that require a security clearance, and
    '!usa' (in locations.txt) drops jobs outside the United States.
    """

    def __init__(self, lines: list[str]):
        switches = {line.lower() for line in lines if line.startswith("!")}
        self.no_clearance = "!clearance" in switches
        self.usa_only = "!usa" in switches
        lines = [line for line in lines if not line.startswith("!")]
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
             description="", posted_date=None, countries=()) -> dict:
    return {
        "title": " ".join((title or "Unknown title").split()),
        "company": company,
        "location": location or "Not specified",
        "countries": [country for country in countries if country],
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
            countries=[job.get("country")],
            salary=lever_salary(job.get("salaryRange")),
            description=job.get("description"),
            posted_date=posted,
        ))
    return jobs


def ashby_countries(job: dict) -> list[str | None]:
    places = [job, *(job.get("secondaryLocations") or [])]
    addresses = [(place.get("address") or {}).get("postalAddress") or {} for place in places]
    return [address.get("addressCountry") for address in addresses]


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
            countries=ashby_countries(job),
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


def workday_details(session, job_url) -> dict:
    host = urlparse(job_url).netloc
    site, path = urlparse(job_url).path.strip("/").split("/", 1)
    api = f"https://{host}/wday/cxs/{host.split('.')[0]}/{site}/{path}"
    info = get(session, api).json()["jobPostingInfo"]
    places = [info.get("location"), *(info.get("additionalLocations") or [])]
    return {
        "description": plain_text(info.get("jobDescription")),
        "location": "; ".join(place for place in places if place),
        "posted_date": info.get("startDate"),
    }


def page_details(session, job_url) -> dict:
    """Read the schema.org data most job pages carry, or else the page text."""
    page = f"{job_url}?in_iframe=1" if detect_platform(job_url) == "icims" else job_url
    soup = BeautifulSoup(get(session, page).content, "html.parser")
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "", strict=False)
        except ValueError:
            continue
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                return {"description": plain_text(item.get("description")),
                        "posted_date": (item.get("datePosted") or "")[:10]}
    for tag in soup(["script", "style", "nav", "header", "footer"]):
        tag.decompose()
    return {"description": " ".join((soup.find("main") or soup).get_text(" ").split())}


def add_details(session, jobs: list[dict], cache: dict[str, dict]) -> int:
    """Fill in descriptions the listing left out. Returns how many failed."""

    def fetch(job) -> bool:
        url = job["url"]
        if url not in cache:
            read = workday_details if job["platform"] == "Workday" else page_details
            try:
                cache[url] = read(session, url)
            except Exception:  # keep the job; it just lacks a description
                return False
        job.update({key: value for key, value in cache[url].items() if value})
        return True

    missing = [job for job in jobs if not job["description"]]
    with ThreadPoolExecutor(DETAIL_WORKERS) as pool:
        fetched = list(pool.map(fetch, missing))
    # Busy sites refuse some parallel requests, so retry those one at a time.
    return [fetch(job) for job, done in zip(missing, fetched) if not done].count(False)


def scrape_icims(session, url, company, keywords) -> list[dict]:
    host = urlparse(url).netloc
    company = company or display_name(re.sub(r"^(careers|jobs)-", "", host.split(".")[0]))
    jobs = {}
    for page in range(ICIMS_MAX_PAGES):
        listing = get(session, f"https://{host}/jobs/search?ss=1&in_iframe=1&pr={page}")
        soup = BeautifulSoup(listing.content, "html.parser")
        for label in soup.select(".sr-only, .field-label"):
            label.decompose()
        found = {}
        for link in soup.find_all("a", href=re.compile(r"/jobs/\d+/.+/job")):
            title = (link.find(["h2", "h3"]) or link).get_text(" ", strip=True)
            row = link.find_parent(class_="row") or link.parent
            place, posted = row.select_one(".header.left"), row.select_one("[title*='/20']")
            date = re.match(r"(\d+)/(\d+)/(\d{4})", posted["title"]) if posted else None
            job_url = urljoin(f"https://{host}", link["href"]).split("?")[0]
            found[job_url] = make_job(
                title, company, job_url, "iCIMS",
                location=place.get_text(" ", strip=True) if place else None,
                posted_date=f"{date[3]}-{int(date[1]):02}-{int(date[2]):02}" if date else None,
            )
        if not found.keys() - jobs.keys():
            break
        jobs.update(found)
    return list(jobs.values())


BOARD_LINK = re.compile(
    r"https?://(?:"
    r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board(?:/js)?\?for=[\w-]+|(?!embed)[\w-]+)"
    r"|jobs(?:\.eu)?\.lever\.co/[\w.-]+"
    r"|jobs\.ashbyhq\.com/[\w.-]+"
    r"|[\w-]+\.wd\d+\.myworkdayjobs\.com/(?:[a-z]{2}-[A-Z]{2}/)?[\w-]+"
    r"|(?:careers|jobs)-[\w-]+\.icims\.com/jobs"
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
    "icims": scrape_icims,
    "generic": scrape_generic,
}


def detect_platform(url: str) -> str:
    host = urlparse(url).netloc.lower()
    for domain, platform in (
        ("greenhouse.io", "greenhouse"),
        ("lever.co", "lever"),
        ("ashbyhq.com", "ashby"),
        ("myworkdayjobs.com", "workday"),
        ("icims.com", "icims"),
    ):
        if host == domain or host.endswith("." + domain):
            return platform
    return "generic"


# --- Clearance and ranking -------------------------------------------------

CLEARANCE = re.compile(
    r"\bTS\s?/\s?SCI\b|\btop[- ]secret\b|\bpolygraph\b"
    r"|\b(?:security|secret|government|federal|DoD|DOE|active) clearances?\b",
    re.I,
)
# Wording around a mention that means the clearance is optional.
OPTIONAL_NEARBY = re.compile(
    r"preferred|a plus|nice to have|desired|desirable|bonus|not required|no (?:security )?clearance", re.I
)
SECTION = re.compile(
    r"(?P<optional>nice if you have|nice to have|(?:preferred|desired|recommended|bonus) "
    r"(?:qualifications|skills|experience)|what makes you stand out)"
    r"|(?P<required>you have:|clearance:|(?:required|minimum|basic) (?:qualifications|skills)|requirements:?)",
    re.I,
)


def requires_clearance(job: dict) -> bool:
    """True if the title or description asks for a clearance, not just prefers one."""
    if CLEARANCE.search(job["title"]):
        return True
    text = job["description"]
    for mention in CLEARANCE.finditer(text):
        if OPTIONAL_NEARBY.search(text[max(0, mention.start() - 40):mention.end() + 40]):
            continue
        section = None
        for section in SECTION.finditer(text, 0, mention.start()):
            pass  # keep the last heading before the mention
        if not section or not section["optional"]:
            return True
    return False


class Profile:
    """Scores jobs from 0 to 100 against the weighted terms in profile.txt."""

    def __init__(self, lines: list[str]):
        self.terms: dict[str, list] = {"title": [], "skill": []}
        for line in lines:
            try:
                kind, weight, term = line.split(None, 2)
                self.terms[kind.lower()].append((int(weight), term, Keywords._compile(term)))
            except (ValueError, KeyError):
                raise ValueError(f"profile.txt: expected 'title|skill WEIGHT TERM', got: {line}") from None

    def score(self, job: dict) -> tuple[int, list[str]]:
        """Up to 50 points for the title and 50 for skills in the description."""
        titles = [(w, term) for w, term, pattern in self.terms["title"] if pattern.search(job["title"])]
        text = f"{job['title']} {job['description']}"
        skills = [(w, term) for w, term, pattern in self.terms["skill"] if pattern.search(text)]
        best = max((w for w, _ in titles if w > 0), default=0)
        penalty = sum(w for w, _ in titles if w < 0)
        total = min(50, best) + penalty + min(50, sum(w for w, _ in skills))
        reasons = [term for _, term in sorted(skills, key=lambda skill: -skill[0])][:6]
        return max(0, min(100, total)), reasons


# --- Running and saving ----------------------------------------------------


VAGUE_LOCATION = re.compile(r"not specified|(?:\d+|multiple) locations|remote|hybrid|anywhere", re.I)
US_NAMES = {"us", "usa", "united states", "united states of america"}
US_STATES = (
    "Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Georgia|"
    "Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|"
    "Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|"
    "New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|"
    "South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|"
    "Wisconsin|Wyoming"
)
US_STATE_CODES = (
    "AL|AK|AZ|AR|CA|CO|CT|DC|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|"
    "NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY"
)
US_TEXT = re.compile(rf"\b(?:United States|USA?|U\.S\.|{US_STATES})(?!\w)|, ?(?:{US_STATE_CODES})\b")


def in_usa(job: dict) -> bool:
    """Trust the country the board gives, else read the location text."""
    if job["countries"]:
        return any(country.lower() in US_NAMES for country in job["countries"])
    return bool(VAGUE_LOCATION.fullmatch(job["location"]) or US_TEXT.search(job["location"]))


def location_allowed(job: dict, locations: Keywords) -> bool:
    """Apply locations.txt. Jobs that do not state a location are kept."""
    if locations.usa_only and not in_usa(job):
        return False
    location = job["location"]
    vague = VAGUE_LOCATION.fullmatch(location) and location.lower() not in ("remote", "hybrid")
    return bool(vague) or locations.matches(location)


def scrape_site(site: tuple[str | None, str], keywords: Keywords, locations: Keywords,
                cache: dict[str, dict]) -> tuple[dict, list[dict]]:
    """Scrape one website. Returns its status and its matching jobs."""
    company, url = site
    source = {"company": company or url, "url": url, "status": "ok", "found": 0, "matched": 0}
    try:
        with make_session() as session:
            jobs = PLATFORMS[detect_platform(url)](session, url, company, keywords)
            matched = [
                job for job in jobs
                if keywords.matches(job["title"]) and not (locations.usa_only and not in_usa(job))
            ]
            for job in matched:
                job["description"] = plain_text(job["description"])
            failed = add_details(session, matched, cache)
    except Exception as error:  # one broken website must not stop the others
        source.update(status="error", error=f"{type(error).__name__}: {error}")
        return source, []
    if failed:
        print(f"  note    {source['company']}: could not read {failed} job descriptions")
    matched = [job for job in matched if location_allowed(job, locations)]
    if keywords.no_clearance:
        cleared = [job for job in matched if not requires_clearance(job)]
        source["needs_clearance"] = len(matched) - len(cleared)
        matched = cleared
    source.update(found=len(jobs), matched=len(matched), status="ok" if jobs else "empty")
    return source, matched


def scrape_all(sites, keywords: Keywords, locations: Keywords,
               cache: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    sources, jobs = [], {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for source, matched in pool.map(lambda site: scrape_site(site, keywords, locations, cache), sites):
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
    dropped = source.get("needs_clearance")
    note = f" ({dropped} dropped: clearance)" if dropped else ""
    return f"  ok      {source['company']}: {source['matched']} matching of {source['found']} read{note}"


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
    jobs.sort(key=lambda j: (j.get("score", 0), j["first_seen"], j["posted_date"] or ""), reverse=True)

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
    """Best fit first when there are scores, otherwise grouped by company."""
    if any("score" in job for job in jobs):
        for job in jobs:
            details = [job["company"], job["location"], job["salary"], job["posted_date"]]
            print(f"\n{job['score']:>3}  {job['title']}")
            print(f"     {' | '.join(detail for detail in details if detail)}")
            if job["matched_skills"]:
                print(f"     Matches: {', '.join(job['matched_skills'])}")
            print(f"     {job['url']}")
        return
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
    parser.add_argument("--top", type=int, metavar="N", help="print only the first N jobs")
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR, help="results folder")
    args = parser.parse_args(argv)

    try:
        sites = load_sites(URLS_FILE)
        keywords = Keywords(read_lines(KEYWORDS_FILE))
        locations = Keywords(read_lines(LOCATIONS_FILE) if LOCATIONS_FILE.exists() else [])
        profile = Profile(read_lines(PROFILE_FILE)) if PROFILE_FILE.exists() else None
    except FileNotFoundError as error:
        print(f"Missing configuration file: {error.filename}", file=sys.stderr)
        return 1
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    if not sites:
        print(f"No websites listed in {URLS_FILE}", file=sys.stderr)
        return 1

    print(f"Checking {len(sites)} websites")
    cache_file = args.output / "details.json"
    cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}
    sources, jobs = scrape_all(sites, keywords, locations, cache)
    if profile:
        for job in jobs:
            job["score"], job["matched_skills"] = profile.score(job)
    problems = [source for source in sources if source["status"] != "ok"]

    if not args.check:
        path, new = save(jobs, sources, keywords, args.output)
        write_json(cache_file, cache)
        print_jobs((new if args.new else jobs)[:args.top])
        print(f"\n{len(jobs)} matching jobs, {len(new)} new. Saved to {path}")
    if problems:
        print(f"{len(problems)} of {len(sites)} websites need attention (listed above)")
    return 1 if len(problems) == len(sites) else 0


if __name__ == "__main__":
    sys.exit(main())
