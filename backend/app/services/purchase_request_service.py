from decimal import Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.document_status import DocumentStatus
from app.models.purchase_request import PurchaseRequest, PurchaseRequestLineItem
from app.schemas.cost_estimate import LineItemCreate
from app.schemas.purchase_request import PurchaseRequestCreate, PurchaseRequestUpdate


class PurchaseRequestService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _calc_line_amount(self, item: LineItemCreate) -> Decimal:
        return (item.quantity * item.unit_price).quantize(Decimal("0.01"))

    async def _set_line_items(self, request_id: int, items: list[LineItemCreate]) -> Decimal:
        await self.db.execute(
            delete(PurchaseRequestLineItem).where(PurchaseRequestLineItem.request_id == request_id)
        )
        total = Decimal("0")
        for idx, item in enumerate(items, start=1):
            amount = self._calc_line_amount(item)
            total += amount
            self.db.add(
                PurchaseRequestLineItem(
                    request_id=request_id,
                    line_order=item.line_order or idx,
                    description=item.description,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    amount=amount,
                )
            )
        return total

    async def create(self, data: PurchaseRequestCreate, initiator_id: str) -> PurchaseRequest:
        pr = PurchaseRequest(
            title=data.title,
            description=data.description,
            justification=data.justification,
            vendor_name=data.vendor_name,
            purchase_category=data.purchase_category,
            urgency=data.urgency,
            needed_by_date=data.needed_by_date,
            department_id=data.department_id,
            initiator_id=initiator_id,
            status=DocumentStatus.DRAFT.value,
        )
        self.db.add(pr)
        await self.db.flush()
        if data.line_items:
            pr.total_amount = await self._set_line_items(pr.id, data.line_items)
        else:
            pr.total_amount = Decimal("0")
        return await self.get(pr.id)  # type: ignore[return-value]

    async def get(self, request_id: int) -> PurchaseRequest | None:
        result = await self.db.execute(
            select(PurchaseRequest)
            .where(PurchaseRequest.id == request_id)
            .options(selectinload(PurchaseRequest.line_items))
        )
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        initiator_id: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[PurchaseRequest], int]:
        stmt = select(PurchaseRequest).order_by(PurchaseRequest.updated_at.desc())
        count_stmt = select(func.count()).select_from(PurchaseRequest)

        if initiator_id:
            stmt = stmt.where(PurchaseRequest.initiator_id == initiator_id)
            count_stmt = count_stmt.where(PurchaseRequest.initiator_id == initiator_id)
        if status:
            stmt = stmt.where(PurchaseRequest.status == status)
            count_stmt = count_stmt.where(PurchaseRequest.status == status)

        total = (await self.db.execute(count_stmt)).scalar_one()
        result = await self.db.execute(stmt.offset((page - 1) * page_size).limit(page_size))
        return list(result.scalars().all()), total

    async def update(
        self,
        request_id: int,
        data: PurchaseRequestUpdate,
        user_id: str,
    ) -> PurchaseRequest:
        pr = await self.get(request_id)
        if not pr:
            raise ValueError("not_found")
        if pr.initiator_id != user_id:
            raise ValueError("forbidden")
        if pr.status not in (DocumentStatus.DRAFT.value, DocumentStatus.REJECTED.value):
            raise ValueError("invalid_status")

        if data.title is not None:
            pr.title = data.title
        if data.description is not None:
            pr.description = data.description
        if data.justification is not None:
            pr.justification = data.justification
        if data.vendor_name is not None:
            pr.vendor_name = data.vendor_name
        if data.purchase_category is not None:
            pr.purchase_category = data.purchase_category
        if data.urgency is not None:
            pr.urgency = data.urgency
        if data.needed_by_date is not None:
            pr.needed_by_date = data.needed_by_date
        if data.department_id is not None:
            pr.department_id = data.department_id
        if data.line_items is not None:
            pr.total_amount = await self._set_line_items(pr.id, data.line_items)

        return await self.get(request_id)  # type: ignore[return-value]

    async def delete(self, request_id: int, user_id: str) -> None:
        pr = await self.get(request_id)
        if not pr:
            raise ValueError("not_found")
        if pr.initiator_id != user_id:
            raise ValueError("forbidden")
        if pr.status != DocumentStatus.DRAFT.value:
            raise ValueError("invalid_status")
        await self.db.delete(pr)
