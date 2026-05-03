import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from playwright.sync_api import sync_playwright
from fake_useragent import UserAgent
from loguru import logger
import json
import time

COOKIES_FILE = "data/linkedin_cookies.json"


def save_linkedin_cookies():
    logger.info("=" * 60)
    logger.info("LINKEDIN LOGIN - Save Cookies")
    logger.info("=" * 60)
    logger.info("A browser will open. Please log in to LinkedIn manually.")
    logger.info("After logging in, press ENTER in this terminal to save cookies.")
    logger.info("=" * 60)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            user_agent=UserAgent().random,
            viewport={"width": 1920, "height": 1080},
        )

        page = context.new_page()
        page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded")

        logger.info("\n>> Browser opened. Please login to LinkedIn...")
        input(">> Press ENTER when you're logged in and seeing your feed: ")

        cookies = context.cookies()

        os.makedirs("data", exist_ok=True)
        with open(COOKIES_FILE, "w") as f:
            json.dump(cookies, f)

        logger.info(f"\nCookies saved to {COOKIES_FILE}")
        logger.info(f"Total cookies saved: {len(cookies)}")

        browser.close()

    logger.info("\nNow you can run the full pipeline with LinkedIn support!")


if __name__ == "__main__":
    save_linkedin_cookies()
