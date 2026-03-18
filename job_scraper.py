"""
Job Scraper - Multi-platform job board scraper
Supports: Greenhouse, Lever, AshbyHQ, and generic HTML scraping
"""

import requests
from bs4 import BeautifulSoup
import json
import time
import os
import re
from datetime import datetime
from typing import List, Dict, Optional
from urllib.parse import urlparse, urljoin


class JobScraper:
    """Base class for job scraping with common functionality"""

    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)

    def make_request(self, url: str) -> Optional[requests.Response]:
        """Make HTTP request with error handling"""
        try:
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            return response
        except requests.exceptions.RequestException as e:
            print(f"Error fetching {url}: {e}")
            return None

    def extract_company_from_url(self, url: str) -> str:
        """Extract company name from URL"""
        parsed = urlparse(url)
        domain_parts = parsed.netloc.split('.')

        # Try to extract company name from subdomain or path
        if 'greenhouse' in parsed.netloc:
            # Format: company.greenhouse.io
            return domain_parts[0].replace('boards-', '').capitalize()
        elif 'lever' in parsed.netloc:
            # Format: jobs.lever.co/company
            path_parts = parsed.path.strip('/').split('/')
            return path_parts[0].capitalize() if path_parts else 'Unknown'
        elif 'ashby' in parsed.netloc:
            # Format: jobs.ashbyhq.com/company
            path_parts = parsed.path.strip('/').split('/')
            return path_parts[0].capitalize() if path_parts else 'Unknown'
        else:
            # Generic extraction from domain
            company = domain_parts[0] if domain_parts[0] != 'www' else domain_parts[1] if len(domain_parts) > 1 else 'Unknown'
            return company.capitalize()


class GreenhouseScraper(JobScraper):
    """Scraper for Greenhouse job boards"""

    def scrape(self, url: str) -> List[Dict]:
        """Scrape jobs from Greenhouse board"""
        jobs = []

        # Try API first
        parsed = urlparse(url)
        base_url = f"{parsed.scheme}://{parsed.netloc}"
        api_url = f"{base_url}/api/board_json"

        response = self.make_request(api_url)
        if response:
            try:
                data = response.json()
                company = self.extract_company_from_url(url)

                for dept in data.get('departments', []):
                    for job in dept.get('jobs', []):
                        jobs.append({
                            'title': job.get('title', 'Unknown Title'),
                            'company': company,
                            'location': job.get('location', {}).get('name', 'Not specified'),
                            'salary': None,  # Greenhouse typically doesn't expose salary in API
                            'description': job.get('content', ''),
                            'url': job.get('absolute_url', url),
                            'posted_date': job.get('updated_at', None),
                            'platform': 'Greenhouse'
                        })

                return jobs
            except Exception as e:
                print(f"Error parsing Greenhouse API response: {e}")

        # Fallback to HTML scraping
        return self._scrape_html(url)

    def _scrape_html(self, url: str) -> List[Dict]:
        """Fallback HTML scraping for Greenhouse"""
        jobs = []
        response = self.make_request(url)

        if not response:
            return jobs

        soup = BeautifulSoup(response.content, 'html.parser')
        company = self.extract_company_from_url(url)

        # Common Greenhouse HTML patterns
        job_sections = soup.find_all('section', class_='level-0') or soup.find_all('div', class_='opening')

        for section in job_sections:
            title_elem = section.find('a')
            location_elem = section.find('span', class_='location')

            if title_elem:
                job_url = urljoin(url, title_elem.get('href', ''))
                jobs.append({
                    'title': title_elem.text.strip(),
                    'company': company,
                    'location': location_elem.text.strip() if location_elem else 'Not specified',
                    'salary': None,
                    'description': '',
                    'url': job_url,
                    'posted_date': None,
                    'platform': 'Greenhouse'
                })

        return jobs


