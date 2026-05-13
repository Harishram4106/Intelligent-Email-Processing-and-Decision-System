"""
Gmail API Service
-----------------
Authenticates via OAuth2 and fetches unread emails.
Returns structured email data:
    email_id, thread_id, sender, subject, body, thread_context

thread_context holds up to 2 plain-text snippets (≤500 chars each) from
previous messages in the same Gmail thread, oldest-first.

Requirements:
    pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client

Setup:
    1. Go to https://console.cloud.google.com/
    2. Enable Gmail API for your project
    3. Create OAuth2 credentials (Desktop App) -> download as credentials.json
    4. Place credentials.json in the same directory as this file
"""

import os
import base64
import json
import logging
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Scopes required: read-only access to Gmail
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

# File paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CREDENTIALS_FILE = os.path.join(BASE_DIR, "credentials.json")   # OAuth2 client secret
TOKEN_FILE = os.path.join(BASE_DIR, "token.json")               # Cached user token

# Thread context settings
THREAD_CONTEXT_MAX_CHARS = 500   # Max characters kept per context message
THREAD_CONTEXT_MAX_MSGS  = 2     # How many previous messages to include

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# OAuth2 Authentication
# ---------------------------------------------------------------------------

def _authenticate() -> Credentials:
    """
    Authenticates the user via OAuth2.

    - If a valid cached token exists (token.json), it is reused.
    - If the token is expired but refreshable, it is refreshed automatically.
    - If no token exists, the OAuth2 browser flow is triggered.

    Returns:
        google.oauth2.credentials.Credentials: Authenticated credentials.

    Raises:
        FileNotFoundError: If credentials.json is missing.
    """
    if not os.path.exists(CREDENTIALS_FILE):
        raise FileNotFoundError(
            f"credentials.json not found at: {CREDENTIALS_FILE}\n"
            "Download it from Google Cloud Console → APIs & Services → Credentials."
        )

    creds: Optional[Credentials] = None

    # Load cached token if available
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        logger.info("Loaded cached token from %s", TOKEN_FILE)

    # Refresh or re-authenticate
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            logger.info("Refreshing expired token...")
            creds.refresh(Request())
        else:
            logger.info("Starting OAuth2 browser flow...")
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)

        # Persist token for future runs
        with open(TOKEN_FILE, "w") as token_file:
            token_file.write(creds.to_json())
        logger.info("Token saved to %s", TOKEN_FILE)

    return creds


# ---------------------------------------------------------------------------
# Email Parsing Helpers
# ---------------------------------------------------------------------------

def _get_header(headers: list[dict], name: str) -> str:
    """Extract a specific header value by name (case-insensitive)."""
    for header in headers:
        if header.get("name", "").lower() == name.lower():
            return header.get("value", "")
    return ""


def _decode_body(part: dict) -> str:
    """
    Recursively extract plain-text body from a message part.

    Gmail messages may be:
    - Single-part (body directly in payload)
    - Multipart (body split across parts/sub-parts)

    Args:
        part: A Gmail message payload part dict.

    Returns:
        Decoded plain-text string, or empty string if not found.
    """
    mime_type = part.get("mimeType", "")

    # Direct plain-text part
    if mime_type == "text/plain":
        data = part.get("body", {}).get("data", "")
        if data:
            return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")

    # Multipart: recurse into sub-parts
    if mime_type.startswith("multipart/"):
        for sub_part in part.get("parts", []):
            text = _decode_body(sub_part)
            if text:
                return text

    return ""


def _fetch_thread_context(
    service,
    thread_id: str,
    current_email_id: str,
    user_id: str = "me",
) -> list[str]:
    """
    Retrieve plain-text bodies of the last 1–2 messages that preceded
    the current email in the same Gmail thread.

    Strategy:
        1. Fetch the full thread (metadata only for efficiency).
        2. Collect all message IDs in chronological order.
        3. Find the position of current_email_id in that list.
        4. Take up to THREAD_CONTEXT_MAX_MSGS messages immediately before it.
        5. Fetch each one with format='full', extract plain text, truncate.

    Args:
        service:          Authenticated Gmail API service resource.
        thread_id:        Gmail thread ID of the current email.
        current_email_id: Gmail message ID of the email being processed
                          (excluded from context).
        user_id:          Gmail user ID (default 'me').

    Returns:
        List of plain-text strings (oldest first), each ≤ THREAD_CONTEXT_MAX_CHARS.
        Returns [] if thread has only one message or on any API error.
    """
    if not thread_id:
        return []

    try:
        thread = (
            service.users()
            .threads()
            .get(userId=user_id, id=thread_id, format="metadata")
            .execute()
        )
    except HttpError as e:
        logger.warning("Could not fetch thread %s: %s", thread_id, e)
        return []

    # All message IDs in the thread, chronological order (API returns oldest first)
    thread_messages = thread.get("messages", [])
    all_ids = [m["id"] for m in thread_messages]

    # Locate the current message and take up to N predecessors
    try:
        current_pos = all_ids.index(current_email_id)
    except ValueError:
        # current email not yet in thread list (edge case); return nothing
        return []

    predecessor_ids = all_ids[max(0, current_pos - THREAD_CONTEXT_MAX_MSGS):current_pos]

    if not predecessor_ids:
        return []

    context_snippets: list[str] = []
    for msg_id in predecessor_ids:
        try:
            raw = (
                service.users()
                .messages()
                .get(userId=user_id, id=msg_id, format="full")
                .execute()
            )
        except HttpError as e:
            logger.warning("Skipping thread context message %s: %s", msg_id, e)
            continue

        text = _decode_body(raw.get("payload", {})).strip()

        # Skip empty or whitespace-only messages
        if not text:
            continue

        # Truncate and mark if clipped
        if len(text) > THREAD_CONTEXT_MAX_CHARS:
            text = text[:THREAD_CONTEXT_MAX_CHARS].rstrip() + "…"

        context_snippets.append(text)

    logger.debug(
        "Thread context for email_id=%s: %d prior message(s) found.",
        current_email_id,
        len(context_snippets),
    )
    return context_snippets


