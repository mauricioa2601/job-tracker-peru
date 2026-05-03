import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.utils.company_loader import (
    load_companies,
    get_companies_with_linkedin,
    get_companies_with_careers_page,
    get_companies_without_urls,
)
from loguru import logger


def analyze_companies():
    companies = load_companies()
    total = len(companies)

    with_linkedin = get_companies_with_linkedin(companies)
    with_careers = get_companies_with_careers_page(companies)
    without_urls = get_companies_without_urls(companies)

    logger.info(f"{'='*60}")
    logger.info(f"ANÁLISIS DE EMPRESAS ({total} total)")
    logger.info(f"{'='*60}")
    logger.info(f"Con LinkedIn: {len(with_linkedin)}")
    logger.info(f"Con Careers Page: {len(with_careers)}")
    logger.info(f"Sin URLs (requieren investigación): {len(without_urls)}")
    logger.info(f"{'='*60}")

    logger.info("\nEMPRESAS SIN URLs (necesitan investigación):")
    for company in without_urls:
        logger.info(f"  - {company['name']} ({company['sector']})")

    return {
        "total": total,
        "with_linkedin": len(with_linkedin),
        "with_careers": len(with_careers),
        "without_urls": len(without_urls),
    }


if __name__ == "__main__":
    analyze_companies()
