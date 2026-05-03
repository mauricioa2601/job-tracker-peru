from playwright.async_api import Page
from bs4 import BeautifulSoup
from loguru import logger
from src.scrapers.playwright_scraper import PlaywrightScraper
from src.scrapers.base_scraper import JobListing
from config.settings import settings
import asyncio
import re


class CareersScraper(PlaywrightScraper):
    ATS_PATTERNS = {
        "workday": ["myworkdayjobs.com", "myworkday.com", "wd1.myworkday.com", "wd3.myworkday.com", "wd5.myworkday.com"],
        "sap_successfactors": ["successfactors.com", "sfaplatform.com"],
        "oracle": ["oraclecloud.com", "taleo.net"],
        "greenhouse": "boards.greenhouse.io",
        "lever": "lever.co",
        "ashbyhq": "jobs.ashbyhq.com",
    }

    def __init__(self, headless: bool = True, proxy_url: str = None):
        super().__init__(headless, proxy_url)
        self.settings = settings

    def detect_ats(self, url: str) -> str:
        url_lower = url.lower()
        for ats_name, pattern in self.ATS_PATTERNS.items():
            if isinstance(pattern, str):
                if pattern in url_lower:
                    return ats_name
            else:
                if any(p in url_lower for p in pattern):
                    return ats_name
        return "custom"

    async def scrape_jobs(self, company_name: str, url: str) -> list[JobListing]:
        ats_type = self.detect_ats(url)
        logger.info(f"Scraping {company_name} via {ats_type} ATS at {url}")

        jobs = []

        try:
            await self.start()
            page = await self.new_page()

            success = await self.goto_with_retry(url)
            if not success:
                logger.warning(f"Could not load careers page for {company_name}")
                return []

            await asyncio.sleep(3)

            if ats_type == "workday":
                jobs = await self._scrape_workday(page, company_name, url)
            elif ats_type == "sap_successfactors":
                jobs = await self._scrape_sap(page, company_name, url)
            elif ats_type == "greenhouse":
                jobs = await self._scrape_greenhouse(page, company_name, url)
            elif ats_type == "lever":
                jobs = await self._scrape_lever(page, company_name, url)
            else:
                jobs = await self._scrape_custom_page(page, company_name, url)

            logger.info(f"Found {len(jobs)} jobs for {company_name}")

        except Exception as e:
            logger.error(f"Error scraping {company_name}: {e}")
        finally:
            await self.close()

        return jobs

    async def _scrape_workday(self, page: Page, company_name: str, url: str) -> list[JobListing]:
        jobs = []
        try:
            await page.wait_for_selector('[data-automation-id="jobResults"]', timeout=10000)
            await asyncio.sleep(2)

            job_links = await page.query_selector_all('a[href*="/job/"]')
            seen_urls = set()

            for link in job_links:
                try:
                    href = await link.get_attribute("href") or ""
                    if not href or href in seen_urls:
                        continue

                    title = await link.inner_text()
                    title = title.strip()

                    if len(title) < 3 or len(title) > 150:
                        continue

                    full_url = href if href.startswith("http") else url.rstrip("/") + "/" + href.lstrip("/")
                    seen_urls.add(full_url)

                    location = "N/A"
                    try:
                        parent = await link.evaluate_handle("el => el.closest('li, [role=\"listitem\"], div')")
                        if parent:
                            loc_el = await parent.query_selector('[data-automation-id="locations"]')
                            if loc_el:
                                location = await loc_el.inner_text()
                    except:
                        pass

                    jobs.append(JobListing(
                        title=title,
                        company=company_name,
                        url=full_url,
                        source="official",
                        location=location.strip() if location else "N/A",
                    ))
                except Exception:
                    continue

            logger.info(f"Workday extracted {len(jobs)} job listings from {len(seen_urls)} unique URLs")

        except Exception as e:
            logger.warning(f"Workday scraping error: {e}")

        return jobs

    async def _scrape_sap(self, page: Page, company_name: str, url: str) -> list[JobListing]:
        jobs = []
        try:
            job_cards = await page.query_selector_all('.rc-job-list-item, .job-list-item, [data-job-id]')

            for card in job_cards:
                title_el = await card.query_selector('.job-title, h3, h2')
                title = await title_el.inner_text() if title_el else "Unknown"

                location_el = await card.query_selector('.location, .job-location')
                location = await location_el.inner_text() if location_el else "N/A"

                link_el = await card.query_selector('a')
                href = await link_el.get_attribute("href") if link_el else url

                jobs.append(JobListing(
                    title=title.strip(),
                    company=company_name,
                    url=href if href else url,
                    source="official",
                    location=location.strip(),
                ))

        except Exception as e:
            logger.warning(f"SAP scraping error: {e}")

        return jobs

    async def _scrape_greenhouse(self, page: Page, company_name: str, url: str) -> list[JobListing]:
        jobs = []
        try:
            job_links = await page.query_selector_all('a.opening-link, a[href*="https://boards.greenhouse.io"]')

            for link in job_links:
                title = await link.inner_text()
                href = await link.get_attribute("href")
                if title and href:
                    jobs.append(JobListing(
                        title=title.strip(),
                        company=company_name,
                        url=href,
                        source="official",
                    ))

            if not jobs:
                content = await page.content()
                soup = BeautifulSoup(content, "lxml")
                for section in soup.select('table tr, [class*="opening"]'):
                    title_el = section.select_one('a')
                    if title_el and title_el.get("href") and "greenhouse.io" in title_el.get("href", ""):
                        jobs.append(JobListing(
                            title=title_el.get_text(strip=True),
                            company=company_name,
                            url=title_el["href"],
                            source="official",
                        ))

        except Exception as e:
            logger.warning(f"Greenhouse scraping error: {e}")

        return jobs

    async def _scrape_lever(self, page: Page, company_name: str, url: str) -> list[JobListing]:
        jobs = []
        try:
            job_links = await page.query_selector_all('a[href*="lever.co"]')

            for link in job_links:
                title = await link.inner_text()
                href = await link.get_attribute("href")
                if title and href:
                    jobs.append(JobListing(
                        title=title.strip(),
                        company=company_name,
                        url=href,
                        source="official",
                    ))

        except Exception as e:
            logger.warning(f"Lever scraping error: {e}")

        return jobs

    async def _scrape_custom_page(self, page: Page, company_name: str, url: str) -> list[JobListing]:
        jobs = []

        try:
            await asyncio.sleep(2)

            content = await page.content()
            soup = BeautifulSoup(content, "lxml")

            job_links = soup.select(
                'a.job-link, a.career-title, a.job-title, '
                'a[href*="job"], a[href*="empleo"], a[href*="vacante"], '
                'a[href*="posicion"], a[href*="career"]'
            )

            valid_jobs = []
            job_url_patterns = [
                r'/job[s]?/', r'/vacante[s]?/', r'/empleo[s]?/',
                r'/posicion[es]?/', r'/oferta[s]?/', r'/career[s]?/',
                r'-\d+\.html', r'-\d+\.aspx', r'jobId=',
            ]

            for link in job_links:
                href = link.get("href", "")
                title = link.get_text(strip=True)

                if len(title) < 5 or len(title) > 150:
                    continue

                if not any(re.search(p, href, re.IGNORECASE) for p in job_url_patterns):
                    continue

                full_url = href if href.startswith("http") else url + href
                valid_jobs.append((title, full_url))

            seen_urls = set()
            for title, job_url in valid_jobs:
                if job_url not in seen_urls:
                    seen_urls.add(job_url)
                    jobs.append(JobListing(
                        title=title,
                        company=company_name,
                        url=job_url,
                        source="official",
                    ))

            if not jobs:
                logger.info(f"No job listings found on {company_name} page. It may be a landing page without actual jobs.")

        except Exception as e:
            logger.warning(f"Custom page scraping error: {e}")

        return jobs