class LeverScraper(JobScraper):
    """Scraper for Lever job boards"""

    def scrape(self, url: str) -> List[Dict]:
        """Scrape jobs from Lever board"""
        jobs = []

        # Try API first
        parsed = urlparse(url)
        company_name = parsed.path.strip('/').split('/')[0]
        api_url = f"https://api.lever.co/v0/postings/{company_name}?mode=json"

        response = self.make_request(api_url)
        if response:
            try:
                data = response.json()
                company = self.extract_company_from_url(url)

                for job in data:
                    # Extract salary if available
                    salary_info = None
                    if 'salaryRange' in job:
                        salary_info = f"{job['salaryRange'].get('min', '')} - {job['salaryRange'].get('max', '')}"

                    jobs.append({
                        'title': job.get('text', 'Unknown Title'),
                        'company': company,
                        'location': job.get('categories', {}).get('location', 'Not specified'),
                        'salary': salary_info,
                        'description': job.get('description', ''),
                        'url': job.get('hostedUrl', url),
                        'posted_date': job.get('createdAt', None),
                        'platform': 'Lever'
                    })

                return jobs
            except Exception as e:
                print(f"Error parsing Lever API response: {e}")

        # Fallback to HTML scraping
        return self._scrape_html(url)

    def _scrape_html(self, url: str) -> List[Dict]:
        """Fallback HTML scraping for Lever"""
        jobs = []
        response = self.make_request(url)

        if not response:
            return jobs

        soup = BeautifulSoup(response.content, 'html.parser')
        company = self.extract_company_from_url(url)

        # Common Lever HTML patterns
        job_postings = soup.find_all('div', class_='posting') or soup.find_all('a', class_='posting-title')

        for posting in job_postings:
            title_elem = posting.find('h5') or posting.find('a', class_='posting-title') or posting
            location_elem = posting.find('span', class_='sort-by-location')

            if title_elem:
                job_link = posting if posting.name == 'a' else posting.find('a')
                job_url = urljoin(url, job_link.get('href', '')) if job_link else url

                jobs.append({
                    'title': title_elem.text.strip(),
                    'company': company,
                    'location': location_elem.text.strip() if location_elem else 'Not specified',
                    'salary': None,
                    'description': '',
                    'url': job_url,
                    'posted_date': None,
                    'platform': 'Lever'
                })

        return jobs


class AshbyScraper(JobScraper):
    """Scraper for AshbyHQ job boards"""

    def scrape(self, url: str) -> List[Dict]:
        """Scrape jobs from AshbyHQ board"""
        jobs = []

        # Try different API endpoint patterns
        parsed = urlparse(url)
        company_name = parsed.path.strip('/').split('/')[0]

        api_urls = [
            f"https://jobs.ashbyhq.com/{company_name}/api/jobs",
            f"{parsed.scheme}://{parsed.netloc}/api/jobs",
        ]

        for api_url in api_urls:
            response = self.make_request(api_url)
            if response:
                try:
                    data = response.json()
                    company = self.extract_company_from_url(url)

                    # Handle different response structures
                    job_list = data if isinstance(data, list) else data.get('jobs', [])

                    for job in job_list:
                        jobs.append({
                            'title': job.get('title', 'Unknown Title'),
                            'company': company,
                            'location': job.get('location', 'Not specified'),
                            'salary': job.get('compensation', None),
                            'description': job.get('description', ''),
                            'url': job.get('jobUrl', url),
                            'posted_date': job.get('publishedDate', None),
                            'platform': 'AshbyHQ'
                        })

                    if jobs:
                        return jobs

                except Exception as e:
                    print(f"Error parsing AshbyHQ API response: {e}")
                    continue

        # Fallback to HTML scraping
        return self._scrape_html(url)

    def _scrape_html(self, url: str) -> List[Dict]:
        """Fallback HTML scraping for AshbyHQ"""
        jobs = []
        response = self.make_request(url)

        if not response:
            return jobs

        soup = BeautifulSoup(response.content, 'html.parser')
        company = self.extract_company_from_url(url)

        # AshbyHQ embeds data in window.__appData in a script tag
        app_data_script = None
        for script in soup.find_all('script'):
            if script.string and 'window.__appData' in script.string:
                app_data_script = script
                break

        if app_data_script:
            try:
                # Extract the JSON from the script tag
                script_content = app_data_script.string.strip()

                # Find the JSON part after "window.__appData = "
                json_start = script_content.find('window.__appData = ') + len('window.__appData = ')
                script_content = script_content[json_start:]

                # Find the end of the JSON object (matching braces)
                brace_count = 0
                json_end = 0
                for i, char in enumerate(script_content):
                    if char == '{':
                        brace_count += 1
                    elif char == '}':
                        brace_count -= 1
                        if brace_count == 0:
                            json_end = i + 1
                            break

                json_str = script_content[:json_end]
                data = json.loads(json_str)

                # Extract job postings from jobBoard
                job_postings = data.get('jobBoard', {}).get('jobPostings', [])

                for job in job_postings:
                    job_id = job.get('id', '')
                    title = job.get('title', 'Unknown Title')
                    location_name = job.get('locationName', 'Not specified')

                    # Build job URL - typically /jobs/{id}
                    base_url = url.rstrip('/')
                    job_url = f"{base_url}/jobs/{job_id}" if job_id else url

                    # Extract compensation if available
                    compensation = job.get('compensationTierSummary', None)

                    jobs.append({
                        'title': title,
                        'company': company,
                        'location': location_name,
                        'salary': compensation,
                        'description': job.get('teamName', ''),
                        'url': job_url,
                        'posted_date': job.get('publishedDate', None),
                        'platform': 'AshbyHQ'
                    })

                return jobs

            except (json.JSONDecodeError, KeyError, ValueError) as e:
                print(f"  Warning: Could not parse window.__appData: {e}")
                # Fall through to basic HTML scraping

        # Fallback: Look for job postings in HTML
        job_links = soup.find_all('a', href=re.compile(r'/jobs/'))

        for link in job_links:
            title = link.text.strip()
            if title and len(title) > 5:  # Filter out short/invalid titles
                jobs.append({
                    'title': title,
                    'company': company,
                    'location': 'Not specified',
                    'salary': None,
                    'description': '',
                    'url': urljoin(url, link.get('href', '')),
                    'posted_date': None,
                    'platform': 'AshbyHQ'
                })

        return jobs


