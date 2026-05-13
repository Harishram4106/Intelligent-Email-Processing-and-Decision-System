"""
Gmail Sender Service
--------------------
Sends email replies via the Gmail API within an existing thread.

Key features:
    - OAuth2 authentication scoped to gmail.send (separate from read-only token)
    - Proper MIME headers (In-Reply-To, References) for thread continuity
    - Duplicate send prevention via a local JSON sent-log keyed by email_id
    - Structured return dict: { success, sent_message_id, error }

Requirements:
    pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client

Setup:
    - Same credentials.json as the fetcher (Desktop App OAuth2 client)
    - On first run a browser window opens to grant gmail.send permission
    - Token is cached in token_sender.json for subsequent runs
"""

import base64
import json
import logging
import os
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Separate scope: send-only (principle of least privilege)
SEND_SCOPES = ["https://www.googleapis.com/auth/gmail.send"]

BASE_DIR         = os.path.dirname(os.path.abspath(__file__))
CREDENTIALS_FILE = os.path.join(BASE_DIR, "credentials.json")
TOKEN_SEND_FILE  = os.path.join(BASE_DIR, "token_sender.json")  # separate from read token
SENT_LOG_FILE    = os.path.join(BASE_DIR, "sent_log.json")      # duplicate-prevention ledger

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# OAuth2 Authentication (send scope)
# ---------------------------------------------------------------------------

def _get_send_service():
    """
    Authenticate with gmail.send scope and return an authorised Gmail service.

    Uses a dedicated token file (token_sender.json) so it never interferes
    with the read-only token used by gmail_fetcher.

    Returns:
        googleapiclient.discovery.Resource: Authenticated Gmail API service.

    Raises:
        FileNotFoundError: If credentials.json is not present.
    """
    if not os.path.exists(CREDENTIALS_FILE):
        raise FileNotFoundError(
            f"credentials.json not found at: {CREDENTIALS_FILE}\n"
            "Download it from Google Cloud Console → APIs & Services → Credentials."
        )

    creds: Optional[Credentials] = None

    if os.path.exists(TOKEN_SEND_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_SEND_FILE, SEND_SCOPES)
        logger.info("Loaded cached sender token from %s", TOKEN_SEND_FILE)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            logger.info("Refreshing sender token...")
            creds.refresh(Request())
        else:
            logger.info("Starting OAuth2 browser flow for gmail.send scope...")
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SEND_SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_SEND_FILE, "w") as fh:
            fh.write(creds.to_json())
        logger.info("Sender token saved to %s", TOKEN_SEND_FILE)

    return build("gmail", "v1", credentials=creds)


# ---------------------------------------------------------------------------
# Sent-log helpers  (duplicate prevention)
# ---------------------------------------------------------------------------

