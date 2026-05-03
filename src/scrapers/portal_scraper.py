from playwright.async_api import Page
from bs4 import BeautifulSoup
from loguru import logger
from src.scrapers.playwright_scraper import PlaywrightScraper
from src.scrapers.base_scraper import JobListing
from config.settings import settings
import asyncio
import urllib.parse


class PortalScraper(PlaywrightScraper):
    PORTALS = {
        "bumeran": {
            "base": "https://www.bumeran.com.pe",
            "search_url": "https://www.bumeran.com.pe/empleos/search?q={query}",
        },
        "computrabajo": {
            "base": "https://www.computrabajo.com.pe",
            "search_url": "https://www.computrabajo.com.pe/search?q={query}",
        },
        "indeed": {
            "base": "https://pe.indeed.com",
            "search_url": "https://pe.indeed.com/jobs?q={query}&l=Peru",
        },
    }

    def __init__(self, headless: bool = True, proxy_url: str = None):
        super().__init__(headless, proxy_url)
        self.settings = settings

    async def scrape_portals(self, keywords: list = None) -> list[JobListing]:
        if keywords is None:
            keywords = ["data engineer", "analista de datos", "business intelligence"]

        all_jobs = []

        for portal_name, portal_config in self.PORTALS.items():
            logger.info(f"Scraping {portal_name}...")

            try:
                await self.start()

                for keyword in keywords:
                    query = urllib.parse.quote(keyword)
                    url = portal_config["search_url"].format(query=query)

                    logger.info(f"  Searching '{keyword}' on {portal_name}")

                    page = await self.new_page()
                    success = await self.goto_with_retry(url)

                    if not success:
                        logger.warning(f"  Failed to load {portal_name}")
                        continue

                    await asyncio.sleep(3)

                    if portal_name == "bumeran":
                        jobs = await self._scrape_bumeran(page, portal_config["base"])
                    elif portal_name == "computrabajo":
                        jobs = await self._scrape_computrabajo(page, portal_config["base"])
                    elif portal_name == "indeed":
                        jobs = await self._scrape_indeed(page, portal_config["base"])

                    all_jobs.extend(jobs)
                    logger.info(f"  Found {len(jobs)} jobs for '{keyword}'")

                    await asyncio.sleep(3)

                await self.close()

            except Exception as e:
                logger.error(f"Error scraping {portal_name}: {e}")
                await self.close()

        logger.info(f"Total jobs from portals: {len(all_jobs)}")
        return all_jobs

    async def _scrape_bumeran(self, page: Page, base_url: str) -> list[JobListing]:
        jobs = []
        try:
            content = await page.content()
            soup = BeautifulSoup(content, "lxml")

            job_cards = soup.select('.vacancy, .vacancy-offer, [class*="vacancy"]')

            if not job_cards:
                job_cards = soup.select('a[href*="empleo"]')

            for card in job_cards[:30]:
                title_el = card.select_one('.title, h2, h3, a')
                if not title_el:
                    continue

                title = title_el.get_text(strip=True)
                link = title_el.get("href", "") if title_el.name == "a" else title_el.parent.get("href", "")

                if not link:
                    link_a = card.select_one('a')
                    if link_a:
                        link = link_a.get("href", "")

                if len(title) < 5:
                    continue

                full_url = link if link.startswith("http") else base_url + link

                company_el = card.select_one('.company, .company-name, [class*="company"]')
                company = company_el.get_text(strip=True) if company_el else "Unknown"

                location_el = card.select_one('.location, [class*="location"]')
                location = location_el.get_text(strip=True) if location_el else "N/A"

                jobs.append(JobListing(
                    title=title,
                    company=company,
                    url=full_url,
                    source="third_party",
                    location=location,
                ))

        except Exception as e:
            logger.warning(f"Bumeran scraping error: {e}")

        return jobs

    async def _scrape_computrabajo(self, page: Page, base_url: str) -> list[JobListing]:
        jobs = []
        try:
            content = await page.content()
            soup = BeautifulSoup(content, "lxml")

            job_items = soup.select('.jobs__card, .job-result, [class*="job-card"]')

            if not job_items:
                job_items = soup.select('a[href*="ofertas-de-empleo"]')

            for item in job_items[:30]:
                title_el = item.select_one('h2, h3, .title, a')
                if not title_el:
                    continue

                title = title_el.get_text(strip=True)
                link = item.get("href", "") if item.name == "a" else ""

                if not link:
                    link_el = item.select_one('a')
                    if link_el:
                        link = link_el.get("href", "")

                if len(title) < 5:
                    continue

                full_url = link if link.startswith("http") else base_url + link

                company_el = item.select_one('.company, [class*="company"]')
                company = company_el.get_text(strip=True) if company_el else "Unknown"

                location_el = item.select_one('.location, [class*="location"]')
                location = location_el.get_text(strip=True) if location_el else "N/A"

                jobs.append(JobListing(
                    title=title,
                    company=company,
                    url=full_url,
                    source="third_party",
                    location=location,
                ))

        except Exception as e:
            logger.warning(f"Computrabajo scraping error: {e}")

        return jobs

    async def _scrape_indeed(self, page: Page, base_url: str) -> list[JobListing]:
        jobs = []
        try:
            content = await page.content()
            soup = BeautifulSoup(content, "lxml")

            job_cards = soup.select('.job_seen_beacon, .jobsearch-SerpJobCard, [data-jk]')

            for card in job_cards[:30]:
                link_el = card.select_one('a[href*="/viewjob"]')
                if not link_el:
                    continue

                title = link_el.get("title", "") or link_el.get_text(strip=True)
                link = link_el.get("href", "")

                if len(title) < 5:
                    continue

                full_url = link if link.startswith("http") else base_url + link

                company_el = card.select_one('.companyName, .company, [class*="company"]')
                company = company_el.get_text(strip=True) if company_el else "Unknown"

                location_el = card.select_one('.companyLocation, .location, [class*="location"]')
                location = location_el.get_text(strip=True) if location_el else "N/A"

                jobs.append(JobListing(
                    title=title,
                    company=company,
                    url=full_url,
                    source="third_party",
                    location=location,
                ))

        except Exception as e:
            logger.warning(f"Indeed scraping error: {e}")

        return jobs
