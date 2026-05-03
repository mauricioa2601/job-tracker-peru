import yaml
from pathlib import Path
from loguru import logger


def load_companies(yaml_path=None):
    if yaml_path is None:
        yaml_path = Path(__file__).parent.parent.parent / "config" / "companies.yaml"

    with open(yaml_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    companies = data.get("companies", [])
    logger.info(f"Loaded {len(companies)} companies from configuration")
    return companies


def get_companies_with_linkedin(companies):
    return [c for c in companies if c.get("linkedin")]


def get_companies_with_careers_page(companies):
    return [c for c in companies if c.get("careers_page")]


def get_companies_without_urls(companies):
    return [c for c in companies if not c.get("linkedin") and not c.get("careers_page")]
