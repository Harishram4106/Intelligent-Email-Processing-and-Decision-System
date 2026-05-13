"""
Email SQLAlchemy Model
----------------------
Defines the `emails` table schema for SQLite via SQLAlchemy ORM.
"""

import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    Float,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.types import JSON

from app.db.database import Base


# ---------------------------------------------------------------------------
# Status Enum
# ---------------------------------------------------------------------------

class EmailStatus(str, enum.Enum):
    """Lifecycle states of a processed email."""
    fetched       = "fetched"        # Raw email pulled from Gmail, not yet processed
    processing    = "processing"     # AI classification / entity extraction in progress
    sending       = "sending"        # AI finished, auto-reply send in progress
    auto_sent     = "auto_sent"      # Auto-reply sent successfully
    manual_queue  = "manual_queue"   # Flagged for human review
    failed        = "failed"         # Processing or sending encountered an error


# ---------------------------------------------------------------------------
# Decision Reason Enum
# ---------------------------------------------------------------------------

class DecisionReason(str, enum.Enum):
    """
    Canonical set of values for Email.decision_reason.

    Every pipeline path MUST assign one of these values.
    Free-text reasons are not permitted.

    Values:
        auto_sent         — all checks passed; auto-reply sent successfully.
        low_confidence    — AI confidence below threshold (< 0.80).
        missing_fields    — required entities absent for this category.
        category_others   — category is "Others"; cannot auto-handle.
        invalid_json      — AI output failed structural/type validation.
        invalid_reply     — reply_body is empty, too short, or contains placeholders.
        api_failure       — AI call or Gmail send exhausted all retries.
    """
    auto_sent       = "auto_sent"
    low_confidence  = "low_confidence"
    missing_fields  = "missing_fields"
    category_others = "category_others"
    invalid_json    = "invalid_json"
    invalid_reply   = "invalid_reply"
    api_failure     = "api_failure"




# ---------------------------------------------------------------------------
# Email Model
# ---------------------------------------------------------------------------

class Email(Base):
    """
    ORM model for the `emails` table.

    Stores raw email data fetched from Gmail alongside the results of
    AI classification, entity extraction, and action decisions.
    """

    __tablename__ = "emails"

    # ------------------------------------------------------------------
    # Primary Key
    # ------------------------------------------------------------------
    id = Column(
        Integer,
        primary_key=True,
        index=True,
        autoincrement=True,
        comment="Internal auto-incremented primary key",
    )

    # ------------------------------------------------------------------
    # Gmail identifiers
    # ------------------------------------------------------------------
    email_id = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True,
        comment="Unique Gmail message ID (prevents duplicate ingestion)",
    )
    thread_id = Column(
        String(255),
        nullable=True,
        comment="Gmail thread/conversation ID",
    )

    # ------------------------------------------------------------------
    # Email content
    # ------------------------------------------------------------------
    sender = Column(
        String(500),
        nullable=True,
        comment="From header value, e.g. 'John Doe <john@example.com>'",
    )
    subject = Column(
        String(1000),
        nullable=True,
        comment="Email subject line",
    )
    body = Column(
        Text,
        nullable=True,
        comment="Plain-text body extracted from the email",
    )

    # ------------------------------------------------------------------
    # AI classification results
    # ------------------------------------------------------------------
    category = Column(
        String(100),
        nullable=True,
        comment="AI-assigned category, e.g. 'Order Status', 'Payment / Invoice'",
    )
    routing_type = Column(
        String(50),
        nullable=True,
        comment="AI routing decision: db_query | invoice_request | payment_transaction | general_reply | manual_review",
    )
    confidence = Column(
        Float,               # Stored as float for numerical analysis
        nullable=True,       # e.g. 0.92
        comment="Model confidence score for the assigned category (0.0 – 1.0)",
    )
    entities = Column(
        JSON,
        nullable=True,
        comment="Structured entities extracted by NLP, e.g. {\"amount\": \"$500\", \"due_date\": \"2026-05-01\"}",
    )
    ai_raw_output = Column(
        Text,
        nullable=True,
        comment="Raw JSON output from AI module",
    )

    # ------------------------------------------------------------------
    # Pipeline state
    # ------------------------------------------------------------------
    status = Column(
        Enum(EmailStatus),
        nullable=False,
        default=EmailStatus.fetched,
        comment="Current lifecycle status of this email record",
    )
    decision_reason = Column(
        Text,
        nullable=True,
        comment="Human-readable explanation of the auto/manual routing decision",
    )
    error_message = Column(
        Text,
        nullable=True,
        comment="Error detail if status='failed'",
    )

    # ------------------------------------------------------------------
    # Timestamps
    # ------------------------------------------------------------------
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        comment="UTC timestamp when this record was first inserted",
    )
    processed_at = Column(
        DateTime(timezone=True),
        nullable=True,
        comment="UTC timestamp when processing began",
    )
    decision_at = Column(
        DateTime(timezone=True),
        nullable=True,
        comment="UTC timestamp when routing decision was made",
    )
    sent_at = Column(
        DateTime(timezone=True),
        nullable=True,
        comment="UTC timestamp when reply was successfully sent",
    )

    # ------------------------------------------------------------------
    # Table-level constraints
    # ------------------------------------------------------------------
    __table_args__ = (
        UniqueConstraint("email_id", name="uq_emails_email_id"),
    )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def to_dict(self) -> dict:
        """Serialize the model to a plain dict (JSON-safe)."""
        return {
            "id":              self.id,
            "email_id":        self.email_id,
            "thread_id":       self.thread_id,
            "sender":          self.sender,
            "subject":         self.subject,
            "body":            self.body,
            "category":        self.category,
            "routing_type":    self.routing_type or "manual_review",
            "confidence":      self.confidence,
            "entities":        self.entities,
            "status":          self.status.value if self.status else None,
            "decision_reason": self.decision_reason,
            "error_message":   self.error_message,
            "created_at":      self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return (
            f"<Email id={self.id} email_id={self.email_id!r} "
            f"status={self.status!r} subject={self.subject!r}>"
        )
