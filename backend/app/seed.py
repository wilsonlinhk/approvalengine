"""Seed default workflows for local development."""

import asyncio
from decimal import Decimal

from sqlalchemy import select

from app.core.db import AsyncSessionLocal, Base, engine
from app.models.approval import ApprovalRoleMember, ApprovalWorkflow, ApprovalWorkflowRule, ApprovalWorkflowStage

ROLE_MEMBERS = [
    ("manager", "manager-1", "manager-1@dev.local", 1, None),
    ("manager", "manager-2", "manager-2@dev.local", 2, None),
    ("finance", "finance-1", "finance-1@dev.local", 1, None),
    ("finance", "finance-2", "finance-2@dev.local", 2, None),
    ("procurement", "procurement-1", "procurement-1@dev.local", 1, None),
    ("procurement", "procurement-2", "procurement-2@dev.local", 2, None),
    ("director", "director-1", "director-1@dev.local", 1, None),
]


async def _seed_role_members(db) -> None:
    existing = await db.execute(select(ApprovalRoleMember).limit(1))
    if existing.scalar_one_or_none():
        return

    for role, user_id, email, priority, department_id in ROLE_MEMBERS:
        db.add(
            ApprovalRoleMember(
                role=role,
                user_id=user_id,
                email=email,
                priority=priority,
                department_id=department_id,
            )
        )


async def _seed_cost_estimate_workflows(db) -> None:
    existing = await db.execute(
        select(ApprovalWorkflow).where(ApprovalWorkflow.entity_type == "cost_estimate").limit(1)
    )
    if existing.scalar_one_or_none():
        return

    standard = ApprovalWorkflow(
        name="Standard Cost Estimate Approval",
        entity_type="cost_estimate",
        description="Two-stage approval for standard cost estimates",
        priority=10,
    )
    db.add(standard)
    await db.flush()

    db.add_all(
        [
            ApprovalWorkflowStage(
                workflow_id=standard.id,
                stage_order=1,
                name="Department Manager",
                approver_role="manager",
                timeout_hours=48,
            ),
            ApprovalWorkflowStage(
                workflow_id=standard.id,
                stage_order=2,
                name="Finance Review",
                approver_role="finance",
                timeout_hours=48,
            ),
        ]
    )
    db.add(
        ApprovalWorkflowRule(
            workflow_id=standard.id,
            entity_type="cost_estimate",
            max_amount=Decimal("50000"),
            priority=10,
        )
    )

    high_value = ApprovalWorkflow(
        name="High Value Cost Estimate Approval",
        entity_type="cost_estimate",
        description="Three-stage approval for estimates over $50,000",
        priority=20,
    )
    db.add(high_value)
    await db.flush()

    db.add_all(
        [
            ApprovalWorkflowStage(
                workflow_id=high_value.id,
                stage_order=1,
                name="Department Manager",
                approver_role="manager",
                timeout_hours=48,
            ),
            ApprovalWorkflowStage(
                workflow_id=high_value.id,
                stage_order=2,
                name="Finance Review",
                approver_role="finance",
                timeout_hours=48,
            ),
            ApprovalWorkflowStage(
                workflow_id=high_value.id,
                stage_order=3,
                name="Director Approval",
                approver_role="director",
                timeout_hours=72,
            ),
        ]
    )
    db.add(
        ApprovalWorkflowRule(
            workflow_id=high_value.id,
            entity_type="cost_estimate",
            min_amount=Decimal("50000.01"),
            priority=20,
        )
    )


async def _seed_purchase_request_workflows(db) -> None:
    existing = await db.execute(
        select(ApprovalWorkflow).where(ApprovalWorkflow.entity_type == "purchase_request").limit(1)
    )
    if existing.scalar_one_or_none():
        return

    standard = ApprovalWorkflow(
        name="Standard Purchase Request",
        entity_type="purchase_request",
        description="Manager then procurement approval for standard purchases",
        priority=10,
    )
    db.add(standard)
    await db.flush()

    db.add_all(
        [
            ApprovalWorkflowStage(
                workflow_id=standard.id,
                stage_order=1,
                name="Department Manager",
                approver_role="manager",
                timeout_hours=48,
            ),
            ApprovalWorkflowStage(
                workflow_id=standard.id,
                stage_order=2,
                name="Procurement Review",
                approver_role="procurement",
                timeout_hours=48,
            ),
        ]
    )
    db.add(
        ApprovalWorkflowRule(
            workflow_id=standard.id,
            entity_type="purchase_request",
            max_amount=Decimal("10000"),
            priority=10,
        )
    )

    urgent = ApprovalWorkflow(
        name="Urgent Purchase Request",
        entity_type="purchase_request",
        description="Fast-track approval for urgent purchases",
        priority=30,
    )
    db.add(urgent)
    await db.flush()

    db.add(
        ApprovalWorkflowStage(
            workflow_id=urgent.id,
            stage_order=1,
            name="Procurement Lead",
            approver_role="procurement",
            timeout_hours=24,
        )
    )
    db.add(
        ApprovalWorkflowRule(
            workflow_id=urgent.id,
            entity_type="purchase_request",
            cost_type="urgent",
            priority=30,
        )
    )

    high_value = ApprovalWorkflow(
        name="High Value Purchase Request",
        entity_type="purchase_request",
        description="Manager, procurement, and finance for large purchases",
        priority=20,
    )
    db.add(high_value)
    await db.flush()

    db.add_all(
        [
            ApprovalWorkflowStage(
                workflow_id=high_value.id,
                stage_order=1,
                name="Department Manager",
                approver_role="manager",
                timeout_hours=48,
            ),
            ApprovalWorkflowStage(
                workflow_id=high_value.id,
                stage_order=2,
                name="Procurement Review",
                approver_role="procurement",
                timeout_hours=48,
            ),
            ApprovalWorkflowStage(
                workflow_id=high_value.id,
                stage_order=3,
                name="Finance Approval",
                approver_role="finance",
                timeout_hours=72,
            ),
        ]
    )
    db.add(
        ApprovalWorkflowRule(
            workflow_id=high_value.id,
            entity_type="purchase_request",
            min_amount=Decimal("10000.01"),
            priority=20,
        )
    )


async def seed() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as db:
        await _seed_role_members(db)
        await _seed_cost_estimate_workflows(db)
        await _seed_purchase_request_workflows(db)
        await db.commit()
        print("Seed data created successfully.")


if __name__ == "__main__":
    asyncio.run(seed())
