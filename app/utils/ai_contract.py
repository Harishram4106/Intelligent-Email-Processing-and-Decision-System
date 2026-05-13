"""
AI Contract Enforcement
-----------------------
Enforces the strict input contract between the pipeline and any AI function.

The AI function MUST always receive exactly this shape:
    {
        "body":           str,       # plain-text email body (never None)
        "subject":        str,       # email subject line (never None)
        "sender":         str,       # From header (never None)
        "thread_context": list[str], # prior messages in thread (never missing)
    }

This module:
    1. Extracts and normalises the four required fields from raw_email.
    2. Validates the normalised payload before the AI call.
    3. Wraps the ai_fn call so the pipeline always passes a clean dict.

Public API:
    build_ai_payload(raw_email)             -> dict
    validate_ai_payload(payload)            -> tuple[bool, list[str]]
    call_ai_with_contract(ai_fn, raw_email) -> dict
"""

import logging
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Contract definition
# ---------------------------------------------------------------------------

# Keys the AI function is guaranteed to receive.
# Values are (expected_type, default_when_missing_or_wrong_type).
_AI_INPUT_CONTRACT: list[tuple[str, type, Any]] = [
    ("body",           str,  ""),
    ("subject",        str,  ""),
    ("sender",         str,  ""),
    ("thread_context", list, []),
]


# ---------------------------------------------------------------------------
# Step 1 — Build normalised payload
# ---------------------------------------------------------------------------

def build_ai_payload(raw_email: dict) -> dict:
    """
    Extract and normalise the four required AI input fields from a raw email dict.

    Normalisation rules:
        - Missing keys         → replaced with the field's default value.
        - Wrong type           → replaced with the field's default value.
        - str fields that are  → kept as-is (empty string is valid).
          None or non-str
        - thread_context None  → replaced with [].
        - thread_context items → non-str items are cast to str and kept.

    Args:
        raw_email: Raw email dict from gmail_fetcher.fetch_emails().
                   May contain extra keys (email_id, thread_id, etc.);
                   they are ignored here.

    Returns:
        A clean dict with exactly the four contract keys, all correctly typed.
    """
    payload: dict = {}

    for key, expected_type, default in _AI_INPUT_CONTRACT:
        raw_value = raw_email.get(key)

        if raw_value is None or not isinstance(raw_value, expected_type):
            payload[key] = default
            if raw_value is not None:
                logger.debug(
                    "build_ai_payload: field '%s' had wrong type %s → defaulting to %r",
                    key, type(raw_value).__name__, default,
                )
        else:
            payload[key] = raw_value

    # Extra normalisation for thread_context:
    # Ensure every item inside the list is a string.
    payload["thread_context"] = [
        str(item) for item in payload["thread_context"]
        if item is not None
    ]

    return payload


# ---------------------------------------------------------------------------
# Step 2 — Validate normalised payload
# ---------------------------------------------------------------------------

def validate_ai_payload(payload: dict) -> tuple[bool, list[str]]:
    """
    Confirm that the normalised payload fully satisfies the AI input contract.

    Checks:
        1. payload is a dict.
        2. All four contract keys are present.
        3. Each field has the correct type.
        4. thread_context contains only str items.

    Args:
        payload: Output of build_ai_payload().

    Returns:
        (True,  [])             — contract satisfied.
        (False, ["reason", …])  — one or more violations found.
    """
    errors: list[str] = []

    if not isinstance(payload, dict):
        return False, [f"payload must be dict, got {type(payload).__name__}"]

    for key, expected_type, _ in _AI_INPUT_CONTRACT:
        if key not in payload:
            errors.append(f"missing required key: '{key}'")
            continue
        if not isinstance(payload[key], expected_type):
            errors.append(
                f"'{key}' must be {expected_type.__name__}, "
                f"got {type(payload[key]).__name__}"
            )

    # Validate list contents for thread_context
    if isinstance(payload.get("thread_context"), list):
        bad_items = [
            i for i, v in enumerate(payload["thread_context"])
            if not isinstance(v, str)
        ]
        if bad_items:
            errors.append(
                f"'thread_context' items at indices {bad_items} are not str"
            )

    return (True, []) if not errors else (False, errors)


# ---------------------------------------------------------------------------
# Step 3 — Contracted AI call wrapper
# ---------------------------------------------------------------------------

def call_ai_with_contract(
    ai_fn:     Callable[[dict], dict],
    raw_email: dict,
) -> Optional[dict]:
    """
    Enforce the AI input contract, then call ai_fn with the clean payload.

    Flow:
        raw_email
            │
            ▼
        build_ai_payload()      ← normalise + fill defaults
            │
            ▼
        validate_ai_payload()   ← assert contract is met
            │ fail → log + return None (caller routes to manual_queue)
            │
            ▼
        ai_fn(payload)          ← guaranteed clean dict
            │
            ▼
        return ai_result dict

    Args:
        ai_fn:     The AI callable. Must accept a single dict argument
                   matching the contract shape and return a dict.
        raw_email: Raw email dict from gmail_fetcher.fetch_emails().

    Returns:
        The dict returned by ai_fn, or None if contract validation failed.
        Does NOT catch exceptions from ai_fn — let call_with_retry handle those.
    """
    # ── Build ──────────────────────────────────────────────────────────────
    payload = build_ai_payload(raw_email)

    # ── Validate ───────────────────────────────────────────────────────────
    valid, errors = validate_ai_payload(payload)
    if not valid:
        logger.error(
            "AI input contract violation for email_id=%s: %s",
            raw_email.get("email_id", "?"),
            errors,
        )
        return None

    logger.debug(
        "AI payload ready: email_id=%s | subject=%r | "
        "thread_context_msgs=%d",
        raw_email.get("email_id", "?"),
        payload["subject"],
        len(payload["thread_context"]),
    )

    # ── Call AI ────────────────────────────────────────────────────────────
    return ai_fn(payload)
