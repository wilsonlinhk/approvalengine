from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser, get_current_user
from app.core.db import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.cost_estimate import (
    CostEstimateCreate,
    CostEstimateListItem,
    CostEstimateResponse,
    CostEstimateUpdate,
)
from app.services.cost_estimate_service import CostEstimateService

router = APIRouter(prefix="/api/cost-estimates", tags=["Cost Estimates"])


def _handle_service_error(exc: ValueError) -> None:
    mapping = {
        "not_found": (status.HTTP_404_NOT_FOUND, "Cost estimate not found"),
        "forbidden": (status.HTTP_403_FORBIDDEN, "Not authorized to modify this estimate"),
        "invalid_status": (status.HTTP_400_BAD_REQUEST, "Estimate cannot be edited in its current status"),
    }
    code, msg = mapping.get(str(exc), (status.HTTP_400_BAD_REQUEST, str(exc)))
    raise HTTPException(status_code=code, detail=msg)


@router.post("", response_model=CostEstimateResponse, status_code=status.HTTP_201_CREATED)
async def create_estimate(
    data: CostEstimateCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    service = CostEstimateService(db)
    return await service.create(data, user.user_id)


@router.get("", response_model=PaginatedResponse[CostEstimateListItem])
async def list_estimates(
    mine: bool = Query(False),
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    service = CostEstimateService(db)
    items, total = await service.list_for_user(
        initiator_id=user.user_id if mine else None,
        status=status_filter,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{estimate_id}", response_model=CostEstimateResponse)
async def get_estimate(
    estimate_id: int,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    service = CostEstimateService(db)
    estimate = await service.get(estimate_id)
    if not estimate:
        raise HTTPException(status_code=404, detail="Cost estimate not found")
    return estimate


@router.put("/{estimate_id}", response_model=CostEstimateResponse)
async def update_estimate(
    estimate_id: int,
    data: CostEstimateUpdate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    service = CostEstimateService(db)
    try:
        return await service.update(estimate_id, data, user.user_id)
    except ValueError as e:
        _handle_service_error(e)


@router.delete("/{estimate_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_estimate(
    estimate_id: int,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    service = CostEstimateService(db)
    try:
        await service.delete(estimate_id, user.user_id)
    except ValueError as e:
        _handle_service_error(e)
