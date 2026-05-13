"""
Sender Service
--------------
DB-gated wrapper around the Gmail send API.

Single source of truth for duplicate-send prevention:
    The Email.status column in SQLite is the ONLY guard.
    sent_log.json is NOT used and NOT required.

Public API:
    send_reply_if_not_sent(email_id, reply_body, db) -> dict
"""

import logging

from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models import Email, EmailStatus, DecisionReason
from app.services.email_store import update_status
from app.utils.retry import call_with_retry

logger = logging.getLogger(__name__)


def send_reply_if_not_sent(
    email_id:   str,
    reply_body: str,
    db:         Session,
    reason:     str = DecisionReason.auto_sent.value,
) -> dict:
    """
    Send a reply for the given email only if it has not already been sent.

    Duplicate prevention strategy:
        1. Load the email record from the DB.
        2. If status == 'auto_sent'  → already sent; skip silently.
        3. If status != 'processing' → unexpected state; skip defensively.
        4. Call Gmail send API via call_with_retry.
        5. On success  → update status to 'auto_sent'  in DB.
        6. On failure  → update status to 'failed'     in DB.

    No file-based sent logs are used. The DB row is the single lock.

    Args:
        email_id:   Gmail message ID of the email to reply to.
        reply_body: Plain-text body of the reply to send.
        db:         Active SQLAlchemy Session.
        reason:     Human-readable decision reason written to decision_reason.

    Returns:
        {
            "success":      bool,
            "skipped":      bool,   # True = already sent, nothing done
            "skip_reason":  str | None,
            "error":        str | None,
        }
    """
    # ── Step 1: Load record ────────────────────────────────────────────────
    record: Email | None = (
        db.query(Email).filter(Email.email_id == email_id).first()
    )

    if not record:
        logger.error("send_reply_if_not_sent: email_id=%s not found in DB.", email_id)
        return {
            "success":     False,
            "skipped":     False,
            "skip_reason": None,
            "error":       f"email_id={email_id} not found in database",
        }

    # ── Step 2: Duplicate guard ────────────────────────────────────────────
    if record.status == EmailStatus.auto_sent:
        logger.warning(
            "Duplicate send blocked (DB guard): email_id=%s already has status=auto_sent.",
            email_id,
        )
        return {
            "success":     True,    # semantically OK — reply already exists
            "skipped":     True,
            "skip_reason": "already_sent",
            "error":       None,
        }

    # ── Step 3: Defensive state check ─────────────────────────────────────
    if record.status != EmailStatus.processing:
        logger.warning(
            "send_reply_if_not_sent: email_id=%s has unexpected status=%s — skipping.",
            email_id, record.status.value,
        )
        return {
            "success":     False,
            "skipped":     True,
            "skip_reason": f"unexpected_status:{record.status.value}",
            "error":       None,
        }

    # ── Step 4: Call Gmail API (no sent_log.json used) ────────────────────
    from gmail_service.gmail_sender import send_email_reply  # noqa: PLC0415

    result = call_with_retry(
        send_email_reply,
        to_email  = record.sender    or "",
        subject   = record.subject   or "",
        body      = reply_body,
        thread_id = record.thread_id or "",
        email_id  = record.email_id,
        # retry failure kwargs — DB updated to 'failed' on exhaustion
        email_id  = record.email_id,
        db        = db,
    )

    send_ok  = bool(result and result.get("success"))
    send_err = (result or {}).get("error")

    # ── Step 5 / 6: Update DB status based on outcome ─────────────────────
    if send_ok:
        update_status(
            email_id = email_id,
            status   = EmailStatus.auto_sent,
            db       = db,
            reason   = reason,
        )
        logger.info("Reply sent and DB updated to auto_sent: email_id=%s", email_id)
        return {
            "success":     True,
            "skipped":     False,
            "skip_reason": None,
            "error":       None,
        }
    else:
        # call_with_retry already wrote status=failed if retries exhausted
        logger.error(
            "Reply send failed: email_id=%s error=%s", email_id, send_err
        )
        return {
            "success":     False,
            "skipped":     False,
            "skip_reason": None,
            "error":       send_err or "Unknown send error",
        }
