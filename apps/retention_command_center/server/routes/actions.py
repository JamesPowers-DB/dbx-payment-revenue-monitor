"""Retention actions — for the demo these are echoed back rather than persisted.

In a follow-up iteration this would insert into an `ml.retention_actions`
table and trigger downstream workflows (batch holds, retention-rep assignment).
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter()


class ActionRequest(BaseModel):
    action: str = Field(pattern=r"^(hold_batches|flag_review|assign_rep)$")
    note: str | None = None
    rep: str | None = None  # only used by assign_rep


@router.post("/merchants/{merchant_id}/action")
def log_action(merchant_id: str, req: ActionRequest) -> dict:
    # Placeholder — echoes success. The UI renders its own activity log
    # client-side for the demo, keeping the action path fast and round-trip free.
    return {
        "merchant_id": merchant_id,
        "action": req.action,
        "note": req.note,
        "rep": req.rep,
        "logged_at": datetime.utcnow().isoformat() + "Z",
        "status": "accepted",
    }
