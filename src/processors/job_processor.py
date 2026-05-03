import re
from loguru import logger
from thefuzz import fuzz
from config.settings import settings
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class TechKeywords:
    high_priority: list = field(default_factory=lambda: [
        "data engineer", "ingeniero de datos", "data scientist", "científico de datos",
        "data analyst", "analista de datos", "machine learning engineer",
        "ai engineer", "ingeniero de ia", "mlops", "big data engineer",
        "data architect", "arquitecto de datos", "analytics engineer",
        "business intelligence", "analista bi", "bi developer",
    ])
    medium_priority: list = field(default_factory=lambda: [
        "python", "sql", "spark", "hadoop", "airflow", "dbt",
        "tableau", "power bi", "looker", "snowflake", "databricks",
        "aws", "azure", "gcp", "cloud data", "etl", "data warehouse",
        "almacén de datos", "data pipeline", "pipeline de datos",
    ])
    low_priority: list = field(default_factory=lambda: [
        "inteligencia artificial", "artificial intelligence", "deep learning",
        "nlp", "computer vision", "data science", "ciencia de datos",
        "estadística", "statistics", "analytics", "analítica",
        "data governance", "gobernanza de datos",
    ])


class JobFilter:
    def __init__(self):
        self.tech_keywords = TechKeywords()
        self.all_keywords = (
            self.tech_keywords.high_priority +
            self.tech_keywords.medium_priority +
            self.tech_keywords.low_priority
        )
        self.pattern = self._build_regex_pattern()

    def _build_regex_pattern(self) -> re.Pattern:
        escaped = [re.escape(kw) for kw in self.all_keywords]
        return re.compile(r'\b(?:' + '|'.join(escaped) + r')\b', re.IGNORECASE)

    def score_and_filter(self, title: str, description: str = "") -> dict:
        text = f"{title} {description}".lower()
        matches = {"high": [], "medium": [], "low": []}

        for match in self.pattern.finditer(text):
            keyword = match.group(0).lower()
            if keyword in self.tech_keywords.high_priority:
                if keyword not in matches["high"]:
                    matches["high"].append(keyword)
            elif keyword in self.tech_keywords.medium_priority:
                if keyword not in matches["medium"]:
                    matches["medium"].append(keyword)
            else:
                if keyword not in matches["low"]:
                    matches["low"].append(keyword)

        score = len(matches["high"]) * 3 + len(matches["medium"]) * 2 + len(matches["low"]) * 1

        is_relevant = len(matches["high"]) > 0 or len(matches["medium"]) >= 2

        if not is_relevant and any(kw in title.lower() for kw in ["senior", "lead", "manager", "head", "director", "jefe"]):
            if len(matches["high"]) + len(matches["medium"]) > 0:
                is_relevant = True
                score += 5

        return {
            "is_relevant": is_relevant,
            "score": score,
            "matches": matches,
            "all_keywords": matches["high"] + matches["medium"] + matches["low"],
        }

    def filter_jobs(self, jobs: list) -> list:
        filtered = []

        for job in jobs:
            result = self.score_and_filter(job.title, job.description or "")

            if result["is_relevant"]:
                job.is_tech_role = True
                job.matched_keywords = ",".join(result["all_keywords"])
                job.relevance_score = result["score"]
                job.keyword_categories = {
                    "high": result["matches"]["high"],
                    "medium": result["matches"]["medium"],
                    "low": result["matches"]["low"],
                }
                filtered.append(job)

        filtered.sort(key=lambda j: getattr(j, "relevance_score", 0), reverse=True)

        logger.info(f"Filtering: {len(jobs)} -> {len(filtered)} tech jobs")
        return filtered


