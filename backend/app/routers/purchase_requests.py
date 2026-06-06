from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser, get_current_user
from app.core.db import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.purchase_request import (
    PurchaseRequestCreate,
    PurchaseRequestListItem,
    PurchaseRequestResponse,
    PurchaseRequestUpdate,
)
from app.services.purchase_request_service import PurchaseRequestService

router = APIRouter(prefix="/api/purchase-requests", tags=["Purchase Requests"])


def _handle_service_error(exc: ValueError) -> None:
    mapping = {
        "not_found": (status.HTTP_404_NOT_FOUND, "Purchase request not found"),
        "forbidden": (status.HTTP_403_FORBIDDEN, "Not authorized to modify this purchase request"),
        "invalid_status": (status.HTTP_400_BAD_REQUEST, "Purchase request cannot be edited in its current status"),
    }
    code, msg = mapping.get(str(exc), (status.HTTP_400_BAD_REQUEST, str(exc)))
    raise HTTPException(status_code=code, detail=msg)


@router.post("", response_model=PurchaseRequestResponse, status_code=status.HTTP_201_CREATED)
async def create_purchase_request(
    data: PurchaseRequestCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    service = PurchaseRequestService(db)
    return await service.create(data, user.user_id)


@router.get("", response_model=PaginatedResponse[PurchaseRequestListItem])
async def list_purchase_requests(
    mine: bool = Query(False),
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    service = PurchaseRequestService(db)
    items, total = await service.list_for_user(
        initiator_id=user.user_id if mine else None,
        status=status_filter,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{request_id}", response_model=PurchaseRequestResponse)
async def get_purchase_request(
    request_id: int,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    service = PurchaseRequestService(db)
    pr = await service.get(request_id)
    if not pr:
        raise HTTPException(status_code=404, detail="Purchase request not found")
    return pr


@router.put("/{request_id}", response_model=PurchaseRequestResponse)
async def update_purchase_request(
    request_id: int,
    data: PurchaseRequestUpdate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    service = PurchaseRequestService(db)
    try:
        return await service.update(request_id, data, user.user_id)
    except ValueError as e:
        _handle_service_error(e)


@router.delete("/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_purchase_request(
    request_id: int,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    service = PurchaseRequestService(db)
    try:
        await service.delete(request_id, user.user_id)
    except ValueError as e:
        _handle_service_error(e)
