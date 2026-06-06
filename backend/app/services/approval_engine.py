import json
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.approval import (
    ApprovalAuditLog,
    ApprovalInstance,
    ApprovalInstanceStatus,
    ApprovalRecord,
    ApprovalRecordStatus,
    ApprovalWorkflow,
    ApprovalWorkflowRule,
    ApprovalWorkflowSnapshot,
    ApprovalWorkflowStage,
)
from app.models.cost_estimate import CostEstimate
from app.models.document_status import DocumentStatus
from app.models.purchase_request import PurchaseRequest
from app.utils.notifications import notify_user

ENTITY_HANDLERS = {
    "cost_estimate": CostEstimate,
    "purchase_request": PurchaseRequest,
}


def _entity_category(entity: Any) -> Optional[str]:
    return getattr(entity, "cost_type", None) or getattr(entity, "purchase_category", None)


class ApprovalEngineError(Exception):
    def __init__(self, message: str, code: str = "approval_error"):
        self.message = message
        self.code = code
        super().__init__(message)


class ApprovalEngineService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _log_audit(
        self,
        *,
        entity_type: str,
        entity_id: int,
        action: str,
        actor_id: str,
        instance_id: Optional[int] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        log = ApprovalAuditLog(
            entity_type=entity_type,
            entity_id=entity_id,
            instance_id=instance_id,
            action=action,
            actor_id=actor_id,
            details_json=json.dumps(details) if details else None,
        )
        self.db.add(log)

    async def determine_workflow(
        self,
        *,
        entity_type: str,
        total_amount: Decimal,
        department_id: str,
        cost_type: Optional[str] = None,
        urgency: Optional[str] = None,
    ) -> ApprovalWorkflow:
        stmt = (
            select(ApprovalWorkflowRule)
            .join(ApprovalWorkflow)
            .where(
                ApprovalWorkflowRule.entity_type == entity_type,
                ApprovalWorkflowRule.is_active.is_(True),
                ApprovalWorkflow.is_active.is_(True),
            )
            .options(
                selectinload(ApprovalWorkflowRule.workflow).selectinload(ApprovalWorkflow.stages),
            )
            .order_by(ApprovalWorkflowRule.priority.desc(), ApprovalWorkflow.priority.desc())
        )
        result = await self.db.execute(stmt)
        rules = result.scalars().all()

        best: Optional[ApprovalWorkflowRule] = None
        best_score = -1

        for rule in rules:
            score = rule.priority
            if rule.department_id and rule.department_id != department_id:
                continue
            if rule.department_id:
                score += 10
            if rule.cost_type:
                category_match = cost_type and rule.cost_type == cost_type
                urgency_match = urgency and rule.cost_type == urgency
                if not category_match and not urgency_match:
                    continue
                score += 10
            if rule.min_amount is not None and total_amount < rule.min_amount:
                continue
            if rule.max_amount is not None and total_amount > rule.max_amount:
                continue
            if rule.min_amount is not None or rule.max_amount is not None:
                score += 20
            if score > best_score:
                best_score = score
                best = rule

        if not best:
            fallback = await self.db.execute(
                select(ApprovalWorkflow)
                .where(
                    ApprovalWorkflow.entity_type == entity_type,
                    ApprovalWorkflow.is_active.is_(True),
                )
                .options(selectinload(ApprovalWorkflow.stages))
                .order_by(ApprovalWorkflow.priority.desc())
                .limit(1)
            )
            workflow = fallback.scalar_one_or_none()
            if not workflow:
                raise ApprovalEngineError(
                    f"No workflow configured for entity type '{entity_type}'",
                    code="no_workflow",
                )
            return workflow

        return best.workflow

    def _resolve_approver(self, stage: ApprovalWorkflowStage, initiator_id: str) -> str:
        if stage.approver_user_id:
            return stage.approver_user_id
        if stage.approver_role:
            return f"role:{stage.approver_role}"
        return "admin"

    async def _build_snapshot(self, entity_type: str, entity: Any) -> dict[str, Any]:
        base = {
            "id": entity.id,
            "title": entity.title,
            "description": getattr(entity, "description", None),
            "total_amount": str(entity.total_amount),
            "department_id": entity.department_id,
            "version": entity.version,
        }
        if entity_type == "cost_estimate":
            base["cost_type"] = entity.cost_type
            base["line_items"] = [
                {
                    "description": li.description,
                    "quantity": str(li.quantity),
                    "unit_price": str(li.unit_price),
                    "amount": str(li.amount),
                }
                for li in entity.line_items
            ]
        elif entity_type == "purchase_request":
            base.update(
                {
                    "justification": entity.justification,
                    "vendor_name": entity.vendor_name,
                    "purchase_category": entity.purchase_category,
                    "urgency": entity.urgency,
                    "needed_by_date": entity.needed_by_date.isoformat() if entity.needed_by_date else None,
                    "line_items": [
                        {
                            "description": li.description,
                            "quantity": str(li.quantity),
                            "unit_price": str(li.unit_price),
                            "amount": str(li.amount),
                        }
                        for li in entity.line_items
                    ],
                }
            )
        return base

    async def submit_for_approval(
        self,
        *,
        entity_type: str,
        entity_id: int,
        submitted_by: str,
    ) -> ApprovalInstance:
        model = ENTITY_HANDLERS.get(entity_type)
        if not model:
            raise ApprovalEngineError(f"Unsupported entity type: {entity_type}", code="unsupported_entity")

        stmt = select(model).where(model.id == entity_id)
        if entity_type == "cost_estimate":
            stmt = stmt.options(selectinload(CostEstimate.line_items))
        elif entity_type == "purchase_request":
            stmt = stmt.options(selectinload(PurchaseRequest.line_items))
        result = await self.db.execute(stmt)
        entity = result.scalar_one_or_none()
        if not entity:
            raise ApprovalEngineError("Document not found", code="not_found")

        if entity.initiator_id != submitted_by:
            raise ApprovalEngineError("Only the initiator can submit", code="forbidden")

        if entity.status not in (DocumentStatus.DRAFT.value, DocumentStatus.REJECTED.value):
            raise ApprovalEngineError(
                f"Cannot submit document in status '{entity.status}'",
                code="invalid_status",
            )

        if entity.status == DocumentStatus.REJECTED.value:
            entity.version += 1
            entity.rejection_comment = None

        workflow = await self.determine_workflow(
            entity_type=entity_type,
            total_amount=entity.total_amount,
            department_id=entity.department_id,
            cost_type=_entity_category(entity),
            urgency=getattr(entity, "urgency", None),
        )

        stages = sorted(workflow.stages, key=lambda s: s.stage_order)
        if not stages:
            raise ApprovalEngineError("Workflow has no stages configured", code="no_stages")

        instance = ApprovalInstance(
            entity_type=entity_type,
            entity_id=entity_id,
            workflow_id=workflow.id,
            version=entity.version,
            status=ApprovalInstanceStatus.PENDING.value,
            current_stage_order=stages[0].stage_order,
            submitted_by=submitted_by,
        )
        self.db.add(instance)
        await self.db.flush()

        snapshot_data = await self._build_snapshot(entity_type, entity)
        snapshot = ApprovalWorkflowSnapshot(
            instance_id=instance.id,
            version=entity.version,
            snapshot_json=json.dumps(snapshot_data),
        )
        self.db.add(snapshot)

        for stage in stages:
            is_first = stage.stage_order == stages[0].stage_order
            self.db.add(
                ApprovalRecord(
                    instance_id=instance.id,
                    stage_order=stage.stage_order,
                    stage_name=stage.name,
                    assigned_approver_id=self._resolve_approver(stage, submitted_by),
                    status=ApprovalRecordStatus.PENDING.value
                    if is_first
                    else ApprovalRecordStatus.SKIPPED.value,
                )
            )

        entity.status = DocumentStatus.SUBMITTED.value
        entity.submitted_at = datetime.now(timezone.utc)

        await self._log_audit(
            entity_type=entity_type,
            entity_id=entity_id,
            instance_id=instance.id,
            action="submitted",
            actor_id=submitted_by,
            details={"version": entity.version, "workflow_id": workflow.id},
        )

        first_stage = stages[0]
        approver_id = self._resolve_approver(first_stage, submitted_by)
        await notify_user(
            self.db,
            user_id=approver_id,
            title="Approval required",
            message=f"A new {entity_type.replace('_', ' ')} requires your approval (stage: {first_stage.name}).",
            entity_type=entity_type,
            entity_id=entity_id,
            instance_id=instance.id,
        )

        await self.db.refresh(instance, attribute_names=["records"])
        return instance

    async def _get_instance(self, instance_id: int) -> ApprovalInstance:
        result = await self.db.execute(
            select(ApprovalInstance)
            .where(ApprovalInstance.id == instance_id)
            .options(selectinload(ApprovalInstance.records))
        )
        instance = result.scalar_one_or_none()
        if not instance:
            raise ApprovalEngineError("Approval instance not found", code="not_found")
        return instance

    async def _get_entity(self, entity_type: str, entity_id: int) -> Any:
        model = ENTITY_HANDLERS.get(entity_type)
        if not model:
            raise ApprovalEngineError(f"Unsupported entity type: {entity_type}")
        result = await self.db.execute(select(model).where(model.id == entity_id))
        entity = result.scalar_one_or_none()
        if not entity:
            raise ApprovalEngineError("Document not found", code="not_found")
        return entity

    def _can_approve(self, user_id: str, roles: list[str], assigned_approver_id: str) -> bool:
        if user_id == assigned_approver_id:
            return True
        if assigned_approver_id.startswith("role:"):
            role = assigned_approver_id.removeprefix("role:")
            return role in roles or "admin" in roles
        return "admin" in roles

    async def process_decision(
        self,
        *,
        instance_id: int,
        stage_order: int,
        decision: str,
        actor_id: str,
        roles: list[str],
        comment: Optional[str] = None,
    ) -> ApprovalInstance:
        instance = await self._get_instance(instance_id)

        if instance.status != ApprovalInstanceStatus.PENDING.value:
            raise ApprovalEngineError("Approval instance is not pending", code="invalid_status")

        if stage_order != instance.current_stage_order:
            raise ApprovalEngineError("This stage is not currently active", code="wrong_stage")

        record = next((r for r in instance.records if r.stage_order == stage_order), None)
        if not record or record.status != ApprovalRecordStatus.PENDING.value:
            raise ApprovalEngineError("No pending record for this stage", code="no_record")

        if not self._can_approve(actor_id, roles, record.assigned_approver_id):
            raise ApprovalEngineError("You are not authorized to decide on this stage", code="forbidden")

        entity = await self._get_entity(instance.entity_type, instance.entity_id)
        now = datetime.now(timezone.utc)

        if decision == "approve":
            record.status = ApprovalRecordStatus.APPROVED.value
            record.decided_by = actor_id
            record.decided_at = now
            record.decision_comment = comment

            pending_stages = sorted(
                [r for r in instance.records if r.status == ApprovalRecordStatus.SKIPPED.value],
                key=lambda r: r.stage_order,
            )
            next_record = next((r for r in pending_stages if r.stage_order > stage_order), None)

            if next_record:
                next_record.status = ApprovalRecordStatus.PENDING.value
                instance.current_stage_order = next_record.stage_order
                entity.status = DocumentStatus.IN_REVIEW.value

                await notify_user(
                    self.db,
                    user_id=next_record.assigned_approver_id,
                    title="Approval required",
                    message=f"Document advanced to stage '{next_record.stage_name}' and requires your approval.",
                    entity_type=instance.entity_type,
                    entity_id=instance.entity_id,
                    instance_id=instance.id,
                )
            else:
                instance.status = ApprovalInstanceStatus.APPROVED.value
                instance.completed_at = now
                entity.status = DocumentStatus.APPROVED.value

                await notify_user(
                    self.db,
                    user_id=instance.submitted_by,
                    title="Document approved",
                    message=f"Your {instance.entity_type.replace('_', ' ')} has been fully approved.",
                    entity_type=instance.entity_type,
                    entity_id=instance.entity_id,
                    instance_id=instance.id,
                )

            await self._log_audit(
                entity_type=instance.entity_type,
                entity_id=instance.entity_id,
                instance_id=instance.id,
                action="approved",
                actor_id=actor_id,
                details={"stage_order": stage_order, "comment": comment},
            )

        elif decision == "reject":
            record.status = ApprovalRecordStatus.REJECTED.value
            record.decided_by = actor_id
            record.decided_at = now
            record.decision_comment = comment

            instance.status = ApprovalInstanceStatus.REJECTED.value
            instance.completed_at = now
            entity.status = DocumentStatus.REJECTED.value
            entity.rejection_comment = comment

            await notify_user(
                self.db,
                user_id=instance.submitted_by,
                title="Document rejected",
                message=f"Your submission was rejected at stage '{record.stage_name}'. "
                f"Comment: {comment or 'No comment provided.'}",
                entity_type=instance.entity_type,
                entity_id=instance.entity_id,
                instance_id=instance.id,
            )

            await self._log_audit(
                entity_type=instance.entity_type,
                entity_id=instance.entity_id,
                instance_id=instance.id,
                action="rejected",
                actor_id=actor_id,
                details={"stage_order": stage_order, "comment": comment},
            )
        else:
            raise ApprovalEngineError(f"Invalid decision: {decision}", code="invalid_decision")

        return instance

    async def get_my_pending_approvals(self, user_id: str, roles: list[str]) -> list[dict[str, Any]]:
        role_assignments = [f"role:{r}" for r in roles]
        assignees = [user_id] + role_assignments
        if "admin" in roles:
            assignees.append("admin")

        stmt = (
            select(ApprovalRecord, ApprovalInstance)
            .join(ApprovalInstance, ApprovalRecord.instance_id == ApprovalInstance.id)
            .where(
                ApprovalRecord.status == ApprovalRecordStatus.PENDING.value,
                ApprovalInstance.status == ApprovalInstanceStatus.PENDING.value,
                ApprovalRecord.stage_order == ApprovalInstance.current_stage_order,
                ApprovalRecord.assigned_approver_id.in_(assignees),
            )
            .order_by(ApprovalInstance.submitted_at.desc())
        )
        result = await self.db.execute(stmt)
        rows = result.all()

        return [
            {
                "instance_id": inst.id,
                "entity_type": inst.entity_type,
                "entity_id": inst.entity_id,
                "stage_order": rec.stage_order,
                "stage_name": rec.stage_name,
                "submitted_by": inst.submitted_by,
                "submitted_at": inst.submitted_at,
                "record_id": rec.id,
            }
            for rec, inst in rows
        ]

    async def get_instance_history(self, entity_type: str, entity_id: int) -> list[ApprovalInstance]:
        result = await self.db.execute(
            select(ApprovalInstance)
            .where(
                and_(
                    ApprovalInstance.entity_type == entity_type,
                    ApprovalInstance.entity_id == entity_id,
                )
            )
            .options(selectinload(ApprovalInstance.records), selectinload(ApprovalInstance.snapshots))
            .order_by(ApprovalInstance.version.desc())
        )
        return list(result.scalars().all())
