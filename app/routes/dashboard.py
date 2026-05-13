"""
Dashboard Routes
----------------
GET  /dashboard            — main table (filter via ?filter=)
GET  /dashboard/email/{id} — email detail JSON (for modal)
POST /dashboard/reply/{id} — submit manual reply
"""

import logging
import os

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models import Email, EmailStatus, DecisionReason

logger = logging.getLogger(__name__)
router = APIRouter()

_TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates")
templates = Jinja2Templates(directory=_TEMPLATE_DIR)

_VALID_FILTERS = {"all", "auto_sent", "manual_queue", "failed", "fetched", "processing"}


# ---------------------------------------------------------------------------
# Metrics helper
# ---------------------------------------------------------------------------

def _compute_metrics(db: Session) -> dict:
    def count(status):
        return db.query(func.count(Email.id)).filter(Email.status == status).scalar() or 0

    auto   = count(EmailStatus.auto_sent)
    manual = count(EmailStatus.manual_queue)
    failed = count(EmailStatus.failed)
    total  = db.query(func.count(Email.id)).scalar() or 0
    decided = auto + manual + failed
    automation_rate = round(auto / decided * 100, 1) if decided else 0.0

    confs = [
        float(r.confidence)
        for r in db.query(Email.confidence).filter(Email.confidence.isnot(None)).all()
        if r.confidence
    ]
    avg_confidence = round(sum(confs) / len(confs), 3) if confs else 0.0

    return {
        "total": total,
        "auto_sent": auto,
        "manual_queue": manual,
        "failed": failed,
        "automation_rate": automation_rate,
        "avg_confidence": avg_confidence,
    }


# ---------------------------------------------------------------------------
# GET /dashboard
# ---------------------------------------------------------------------------

@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, filter: str = "all", db: Session = Depends(get_db)):
    active = filter if filter in _VALID_FILTERS else "all"
    query  = db.query(Email).order_by(Email.created_at.desc())
    if active != "all":
        try:
            query = query.filter(Email.status == EmailStatus(active))
        except ValueError:
            pass
    emails  = query.limit(200).all()
    metrics = _compute_metrics(db)
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "emails":  emails,
            "metrics": metrics,
            "active_filter": active,
            "filters": ["all", "auto_sent", "manual_queue", "failed", "fetched", "processing"],
        }
    )


# ---------------------------------------------------------------------------
# GET /dashboard/email/{email_id}
# ---------------------------------------------------------------------------

@router.get("/dashboard/email/{email_id}")
def email_detail(email_id: str, db: Session = Depends(get_db)):
    rec = db.query(Email).filter(Email.email_id == email_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Email not found")
    return JSONResponse(content={
        "email_id":        rec.email_id,
        "thread_id":       rec.thread_id,
        "sender":          rec.sender,
        "subject":         rec.subject,
        "body":            rec.body,
        "category":        rec.category,
        "confidence":      rec.confidence,
        "entities":        rec.entities or {},
        "status":          rec.status.value if rec.status else None,
        "decision_reason": rec.decision_reason,
        "error_message":   rec.error_message,
        "created_at":      rec.created_at.isoformat() if rec.created_at else None,
    })


# ---------------------------------------------------------------------------
# POST /dashboard/reply/{email_id}
# ---------------------------------------------------------------------------

@router.post("/dashboard/reply/{email_id}")
def send_manual_reply(
    email_id:   str,
    reply_body: str = Form(...),
    db:         Session = Depends(get_db),
):
    rec = db.query(Email).filter(Email.email_id == email_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Email not found")
    if rec.status != EmailStatus.manual_queue:
        raise HTTPException(status_code=400, detail=f"Status must be manual_queue, got {rec.status.value}")
    if not reply_body.strip():
        raise HTTPException(status_code=400, detail="Reply body cannot be empty.")

    send_ok, send_err = False, None
    try:
        from gmail_service.gmail_sender import send_email_reply  # noqa: PLC0415
        result   = send_email_reply(
            to_email=rec.sender, subject=rec.subject or "",
            body=reply_body.strip(), thread_id=rec.thread_id or "",
            email_id=rec.email_id,
        )
        send_ok  = result.get("success", False)
        send_err = result.get("error")
    except Exception as exc:
        send_err = str(exc)
        logger.error("Manual reply failed email_id=%s: %s", email_id, exc)

    if send_ok:
        rec.status          = EmailStatus.auto_sent
        rec.decision_reason = DecisionReason.auto_sent.value
        rec.error_message   = None
    else:
        rec.status        = EmailStatus.failed
        rec.error_message = send_err or "Unknown send error"
    db.commit()

    return RedirectResponse(url="/dashboard?filter=manual_queue", status_code=303)
