from decimal import Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.cost_estimate import CostEstimate, CostEstimateLineItem, CostEstimateStatus
from app.schemas.cost_estimate import CostEstimateCreate, CostEstimateUpdate, LineItemCreate


class CostEstimateService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _calc_line_amount(self, item: LineItemCreate) -> Decimal:
        return (item.quantity * item.unit_price).quantize(Decimal("0.01"))

    async def _set_line_items(self, estimate_id: int, items: list[LineItemCreate]) -> Decimal:
        await self.db.execute(
            delete(CostEstimateLineItem).where(CostEstimateLineItem.estimate_id == estimate_id)
        )
        total = Decimal("0")
        for idx, item in enumerate(items, start=1):
            amount = self._calc_line_amount(item)
            total += amount
            self.db.add(
                CostEstimateLineItem(
                    estimate_id=estimate_id,
                    line_order=item.line_order or idx,
                    description=item.description,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    amount=amount,
                )
            )
        return total

    async def create(self, data: CostEstimateCreate, initiator_id: str) -> CostEstimate:
        estimate = CostEstimate(
            title=data.title,
            description=data.description,
            department_id=data.department_id,
            cost_type=data.cost_type,
            initiator_id=initiator_id,
            status=CostEstimateStatus.DRAFT.value,
        )
        self.db.add(estimate)
        await self.db.flush()
        if data.line_items:
            estimate.total_amount = await self._set_line_items(estimate.id, data.line_items)
        else:
            estimate.total_amount = Decimal("0")
        return await self.get(estimate.id)  # type: ignore[return-value]

    async def get(self, estimate_id: int) -> CostEstimate | None:
        result = await self.db.execute(
            select(CostEstimate)
            .where(CostEstimate.id == estimate_id)
            .options(selectinload(CostEstimate.line_items))
        )
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        initiator_id: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[CostEstimate], int]:
        stmt = select(CostEstimate).order_by(CostEstimate.updated_at.desc())
        count_stmt = select(func.count()).select_from(CostEstimate)

        if initiator_id:
            stmt = stmt.where(CostEstimate.initiator_id == initiator_id)
            count_stmt = count_stmt.where(CostEstimate.initiator_id == initiator_id)
        if status:
            stmt = stmt.where(CostEstimate.status == status)
            count_stmt = count_stmt.where(CostEstimate.status == status)

        total = (await self.db.execute(count_stmt)).scalar_one()
        result = await self.db.execute(stmt.offset((page - 1) * page_size).limit(page_size))
        return list(result.scalars().all()), total

    async def update(
        self,
        estimate_id: int,
        data: CostEstimateUpdate,
        user_id: str,
    ) -> CostEstimate:
        estimate = await self.get(estimate_id)
        if not estimate:
            raise ValueError("not_found")
        if estimate.initiator_id != user_id:
            raise ValueError("forbidden")
        if estimate.status not in (CostEstimateStatus.DRAFT.value, CostEstimateStatus.REJECTED.value):
            raise ValueError("invalid_status")

        if data.title is not None:
            estimate.title = data.title
        if data.description is not None:
            estimate.description = data.description
        if data.department_id is not None:
            estimate.department_id = data.department_id
        if data.cost_type is not None:
            estimate.cost_type = data.cost_type
        if data.line_items is not None:
            estimate.total_amount = await self._set_line_items(estimate.id, data.line_items)

        return await self.get(estimate_id)  # type: ignore[return-value]

    async def delete(self, estimate_id: int, user_id: str) -> None:
        estimate = await self.get(estimate_id)
        if not estimate:
            raise ValueError("not_found")
        if estimate.initiator_id != user_id:
            raise ValueError("forbidden")
        if estimate.status != CostEstimateStatus.DRAFT.value:
            raise ValueError("invalid_status")
        await self.db.delete(estimate)
