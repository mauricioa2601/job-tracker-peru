import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import asyncio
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
from src.scrapers.linkedin_scraper import LinkedInScraperAuth as LinkedInScraper
from src.scrapers.portal_scraper import PortalScraper
from src.scrapers.base_scraper import JobListing
from src.processors.job_processor import JobFilter, JobDeduplicator, JobCategorizer
from src.processors.job_exporter import JobExporter
from config.settings import settings


class JobTrackerPipeline:
    def __init__(self):
        self.engine = init_db()
        self.session = get_session(self.engine)
        self.filter = JobFilter()
        self.deduplicator = JobDeduplicator()
        self.categorizer = JobCategorizer()
        self.exporter = JobExporter()
        self.stats = {
            "careers_jobs": 0,
            "linkedin_jobs": 0,
            "portal_jobs": 0,
            "raw_total": 0,
            "filtered": 0,
            "deduplicated": 0,
        }

    async def run_full_pipeline(self):
        logger.info("=" * 70)
        logger.info("JOB TRACKER PERU - PIPELINE COMPLETO")
        logger.info(f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info("=" * 70)

        all_jobs = []

        all_jobs.extend(await self._scrape_careers())

        await asyncio.sleep(3)

        all_jobs.extend(await self._scrape_linkedin())

        await asyncio.sleep(3)

        all_jobs.extend(await self._scrape_portals())

        self.stats["raw_total"] = len(all_jobs)
        logger.info(f"\n{'='*70}")
        logger.info(f"EXTRACCION COMPLETADA - Total raw jobs: {self.stats['raw_total']}")
        logger.info(f"  Careers pages: {self.stats['careers_jobs']}")
        logger.info(f"  LinkedIn: {self.stats['linkedin_jobs']}")
        logger.info(f"  Portales: {self.stats['portal_jobs']}")

        logger.info(f"\n{'='*70}")
        logger.info("PROCESAMIENTO: Filtrado de roles tech")
        logger.info(f"{'='*70}")
        filtered = self.filter.filter_jobs(all_jobs)
        self.stats["filtered"] = len(filtered)

        logger.info(f"\n{'='*70}")
        logger.info("PROCESAMIENTO: Categorizacion")
        logger.info(f"{'='*70}")
        for job in filtered:
            job.categories = self.categorizer.categorize(job)

        logger.info(f"\n{'='*70}")
        logger.info("PROCESAMIENTO: Deduplicacion fuzzy")
        logger.info(f"{'='*70}")
        deduplicated = self.deduplicator.deduplicate(filtered)
        self.stats["deduplicated"] = len(deduplicated)

        self._insert_to_db(deduplicated)

        self.exporter.export_json(deduplicated)
        self.exporter.export_csv(deduplicated)
        self.exporter.export_summary(deduplicated)

        self._print_final_summary(deduplicated)

        self.session.close()

        return deduplicated

    async def _scrape_careers(self):
        logger.info("\n[1/3] Scraping de Paginas Oficiales")

        companies = load_companies()
        companies_with_careers = get_companies_with_careers_page(companies)

        if not companies_with_careers:
            return []

        jobs = []
        for company in companies_with_careers:
            name = company["name"]
            url = company["careers_page"]

            if not url:
                continue

            logger.info(f"  >> {name}")
            scraper = CareersScraper(headless=settings.HEADLESS_BROWSER)
            company_jobs = await scraper.scrape_jobs(name, url)
            jobs.extend(company_jobs)
            logger.info(f"  Found {len(company_jobs)} jobs")

            await asyncio.sleep(3)

        self.stats["careers_jobs"] = len(jobs)
        return jobs

    async def _scrape_linkedin(self):
        logger.info("\n[2/3] Scraping de LinkedIn")

        companies = load_companies()
        companies_with_linkedin = get_companies_with_linkedin(companies)

        if not companies_with_linkedin:
            return []

        jobs = []
        for company in companies_with_linkedin:
            name = company["name"]
            linkedin_url = company["linkedin"]

            if not linkedin_url:
                continue

            logger.info(f"  >> {name}")
            scraper = LinkedInScraper(headless=settings.HEADLESS_BROWSER)
            company_jobs = await scraper.search_company_jobs(name, linkedin_url)
            jobs.extend(company_jobs)
            logger.info(f"  Found {len(company_jobs)} jobs")

            await asyncio.sleep(5)

        self.stats["linkedin_jobs"] = len(jobs)
        return jobs

    async def _scrape_portals(self):
        logger.info("\n[3/3] Scraping de Portales (Bumeran, Computrabajo, Indeed)")

        scraper = PortalScraper(headless=settings.HEADLESS_BROWSER)
        jobs = await scraper.scrape_portals()

        self.stats["portal_jobs"] = len(jobs)
        return jobs

    def _insert_to_db(self, jobs: list):
        try:
            inserted = 0
            for job in jobs:
                fingerprint = job.generate_fingerprint()

                existing = self.session.query(Job).filter(
                    Job.fingerprint == fingerprint,
                    Job.source == job.source,
                ).first()

                if existing:
                    existing.updated_at = datetime.utcnow()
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
            logger.info(f"\nBD: {inserted} nuevos jobs insertados")

        except Exception as e:
            self.session.rollback()
            logger.error(f"Error en BD: {e}")

    def _print_final_summary(self, jobs: list):
        by_source = {}
        by_category = {}
        by_company = {}

        for job in jobs:
            source = getattr(job, 'source', 'unknown')
            by_source[source] = by_source.get(source, 0) + 1

            for cat in getattr(job, 'categories', []):
                by_category[cat] = by_category.get(cat, 0) + 1

            company = getattr(job, 'company', 'Unknown')
            by_company[company] = by_company.get(company, 0) + 1

        logger.info("\n" + "=" * 70)
        logger.info("RESUMEN FINAL")
        logger.info("=" * 70)
        logger.info(f"Jobs raw: {self.stats['raw_total']}")
        logger.info(f"Jobs filtrados (tech): {self.stats['filtered']}")
        logger.info(f"Jobs unicos (dedup): {self.stats['deduplicated']}")

        logger.info(f"\nPOR FUENTE:")
        for source, count in sorted(by_source.items(), key=lambda x: x[1], reverse=True):
            logger.info(f"  {source}: {count}")

        logger.info(f"\nPOR CATEGORIA:")
        for cat, count in sorted(by_category.items(), key=lambda x: x[1], reverse=True):
            logger.info(f"  {cat}: {count}")

        logger.info(f"\nTOP EMPRESAS:")
        for company, count in sorted(by_company.items(), key=lambda x: x[1], reverse=True)[:10]:
            logger.info(f"  {company}: {count}")

        if jobs:
            logger.info(f"\nTOP 10 OFERTAS POR RELEVANCIA:")
            sorted_jobs = sorted(jobs, key=lambda j: getattr(j, 'relevance_score', 0), reverse=True)
            for i, job in enumerate(sorted_jobs[:10], 1):
                score = getattr(job, 'relevance_score', 0)
                logger.info(f"  {i}. [{score:2d}] {job.title} @ {job.company} [{job.source}]")

        logger.info("=" * 70)


async def main():
    pipeline = JobTrackerPipeline()
    await pipeline.run_full_pipeline()


if __name__ == "__main__":
    asyncio.run(main())
