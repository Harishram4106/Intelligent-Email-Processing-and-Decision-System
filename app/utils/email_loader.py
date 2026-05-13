"""
Email Loader
------------
Unified email source abstraction for the pipeline.

Provides load_emails() which switches between:
    - Gmail API  (live mode, default)
    - Local JSON file (mock/fallback mode, use_mock_data=True)

Public API:
    load_emails(
        max_emails:    int  = 10,
        gmail_query:   str  = "is:unread",
        use_mock_data: bool = False,
        mock_file:     str  = "mock_emails.json",
    ) -> list[dict]
"""

import json
import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Required keys every email dict must contain (regardless of source)
_REQUIRED_EMAIL_KEYS: tuple[str, ...] = (
    "email_id",
    "thread_id",
    "sender",
    "subject",
    "body",
    "thread_context",
)

# Default mock file location (same directory as this file, or override via arg)
_DEFAULT_MOCK_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..",          # app/
    "..",          # project root
    "mock_emails.json",
)


# ---------------------------------------------------------------------------
# Internal: Gmail source
# ---------------------------------------------------------------------------

def _load_from_gmail(max_emails: int, gmail_query: str) -> Optional[list[dict]]:
    """
    Attempt to fetch emails from the Gmail API.

    Returns:
        List of email dicts on success.
        None if the Gmail API is unavailable (auth error, network failure, etc.).
        An empty list [] if the API is reachable but no emails match the query.
    """
    try:
        from gmail_service.gmail_fetcher import fetch_emails  # noqa: PLC0415
        from app.utils.retry import call_with_retry           # noqa: PLC0415

        result = call_with_retry(
            fetch_emails,
            max_results = max_emails,
            query       = gmail_query,
        )
        # call_with_retry returns None on total failure
        if result is None:
            logger.warning(
                "Gmail API: fetch_emails returned None after retries "
                "(API may be unavailable)."
            )
            return None

        logger.info("Gmail API: fetched %d email(s).", len(result))
        return result

    except FileNotFoundError as exc:
        # credentials.json missing — treat as unavailable, not a crash
        logger.warning("Gmail API unavailable: %s", exc)
        return None

    except Exception as exc:
        logger.warning(
            "Gmail API unavailable (unexpected error): %s: %s",
            type(exc).__name__, exc,
        )
        return None


# ---------------------------------------------------------------------------
# Internal: Mock/local JSON source
# ---------------------------------------------------------------------------

def _validate_mock_record(record: object, index: int) -> Optional[str]:
    """
    Validate a single record from the mock JSON file.

    Returns:
        None  — record is valid.
        str   — human-readable error description.
    """
    if not isinstance(record, dict):
        return f"record[{index}] is {type(record).__name__}, expected dict"

    missing = [k for k in _REQUIRED_EMAIL_KEYS if k not in record]
    if missing:
        return f"record[{index}] missing keys: {missing}"

    if not isinstance(record.get("thread_context"), list):
        return (
            f"record[{index}]['thread_context'] must be list, "
            f"got {type(record.get('thread_context')).__name__}"
        )

    return None


def _normalise_mock_record(record: dict) -> dict:
    """
    Ensure all required fields exist and have correct types.
    Fills defaults for any missing/wrong-typed optional fields.
    """
    return {
        "email_id":       str(record.get("email_id", "") or ""),
        "thread_id":      str(record.get("thread_id", "") or ""),
        "sender":         str(record.get("sender",   "") or ""),
        "subject":        str(record.get("subject",  "") or ""),
        "body":           str(record.get("body",     "") or ""),
        "thread_context": [
            str(item) for item in record.get("thread_context", [])
            if item is not None
        ],
    }


