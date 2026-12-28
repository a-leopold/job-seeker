"""Offline tests. Run with: python -m pytest"""

import json
import runpy
import sys
from datetime import datetime
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import job_scraper as js  # noqa: E402

EVERYTHING = js.Keywords([])


class FakeSession:
    """Answers every request with the next canned JSON payload."""

    def __init__(self, *payloads):
        self.payloads = list(payloads)
        self.urls = []

    def get(self, url, **kwargs):
        self.urls.append(url)
        return self

    post = get

    def raise_for_status(self):
        pass

    def json(self):
        return self.payloads.pop(0)


@pytest.mark.parametrize("title, expected", [
    ("GIS Analyst", True),
    ("Registration of interest - Talent manager", False),
    ("Logistics Lead", False),
    ("Senior DATA Engineer", True),
    ("Data Intern", False),
    ("Geographer", True),
])
def test_keywords(title, expected):
    assert js.Keywords(["GIS", "data", "geograph*", "-intern"]).matches(title) is expected


def test_no_keywords_keeps_everything():
    assert EVERYTHING.matches("Anything")
    assert EVERYTHING.search_terms() == [""]


def test_search_terms_drop_redundant_phrases():
    assert js.Keywords(["Data Analyst", "Data", "GIS"]).search_terms() == ["Data", "GIS"]


def test_location_filter_keeps_vague_locations():
    remote = js.Keywords(["Remote"])
    for location, expected in [("Remote - US", True), ("3 Locations", True), ("Not specified", True), ("Chennai", False)]:
        job = js.make_job("Analyst", "Acme", "u", "Lever", location)
        assert js.location_allowed(job, remote) is expected


@pytest.mark.parametrize("location, countries, expected", [
    ("Redlands, CA", [], True),
    ("Denver, CO - Louisville", [], True),
    ("US - Remote, OR; US - Remote, CO", [], True),
    ("Katy Fwy, Houston US", [], True),
    ("Hybrid - San Diego, California", [], True),
    ("Remote", [], True),
    ("Strava SF", ["United States"], True),
    ("Estonia", ["Estonia", "United States"], True),
    ("REMOTE", ["FR"], False),
    ("North Vancouver, BC (Corporate)", ["CA"], False),
    ("Rotterdam, NL", [], False),
    ("Mexico - Mexicali", [], False),
    ("Remote (GCC) - Gulf Cooperation Council", [], False),
    ("Perth, Australia", [], False),
])
def test_usa_only(location, countries, expected):
    job = js.make_job("Analyst", "Acme", "u", "Lever", location, countries=countries)
    assert js.location_allowed(job, js.Keywords(["!usa"])) is expected


def test_load_sites_names_comments_and_duplicates(tmp_path):
    path = tmp_path / "sites.txt"
    path.write_text("# note\nAcme | https://a.co/jobs\nhttps://b.co\nhttps://b.co\n")
    assert js.load_sites(path) == [("Acme", "https://a.co/jobs"), (None, "https://b.co")]


@pytest.mark.parametrize("url, platform", [
    ("https://job-boards.greenhouse.io/acme", "greenhouse"),
    ("https://jobs.lever.co/acme", "lever"),
    ("https://jobs.ashbyhq.com/acme", "ashby"),
    ("https://acme.wd1.myworkdayjobs.com/en-US/Careers", "workday"),
    ("https://careers-acme.icims.com/jobs/search", "icims"),
    ("https://www.cleverco.com/careers", "generic"),
])
def test_detect_platform(url, platform):
    assert js.detect_platform(url) == platform


def test_greenhouse_embed_url():
    session = FakeSession({"jobs": [{"title": "Analyst", "absolute_url": "u", "location": None,
                                     "first_published": "2026-12-16T16:50:36-05:00"}]})
    [job] = js.scrape_greenhouse(
        session, "https://boards.greenhouse.io/embed/job_board/js?for=acme", None, EVERYTHING)
    assert "/boards/acme/jobs" in session.urls[0]
    assert (job["company"], job["location"], job["posted_date"]) == ("Acme", "Not specified", "2026-12-16")


def test_lever_date_and_salary():
    session = FakeSession([{"text": "Analyst", "createdAt": 1790359545028, "hostedUrl": "u",
                            "salaryRange": {"min": 94000, "max": 118000, "currency": "CAD",
                                            "interval": "per-year-salary"}}])
    [job] = js.scrape_lever(session, "https://jobs.lever.co/acme", None, EVERYTHING)
    assert job["posted_date"] == "2026-09-25"
    assert job["salary"] == "94,000 - 118,000 CAD per year salary"


def test_ashby_skips_unlisted():
    session = FakeSession({"jobs": [{"title": "Shown", "compensation": None}, {"title": "Hidden", "isListed": False}]})
    jobs = js.scrape_ashby(session, "https://jobs.ashbyhq.com/acme", None, EVERYTHING)
    assert [job["title"] for job in jobs] == ["Shown"]


def test_workday_locale_url_and_paging():
    page = [{"title": f"Job {n}", "externalPath": f"/job/{n}"} for n in range(20)]
    session = FakeSession({"jobPostings": page}, {"jobPostings": [{"title": "Last", "externalPath": "/job/x"}]})
    jobs = js.scrape_workday(session, "https://acme.wd1.myworkdayjobs.com/en-US/Careers", None, EVERYTHING)
    assert len(jobs) == 21
    assert session.urls[0] == "https://acme.wd1.myworkdayjobs.com/wday/cxs/acme/Careers/jobs"
    assert jobs[-1]["url"] == "https://acme.wd1.myworkdayjobs.com/Careers/job/x"


