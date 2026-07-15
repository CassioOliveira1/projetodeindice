import logging
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.services.data_fetcher import fetch_all

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler()
last_sync: datetime | None = None


def _scheduled_sync():
    global last_sync
    logger.info("Scheduled sync started at %s", datetime.now())
    result = fetch_all()
    last_sync = datetime.now()
    logger.info("Scheduled sync finished: %s", result)


def start_scheduler():
    scheduler.add_job(
        _scheduled_sync,
        trigger=CronTrigger(hour=13, minute=0, day_of_week="mon-fri"),
        id="daily_sync",
        name="Daily BCB sync (13h)",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("Scheduler started — daily sync at 13:00 (mon-fri)")


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")


def run_sync_now() -> dict:
    global last_sync
    result = fetch_all()
    last_sync = datetime.now()
    return result


def get_last_sync() -> datetime | None:
    return last_sync