class GenericScraper(JobScraper):
    """Generic scraper for unknown job board platforms"""

    def scrape(self, url: str) -> List[Dict]:
        """Generic HTML scraping"""
        jobs = []
        response = self.make_request(url)

        if not response:
            return jobs

        soup = BeautifulSoup(response.content, 'html.parser')
        company = self.extract_company_from_url(url)

        # First, try to extract from __NEXT_DATA__ (Next.js sites)
        next_data_script = soup.find('script', id='__NEXT_DATA__')
        if next_data_script:
            try:
                data = json.loads(next_data_script.string)

                # Try common Next.js structures for job listings
                # Pattern 1: props.pageProps.list (Bending Spoons style)
                job_list = data.get('props', {}).get('pageProps', {}).get('list', [])

                # Pattern 2: props.pageProps.jobs
                if not job_list:
                    job_list = data.get('props', {}).get('pageProps', {}).get('jobs', [])

                # Pattern 3: props.pageProps.jobPostings
                if not job_list:
                    job_list = data.get('props', {}).get('pageProps', {}).get('jobPostings', [])

                if job_list:
                    for job in job_list:
                        # Skip non-visible jobs
                        if job.get('visible') == False:
                            continue

                        # Extract job title
                        title = job.get('jobTitle') or job.get('title') or 'Unknown Title'

                        # Extract locations
                        locations = job.get('officeLocations', [])
                        if locations and isinstance(locations, list) and len(locations) > 0:
                            location = locations[0].get('title', 'Not specified')
                        else:
                            location = job.get('location', 'Not specified')

                        # Build job URL
                        job_id = job.get('id', '')
                        if job_id:
                            # Try common patterns
                            job_url = urljoin(url, f"/positions/{job_id}")
                        else:
                            job_url = url

                        # Extract department/type of work
                        types_of_work = job.get('typesOfWork', [])
                        description = types_of_work[0] if types_of_work else ''

                        jobs.append({
                            'title': title,
                            'company': company,
                            'location': location,
                            'salary': None,
                            'description': description,
                            'url': job_url,
                            'posted_date': None,
                            'platform': 'Generic (Next.js)'
                        })

                    if jobs:
                        return jobs

            except (json.JSONDecodeError, KeyError, ValueError) as e:
                print(f"  Warning: Could not parse __NEXT_DATA__: {e}")
                # Fall through to HTML scraping

        # Fallback: Look for common job board patterns in HTML
        # Try multiple common selectors
        job_containers = (
            soup.find_all('div', class_=re.compile(r'job|position|opening|career', re.I)) or
            soup.find_all('a', href=re.compile(r'/job|/career|/position', re.I)) or
            soup.find_all('li', class_=re.compile(r'job|position', re.I))
        )

        for container in job_containers[:50]:  # Limit to avoid too much noise
            title_elem = container.find(['h1', 'h2', 'h3', 'h4', 'a'])

            if title_elem:
                title = title_elem.text.strip()

                # Filter out navigation links and too-short titles
                if len(title) > 10 and len(title) < 100:
                    link = container.find('a') or (title_elem if title_elem.name == 'a' else None)
                    job_url = urljoin(url, link.get('href', '')) if link else url

                    jobs.append({
                        'title': title,
                        'company': company,
                        'location': 'Not specified',
                        'salary': None,
                        'description': '',
                        'url': job_url,
                        'posted_date': None,
                        'platform': 'Generic'
                    })

        return jobs


