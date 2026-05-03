import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import yaml
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.db.models import Base, Company
from config.settings import settings
from loguru import logger


def load_companies_from_yaml(yaml_path="config/companies.yaml"):
    with open(yaml_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data.get("companies", [])


def init_database():
    logger.info(f"Initializing database: {settings.DATABASE_URL}")
    engine = create_engine(settings.DATABASE_URL)
    Base.metadata.create_all(engine)
    logger.info("Database tables created successfully")
    return engine


def populate_companies(engine, companies_data):
    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        existing_count = session.query(Company).count()
        if existing_count > 0:
            logger.info(f"Database already has {existing_count} companies. Skipping population.")
            return

        companies_to_insert = []
        for company_data in companies_data:
            company = Company(
                name=company_data["name"],
                sector=company_data.get("sector", ""),
                linkedin_url=company_data.get("linkedin", ""),
                careers_page_url=company_data.get("careers_page", ""),
                ats_type=company_data.get("ats_type", "unknown"),
            )
            companies_to_insert.append(company)

        session.bulk_save_objects(companies_to_insert)
        session.commit()
        logger.info(f"Successfully inserted {len(companies_to_insert)} companies")

    except Exception as e:
        session.rollback()
        logger.error(f"Error populating companies: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    logger.info("Starting database initialization...")
    engine = init_database()
    companies = load_companies_from_yaml()
    populate_companies(engine, companies)
    logger.info("Database initialization completed!")
