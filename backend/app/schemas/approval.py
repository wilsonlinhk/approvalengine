from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMBase


class ApprovalDecisionRequest(BaseModel):
    comment: Optional[str] = Field(None, max_length=2000)


class ApprovalRecordResponse(ORMBase):
    id: int
    stage_order: int
    stage_name: str
    assigned_approver_id: str
    status: str
    decision_comment: Optional[str]
    decided_by: Optional[str]
    decided_at: Optional[datetime]


class ApprovalInstanceResponse(ORMBase):
    id: int
    entity_type: str
    entity_id: int
    workflow_id: int
    version: int
    status: str
    current_stage_order: int
    submitted_by: str
    submitted_at: datetime
    completed_at: Optional[datetime]
    records: list[ApprovalRecordResponse] = []


class PendingApprovalItem(ORMBase):
    instance_id: int
    entity_type: str
    entity_id: int
    stage_order: int
    stage_name: str
    submitted_by: str
    submitted_at: datetime
    record_id: int


class WorkflowStageCreate(BaseModel):
    stage_order: int = Field(..., ge=1)
    name: str = Field(..., min_length=1, max_length=200)
    approver_role: Optional[str] = None
    approver_user_id: Optional[str] = None
    timeout_hours: Optional[int] = Field(None, ge=1)


class WorkflowRuleCreate(BaseModel):
    entity_type: str
    min_amount: Optional[Decimal] = None
    max_amount: Optional[Decimal] = None
    department_id: Optional[str] = None
    cost_type: Optional[str] = None
    priority: int = 0


class WorkflowCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    entity_type: str
    description: Optional[str] = None
    priority: int = 0
    stages: list[WorkflowStageCreate] = Field(default_factory=list)
    rules: list[WorkflowRuleCreate] = Field(default_factory=list)


class WorkflowUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    is_active: Optional[bool] = None
    priority: Optional[int] = None


class WorkflowStageResponse(ORMBase):
    id: int
    stage_order: int
    name: str
    approver_role: Optional[str]
    approver_user_id: Optional[str]
    timeout_hours: Optional[int]


class WorkflowRuleResponse(ORMBase):
    id: int
    entity_type: str
    min_amount: Optional[Decimal]
    max_amount: Optional[Decimal]
    department_id: Optional[str]
    cost_type: Optional[str]
    priority: int
    is_active: bool


class WorkflowResponse(ORMBase):
    id: int
    name: str
    entity_type: str
    description: Optional[str]
    is_active: bool
    priority: int
    stages: list[WorkflowStageResponse] = []
    rules: list[WorkflowRuleResponse] = []


class RoleMemberCreate(BaseModel):
    role: str = Field(..., min_length=1, max_length=100)
    user_id: str = Field(..., min_length=1, max_length=255)
    email: str = Field(..., min_length=3, max_length=255)
    priority: int = Field(..., ge=1)
    department_id: Optional[str] = Field(None, max_length=100)


class RoleMemberResponse(ORMBase):
    id: int
    role: str
    user_id: str
    email: str
    priority: int
    department_id: Optional[str]
    is_active: bool
