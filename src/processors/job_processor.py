import re
from loguru import logger
from thefuzz import fuzz
from config.settings import settings


class JobFilter:
    def __init__(self):
        self.keywords = settings.KEYWORDS_DATA
        self.pattern = self._build_regex_pattern()

    def _build_regex_pattern(self) -> re.Pattern:
        escaped_keywords = [re.escape(kw) for kw in self.keywords]
        pattern_str = r'\b(?:' + '|'.join(escaped_keywords) + r')\b'
        return re.compile(pattern_str, re.IGNORECASE)

    def is_tech_role(self, title: str, description: str = "") -> tuple[bool, list[str]]:
        text = f"{title} {description}".lower()
        matched = []

        for match in self.pattern.finditer(text):
            keyword = match.group(0).lower()
            if keyword not in matched:
                matched.append(keyword)

        return len(matched) > 0, matched

    def filter_jobs(self, jobs: list) -> list:
        filtered = []

        for job in jobs:
            is_tech, keywords = self.is_tech_role(job.title, job.description or "")

            if is_tech:
                job.is_tech_role = True
                job.matched_keywords = ",".join(keywords)
                filtered.append(job)
                logger.info(f"Matched: '{job.title}' - Keywords: {', '.join(keywords)}")
            else:
                logger.debug(f"Filtered out: '{job.title}'")

        logger.info(f"Filtering: {len(jobs)} -> {len(filtered)} tech jobs")
        return filtered


class JobDeduplicator:
    def __init__(self, threshold: int = None):
        self.threshold = threshold or settings.FUZZY_THRESHOLD

    def deduplicate(self, jobs: list) -> list:
        if len(jobs) <= 1:
            return jobs

        unique_jobs = []
        matched_pairs = []

        for job in jobs:
            is_duplicate = False

            for unique_job in unique_jobs:
                similarity = self._calculate_similarity(job, unique_job)

                if similarity >= self.threshold:
                    is_duplicate = True

                    if self._should_replace(unique_job, job):
                        idx = unique_jobs.index(unique_job)
                        unique_jobs[idx] = job

                    matched_pairs.append((job.title, unique_job.title, similarity))
                    break

            if not is_duplicate:
                unique_jobs.append(job)

        logger.info(f"Deduplication: {len(jobs)} -> {len(unique_jobs)} unique jobs")
        logger.info(f"Found {len(matched_pairs)} duplicate pairs")

        for orig, dup, score in matched_pairs[:10]:
            logger.debug(f"  Duplicate: '{orig}' ~ '{dup}' ({score}%)")

        return unique_jobs

    def _calculate_similarity(self, job1, job2) -> int:
        title_sim = fuzz.ratio(job1.title.lower(), job2.title.lower())
        location_sim = fuzz.ratio(
            (job1.location or "").lower(),
            (job2.location or "").lower(),
        )

        return int(title_sim * 0.8 + location_sim * 0.2)

    def _should_replace(self, existing, new) -> bool:
        priority_map = settings.SOURCE_PRIORITY
        existing_priority = priority_map.get(existing.source, 3)
        new_priority = priority_map.get(new.source, 3)

        return new_priority < existing_priority
