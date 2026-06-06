from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMBase
from app.schemas.cost_estimate import LineItemCreate, LineItemResponse


class PurchaseRequestCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    description: Optional[str] = None
    justification: str = Field(..., min_length=1)
    vendor_name: str = Field(..., min_length=1, max_length=200)
    purchase_category: str = Field(..., min_length=1, max_length=100)
    urgency: str = Field(default="normal", pattern="^(normal|urgent)$")
    needed_by_date: Optional[date] = None
    department_id: str = Field(..., min_length=1, max_length=100)
    line_items: list[LineItemCreate] = Field(default_factory=list)


class PurchaseRequestUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=300)
    description: Optional[str] = None
    justification: Optional[str] = Field(None, min_length=1)
    vendor_name: Optional[str] = Field(None, min_length=1, max_length=200)
    purchase_category: Optional[str] = Field(None, min_length=1, max_length=100)
    urgency: Optional[str] = Field(None, pattern="^(normal|urgent)$")
    needed_by_date: Optional[date] = None
    department_id: Optional[str] = Field(None, min_length=1, max_length=100)
    line_items: Optional[list[LineItemCreate]] = None


class PurchaseRequestResponse(ORMBase):
    id: int
    title: str
    description: Optional[str]
    justification: str
    vendor_name: str
    purchase_category: str
    urgency: str
    needed_by_date: Optional[date]
    total_amount: Decimal
    department_id: str
    status: str
    version: int
    initiator_id: str
    rejection_comment: Optional[str]
    created_at: datetime
    updated_at: datetime
    submitted_at: Optional[datetime]
    line_items: list[LineItemResponse] = []


class PurchaseRequestListItem(ORMBase):
    id: int
    title: str
    vendor_name: str
    total_amount: Decimal
    department_id: str
    purchase_category: str
    urgency: str
    status: str
    version: int
    created_at: datetime
    updated_at: datetime