def _parse_email(raw_message: dict, service=None, user_id: str = "me") -> dict:
    """
    Parse a raw Gmail API message into a clean structured dict.

    Args:
        raw_message: Full message resource from Gmail API (format='full').
        service:     Authenticated Gmail API service resource.
                     When provided, thread_context is populated by fetching
                     previous messages in the same thread.
        user_id:     Gmail user ID (default 'me').

    Returns:
        Dict with keys:
            email_id, thread_id, sender, subject, body, thread_context
    """
    payload = raw_message.get("payload", {})
    headers = payload.get("headers", [])

    email_id  = raw_message.get("id", "")
    thread_id = raw_message.get("threadId", "")
    sender    = _get_header(headers, "From")
    subject   = _get_header(headers, "Subject")
    body      = _decode_body(payload)

    # Fetch thread context only when a live service is available
    thread_context: list[str] = []
    if service and thread_id:
        thread_context = _fetch_thread_context(
            service=service,
            thread_id=thread_id,
            current_email_id=email_id,
            user_id=user_id,
        )

    return {
        "email_id":       email_id,
        "thread_id":      thread_id,
        "sender":         sender,
        "subject":        subject,
        "body":           body.strip(),
        "thread_context": thread_context,   # list[str], oldest-first, ≤500 chars each
    }


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_emails(
    max_results: int = 10,
    query: str = "is:unread",
    user_id: str = "me",
) -> list[dict]:
    """
    Fetch unread emails from Gmail and return structured data.

    Args:
        max_results (int):  Maximum number of emails to fetch. Default: 10.
        query       (str):  Gmail search query. Default: 'is:unread'.
                            Examples:
                              'is:unread'                  → all unread
                              'is:unread in:inbox'         → unread in inbox only
                              'is:unread from:boss@co.com' → unread from specific sender
        user_id     (str):  Gmail user ID. Use 'me' for authenticated user.

    Returns:
        List of dicts, each with:
        {
            "email_id":       str,        # Unique Gmail message ID
            "thread_id":      str,        # Thread/conversation ID
            "sender":         str,        # From header (name + email)
            "subject":        str,        # Email subject line
            "body":           str,        # Plain-text body content
            "thread_context": list[str],  # Up to 2 prior messages (≤500 chars each)
        }

    Raises:
        FileNotFoundError: If credentials.json is missing.
        googleapiclient.errors.HttpError: On Gmail API errors.
    """
    creds = _authenticate()
    service = build("gmail", "v1", credentials=creds)

    logger.info("Fetching emails with query: '%s' (max: %d)", query, max_results)

    # Step 1: List matching message IDs
    try:
        list_response = (
            service.users()
            .messages()
            .list(userId=user_id, q=query, maxResults=max_results)
            .execute()
        )
    except HttpError as e:
        logger.error("Failed to list messages: %s", e)
        raise

    messages_meta = list_response.get("messages", [])

    if not messages_meta:
        logger.info("No emails found matching query: '%s'", query)
        return []

    logger.info("Found %d email(s). Fetching full details...", len(messages_meta))

    # Step 2: Fetch full details for each message
    emails = []
    for meta in messages_meta:
        msg_id = meta["id"]
        try:
            raw_message = (
                service.users()
                .messages()
                .get(userId=user_id, id=msg_id, format="full")
                .execute()
            )
            parsed = _parse_email(raw_message, service=service, user_id=user_id)
            emails.append(parsed)
            logger.debug(
                "Parsed email: %s | Subject: %s | Thread context msgs: %d",
                msg_id,
                parsed["subject"],
                len(parsed["thread_context"]),
            )
        except HttpError as e:
            logger.warning("Skipping message %s due to error: %s", msg_id, e)
            continue

    logger.info("Successfully fetched %d email(s).", len(emails))
    return emails


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    results = fetch_emails(max_results=5)

    if not results:
        print("No unread emails found.")
    else:
        print(f"\nFetched {len(results)} unread email(s):\n")
        for i, email in enumerate(results, start=1):
            print(f"--- Email {i} ---")
            print(json.dumps(email, indent=2, ensure_ascii=False))
            print()
