from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser, get_current_user
from app.core.db import get_db
from app.schemas.approval import (
    ApprovalDecisionRequest,
    ApprovalInstanceResponse,
    PendingApprovalItem,
)
from app.schemas.common import MessageResponse
from app.services.approval_engine import ApprovalEngineError, ApprovalEngineService

router = APIRouter(prefix="/api", tags=["Approvals"])


def _handle_engine_error(exc: ApprovalEngineError) -> None:
    code_map = {
        "not_found": status.HTTP_404_NOT_FOUND,
        "forbidden": status.HTTP_403_FORBIDDEN,
        "invalid_status": status.HTTP_400_BAD_REQUEST,
        "wrong_stage": status.HTTP_400_BAD_REQUEST,
        "no_workflow": status.HTTP_422_UNPROCESSABLE_ENTITY,
    }
    raise HTTPException(
        status_code=code_map.get(exc.code, status.HTTP_400_BAD_REQUEST),
        detail=exc.message,
    )


@router.post(
    "/documents/{entity_type}/{entity_id}/submit",
    response_model=ApprovalInstanceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_document(
    entity_type: str,
    entity_id: int,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    engine = ApprovalEngineService(db)
    try:
        return await engine.submit_for_approval(
            entity_type=entity_type,
            entity_id=entity_id,
            submitted_by=user.user_id,
        )
    except ApprovalEngineError as e:
        _handle_engine_error(e)


@router.post(
    "/approvals/{instance_id}/stages/{stage_order}/approve",
    response_model=ApprovalInstanceResponse,
)
async def approve_stage(
    instance_id: int,
    stage_order: int,
    body: ApprovalDecisionRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    engine = ApprovalEngineService(db)
    try:
        return await engine.process_decision(
            instance_id=instance_id,
            stage_order=stage_order,
            decision="approve",
            actor_id=user.user_id,
            roles=user.roles,
            comment=body.comment,
        )
    except ApprovalEngineError as e:
        _handle_engine_error(e)


@router.post(
    "/approvals/{instance_id}/stages/{stage_order}/reject",
    response_model=ApprovalInstanceResponse,
)
async def reject_stage(
    instance_id: int,
    stage_order: int,
    body: ApprovalDecisionRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    engine = ApprovalEngineService(db)
    try:
        return await engine.process_decision(
            instance_id=instance_id,
            stage_order=stage_order,
            decision="reject",
            actor_id=user.user_id,
            roles=user.roles,
            comment=body.comment,
        )
    except ApprovalEngineError as e:
        _handle_engine_error(e)


@router.get("/my-pending-approvals", response_model=list[PendingApprovalItem])
async def my_pending_approvals(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    engine = ApprovalEngineService(db)
    return await engine.get_my_pending_approvals(user.user_id, user.roles)


@router.get(
    "/documents/{entity_type}/{entity_id}/approval-history",
    response_model=list[ApprovalInstanceResponse],
)
async def approval_history(
    entity_type: str,
    entity_id: int,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    engine = ApprovalEngineService(db)
    return await engine.get_instance_history(entity_type, entity_id)


@router.get("/approvals/{instance_id}", response_model=ApprovalInstanceResponse)
async def get_approval_instance(
    instance_id: int,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    engine = ApprovalEngineService(db)
    try:
        return await engine._get_instance(instance_id)
    except ApprovalEngineError as e:
        _handle_engine_error(e)
