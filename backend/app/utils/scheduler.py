import logging
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.db import AsyncSessionLocal
from app.services.role_assignee import process_assignee_escalations

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()


async def process_reminders_and_escalations() -> None:
    async with AsyncSessionLocal() as db:
        await process_assignee_escalations(db)
        await db.commit()
        logger.debug("Assignee escalation job completed at %s", datetime.now(timezone.utc))


def start_scheduler() -> None:
    if not scheduler.running:
        scheduler.add_job(
            process_reminders_and_escalations,
            "interval",
            hours=1,
            id="approval_reminders",
            replace_existing=True,
        )
        scheduler.start()
        logger.info("Approval assignee escalation scheduler started")


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
