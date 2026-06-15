from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.auth import CurrentUser, require_admin
from app.core.db import get_db
from app.models.approval import ApprovalRoleMember, ApprovalWorkflow, ApprovalWorkflowRule, ApprovalWorkflowStage
from app.schemas.approval import (
    RoleMemberCreate,
    RoleMemberResponse,
    WorkflowCreate,
    WorkflowResponse,
    WorkflowRuleCreate,
    WorkflowStageCreate,
    WorkflowUpdate,
)
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/api/admin", tags=["Admin"])


@router.get("/workflows", response_model=list[WorkflowResponse])
async def list_workflows(
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(require_admin),
):
    result = await db.execute(
        select(ApprovalWorkflow)
        .options(
            selectinload(ApprovalWorkflow.stages),
            selectinload(ApprovalWorkflow.rules),
        )
        .order_by(ApprovalWorkflow.entity_type, ApprovalWorkflow.priority.desc())
    )
    return result.scalars().all()


@router.post("/workflows", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    data: WorkflowCreate,
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(require_admin),
):
    workflow = ApprovalWorkflow(
        name=data.name,
        entity_type=data.entity_type,
        description=data.description,
        priority=data.priority,
    )
    db.add(workflow)
    await db.flush()

    for stage in data.stages:
        db.add(
            ApprovalWorkflowStage(
                workflow_id=workflow.id,
                stage_order=stage.stage_order,
                name=stage.name,
                approver_role=stage.approver_role,
                approver_user_id=stage.approver_user_id,
                timeout_hours=stage.timeout_hours,
            )
        )

    for rule in data.rules:
        db.add(
            ApprovalWorkflowRule(
                workflow_id=workflow.id,
                entity_type=rule.entity_type,
                min_amount=rule.min_amount,
                max_amount=rule.max_amount,
                department_id=rule.department_id,
                cost_type=rule.cost_type,
                priority=rule.priority,
            )
        )

    await db.refresh(workflow, attribute_names=["stages", "rules"])
    return workflow


@router.get("/workflows/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(require_admin),
):
    result = await db.execute(
        select(ApprovalWorkflow)
        .where(ApprovalWorkflow.id == workflow_id)
        .options(
            selectinload(ApprovalWorkflow.stages),
            selectinload(ApprovalWorkflow.rules),
        )
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow


@router.patch("/workflows/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(
    workflow_id: int,
    data: WorkflowUpdate,
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(require_admin),
):
    result = await db.execute(
        select(ApprovalWorkflow)
        .where(ApprovalWorkflow.id == workflow_id)
        .options(
            selectinload(ApprovalWorkflow.stages),
            selectinload(ApprovalWorkflow.rules),
        )
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    if data.name is not None:
        workflow.name = data.name
    if data.description is not None:
        workflow.description = data.description
    if data.is_active is not None:
        workflow.is_active = data.is_active
    if data.priority is not None:
        workflow.priority = data.priority

    return workflow


@router.post("/workflows/{workflow_id}/stages", response_model=WorkflowResponse)
async def add_stage(
    workflow_id: int,
    data: WorkflowStageCreate,
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(require_admin),
):
    result = await db.execute(select(ApprovalWorkflow).where(ApprovalWorkflow.id == workflow_id))
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    db.add(
        ApprovalWorkflowStage(
            workflow_id=workflow_id,
            stage_order=data.stage_order,
            name=data.name,
            approver_role=data.approver_role,
            approver_user_id=data.approver_user_id,
            timeout_hours=data.timeout_hours,
        )
    )
    await db.refresh(workflow, attribute_names=["stages", "rules"])
    result = await db.execute(
        select(ApprovalWorkflow)
        .where(ApprovalWorkflow.id == workflow_id)
        .options(
            selectinload(ApprovalWorkflow.stages),
            selectinload(ApprovalWorkflow.rules),
        )
    )
    return result.scalar_one()


@router.post("/workflows/{workflow_id}/rules", response_model=WorkflowResponse)
async def add_rule(
    workflow_id: int,
    data: WorkflowRuleCreate,
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(require_admin),
):
    result = await db.execute(select(ApprovalWorkflow).where(ApprovalWorkflow.id == workflow_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Workflow not found")

    db.add(
        ApprovalWorkflowRule(
            workflow_id=workflow_id,
            entity_type=data.entity_type,
            min_amount=data.min_amount,
            max_amount=data.max_amount,
            department_id=data.department_id,
            cost_type=data.cost_type,
            priority=data.priority,
        )
    )
    result = await db.execute(
        select(ApprovalWorkflow)
        .where(ApprovalWorkflow.id == workflow_id)
        .options(
            selectinload(ApprovalWorkflow.stages),
            selectinload(ApprovalWorkflow.rules),
        )
    )
    return result.scalar_one()


@router.delete("/workflows/{workflow_id}", response_model=MessageResponse)
async def deactivate_workflow(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(require_admin),
):
    result = await db.execute(select(ApprovalWorkflow).where(ApprovalWorkflow.id == workflow_id))
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    workflow.is_active = False
    return MessageResponse(message="Workflow deactivated")


@router.get("/role-members", response_model=list[RoleMemberResponse])
async def list_role_members(
    role: str | None = None,
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(require_admin),
):
    stmt = select(ApprovalRoleMember).order_by(
        ApprovalRoleMember.role, ApprovalRoleMember.priority.asc(), ApprovalRoleMember.id.asc()
    )
    if role:
        stmt = stmt.where(ApprovalRoleMember.role == role)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/role-members", response_model=RoleMemberResponse, status_code=status.HTTP_201_CREATED)
async def create_role_member(
    data: RoleMemberCreate,
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(require_admin),
):
    existing = await db.execute(
        select(ApprovalRoleMember).where(
            ApprovalRoleMember.role == data.role,
            ApprovalRoleMember.user_id == data.user_id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="User already assigned to this role")

    member = ApprovalRoleMember(
        role=data.role,
        user_id=data.user_id,
        email=data.email,
        priority=data.priority,
        department_id=data.department_id,
    )
    db.add(member)
    await db.flush()
    await db.refresh(member)
    return member
