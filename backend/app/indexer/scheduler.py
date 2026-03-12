import logging
import os

from apscheduler.schedulers.background import BackgroundScheduler  # 3.x only — NOT 4.x

logger = logging.getLogger(__name__)


def build_scheduler(index_all_sources_fn) -> BackgroundScheduler:
    """Create a BackgroundScheduler with one interval job for all sources.

    Interval is read from INDEX_INTERVAL_HOURS env var (default: 24).
    Pin to apscheduler>=3.11,<4.0 — 4.x removes BackgroundScheduler entirely.
    """
    scheduler = BackgroundScheduler()
    interval_hours = float(os.getenv("INDEX_INTERVAL_HOURS", "24"))
    scheduler.add_job(
        index_all_sources_fn,
        trigger="interval",
        hours=interval_hours,
        id="index_all_sources",
        replace_existing=True,
    )
    logger.info("Index scheduler configured: every %.1f hours", interval_hours)
    return scheduler
