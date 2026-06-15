"""Resolve approver roles to ordered users and handle assignee notifications."""

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models.approval import (
    ApprovalAuditLog,
    ApprovalInstance,
    ApprovalInstanceStatus,
    ApprovalRecord,
    ApprovalRecordStatus,
    ApprovalRoleMember,
    ApprovalWorkflowStage,
)
from app.utils.notifications import notify_user


def parse_assignee_chain(chain_json: Optional[str]) -> list[dict[str, Any]]:
    if not chain_json:
        return []
    try:
        data = json.loads(chain_json)
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    return data


def chain_entry(user_id: str, email: str, priority: int) -> dict[str, Any]:
    return {"user_id": user_id, "email": email, "priority": priority}


async def resolve_assignee_chain(
    db: AsyncSession,
    stage: ApprovalWorkflowStage,
    department_id: Optional[str] = None,
) -> list[dict[str, Any]]:
    if stage.approver_user_id:
        uid = stage.approver_user_id
        return [chain_entry(uid, f"{uid}@dev.local", 1)]

    if stage.approver_role:
        stmt = (
            select(ApprovalRoleMember)
            .where(
                ApprovalRoleMember.role == stage.approver_role,
                ApprovalRoleMember.is_active.is_(True),
            )
            .order_by(ApprovalRoleMember.priority.asc(), ApprovalRoleMember.id.asc())
        )
        result = await db.execute(stmt)
        members = list(result.scalars().all())

        if department_id:
            scoped = [m for m in members if m.department_id is None or m.department_id == department_id]
            if scoped:
                members = scoped

        if members:
            return [
                chain_entry(m.user_id, m.email, m.priority)
                for m in members
            ]

    return [chain_entry("admin", "admin@dev.local", 1)]


async def notify_assignee(
    db: AsyncSession,
    *,
    assignee: dict[str, Any],
    title: str,
    message: str,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    instance_id: Optional[int] = None,
) -> None:
    email = assignee.get("email") or None
    if email and email.endswith("@dev.local"):
        settings = get_settings()
        if not settings.email_enabled:
            email = None
    await notify_user(
        db,
        user_id=assignee["user_id"],
        title=title,
        message=message,
        entity_type=entity_type,
        entity_id=entity_id,
        instance_id=instance_id,
        email=email,
    )


def _aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


async def process_assignee_escalations(db: AsyncSession) -> None:
    """Remind current assignee, then escalate to next priority user on stage timeout."""
    settings = get_settings()
    now = datetime.now(timezone.utc)

    result = await db.execute(
        select(ApprovalRecord)
        .join(ApprovalInstance)
        .where(
            ApprovalRecord.status == ApprovalRecordStatus.PENDING.value,
            ApprovalInstance.status == ApprovalInstanceStatus.PENDING.value,
            ApprovalRecord.stage_order == ApprovalInstance.current_stage_order,
            ApprovalRecord.current_notified_at.isnot(None),
        )
        .options(selectinload(ApprovalRecord.instance))
    )
    records = result.scalars().all()

    for record in records:
        chain = parse_assignee_chain(record.assignee_chain_json)
        if not chain:
            continue

        notified_at = _aware(record.current_notified_at)  # type: ignore[arg-type]
        timeout_hours = record.stage_timeout_hours or settings.escalation_hours
        reminder_hours = settings.reminder_hours

        elapsed = now - notified_at

        if (
            record.reminder_sent_at is None
            and elapsed >= timedelta(hours=reminder_hours)
            and elapsed < timedelta(hours=timeout_hours)
        ):
            idx = record.current_assignee_index
            if 0 <= idx < len(chain):
                await notify_assignee(
                    db,
                    assignee=chain[idx],
                    title="Approval reminder",
                    message=f"Pending approval at stage '{record.stage_name}' is awaiting your decision.",
                    entity_type=record.instance.entity_type if record.instance else None,
                    entity_id=record.instance.entity_id if record.instance else None,
                    instance_id=record.instance_id,
                )
                record.reminder_sent_at = now

        if elapsed < timedelta(hours=timeout_hours):
            continue

        idx = record.current_assignee_index
        next_idx = idx + 1

        if next_idx < len(chain):
            record.current_assignee_index = next_idx
            record.assigned_approver_id = chain[next_idx]["user_id"]
            record.current_notified_at = now
            record.reminder_sent_at = None

            await notify_assignee(
                db,
                assignee=chain[next_idx],
                title="Approval required",
                message=(
                    f"Approval escalated to you at stage '{record.stage_name}' "
                    f"(priority {chain[next_idx]['priority']})."
                ),
                entity_type=record.instance.entity_type if record.instance else None,
                entity_id=record.instance.entity_id if record.instance else None,
                instance_id=record.instance_id,
            )

            db.add(
                ApprovalAuditLog(
                    entity_type=record.instance.entity_type if record.instance else "",
                    entity_id=record.instance.entity_id if record.instance else 0,
                    instance_id=record.instance_id,
                    action="assignee_escalated",
                    actor_id="system",
                    details_json=json.dumps(
                        {
                            "from_user": chain[idx]["user_id"],
                            "to_user": chain[next_idx]["user_id"],
                            "stage_order": record.stage_order,
                            "stage_name": record.stage_name,
                        }
                    ),
                )
            )
        elif record.escalated_at is None:
            await notify_user(
                db,
                user_id="admin",
                title="Approval escalation",
                message=(
                    f"All assignees for stage '{record.stage_name}' were notified "
                    "with no decision; admin attention required."
                ),
                entity_type=record.instance.entity_type if record.instance else None,
                entity_id=record.instance.entity_id if record.instance else None,
                instance_id=record.instance_id,
            )
            record.escalated_at = now

            db.add(
                ApprovalAuditLog(
                    entity_type=record.instance.entity_type if record.instance else "",
                    entity_id=record.instance.entity_id if record.instance else 0,
                    instance_id=record.instance_id,
                    action="admin_escalated",
                    actor_id="system",
                    details_json=json.dumps(
                        {
                            "stage_order": record.stage_order,
                            "stage_name": record.stage_name,
                            "assignees_notified": [c["user_id"] for c in chain],
                        }
                    ),
                )
            )
