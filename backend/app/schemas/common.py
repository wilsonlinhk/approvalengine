from datetime import datetime
from typing import Generic, Optional, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class ORMBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class MessageResponse(BaseModel):
    message: str
    detail: Optional[str] = None


class AuditLogResponse(ORMBase):
    id: int
    entity_type: str
    entity_id: int
    instance_id: Optional[int]
    action: str
    actor_id: str
    details_json: Optional[str]
    created_at: datetime
