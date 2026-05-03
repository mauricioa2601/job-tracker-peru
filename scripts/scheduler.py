import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import asyncio
import schedule
import time
from datetime import datetime
from loguru import logger
from main import JobTrackerPipeline

SCHEDULE_CONFIG = {
    "day": "monday",
    "time": "09:00",
    "timezone": "America/Lima",
}


def run_pipeline():
    logger.info("=" * 60)
    logger.info(f"SCHEDULED RUN - {datetime.now().isoformat()}")
    logger.info("=" * 60)

    async def _run():
        pipeline = JobTrackerPipeline()
        jobs = await pipeline.run_full_pipeline()
        return jobs

    try:
        jobs = asyncio.run(_run())
        logger.info(f"Scheduled run completed: {len(jobs)} jobs found")
    except Exception as e:
        logger.error(f"Scheduled run failed: {e}")


def main():
    day = SCHEDULE_CONFIG["day"]
    time_str = SCHEDULE_CONFIG["time"]

    logger.info(f"Scheduler configured: Every {day} at {time_str}")

    if day == "monday":
        schedule.every().monday.at(time_str).do(run_pipeline)
    elif day == "tuesday":
        schedule.every().tuesday.at(time_str).do(run_pipeline)
    elif day == "wednesday":
        schedule.every().wednesday.at(time_str).do(run_pipeline)
    elif day == "thursday":
        schedule.every().thursday.at(time_str).do(run_pipeline)
    elif day == "friday":
        schedule.every().friday.at(time_str).do(run_pipeline)
    else:
        schedule.every().week.at(f"{day} {time_str}").do(run_pipeline)

    logger.info("Scheduler started. Waiting for next run...")

    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    main()
