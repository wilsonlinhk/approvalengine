from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMBase


class LineItemBase(BaseModel):
    description: str = Field(..., min_length=1, max_length=500)
    quantity: Decimal = Field(default=Decimal("1"), gt=0)
    unit_price: Decimal = Field(default=Decimal("0"), ge=0)
    line_order: int = Field(default=1, ge=1)


class LineItemCreate(LineItemBase):
    pass


class LineItemResponse(ORMBase):
    id: int
    line_order: int
    description: str
    quantity: Decimal
    unit_price: Decimal
    amount: Decimal


class CostEstimateCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    description: Optional[str] = None
    department_id: str = Field(..., min_length=1, max_length=100)
    cost_type: str = Field(..., min_length=1, max_length=100)
    line_items: list[LineItemCreate] = Field(default_factory=list)


class CostEstimateUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=300)
    description: Optional[str] = None
    department_id: Optional[str] = Field(None, min_length=1, max_length=100)
    cost_type: Optional[str] = Field(None, min_length=1, max_length=100)
    line_items: Optional[list[LineItemCreate]] = None


class CostEstimateResponse(ORMBase):
    id: int
    title: str
    description: Optional[str]
    total_amount: Decimal
    department_id: str
    cost_type: str
    status: str
    version: int
    initiator_id: str
    rejection_comment: Optional[str]
    created_at: datetime
    updated_at: datetime
    submitted_at: Optional[datetime]
    line_items: list[LineItemResponse] = []


class CostEstimateListItem(ORMBase):
    id: int
    title: str
    total_amount: Decimal
    department_id: str
    cost_type: str
    status: str
    version: int
    created_at: datetime
    updated_at: datetime
