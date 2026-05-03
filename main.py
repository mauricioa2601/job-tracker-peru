import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import asyncio
import json
from datetime import datetime
from loguru import logger
from sqlalchemy.orm import Session

from src.db.models import Job, init_db, get_session
from src.utils.company_loader import (
    load_companies,
    get_companies_with_careers_page,
    get_companies_with_linkedin,
)
from src.scrapers.careers_scraper import CareersScraper
from src.scrapers.linkedin_scraper import LinkedInScraper
from src.scrapers.portal_scraper import PortalScraper
from src.scrapers.base_scraper import JobListing
from src.processors.job_processor import JobFilter, JobDeduplicator
from config.settings import settings


class JobTrackerPipeline:
    def __init__(self):
        self.engine = init_db()
        self.session = get_session(self.engine)
        self.filter = JobFilter()
        self.deduplicator = JobDeduplicator()
        self.output_dir = settings.OUTPUT_DIR
        os.makedirs(self.output_dir, exist_ok=True)

    async def run_full_pipeline(self):
        logger.info("=" * 70)
        logger.info("JOB TRACKER PERÚ - EJECUTANDO PIPELINE COMPLETO")
        logger.info(f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info("=" * 70)

        all_jobs = []

        all_jobs.extend(await self._scrape_careers())

        await asyncio.sleep(5)

        all_jobs.extend(await self._scrape_linkedin())

        await asyncio.sleep(5)

        all_jobs.extend(await self._scrape_portals())

        logger.info(f"\n{'='*70}")
        logger.info(f"TOTAL RAW JOBS: {len(all_jobs)}")

        filtered = self.filter.filter_jobs(all_jobs)
        logger.info(f"TECH JOBS AFTER FILTERING: {len(filtered)}")

        deduplicated = self.deduplicator.deduplicate(filtered)
        logger.info(f"FINAL UNIQUE TECH JOBS: {len(deduplicated)}")

        self._save_results(deduplicated)
        self._insert_to_db(deduplicated)

        self._print_summary(deduplicated)

        self.session.close()

        return deduplicated

    async def _scrape_careers(self):
        logger.info("\n" + "=" * 70)
        logger.info("FASE 1: Scraping de Páginas Oficiales")
        logger.info("=" * 70)

        companies = load_companies()
        companies_with_careers = get_companies_with_careers_page(companies)

        if not companies_with_careers:
            logger.info("No companies with careers pages")
            return []

        jobs = []
        for company in companies_with_careers:
            name = company["name"]
            url = company["careers_page"]

            if not url:
                continue

            logger.info(f"\n  >> {name}")
            scraper = CareersScraper(headless=settings.HEADLESS_BROWSER)
            company_jobs = await scraper.scrape_jobs(name, url)
            jobs.extend(company_jobs)
            logger.info(f"  Found {len(company_jobs)} jobs")

            await asyncio.sleep(3)

        logger.info(f"\nCareers jobs: {len(jobs)}")
        return jobs

    async def _scrape_linkedin(self):
        logger.info("\n" + "=" * 70)
        logger.info("FASE 2: Scraping de LinkedIn")
        logger.info("=" * 70)

        companies = load_companies()
        companies_with_linkedin = get_companies_with_linkedin(companies)

        if not companies_with_linkedin:
            logger.info("No companies with LinkedIn URLs")
            return []

        jobs = []
        for company in companies_with_linkedin:
            name = company["name"]
            linkedin_url = company["linkedin"]

            if not linkedin_url:
                continue

            logger.info(f"\n  >> {name}")
            scraper = LinkedInScraper(headless=settings.HEADLESS_BROWSER)
            company_jobs = await scraper.search_company_jobs(name, linkedin_url)
            jobs.extend(company_jobs)
            logger.info(f"  Found {len(company_jobs)} jobs")

            await asyncio.sleep(8)

        logger.info(f"\nLinkedIn jobs: {len(jobs)}")
        return jobs

    async def _scrape_portals(self):
        logger.info("\n" + "=" * 70)
        logger.info("FASE 3: Scraping de Portales (Bumeran, Computrabajo, Indeed)")
        logger.info("=" * 70)

        scraper = PortalScraper(headless=settings.HEADLESS_BROWSER)
        jobs = await scraper.scrape_portals()

        logger.info(f"\nPortal jobs: {len(jobs)}")
        return jobs

    def _insert_to_db(self, jobs: list[JobListing]):
        try:
            inserted = 0
            for job in jobs:
                fingerprint = job.generate_fingerprint()

                existing = self.session.query(Job).filter(
                    Job.fingerprint == fingerprint,
                    Job.source == job.source,
                ).first()

                if existing:
                    continue

                db_job = Job(
                    title=job.title[:500],
                    company_id=None,
                    description=(job.description or "")[:5000],
                    url=job.url[:1000],
                    source=job.source,
                    location=(job.location or "")[:255],
                    posted_date=job.posted_date,
                    is_tech_role=True,
                    matched_keywords=getattr(job, 'matched_keywords', ''),
                    fingerprint=fingerprint,
                )

                self.session.add(db_job)
                inserted += 1

            self.session.commit()
            logger.info(f"Inserted {inserted} new jobs to database")

        except Exception as e:
            self.session.rollback()
            logger.error(f"Error inserting jobs to DB: {e}")

    def _save_results(self, jobs: list[JobListing]):
        if not jobs:
            return

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = os.path.join(self.output_dir, f"jobs_{timestamp}.json")

        jobs_data = []
        for job in jobs:
            jobs_data.append({
                "title": job.title,
                "company": job.company,
                "url": job.url,
                "source": job.source,
                "location": getattr(job, 'location', 'N/A'),
                "matched_keywords": getattr(job, 'matched_keywords', ''),
                "fingerprint": job.generate_fingerprint(),
                "scraped_at": timestamp,
            })

        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(jobs_data, f, indent=2, ensure_ascii=False)

        logger.info(f"Results saved to {output_file}")

    def _print_summary(self, jobs: list[JobListing]):
        logger.info("\n" + "=" * 70)
        logger.info("RESUMEN FINAL")
        logger.info("=" * 70)

        by_source = {}
        for job in jobs:
            by_source[job.source] = by_source.get(job.source, 0) + 1

        for source, count in sorted(by_source.items(), key=lambda x: x[1], reverse=True):
            logger.info(f"  {source}: {count}")

        logger.info(f"\nTotal tech jobs: {len(jobs)}")

        if jobs:
            logger.info("\nTop ofertas:")
            for i, job in enumerate(jobs[:10], 1):
                logger.info(f"  {i}. {job.title} @ {job.company} [{job.source}]")

        logger.info("=" * 70)


async def main():
    pipeline = JobTrackerPipeline()
    await pipeline.run_full_pipeline()


if __name__ == "__main__":
    asyncio.run(main())
