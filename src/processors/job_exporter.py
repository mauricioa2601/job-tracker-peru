import json
import csv
import os
from datetime import datetime
from loguru import logger


class JobExporter:
    def __init__(self, output_dir: str = "./output"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def export_json(self, jobs: list, filename: str = None):
        if not filename:
            filename = f"jobs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

        filepath = os.path.join(self.output_dir, filename)

        jobs_data = []
        for job in jobs:
            jobs_data.append({
                "title": getattr(job, 'title', ''),
                "company": getattr(job, 'company', ''),
                "url": getattr(job, 'url', ''),
                "source": getattr(job, 'source', ''),
                "location": getattr(job, 'location', 'N/A'),
                "description": (getattr(job, 'description', '') or '')[:500],
                "relevance_score": getattr(job, 'relevance_score', 0),
                "matched_keywords": getattr(job, 'matched_keywords', ''),
                "categories": getattr(job, 'categories', []),
                "posted_date": str(getattr(job, 'posted_date', '')),
                "fingerprint": getattr(job, 'fingerprint', ''),
                "scraped_at": datetime.now().isoformat(),
            })

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(jobs_data, f, indent=2, ensure_ascii=False)

        logger.info(f"Exported {len(jobs)} jobs to JSON: {filepath}")
        return filepath

    def export_csv(self, jobs: list, filename: str = None):
        if not filename:
            filename = f"jobs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

        filepath = os.path.join(self.output_dir, filename)

        with open(filepath, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Titulo", "Empresa", "Ubicacion", "Fuente",
                "URL", "Keywords", "Score", "Categorias",
            ])

            for job in jobs:
                writer.writerow([
                    getattr(job, 'title', ''),
                    getattr(job, 'company', ''),
                    getattr(job, 'location', 'N/A'),
                    getattr(job, 'source', ''),
                    getattr(job, 'url', ''),
                    getattr(job, 'matched_keywords', ''),
                    getattr(job, 'relevance_score', 0),
                    ", ".join(getattr(job, 'categories', [])),
                ])

        logger.info(f"Exported {len(jobs)} jobs to CSV: {filepath}")
        return filepath

    def export_summary(self, jobs: list):
        filepath = os.path.join(self.output_dir, f"summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")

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

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"RESUMEN DE OFERTAS - {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
            f.write(f"{'='*60}\n")
            f.write(f"Total ofertas tech: {len(jobs)}\n\n")

            f.write("POR FUENTE:\n")
            for source, count in sorted(by_source.items(), key=lambda x: x[1], reverse=True):
                f.write(f"  {source}: {count}\n")

            f.write(f"\nPOR CATEGORIA:\n")
            for cat, count in sorted(by_category.items(), key=lambda x: x[1], reverse=True):
                f.write(f"  {cat}: {count}\n")

            f.write(f"\nPOR EMPRESA (Top 15):\n")
            for company, count in sorted(by_company.items(), key=lambda x: x[1], reverse=True)[:15]:
                f.write(f"  {company}: {count}\n")

            f.write(f"\nTOP OFERTAS POR RELEVANCIA:\n")
            sorted_jobs = sorted(jobs, key=lambda j: getattr(j, 'relevance_score', 0), reverse=True)
            for i, job in enumerate(sorted_jobs[:20], 1):
                f.write(f"  {i}. [{getattr(job, 'relevance_score', 0):2d}] {getattr(job, 'title', '')} @ {getattr(job, 'company', '')}\n")

        logger.info(f"Summary exported to {filepath}")
        return filepath
