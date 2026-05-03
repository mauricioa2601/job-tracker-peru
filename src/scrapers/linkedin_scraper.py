from playwright.async_api import Page
from loguru import logger
from src.scrapers.playwright_scraper import PlaywrightScraper
from src.scrapers.base_scraper import JobListing
from config.settings import settings
import asyncio
import json
import os


class LinkedInScraperAuth(PlaywrightScraper):
    """LinkedIn scraper that uses saved cookies for authentication."""

    COOKIES_FILE = "data/linkedin_cookies.json"

    def __init__(self, headless: bool = True, proxy_url: str = None):
        super().__init__(headless, proxy_url)
        self.settings = settings
        self.base_url = "https://www.linkedin.com"

    async def save_cookies_from_browser(self, page: Page):
        cookies = await self.context.cookies()
        with open(self.COOKIES_FILE, "w") as f:
            json.dump(cookies, f)
        logger.info(f"Cookies saved to {self.COOKIES_FILE}")

    async def load_cookies(self):
        if not os.path.exists(self.COOKIES_FILE):
            return False

        with open(self.COOKIES_FILE, "r") as f:
            cookies = json.load(f)

        await self.context.add_cookies(cookies)
        logger.info("LinkedIn cookies loaded")
        return True

    async def search_company_jobs(self, company_name: str, company_linkedin: str) -> list[JobListing]:
        jobs = []

        if not company_linkedin:
            logger.warning(f"No LinkedIn URL for {company_name}, skipping")
            return []

        company_slug = self._extract_company_slug(company_linkedin)

        logger.info(f"Searching LinkedIn jobs for {company_name}")

        try:
            await self.start()

            if not await self.load_cookies():
                logger.warning(f"No LinkedIn cookies found. Run 'python src/scrapers/linkedin_login.py' first.")
                return []

            page = await self.new_page()

            await page.goto(self.base_url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(3)

            jobs_url = f"{self.base_url}/jobs/search/?f_C={company_slug}&geoId=103350134&keywords=data"
            success = await self.goto_with_retry(jobs_url)

            if not success:
                logger.warning(f"Could not load LinkedIn jobs for {company_name}")
                return []

            await asyncio.sleep(3)

            if await self._is_blocked(page):
                logger.warning(f"LinkedIn blocked (cookies expired) for {company_name}")
                return []

            jobs = await self._extract_jobs(page, company_name)
            logger.info(f"Found {len(jobs)} LinkedIn jobs for {company_name}")

        except Exception as e:
            logger.error(f"Error scraping LinkedIn for {company_name}: {e}")
        finally:
            await self.close()

        return jobs

    def _extract_company_slug(self, url: str) -> str:
        if "/company/" in url:
            return url.split("/company/")[-1].rstrip("/")
        return url.rstrip("/").split("/")[-1]

    async def _is_blocked(self, page: Page) -> bool:
        try:
            url = page.url
            if "checkpoint" in url or "captcha" in url or "restricted" in url:
                return True
            title = await page.title()
            if any(word in title.lower() for word in ["blocked", "restricted", "verify", "login", "sign in"]):
                return True
            return False
        except:
            return True

    async def _extract_jobs(self, page: Page, company_name: str) -> list[JobListing]:
        jobs = []
        try:
            await page.wait_for_selector('.job-card-container__link, .base-search-card__title', timeout=10000)
        except:
            logger.info(f"No job cards found on LinkedIn for {company_name}")
            return []

        job_cards = await page.query_selector_all('.job-card-container__link, .base-search-card__title')

        seen_urls = set()
        for card in job_cards[:20]:
            try:
                title = await card.inner_text()
                href = await card.get_attribute("href")

                if not href or href in seen_urls:
                    continue
                seen_urls.add(href)

                full_url = href if href.startswith("http") else self.base_url + href

                jobs.append(JobListing(
                    title=title.strip()[:500],
                    company=company_name,
                    url=full_url.split("?")[0],
                    source="linkedin",
                ))

                await asyncio.sleep(1)

            except Exception as e:
                logger.warning(f"Error extracting job card: {e}")
                continue

        return jobs