def _load_from_mock_file(mock_file: str) -> list[dict]:
    """
    Load emails from a local JSON file.

    File must contain a JSON array of email objects matching the schema:
    [
      {
        "email_id":       "...",
        "thread_id":      "...",
        "sender":         "...",
        "subject":        "...",
        "body":           "...",
        "thread_context": []
      },
      ...
    ]

    Args:
        mock_file: Absolute or relative path to the JSON file.

    Returns:
        List of normalised email dicts (invalid records are skipped with a warning).
        Returns [] if the file is missing, empty, or entirely malformed.
    """
    resolved = os.path.abspath(mock_file)

    # ── File existence ────────────────────────────────────────────────────
    if not os.path.exists(resolved):
        logger.error(
            "Mock file not found: %s\n"
            "Create the file with at least one email record to use fallback mode.",
            resolved,
        )
        return []

    # ── Parse JSON ────────────────────────────────────────────────────────
    try:
        with open(resolved, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except json.JSONDecodeError as exc:
        logger.error("Mock file contains invalid JSON: %s | error: %s", resolved, exc)
        return []
    except OSError as exc:
        logger.error("Could not read mock file: %s | error: %s", resolved, exc)
        return []

    # ── Top-level must be a list ───────────────────────────────────────────
    if not isinstance(raw, list):
        logger.error(
            "Mock file must contain a JSON array at the top level, "
            "got %s: %s", type(raw).__name__, resolved,
        )
        return []

    if len(raw) == 0:
        logger.warning("Mock file is empty (no records): %s", resolved)
        return []

    # ── Validate and normalise each record ────────────────────────────────
    emails: list[dict] = []
    for i, record in enumerate(raw):
        err = _validate_mock_record(record, i)
        if err:
            logger.warning("Skipping invalid mock record: %s", err)
            continue
        emails.append(_normalise_mock_record(record))

    logger.info(
        "Mock file: loaded %d/%d valid email(s) from %s",
        len(emails), len(raw), resolved,
    )
    return emails


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def load_emails(
    max_emails:    int  = 10,
    gmail_query:   str  = "is:unread",
    use_mock_data: bool = False,
    mock_file:     str  = _DEFAULT_MOCK_FILE,
) -> list[dict]:
    """
    Load emails from Gmail API or a local JSON mock file.

    Source selection:
        use_mock_data=False (default)
            → Fetch from Gmail API via gmail_fetcher.fetch_emails().
            → If the API is unavailable (auth failure, network error,
              missing credentials), automatically falls back to mock_file
              and logs a WARNING.

        use_mock_data=True  (explicit fallback / testing mode)
            → Load directly from mock_file, skip Gmail entirely.

    Args:
        max_emails:    Maximum emails to fetch (Gmail only; mock returns all).
        gmail_query:   Gmail search filter (Gmail only). Default: 'is:unread'.
        use_mock_data: If True, skip Gmail and load from mock_file.
        mock_file:     Path to the local JSON fallback file.
                       Defaults to <project_root>/mock_emails.json.

    Returns:
        List of email dicts, each containing:
            email_id, thread_id, sender, subject, body, thread_context.
        Returns [] if both sources fail.
    """
    if use_mock_data:
        # Explicit mock mode — no Gmail attempt
        logger.info(
            "Email loader: MOCK MODE (use_mock_data=True) — "
            "loading from %s", os.path.abspath(mock_file),
        )
        return _load_from_mock_file(mock_file)

    # ── Live mode: try Gmail first ─────────────────────────────────────────
    logger.info(
        "Email loader: LIVE MODE — fetching from Gmail API "
        "(query=%r, max=%d).", gmail_query, max_emails,
    )
    gmail_result = _load_from_gmail(max_emails, gmail_query)

    if gmail_result is not None:
        # None = API unavailable; [] = reachable but no emails (not a fallback case)
        return gmail_result

    # ── Auto-fallback: Gmail unavailable ──────────────────────────────────
    logger.warning(
        "Email loader: Gmail API unavailable — "
        "falling back to mock file: %s", os.path.abspath(mock_file),
    )
    return _load_from_mock_file(mock_file)