def _load_sent_log() -> dict:
    """
    Load the sent log from disk.

    Structure:
        {
            "<email_id>": {
                "sent_at":         "2026-04-28T08:00:00+00:00",
                "sent_message_id": "<Gmail message ID of the reply>"
            },
            ...
        }

    Returns:
        Dict (empty if the file does not exist or is corrupt).
    """
    if not os.path.exists(SENT_LOG_FILE):
        return {}
    try:
        with open(SENT_LOG_FILE, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Could not read sent log (%s). Treating as empty.", exc)
        return {}


def _record_sent(email_id: str, sent_message_id: str) -> None:
    """
    Append a successful send to the sent log.

    Args:
        email_id:        Original email being replied to (dedup key).
        sent_message_id: Gmail message ID returned after sending.
    """
    log = _load_sent_log()
    log[email_id] = {
        "sent_at":         datetime.now(timezone.utc).isoformat(),
        "sent_message_id": sent_message_id,
    }
    with open(SENT_LOG_FILE, "w", encoding="utf-8") as fh:
        json.dump(log, fh, indent=2)
    logger.info("Recorded send for email_id=%s in sent log.", email_id)


def _already_sent(email_id: str) -> bool:
    """Return True if a reply for this email_id was already sent."""
    return email_id in _load_sent_log()


# ---------------------------------------------------------------------------
# MIME construction
# ---------------------------------------------------------------------------

def _build_reply_message(
    to_email:        str,
    subject:         str,
    body:            str,
    thread_id:       str,
    in_reply_to_msg: Optional[str] = None,
) -> dict:
    """
    Build a Gmail API message resource for a threaded reply.

    Threading requires two things:
        1. The ``threadId`` field on the API request body.
        2. ``In-Reply-To`` / ``References`` MIME headers set to the
           Message-ID of the email being replied to.
           Without these, most mail clients will show the reply as a
           separate conversation even if threadId is correct.

    Args:
        to_email:        Recipient email address.
        subject:         Email subject (prefix with "Re: " if not already set).
        body:            Plain-text reply body.
        thread_id:       Gmail thread ID — keeps reply in the same conversation.
        in_reply_to_msg: RFC 2822 Message-ID of the original message
                         (e.g. "<CABc123@mail.gmail.com>"). Optional but
                         strongly recommended for proper client threading.

    Returns:
        Dict with 'raw' (base64url-encoded MIME) and 'threadId' keys,
        ready to pass to messages.send().
    """
    mime = MIMEMultipart("alternative")

    # Ensure subject carries "Re:" prefix for convention
    if not subject.lower().startswith("re:"):
        subject = f"Re: {subject}"

    mime["To"]      = to_email
    mime["Subject"] = subject

    # Threading headers
    if in_reply_to_msg:
        mime["In-Reply-To"] = in_reply_to_msg
        mime["References"]  = in_reply_to_msg  # RFC 2822 thread chain

    mime.attach(MIMEText(body, "plain", "utf-8"))

    raw_bytes = base64.urlsafe_b64encode(mime.as_bytes()).decode("utf-8")

    return {
        "raw":      raw_bytes,
        "threadId": thread_id,
    }


# ---------------------------------------------------------------------------
# Thread metadata helper
# ---------------------------------------------------------------------------

def _get_latest_message_id_header(service, thread_id: str, user_id: str = "me") -> Optional[str]:
    """
    Retrieve the RFC 2822 Message-ID header of the most recent message in a thread.

    This is used to populate ``In-Reply-To`` so mail clients render the
    reply correctly inside the conversation view.

    Args:
        service:   Authenticated Gmail API service.
        thread_id: Gmail thread ID to inspect.
        user_id:   Gmail user ID (default 'me').

    Returns:
        Message-ID string (e.g. '<CABc123@mail.gmail.com>') or None if not found.
    """
    try:
        thread = (
            service.users()
            .threads()
            .get(userId=user_id, id=thread_id, format="metadata")
            .execute()
        )
    except HttpError as exc:
        logger.warning("Could not fetch thread %s for Message-ID: %s", thread_id, exc)
        return None

    messages = thread.get("messages", [])
    if not messages:
        return None

    # Last message in the thread (API returns chronological order)
    last_msg = messages[-1]
    headers  = last_msg.get("payload", {}).get("headers", [])

    for header in headers:
        if header.get("name", "").lower() == "message-id":
            return header.get("value")

    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def send_email_reply(
    to_email:  str,
    subject:   str,
    body:      str,
    thread_id: str,
    email_id:  str,
    user_id:   str = "me",
) -> dict:
    """
    Send a plain-text reply within an existing Gmail thread.

    Duplicate prevention:
        Before sending, the function checks sent_log.json for the given
        email_id. If an entry exists, sending is skipped and the original
        sent_message_id is returned so the caller can update DB state
        idempotently.

    Args:
        to_email:  Recipient's email address.
        subject:   Subject line (automatically prefixed with "Re: " if needed).
        body:      Plain-text reply body.
        thread_id: Gmail thread ID — reply is appended to this conversation.
        email_id:  Original email's Gmail message ID. Used as the dedup key
                   in sent_log.json; also sets In-Reply-To for threading.
        user_id:   Gmail user ID (default 'me' for authenticated account).

    Returns:
        {
            "success":          bool,
            "sent_message_id":  str | None,   # Gmail ID of the sent reply
            "already_sent":     bool,          # True if skipped due to dedup
            "error":            str | None,    # Error message on failure
        }
    """
    # ── Validate inputs ────────────────────────────────────────────────────
    if not all([to_email, subject, body, thread_id, email_id]):
        return {
            "success":         False,
            "sent_message_id": None,
            "already_sent":    False,
            "error":           "All of to_email, subject, body, thread_id, email_id are required.",
        }

    # ── Duplicate check ────────────────────────────────────────────────────
    if _already_sent(email_id):
        log      = _load_sent_log()
        prev_id  = log[email_id]["sent_message_id"]
        prev_at  = log[email_id]["sent_at"]
        logger.warning(
            "Duplicate send blocked: email_id=%s was already replied to at %s "
            "(sent_message_id=%s).",
            email_id, prev_at, prev_id,
        )
        return {
            "success":         True,    # semantically succeeded (reply exists)
            "sent_message_id": prev_id,
            "already_sent":    True,
            "error":           None,
        }

    # ── Authenticate and build service ────────────────────────────────────
    try:
        service = _get_send_service()
    except FileNotFoundError as exc:
        return {
            "success":         False,
            "sent_message_id": None,
            "already_sent":    False,
            "error":           str(exc),
        }

    # ── Resolve In-Reply-To header from thread ────────────────────────────
    # Try to get the RFC 2822 Message-ID of the latest message in the thread.
    # Falls back to None gracefully — threading still works via threadId.
    in_reply_to = _get_latest_message_id_header(service, thread_id, user_id)
    logger.debug("In-Reply-To resolved: %s", in_reply_to)

    # ── Build MIME message ────────────────────────────────────────────────
    message_body = _build_reply_message(
        to_email        = to_email,
        subject         = subject,
        body            = body,
        thread_id       = thread_id,
        in_reply_to_msg = in_reply_to,
    )

    # ── Send ──────────────────────────────────────────────────────────────
    try:
        sent = (
            service.users()
            .messages()
            .send(userId=user_id, body=message_body)
            .execute()
        )
    except HttpError as exc:
        logger.error("Failed to send reply for email_id=%s: %s", email_id, exc)
        return {
            "success":         False,
            "sent_message_id": None,
            "already_sent":    False,
            "error":           f"Gmail API error: {exc}",
        }

    sent_message_id = sent.get("id", "")

    # ── Record in sent log (prevents future duplicates) ───────────────────
    _record_sent(email_id=email_id, sent_message_id=sent_message_id)

    logger.info(
        "Reply sent: email_id=%s → sent_message_id=%s (thread=%s).",
        email_id, sent_message_id, thread_id,
    )

    return {
        "success":         True,
        "sent_message_id": sent_message_id,
        "already_sent":    False,
        "error":           None,
    }


# ---------------------------------------------------------------------------
# CLI smoke-test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    # Quick manual test — fill these in before running
    result = send_email_reply(
        to_email  = "recipient@example.com",
        subject   = "Test reply",
        body      = "This is a test reply from the Gmail sender service.",
        thread_id = "<PASTE_THREAD_ID>",
        email_id  = "<PASTE_EMAIL_ID>",
    )

    print(json.dumps(result, indent=2))
    sys.exit(0 if result["success"] else 1)
