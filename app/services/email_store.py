"""
Email Store Service
-------------------
Database operations for the `emails` table.

Provides three public functions:
    - insert_email_if_not_exists(email_data, db) → Email | None
    - update_status(email_id, status, db, reason, error) → bool
    - mark_processing(email_id, db) → bool

Race-condition strategy:
    SQLite does not support SELECT ... FOR UPDATE, so we use a
    single atomic UPDATE with a WHERE clause that filters on the
    *expected current status*. If another process/thread already
    moved the row forward, the UPDATE touches 0 rows and we bail out.
    This is equivalent to an optimistic-lock check at the DB level.
"""

import logging
from typing import Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Email, EmailStatus

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 1. insert_email_if_not_exists
# ---------------------------------------------------------------------------

def insert_email_if_not_exists(
    email_data: dict,
    db: Session,
) -> Optional[Email]:
    """
    Insert an email record only if its email_id has not been seen before.

    Duplicate detection happens at two levels:
      1. Pre-check  — fast SELECT before attempting the INSERT.
      2. DB-level   — UNIQUE constraint on email_id catches any race where
                      two threads pass the pre-check simultaneously;
                      IntegrityError is caught and treated as "already exists".

    Args:
        email_data: Dict containing at minimum 'email_id'. Optional keys:
                    thread_id, sender, subject, body, category,
                    confidence, entities, decision_reason, error_message.
        db:         Active SQLAlchemy Session (inject via FastAPI Depends or
                    pass explicitly in scripts).

    Returns:
        The newly created Email ORM object, or None if email_id already exists.

    Raises:
        ValueError: If 'email_id' is missing or empty in email_data.
    """
    email_id = email_data.get("email_id", "").strip()
    if not email_id:
        raise ValueError("email_data must contain a non-empty 'email_id'.")

    # ── Pre-check ──────────────────────────────────────────────────────────
    existing = db.query(Email).filter(Email.email_id == email_id).first()
    if existing:
        logger.debug("Skipping duplicate email_id=%s (pre-check).", email_id)
        return None

    # ── Build and insert ───────────────────────────────────────────────────
    record = Email(
        email_id        = email_id,
        thread_id       = email_data.get("thread_id"),
        sender          = email_data.get("sender"),
        subject         = email_data.get("subject"),
        body            = email_data.get("body"),
        category        = email_data.get("category"),
        confidence      = email_data.get("confidence"),
        entities        = email_data.get("entities"),          # stored as JSON
        decision_reason = email_data.get("decision_reason"),
        error_message   = email_data.get("error_message"),
        status          = EmailStatus.fetched,                 # always start here
    )

    try:
        db.add(record)
        db.commit()
        db.refresh(record)
        logger.info("Inserted new email: email_id=%s id=%s.", email_id, record.id)
        return record

    except IntegrityError:
        # Another concurrent writer beat us to the UNIQUE constraint.
        db.rollback()
        logger.warning(
            "Concurrent duplicate detected for email_id=%s — skipping.", email_id
        )
        return None


# ---------------------------------------------------------------------------
# 2. update_status
# ---------------------------------------------------------------------------

def update_status(
    email_id: str,
    status: EmailStatus,
    db: Session,
    reason: Optional[str] = None,
    error: Optional[str] = None,
) -> bool:
    """
    Update the status (and optional reason/error) of an email record.

    Unlike mark_processing(), this function performs an unconditional
    status update — useful for terminal transitions such as:
        processing → auto_sent
        processing → manual_queue
        processing → failed

    Args:
        email_id: The Gmail message ID of the target record.
        status:   New EmailStatus value.
        db:       Active SQLAlchemy Session.
        reason:   Optional human-readable decision explanation
                  (written to `decision_reason`).
        error:    Optional error detail (written to `error_message`).

    Returns:
        True if the record was found and updated, False otherwise.
    """
    record = db.query(Email).filter(Email.email_id == email_id).first()

    if not record:
        logger.warning("update_status: email_id=%s not found.", email_id)
        return False

    record.status = status

    if reason is not None:
        record.decision_reason = reason

    if error is not None:
        record.error_message = error

    db.commit()
    db.refresh(record)

    logger.info(
        "Status updated: email_id=%s → %s%s.",
        email_id,
        status.value,
        f" | reason: {reason}" if reason else "",
    )
    return True


# ---------------------------------------------------------------------------
# 3. mark_processing
# ---------------------------------------------------------------------------

def mark_processing(email_id: str, db: Session) -> bool:
    """
    Atomically transition an email from `fetched` → `processing`.

    Race-condition protection:
        The UPDATE targets only rows where status IS STILL 'fetched'.
        If two threads call mark_processing() for the same email_id
        simultaneously, only one will match rowcount > 0; the other
        gets False and must not proceed.

        Implementation uses SQLAlchemy Core-style UPDATE with
        `synchronize_session=False` to avoid a redundant re-SELECT,
        then reads `rowcount` to verify exactly one row was changed.

    Args:
        email_id: The Gmail message ID to lock for processing.
        db:       Active SQLAlchemy Session.

    Returns:
        True  — this caller successfully claimed the email for processing.
        False — email not found, already past `fetched`, or claimed by another
                thread (caller must skip this email).
    """
    updated_count = (
        db.query(Email)
        .filter(
            Email.email_id == email_id,
            Email.status   == EmailStatus.fetched,   # ← atomic guard
        )
        .update(
            {Email.status: EmailStatus.processing},
            synchronize_session=False,               # skip ORM cache re-sync
        )
    )
    db.commit()

    if updated_count == 1:
        logger.info("Claimed for processing: email_id=%s.", email_id)
        return True

    logger.warning(
        "mark_processing: email_id=%s not claimed "
        "(not found, wrong status, or race condition).",
        email_id,
    )
    return False
