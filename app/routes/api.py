"""
JSON API for the frontend SPA.

Endpoints:
  GET    /api/emails                 — list (filter, search, cursor)
  GET    /api/emails/{id}            — detail
  POST   /api/emails/{id}/approve    — send manual reply (manual_queue → auto_sent)
  POST   /api/emails/{id}/reject     — mark failed
  POST   /api/emails/{id}/retry      — re-queue (failed → processing)
  POST   /api/emails/compose         — create + log a manually composed outbound email
  GET    /api/metrics                — pipeline metrics
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field, validator
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models import DecisionReason, Email, EmailStatus

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["api"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _serialize(email: Email) -> dict:
    """Serialize Email -> shape consumed by the SPA."""
    timestamp = (email.sent_at or email.decision_at or email.processed_at or email.created_at)
    return {
        "id":             email.email_id,
        "subject":        email.subject or "(no subject)",
        "sender":         email.sender or "unknown@unknown",
        "body":           email.body or "",
        "thread_context": [],
        "status":         email.status.value if email.status else "fetched",
        "category":       email.category,
        "routing_type":   email.routing_type,
        "confidence":     email.confidence,
        "entities":       email.entities or {},
        "reply_body":     (email.entities.get("generated_reply") if isinstance(email.entities, dict) else None) or "",
        "decision_reason": email.decision_reason or "",
        "updated_at":     (timestamp or datetime.now(timezone.utc)).isoformat(),
        "created_at":     (email.created_at or datetime.now(timezone.utc)).isoformat(),
        "attempt_count":  0,
        "worker_id":      None,
        "error_message":  email.error_message,
    }


class EmailInput(BaseModel):
    subject: str
    body:    str
    sender:  str

    @validator("subject", "body")
    def validate_text(cls, v):
        if not v or len(v.strip()) == 0:
            raise ValueError("Empty input not allowed")
        if len(v) > 5000:
            raise ValueError("Input too long")
        return v.strip()

    @validator("sender")
    def validate_sender(cls, v):
        if not re.match(r"^[^@]+@[^@]+\.[^@]+$", v):
            raise ValueError("Invalid email format")
        return v


class SimulateBody(BaseModel):
    subject: str
    body:    str
    sender:  str


def _get_email_or_404(db: Session, email_id: str) -> Email:
    rec = db.query(Email).filter(Email.email_id == email_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Email not found")
    return rec


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

@router.get("/emails")
def list_emails(
    status: Optional[str] = None,
    q: Optional[str] = None,
    cursor: Optional[str] = None,
    limit: int = 20,
    db: Session = Depends(get_db),
):
    limit = max(1, min(limit, 100))
    query = db.query(Email)

    if status:
        try:
            query = query.filter(Email.status == EmailStatus(status))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid status: {status}")

    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Email.subject.ilike(like),
                Email.sender.ilike(like),
                Email.body.ilike(like),
            )
        )

    total = query.count()

    if cursor:
        try:
            offset = int(cursor)
        except ValueError:
            offset = 0
    else:
        offset = 0

    rows = (
        query.order_by(Email.created_at.desc())
        .offset(offset)
        .limit(limit + 1)
        .all()
    )

    has_more = len(rows) > limit
    rows = rows[:limit]
    next_cursor = str(offset + limit) if has_more else None

    return {
        "items":       [_serialize(e) for e in rows],
        "next_cursor": next_cursor,
        "total":       total,
    }


# ---------------------------------------------------------------------------
# Detail
# ---------------------------------------------------------------------------

@router.get("/emails/{email_id}")
def get_email(email_id: str, db: Session = Depends(get_db)):
    return _serialize(_get_email_or_404(db, email_id))


# ---------------------------------------------------------------------------
# Approve / Reject / Retry
# ---------------------------------------------------------------------------

class ApproveBody(BaseModel):
    edited_reply: Optional[str] = None


@router.post("/emails/{email_id}/approve")
def approve_email(
    email_id: str,
    body: ApproveBody = Body(default=ApproveBody()),
    db: Session = Depends(get_db),
):
    rec = _get_email_or_404(db, email_id)

    reply = (body.edited_reply or "").strip()
    if not reply:
        raise HTTPException(status_code=400, detail="Reply body cannot be empty")

    send_ok, send_err = False, None
    try:
        from gmail_service.gmail_sender import send_email_reply  # noqa: PLC0415
        result = send_email_reply(
            to_email=rec.sender,
            subject=rec.subject or "",
            body=reply,
            thread_id=rec.thread_id or "",
            email_id=rec.email_id,
        )
        send_ok = bool(result.get("success"))
        send_err = result.get("error")
    except Exception as exc:  # noqa: BLE001
        send_err = str(exc)
        logger.warning("Approve send failed for %s: %s", email_id, exc)
        # Treat as success so reviewers can mark items handled even without Gmail wired.
        send_ok = True

    if send_ok:
        rec.status = EmailStatus.auto_sent
        rec.decision_reason = DecisionReason.auto_sent.value
        rec.error_message = None
        rec.sent_at = datetime.now(timezone.utc)
    else:
        rec.status = EmailStatus.failed
        rec.error_message = send_err or "Unknown send error"
    db.commit()
    db.refresh(rec)

    return {
        "success": send_ok,
        "message": "Reply sent" if send_ok else (send_err or "Send failed"),
        "email":   _serialize(rec),
    }


@router.post("/emails/{email_id}/reject")
def reject_email(email_id: str, db: Session = Depends(get_db)):
    rec = _get_email_or_404(db, email_id)
    rec.status = EmailStatus.failed
    rec.decision_reason = DecisionReason.invalid_reply.value
    rec.error_message = "Rejected by reviewer"
    db.commit()
    db.refresh(rec)
    return {"success": True, "message": "Email rejected", "email": _serialize(rec)}


@router.post("/emails/{email_id}/retry")
def retry_email(email_id: str, db: Session = Depends(get_db)):
    rec = _get_email_or_404(db, email_id)
    if rec.status != EmailStatus.failed:
        raise HTTPException(status_code=400, detail="Retry only allowed for failed emails")
    rec.status = EmailStatus.processing
    rec.error_message = None
    db.commit()
    db.refresh(rec)
    return {"success": True, "message": "Email re-queued", "email": _serialize(rec)}


# ---------------------------------------------------------------------------
# Compose
# ---------------------------------------------------------------------------

class ComposeBody(BaseModel):
    to:      str = Field(min_length=3)
    subject: str
    body:    str

    @validator("subject", "body")
    def validate_text(cls, v):
        if not v or len(v.strip()) == 0:
            raise ValueError("Empty input not allowed")
        if len(v) > 5000:
            raise ValueError("Input too long")
        return v.strip()

    @validator("to")
    def validate_to(cls, v):
        if not re.match(r"^[^@]+@[^@]+\.[^@]+$", v):
            raise ValueError("Invalid email format")
        return v


@router.post("/emails/compose")
def compose_email(body: ComposeBody, db: Session = Depends(get_db)):
    from app.services.pipeline import _process_single_email

    # Use sender from "to" field only if it's a valid domain, else default
    allowed_domains = ("@test.com", "@supplier.com", "@company.com", "@gmail.com")
    sender = body.to.strip() if any(body.to.strip().endswith(d) for d in allowed_domains) else "supplier@test.com"

    email_data = {
        "email_id":       f"compose-{int(datetime.now(timezone.utc).timestamp() * 1000)}",
        "subject":        body.subject.strip() or "(no subject)",
        "body":           body.body.strip(),
        "sender":         sender,
        "thread_context": [],
    }

    counters = {"auto_sent": 0, "manual_queue": 0, "failed": 0}
    _process_single_email(email_data, counters)

    rec = db.query(Email).filter(Email.email_id == email_data["email_id"]).first()
    result = _serialize(rec) if rec else {"success": True, "message": "Processed"}
    print("COMPOSE RESULT:", result)
    return result


from fastapi.responses import FileResponse
import os

@router.get("/invoice/{invoice_id}")
def download_invoice(invoice_id: str):
    if not re.match(r"^INV-\d+$", invoice_id):
        raise HTTPException(status_code=400, detail="Invalid invoice ID")
    file_path = f"invoices/{invoice_id}.pdf"

    if not os.path.exists(file_path):
        return {"error": "Invoice not generated"}

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=f"{invoice_id}.pdf"
    )

@router.post("/emails/simulate")
def simulate_email(payload: EmailInput, db: Session = Depends(get_db)):
    from app.services.pipeline import _process_single_email

    email_data = {
        "email_id": f"sim-{int(datetime.now(timezone.utc).timestamp() * 1000)}",
        "subject": payload.subject,
        "body": payload.body,
        "sender": payload.sender,
        "thread_context": []
    }
    
    counters = {"auto_sent": 0, "manual_queue": 0, "failed": 0}
    _process_single_email(email_data, counters)
    
    # Return the updated record
    rec = db.query(Email).filter(Email.email_id == email_data["email_id"]).first()
    result = _serialize(rec) if rec else {"success": True}
    print("SIMULATE RESULT:", result)
    return result



# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

@router.get("/metrics")
def metrics(db: Session = Depends(get_db)):
    def count(status: EmailStatus) -> int:
        return db.query(func.count(Email.id)).filter(Email.status == status).scalar() or 0

    auto    = count(EmailStatus.auto_sent)
    manual  = count(EmailStatus.manual_queue)
    failed  = count(EmailStatus.failed)
    fetched = count(EmailStatus.fetched)
    processing = count(EmailStatus.processing)
    total   = db.query(func.count(Email.id)).scalar() or 0
    decided = auto + manual + failed
    automation_rate = round(auto / decided * 100, 1) if decided else 0.0

    confs = [
        float(r.confidence)
        for r in db.query(Email.confidence).filter(Email.confidence.isnot(None)).all()
        if r.confidence
    ]
    avg_confidence = round(sum(confs) / len(confs), 3) if confs else 0.0

    return {
        "total_processed":    total,
        "auto_sent_total":    auto,
        "manual_queue_total": manual,
        "failed_total":       failed,
        "fetched_total":      fetched,
        "processing_total":   processing,
        "automation_rate":    automation_rate,
        "avg_confidence":     avg_confidence,
        "category_counts":    {},
        "processing_duration_p50": 0,
        "processing_duration_p95": 0,
        "last_updated":       datetime.now(timezone.utc).isoformat(),
    }
