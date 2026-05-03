from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from fake_useragent import UserAgent
from loguru import logger
from config.settings import settings
import asyncio
import time


class PlaywrightScraper:
    def __init__(self, headless: bool = True, proxy_url: str = None):
        self.headless = headless
        self.proxy_url = proxy_url
        self.playwright = None
        self.browser: Browser = None
        self.context: BrowserContext = None
        self.page: Page = None
        self.ua = UserAgent()

    async def start(self):
        logger.info("Starting Playwright browser...")
        self.playwright = await async_playwright().start()

        launch_args = {
            "headless": self.headless,
            "args": [
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
            ]
        }

        if self.proxy_url:
            launch_args["proxy"] = {"server": self.proxy_url}

        self.browser = await self.playwright.chromium.launch(**launch_args)

        self.context = await self.browser.new_context(
            user_agent=self.ua.random,
            viewport={"width": 1920, "height": 1080},
            locale="es-PE",
        )

        await self.context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
            window.chrome = { runtime: {} };
        """)

        logger.info("Browser started successfully")

    async def new_page(self) -> Page:
        if not self.context:
            await self.start()
        self.page = await self.context.new_page()
        return self.page

    async def goto_with_retry(self, url: str, max_retries: int = None) -> bool:
        if max_retries is None:
            max_retries = self.settings.MAX_RETRIES if hasattr(self, 'settings') else 3

        for attempt in range(max_retries):
            try:
                logger.info(f"Navigating to: {url} (attempt {attempt + 1}/{max_retries})")
                response = await self.page.goto(url, wait_until="domcontentloaded", timeout=30000)

                if response.status == 404:
                    logger.error(f"Page not found: {url}")
                    return False

                if response.status == 403:
                    logger.warning(f"Access forbidden, waiting before retry: {url}")
                    await asyncio.sleep(5 * (attempt + 1))
                    continue

                await self.page.wait_for_load_state("networkidle", timeout=15000)
                logger.info(f"Page loaded successfully: {url}")
                return True

            except Exception as e:
                logger.warning(f"Error loading page (attempt {attempt + 1}): {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(3 * (attempt + 1))
                else:
                    logger.error(f"Failed to load page after {max_retries} attempts: {url}")
                    return False

        return False

    async def random_delay(self):
        delay = self.settings.REQUEST_DELAY if hasattr(self, 'settings') else 2.0
        await asyncio.sleep(delay + (time.time() % 2))

    async def close(self):
        if self.browser:
            await self.browser.close()
            logger.info("Browser closed")
        if self.playwright:
            await self.playwright.stop()
