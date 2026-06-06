from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from app.schemas.common import ORMBase


class NotificationResponse(ORMBase):
    id: int
    title: str
    message: str
    entity_type: Optional[str]
    entity_id: Optional[int]
    instance_id: Optional[int]
    is_read: bool
    created_at: datetime


class UnreadCountResponse(BaseModel):
    count: int
