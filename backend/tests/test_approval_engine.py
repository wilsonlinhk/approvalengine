import pytest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db import Base, get_db
from app.main import app
from app.models.approval import ApprovalRecord, ApprovalRoleMember, ApprovalWorkflow, ApprovalWorkflowRule, ApprovalWorkflowStage
from app.services.role_assignee import process_assignee_escalations

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture
async def client():
    engine = create_async_engine(TEST_DB_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncSession(engine) as db:
        # Inline seed for tests
        from app.models.approval import ApprovalWorkflow, ApprovalWorkflowRule, ApprovalWorkflowStage

        workflow = ApprovalWorkflow(name="Test", entity_type="cost_estimate", priority=1)
        db.add(workflow)
        await db.flush()
        db.add(
            ApprovalWorkflowStage(
                workflow_id=workflow.id,
                stage_order=1,
                name="Manager",
                approver_user_id="manager-1",
            )
        )
        db.add(ApprovalWorkflowRule(workflow_id=workflow.id, entity_type="cost_estimate", priority=1))
        await db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.mark.asyncio
async def test_create_and_submit_estimate(client: AsyncClient):
    headers = {"Authorization": "Bearer initiator-1"}

    create_resp = await client.post(
        "/api/cost-estimates",
        json={
            "title": "Office Renovation",
            "description": "Q2 renovation",
            "department_id": "ENG",
            "cost_type": "capex",
            "line_items": [
                {"description": "Paint", "quantity": "10", "unit_price": "50"},
                {"description": "Flooring", "quantity": "1", "unit_price": "2000"},
            ],
        },
        headers=headers,
    )
    assert create_resp.status_code == 201
    estimate = create_resp.json()
    assert estimate["total_amount"] == "2500.00"
    assert estimate["status"] == "draft"

    submit_resp = await client.post(
        f"/api/documents/cost_estimate/{estimate['id']}/submit",
        headers=headers,
    )
    assert submit_resp.status_code == 201
    instance = submit_resp.json()
    assert instance["status"] == "pending"
    assert len(instance["records"]) == 1


@pytest.mark.asyncio
async def test_approve_flow(client: AsyncClient):
    headers_init = {"Authorization": "Bearer initiator-1"}
    headers_mgr = {"Authorization": "Bearer manager-1"}

    create_resp = await client.post(
        "/api/cost-estimates",
        json={
            "title": "Small Purchase",
            "department_id": "ENG",
            "cost_type": "opex",
            "line_items": [{"description": "Supplies", "quantity": "1", "unit_price": "100"}],
        },
        headers=headers_init,
    )
    estimate_id = create_resp.json()["id"]

    submit_resp = await client.post(
        f"/api/documents/cost_estimate/{estimate_id}/submit",
        headers=headers_init,
    )
    instance = submit_resp.json()

    approve_resp = await client.post(
        f"/api/approvals/{instance['id']}/stages/1/approve",
        json={"comment": "Looks good"},
        headers=headers_mgr,
    )
    assert approve_resp.status_code == 200
    approved = approve_resp.json()
    assert approved["status"] == "approved"

    estimate_resp = await client.get(f"/api/cost-estimates/{estimate_id}", headers=headers_init)
    assert estimate_resp.json()["status"] == "approved"


@pytest.fixture
async def pr_client():
    engine = create_async_engine(TEST_DB_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncSession(engine) as db:
        from app.models.approval import ApprovalWorkflow, ApprovalWorkflowRule, ApprovalWorkflowStage

        workflow = ApprovalWorkflow(name="PR Test", entity_type="purchase_request", priority=1)
        db.add(workflow)
        await db.flush()
        db.add(
            ApprovalWorkflowStage(
                workflow_id=workflow.id,
                stage_order=1,
                name="Procurement",
                approver_user_id="procurement-1",
            )
        )
        db.add(ApprovalWorkflowRule(workflow_id=workflow.id, entity_type="purchase_request", priority=1))
        await db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.mark.asyncio
async def test_purchase_request_flow(pr_client: AsyncClient):
    headers_init = {"Authorization": "Bearer initiator-1"}
    headers_proc = {"Authorization": "Bearer procurement-1:procurement"}

    create_resp = await pr_client.post(
        "/api/purchase-requests",
        json={
            "title": "Office Supplies",
            "justification": "Monthly restock",
            "vendor_name": "Staples",
            "purchase_category": "supplies",
            "department_id": "OPS",
            "line_items": [{"description": "Paper", "quantity": "5", "unit_price": "20"}],
        },
        headers=headers_init,
    )
    assert create_resp.status_code == 201
    pr = create_resp.json()
    assert pr["total_amount"] == "100.00"

    submit_resp = await pr_client.post(
        f"/api/documents/purchase_request/{pr['id']}/submit",
        headers=headers_init,
    )
    assert submit_resp.status_code == 201

    approve_resp = await pr_client.post(
        f"/api/approvals/{submit_resp.json()['id']}/stages/1/approve",
        json={"comment": "Approved"},
        headers=headers_proc,
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "approved"


@pytest.fixture
async def role_client():
    engine = create_async_engine(TEST_DB_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncSession(engine) as db:
        workflow = ApprovalWorkflow(name="Role Test", entity_type="cost_estimate", priority=1)
        db.add(workflow)
        await db.flush()
        db.add(
            ApprovalWorkflowStage(
                workflow_id=workflow.id,
                stage_order=1,
                name="Manager",
                approver_role="manager",
                timeout_hours=1,
            )
        )
        db.add(ApprovalWorkflowRule(workflow_id=workflow.id, entity_type="cost_estimate", priority=1))
        db.add_all(
            [
                ApprovalRoleMember(role="manager", user_id="manager-1", email="m1@test.com", priority=1),
                ApprovalRoleMember(role="manager", user_id="manager-2", email="m2@test.com", priority=2),
            ]
        )
        await db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac, session_factory

    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.mark.asyncio
async def test_role_assignee_first_priority_only(role_client):
    client, _ = role_client
    headers_init = {"Authorization": "Bearer initiator-1"}
    headers_mgr1 = {"Authorization": "Bearer manager-1:manager"}
    headers_mgr2 = {"Authorization": "Bearer manager-2:manager"}

    create_resp = await client.post(
        "/api/cost-estimates",
        json={
            "title": "Role Queue Test",
            "department_id": "ENG",
            "cost_type": "opex",
            "line_items": [{"description": "Item", "quantity": "1", "unit_price": "100"}],
        },
        headers=headers_init,
    )
    estimate_id = create_resp.json()["id"]

    submit_resp = await client.post(
        f"/api/documents/cost_estimate/{estimate_id}/submit",
        headers=headers_init,
    )
    instance = submit_resp.json()
    assert instance["records"][0]["assigned_approver_id"] == "manager-1"

    pending1 = await client.get("/api/my-pending-approvals", headers=headers_mgr1)
    pending2 = await client.get("/api/my-pending-approvals", headers=headers_mgr2)
    assert len(pending1.json()) == 1
    assert len(pending2.json()) == 0


@pytest.mark.asyncio
async def test_role_assignee_escalation(role_client):
    client, session_factory = role_client
    headers_init = {"Authorization": "Bearer initiator-1"}
    headers_mgr2 = {"Authorization": "Bearer manager-2:manager"}

    create_resp = await client.post(
        "/api/cost-estimates",
        json={
            "title": "Escalation Test",
            "department_id": "ENG",
            "cost_type": "opex",
            "line_items": [{"description": "Item", "quantity": "1", "unit_price": "100"}],
        },
        headers=headers_init,
    )
    estimate_id = create_resp.json()["id"]
    submit_resp = await client.post(
        f"/api/documents/cost_estimate/{estimate_id}/submit",
        headers=headers_init,
    )
    instance_id = submit_resp.json()["id"]

    async with session_factory() as db:
        result = await db.execute(
            select(ApprovalRecord).where(ApprovalRecord.instance_id == instance_id)
        )
        record = result.scalar_one()
        record.current_notified_at = datetime.now(timezone.utc) - timedelta(hours=2)
        await db.commit()

    async with session_factory() as db:
        await process_assignee_escalations(db)
        await db.commit()

    async with session_factory() as db:
        result = await db.execute(
            select(ApprovalRecord).where(ApprovalRecord.instance_id == instance_id)
        )
        record = result.scalar_one()
        assert record.assigned_approver_id == "manager-2"
        assert record.current_assignee_index == 1

    pending2 = await client.get("/api/my-pending-approvals", headers=headers_mgr2)
    assert len(pending2.json()) == 1
