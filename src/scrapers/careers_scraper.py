from playwright.async_api import Page
from bs4 import BeautifulSoup
from loguru import logger
from src.scrapers.playwright_scraper import PlaywrightScraper
from src.scrapers.base_scraper import JobListing
from config.settings import settings
from datetime import datetime
import asyncio


class CareersScraper(PlaywrightScraper):
    ATS_PATTERNS = {
        "workday": ["myworkdayjobs.com", "myworkday.com", "wd1.myworkday.com"],
        "sap_successfactors": ["successfactors.com", "sfaplatform.com"],
        "oracle": ["oraclecloud.com", "taleo.net"],
        "greenhouse": "boards.greenhouse.io",
        "lever": "lever.co",
        "ashbyhq": "jobs.ashbyhq.com",
        "bamboohr": "bamboohr.com/careers",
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
            else:
                jobs = await self._scrape_generic(page, company_name, url)

            logger.info(f"Found {len(jobs)} jobs for {company_name}")

        except Exception as e:
            logger.error(f"Error scraping {company_name}: {e}")
        finally:
            await self.close()

        return jobs

    async def _scrape_workday(self, page: Page, company_name: str, url: str) -> list[JobListing]:
        jobs = []
        try:
            job_items = await page.query_selector_all('a[data-automation-id="jobTitle"]')

            for item in job_items:
                title = await item.inner_text()
                href = await item.get_attribute("href")
                location_el = await item.query_selector('[data-automation-id="location"]')
                location = await location_el.inner_text() if location_el else "N/A"

                full_url = href if href.startswith("http") else url + href

                jobs.append(JobListing(
                    title=title.strip(),
                    company=company_name,
                    url=full_url,
                    source="official",
                    location=location.strip(),
                ))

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
            job_links = await page.query_selector('a[href^="https://boards.greenhouse.io"]')
            rows = await page.query_selector_all('.opening, tr[data-location]')

            for row in rows:
                link = await row.query_selector('a')
                if link:
                    title = await link.inner_text()
                    href = await link.get_attribute("href")
                    jobs.append(JobListing(
                        title=title.strip(),
                        company=company_name,
                        url=href,
                        source="official",
                    ))

        except Exception as e:
            logger.warning(f"Greenhouse scraping error: {e}")

        return jobs

    async def _scrape_generic(self, page: Page, company_name: str, url: str) -> list[JobListing]:
        jobs = []

        try:
            content = await page.content()
            soup = BeautifulSoup(content, "lxml")

            title_selectors = [
                "a.job-link", "a.career-title", "a.job-title",
                ".job-listing h3 a", ".vacancy h2 a", "table.jobs a",
                ".job-listings__item a", ".job-item__title a",
                ".jobs-list-item a", "h3 a[href*='job']",
                "a[href*='empleo']", "a[href*='trabajo']",
                "a[href*='vacante']", "a[href*='posicion']",
            ]

            found_links = []
            for selector in title_selectors:
                elements = soup.select(selector)
                for el in elements:
                    href = el.get("href", "")
                    title = el.get_text(strip=True)
                    if title and href and ("job" in href.lower() or "empleo" in href.lower() or "vacante" in href.lower() or "career" in href.lower() or len(title) > 5):
                        full_url = href if href.startswith("http") else url + href
                        found_links.append((title, full_url))

            seen = set()
            for title, job_url in found_links:
                if job_url not in seen:
                    seen.add(job_url)

                    jobs.append(JobListing(
                        title=title.strip(),
                        company=company_name,
                        url=job_url,
                        source="official",
                    ))

            if not jobs:
                logger.warning(f"No jobs found with standard selectors for {company_name}. Trying fallback...")
                jobs = await self._fallback_scrape(page, company_name, url)

        except Exception as e:
            logger.warning(f"Generic scraping error: {e}")

        return jobs

    async def _fallback_scrape(self, page: Page, company_name: str, url: str) -> list[JobListing]:
        jobs = []
        try:
            content = await page.content()
            soup = BeautifulSoup(content, "lxml")

            all_links = soup.find_all("a", href=True)
            job_keywords = ["job", "empleo", "vacante", "posicion", "career", "position", "careers", "trabaja"]

            for link in all_links:
                href = link.get("href", "").lower()
                title = link.get_text(strip=True)

                if any(kw in href for kw in job_keywords) and len(title) > 5:
                    full_url = link["href"] if link["href"].startswith("http") else url + link["href"]

                    jobs.append(JobListing(
                        title=title.strip(),
                        company=company_name,
                        url=full_url,
                        source="official",
                    ))

        except Exception as e:
            logger.warning(f"Fallback scraping error: {e}")

        return jobs