def test_linked_jobs_reads_table_and_ignores_navigation():
    soup = BeautifulSoup(
        '<a href="/careers/early-careers/">Early Careers</a><table><tr><td><a href="/careers/jobs/data-lead-12">Data Lead</a></td>'
        '<td class="job-location">Jakarta</td></tr></table>', "html.parser")
    [job] = js.linked_jobs(soup, "https://acme.org/careers", "Acme")
    assert (job["title"], job["location"]) == ("Data Lead", "Jakarta")
    assert job["url"] == "https://acme.org/careers/jobs/data-lead-12"


def test_plain_text_handles_escaped_html():
    assert js.plain_text("&lt;p&gt;Hello&amp;nbsp;there&lt;/p&gt;") == "Hello there"


def test_failed_site_is_reported(monkeypatch):
    def fail(*args):
        raise ValueError("boom")
    monkeypatch.setitem(js.PLATFORMS, "generic", fail)
    source, jobs = js.scrape_site(("Acme", "https://acme.org"), EVERYTHING, EVERYTHING, {})
    assert (source["status"], source["error"], jobs) == ("error", "ValueError: boom", [])


def test_save_tracks_new_jobs_and_writes_empty_runs(tmp_path):
    job = js.make_job("Analyst", "Acme", "https://acme.org/1", "Lever")
    _, new = js.save([dict(job)], [], EVERYTHING, tmp_path)
    assert len(new) == 1
    _, new = js.save([dict(job)], [], EVERYTHING, tmp_path)
    assert new == []
    path, _ = js.save([], [], EVERYTHING, tmp_path)
    assert json.loads(path.read_text())["total_jobs"] == 0


def test_widget_escapes_menu_syntax(tmp_path, capsys):
    widget = runpy.run_path(str(ROOT / "widget" / "job-scraper.5m.py"))
    now = datetime.now().isoformat()
    widget["print_results"]({"scraped_at": now, "sources": [], "jobs": [
        {"title": "Analyst | Maps", "company": "Acme", "url": "https://acme.org/1", "first_seen": now}]})
    output = capsys.readouterr().out
    assert output.startswith("1 new | sfimage=briefcase")
    assert "-- Analyst / Maps | href=https://acme.org/1" in output


@pytest.mark.parametrize("title, description, expected", [
    ("Data Engineer (TS/SCI)", "", True),
    ("Analyst", "Ability to maintain a US Security Clearance", True),
    ("Analyst", "You Have: Python. Secret clearance. Nice If You Have: Spark", True),
    ("Analyst", "You Have: Python. Nice If You Have: Spark. TS/SCI clearance", False),
    ("Analyst", "An active security clearance is a plus", False),
    ("Analyst", "Handles customs clearance paperwork", False),
])
def test_requires_clearance(title, description, expected):
    job = js.make_job(title, "Acme", "u", "Lever", description=description)
    assert js.requires_clearance(job) is expected


def test_clearance_line_is_a_switch_not_a_keyword():
    keywords = js.Keywords(["Data", "!clearance"])
    assert keywords.no_clearance and keywords.include == ["Data"]


def test_profile_score():
    profile = js.Profile(["title 50 Data Scientist", "title -20 Junior", "skill 10 Python", "skill 5 SQL"])
    job = js.make_job("Junior Data Scientist", "Acme", "u", "Lever", description="SQL and Python")
    assert profile.score(job) == (45, ["Python", "SQL"])
    with pytest.raises(ValueError):
        js.Profile(["Python"])


class PageSession(FakeSession):
    @property
    def content(self):
        return self.payloads.pop(0)


def test_icims_rows_and_paging():
    # Sample of the standard iCIMS layout, not a capture from a live site.
    row = """<div class="iCIMS_JobsTable"><div class="row">
      <div class="header left"><span class="sr-only field-label">Job Locations</span><span>US-CO-Broomfield</span></div>
      <div class="header right"><span title="12/3/2026 4:10 PM">3 weeks ago</span></div>
      <div class="title"><a class="iCIMS_Anchor" href="https://careers-acme.icims.com/jobs/12/gis-analyst/job?in_iframe=1">
      <span class="sr-only field-label">Title</span><h3>GIS Analyst</h3></a></div></div></div>"""
    session = PageSession(row, row)
    [job] = js.scrape_icims(session, "https://careers-acme.icims.com/jobs/search", None, EVERYTHING)
    assert (job["title"], job["company"], job["location"]) == ("GIS Analyst", "Acme", "US-CO-Broomfield")
    assert job["posted_date"] == "2026-12-03"
    assert job["url"] == "https://careers-acme.icims.com/jobs/12/gis-analyst/job"


def test_details_are_cached():
    page = '<script type="application/ld+json">{"@type": "JobPosting", "description": "<p>Python</p>"}</script>'
    session, cache = PageSession(page), {}
    for _ in range(2):  # the second pass has no page left to read
        job = js.make_job("Analyst", "Acme", "https://acme.org/1", "Web page")
        assert js.add_details(session, [job], cache) == 0
        assert job["description"] == "Python"
