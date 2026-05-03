from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "sqlite:///./data/job_tracker.db"
    DB_TYPE: str = "sqlite"  # sqlite or postgresql

    # Scraping
    SCRAPE_TIMEOUT: int = 30  # seconds
    HEADLESS_BROWSER: bool = True
    MAX_RETRIES: int = 3
    REQUEST_DELAY: float = 2.0  # seconds between requests to avoid blocking

    # Proxies (optional)
    PROXY_URL: Optional[str] = None

    # Proxies (optional)
    PROXY_URL: Optional[str] = None

    # Job filters
    KEYWORDS_DATA: list = [
        "data engineer", "ingeniero de datos", "data analyst", "analista de datos",
        "data scientist", "científico de datos", "bi analyst", "analista bi",
        "business intelligence", "big data", "machine learning", "aprendizaje automático",
        "artificial intelligence", "inteligencia artificial", "python", "sql",
        "etl", "data warehouse", "almacén de datos", "data analytics",
        "analítica de datos", "power bi", "tableau", "spark", "hadoop",
        "cloud data", "datos en la nube", "ia", "ai engineer"
    ]

    # Deduplication threshold
    FUZZY_THRESHOLD: int = 85

    # Priority order for sources
    SOURCE_PRIORITY: dict = {
        "official": 1,
        "linkedin": 2,
        "third_party": 3
    }

    # Schedule (cron expression for weekly runs)
    SCHEDULE: str = "0 9 * * 1"  # Monday at 9 AM

    # Output
    OUTPUT_DIR: str = "./output"
    DATA_DIR: str = "./data"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
