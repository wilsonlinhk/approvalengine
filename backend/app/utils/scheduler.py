import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.db import AsyncSessionLocal
from app.models.approval import (
    ApprovalInstance,
    ApprovalInstanceStatus,
    ApprovalRecord,
    ApprovalRecordStatus,
)
from app.utils.notifications import notify_user

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()


async def process_reminders_and_escalations() -> None:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    reminder_threshold = now - timedelta(hours=settings.reminder_hours)
    escalation_threshold = now - timedelta(hours=settings.escalation_hours)

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(ApprovalRecord)
            .join(ApprovalInstance)
            .where(
                ApprovalRecord.status == ApprovalRecordStatus.PENDING.value,
                ApprovalInstance.status == ApprovalInstanceStatus.PENDING.value,
                ApprovalRecord.stage_order == ApprovalInstance.current_stage_order,
            )
            .options(selectinload(ApprovalRecord.instance))
        )
        records = result.scalars().all()

        for record in records:
            created = record.created_at
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)

            if record.reminder_sent_at is None and created <= reminder_threshold:
                await notify_user(
                    db,
                    user_id=record.assigned_approver_id,
                    title="Approval reminder",
                    message=f"Pending approval at stage '{record.stage_name}' is awaiting your decision.",
                    entity_type=record.instance.entity_type,
                    entity_id=record.instance.entity_id,
                    instance_id=record.instance_id,
                )
                record.reminder_sent_at = now
                logger.info("Sent reminder for record %s", record.id)

            if record.escalated_at is None and created <= escalation_threshold:
                await notify_user(
                    db,
                    user_id="admin",
                    title="Approval escalation",
                    message=f"Approval at stage '{record.stage_name}' has exceeded the escalation threshold.",
                    entity_type=record.instance.entity_type,
                    entity_id=record.instance.entity_id,
                    instance_id=record.instance_id,
                )
                record.escalated_at = now
                logger.info("Escalated record %s", record.id)

        await db.commit()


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
        logger.info("Approval reminder scheduler started")


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