class JobScraperManager:
    """Main manager class to coordinate scraping across platforms"""

    def __init__(self, urls_file: str = 'scraped_websites.txt', keywords_file: str = 'keywords.txt'):
        self.urls_file = urls_file
        self.keywords_file = keywords_file
        self.scrapers = {
            'greenhouse': GreenhouseScraper(),
            'lever': LeverScraper(),
            'ashby': AshbyScraper(),
            'generic': GenericScraper()
        }
        self.keywords = self._load_keywords()

    def _load_keywords(self) -> List[str]:
        """Load keywords from file"""
        if not os.path.exists(self.keywords_file):
            print(f"Warning: Keywords file {self.keywords_file} not found. Using empty keywords.")
            return []

        keywords = []
        with open(self.keywords_file, 'r') as f:
            for line in f:
                line = line.strip()
                # Skip comments and empty lines
                if line and not line.startswith('#'):
                    keywords.append(line.lower())

        return keywords

    def _load_urls(self) -> List[str]:
        """Load URLs from file"""
        if not os.path.exists(self.urls_file):
            print(f"Error: URLs file {self.urls_file} not found!")
            return []

        urls = []
        with open(self.urls_file, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    urls.append(line)

        return urls

    def _detect_platform(self, url: str) -> str:
        """Detect which job board platform the URL belongs to"""
        url_lower = url.lower()

        if 'greenhouse' in url_lower:
            return 'greenhouse'
        elif 'lever' in url_lower:
            return 'lever'
        elif 'ashby' in url_lower:
            return 'ashby'
        else:
            return 'generic'

    def _matches_keywords(self, job: Dict) -> bool:
        """Check if job title matches any keyword"""
        if not self.keywords:
            return True  # If no keywords, return all jobs

        title_lower = job.get('title', '').lower()

        # Match if ANY keyword appears in the title
        for keyword in self.keywords:
            if keyword in title_lower:
                return True

        return False

    def scrape_all(self) -> List[Dict]:
        """Scrape all URLs and return filtered results"""
        urls = self._load_urls()

        if not urls:
            print("No URLs to scrape!")
            return []

        print(f"Loaded {len(urls)} URLs to scrape")
        print(f"Loaded {len(self.keywords)} keywords for filtering")
        print("-" * 60)

        all_jobs = []

        for i, url in enumerate(urls, 1):
            print(f"\n[{i}/{len(urls)}] Scraping: {url}")

            platform = self._detect_platform(url)
            scraper = self.scrapers[platform]

            print(f"  Platform detected: {platform}")

            try:
                jobs = scraper.scrape(url)
                print(f"  Found {len(jobs)} jobs")
                all_jobs.extend(jobs)

                # Be polite - add delay between requests
                time.sleep(2)

            except Exception as e:
                print(f"  Error scraping: {e}")

        print("\n" + "=" * 60)
        print(f"Total jobs found: {len(all_jobs)}")

        # Filter by keywords
        filtered_jobs = [job for job in all_jobs if self._matches_keywords(job)]

        print(f"Jobs matching keywords: {len(filtered_jobs)}")
        print("=" * 60)

        return filtered_jobs

    def save_to_json(self, jobs: List[Dict], output_file: str = None):
        """Save jobs to JSON file"""
        # Create output directory if it doesn't exist
        output_dir = 'output'
        os.makedirs(output_dir, exist_ok=True)

        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = os.path.join(output_dir, f"jobs_{timestamp}.json")
        elif not output_file.startswith(output_dir):
            # Ensure output_file is in the output directory
            output_file = os.path.join(output_dir, os.path.basename(output_file))

        output_data = {
            'scraped_at': datetime.now().isoformat(),
            'total_jobs': len(jobs),
            'keywords_used': self.keywords,
            'jobs': jobs
        }

        with open(output_file, 'w') as f:
            json.dump(output_data, f, indent=2)

        print(f"\nResults saved to: {output_file}")

        # Delete files older than 7 days
        cutoff = datetime.now().timestamp() - 7 * 24 * 60 * 60
        for f in os.listdir(output_dir):
            if f.startswith('jobs_') and f.endswith('.json'):
                path = os.path.join(output_dir, f)
                if os.path.getmtime(path) < cutoff:
                    os.remove(path)
                    print(f"Deleted old file: {f}")

        return output_file


def main():
    """Main entry point"""
    print("Job Scraper - Multi-platform Job Board Scraper")
    print("=" * 60)

    # Initialize manager
    manager = JobScraperManager(
        urls_file='scraped_websites.txt',
        keywords_file='keywords.txt'
    )

    # Scrape all jobs
    jobs = manager.scrape_all()

    # Save to JSON
    if jobs:
        output_file = manager.save_to_json(jobs)

        # Print sample of results
        print(f"\nSample of first 3 jobs:")
        print("-" * 60)
        for job in jobs[:3]:
            print(f"Title: {job['title']}")
            print(f"Company: {job['company']}")
            print(f"Location: {job['location']}")
            print(f"Platform: {job['platform']}")
            print(f"URL: {job['url']}")
            print("-" * 60)
    else:
        print("\nNo matching jobs found!")


if __name__ == '__main__':
    main()
