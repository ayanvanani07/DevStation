"""Scoped approval gate creation, listing, approval, and rejection service."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.core.ws_events import ws_event_hub
from src.models.activity import Activity
from src.models.automation import (
    AutomationApproval,
    AutomationExecution,
    AutomationStepExecution,
    AutomationWorkflow,
)


def list_approvals(
    db: Session,
    status: Optional[str] = None,
    workflow_id: Optional[int] = None,
) -> List[AutomationApproval]:
    query = db.query(AutomationApproval)
    if status:
        query = query.filter(AutomationApproval.status == status)
    if workflow_id is not None:
        query = query.filter(AutomationApproval.workflow_id == workflow_id)
    return query.order_by(AutomationApproval.requested_at.desc(), AutomationApproval.id.desc()).all()


def get_approval_or_404(db: Session, approval_id: int) -> AutomationApproval:
    row = db.query(AutomationApproval).filter(AutomationApproval.id == approval_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Approval request {approval_id} not found.")
    return row


def decide_approval(
    db: Session,
    approval_id: int,
    *,
    approve: bool,
    note: Optional[str] = None,
) -> AutomationApproval:
    """Approve or reject a single scoped pending approval request."""
    approval = get_approval_or_404(db, approval_id)
    if approval.status != "Pending":
        raise HTTPException(
            status_code=409,
            detail=f"Approval {approval_id} is already '{approval.status}' and cannot be modified.",
        )

    approval.status = "Approved" if approve else "Rejected"
    approval.decision_note = (note or "").strip() or None
    approval.decided_at = datetime.now(timezone.utc)

    db.add(
        Activity(
            entity_type="automation",
            entity_id=approval.execution_id,
            action=f"automation.approval_{approval.status.lower()}",
            message=f"Approval #{approval.id} ({approval.action_summary}) marked {approval.status}.",
        )
    )

    if not approve:
        step_exec = (
            db.query(AutomationStepExecution)
            .filter(AutomationStepExecution.id == approval.step_execution_id)
            .first()
        )
        if step_exec is not None:
            step_exec.status = "Failed"
            step_exec.completed_at = datetime.now(timezone.utc)
            step_exec.error_message = f"Rejected by user{': ' + approval.decision_note if approval.decision_note else ''}."

        exec_row = (
            db.query(AutomationExecution)
            .filter(AutomationExecution.id == approval.execution_id)
            .first()
        )
        if exec_row is not None:
            exec_row.status = "Failed"
            exec_row.completed_at = datetime.now(timezone.utc)
            exec_row.error_summary = f"Approval rejected for step action '{approval.action_summary}'."
            if exec_row.started_at:
                st = exec_row.started_at if exec_row.started_at.tzinfo else exec_row.started_at.replace(tzinfo=timezone.utc)
                exec_row.duration = round((datetime.now(timezone.utc) - st).total_seconds(), 3)

    db.commit()
    db.refresh(approval)
    ws_event_hub.publish(
        "automation.approval_decided",
        {"approval_id": approval.id, "execution_id": approval.execution_id, "status": approval.status},
    )
    return approval
