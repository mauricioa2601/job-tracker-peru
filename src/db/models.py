from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, Boolean, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
from config.settings import settings

Base = declarative_base()


class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, unique=True)
    sector = Column(String(100))
    linkedin_url = Column(String(500))
    careers_page_url = Column(String(500))
    ats_type = Column(String(50), default="unknown")
    created_at = Column(DateTime, default=datetime.utcnow)

    jobs = relationship("Job", back_populates="company")

    def __repr__(self):
        return f"<Company(name='{self.name}', sector='{self.sector}')>"


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    company_id = Column(Integer, ForeignKey("companies.id"))
    title = Column(String(500), nullable=False)
    description = Column(Text)
    url = Column(String(1000), nullable=False)
    source = Column(String(50), nullable=False)  # official, linkedin, third_party
    location = Column(String(255))
    posted_date = Column(DateTime)
    is_tech_role = Column(Boolean, default=False)
    matched_keywords = Column(Text)  # comma-separated
    fingerprint = Column(String(255), unique=True)  # for deduplication
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    company = relationship("Company", back_populates="jobs")

    def __repr__(self):
        return f"<Job(title='{self.title}', company_id={self.company_id})>"


class JobMatch(Base):
    """Tracks deduplicated job matches across multiple sources."""
    __tablename__ = "job_matches"

    id = Column(Integer, primary_key=True, autoincrement=True)
    master_job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False)
    duplicate_job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False)
    similarity_score = Column(Integer)  # fuzzy match percentage
    matched_at = Column(DateTime, default=datetime.utcnow)

    master_job = relationship("Job", foreign_keys=[master_job_id])
    duplicate_job = relationship("Job", foreign_keys=[duplicate_job_id])

    def __repr__(self):
        return f"<JobMatch(master={self.master_job_id}, duplicate={self.duplicate_job_id})>"


def init_db():
    engine = create_engine(settings.DATABASE_URL)
    Base.metadata.create_all(engine)
    return engine


def get_session(engine):
    Session = sessionmaker(bind=engine)
    return Session()