class JobDeduplicator:
    def __init__(self, threshold: int = None):
        self.threshold = threshold or settings.FUZZY_THRESHOLD

    def deduplicate(self, jobs: list) -> list:
        if len(jobs) <= 1:
            return jobs

        unique_jobs = []
        duplicates_removed = 0
        duplicate_log = []

        for job in jobs:
            is_duplicate = False
            matched_with = None
            match_score = 0

            for unique_job in unique_jobs:
                similarity = self._calculate_similarity(job, unique_job)

                if similarity >= self.threshold:
                    is_duplicate = True
                    matched_with = unique_job
                    match_score = similarity

                    if self._should_replace(unique_job, job):
                        idx = unique_jobs.index(unique_job)
                        unique_jobs[idx] = job

                    duplicate_log.append({
                        "duplicate": job.title,
                        "master": unique_job.title,
                        "score": similarity,
                        "sources": f"{job.source} vs {unique_job.source}",
                    })
                    break

            if is_duplicate:
                duplicates_removed += 1
            else:
                unique_jobs.append(job)

        logger.info(f"Deduplication: {len(jobs)} -> {len(unique_jobs)} unique jobs")
        logger.info(f"Duplicates removed: {duplicates_removed}")

        for log in duplicate_log[:15]:
            logger.debug(f"  '{log['duplicate']}' ~= '{log['master']}' ({log['score']}%) [{log['sources']}]")

        return unique_jobs

    def _calculate_similarity(self, job1, job2) -> int:
        title1 = self._normalize_title(job1.title)
        title2 = self._normalize_title(job2.title)

        title_sim = fuzz.token_set_ratio(title1, title2)
        location_sim = fuzz.ratio(
            self._normalize_location(job1.location or ""),
            self._normalize_location(job2.location or ""),
        )

        company_sim = fuzz.ratio(
            (job1.company or "").lower(),
            (job2.company or "").lower(),
        )

        if company_sim > 70:
            return int(title_sim * 0.7 + location_sim * 0.3)
        else:
            return int(title_sim * 0.6 + location_sim * 0.2 + company_sim * 0.2)

    def _normalize_title(self, title: str) -> str:
        title = title.lower()
        title = re.sub(r'\b(m|f|sr|sr\.|jr|jr\.|i|ii|iii|iv|senior|junior|lead|head)\b', '', title)
        title = re.sub(r'[^\w\s]', '', title)
        title = re.sub(r'\s+', ' ', title).strip()
        return title

    def _normalize_location(self, location: str) -> str:
        location = location.lower()
        location = re.sub(r'\b(remote|remoto|híbrido|hybrid|presencial)\b', '', location)
        return location.strip()

    def _should_replace(self, existing, new) -> bool:
        priority_map = settings.SOURCE_PRIORITY
        existing_priority = priority_map.get(existing.source, 3)
        new_priority = priority_map.get(new.source, 3)

        if new_priority < existing_priority:
            return True

        if new_priority == existing_priority:
            existing_score = getattr(existing, 'relevance_score', 0)
            new_score = getattr(new, 'relevance_score', 0)
            if new_score > existing_score:
                return True

            existing_desc_len = len(existing.description or "")
            new_desc_len = len(new.description or "")
            if new_desc_len > existing_desc_len + 100:
                return True

        return False


class JobCategorizer:
    def __init__(self):
        self.categories = {
            "Data Engineering": ["data engineer", "ingeniero de datos", "etl", "data pipeline", "big data", "spark", "airflow", "dbt"],
            "Business Intelligence": ["bi analyst", "analista bi", "business intelligence", "power bi", "tableau", "looker", "qlik"],
            "Data Science": ["data scientist", "científico de datos", "machine learning", "deep learning", "nlp", "computer vision"],
            "Data Analytics": ["data analyst", "analista de datos", "analytics", "analítica", "insights"],
            "AI/ML Engineering": ["ai engineer", "ingeniero de ia", "mlops", "machine learning engineer"],
            "Data Architecture": ["data architect", "arquitecto de datos", "data warehouse", "almacén de datos", "snowflake"],
            "Data Management": ["data governance", "gobernanza de datos", "data quality", "calidad de datos", "data steward"],
        }

    def categorize(self, job) -> list[str]:
        text = f"{job.title} {job.description or ''} {job.matched_keywords or ''}".lower()
        matched_categories = []

        for category, keywords in self.categories.items():
            if any(kw in text for kw in keywords):
                matched_categories.append(category)

        if not matched_categories:
            matched_categories.append("Other Data Role")

        return matched_categories
