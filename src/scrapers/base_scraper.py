from abc import ABC, abstractmethod
from typing import Optional
from dataclasses import dataclass
from datetime import datetime
import hashlib


@dataclass
class JobListing:
    title: str
    company: str
    url: str
    source: str  # official, linkedin, third_party
    location: Optional[str] = None
    description: Optional[str] = None
    posted_date: Optional[datetime] = None
    raw_html: Optional[str] = None

    def generate_fingerprint(self) -> str:
        content = f"{self.title.lower().strip()}|{self.company.lower().strip()}|{self.location or ''}".encode()
        return hashlib.md5(content).hexdigest()


class BaseScraper(ABC):
    def __init__(self, settings):
        self.settings = settings
        self.browser = None
        self.context = None
        self.page = None

    @abstractmethod
    async def scrape(self, company_name: str, url: str) -> list[JobListing]:
        pass

    @abstractmethod
    async def close(self):
        pass
