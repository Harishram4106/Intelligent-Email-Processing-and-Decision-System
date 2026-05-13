"""
Validators
----------
Validates the structure/types of AI output and enforces
category-specific required entity field rules.

Public API:
    validate_ai_output(ai_result)             -> bool
    validate_ai_output_strict(ai_result)      -> tuple[bool, list[str]]
    check_required_fields(category, entities) -> bool
    validate_reply(reply_body)                -> bool
"""

import logging
import re
from typing import Union

logger = logging.getLogger(__name__)

EXPECTED_ENTITIES_KEYS = {
    "product_name", "quantity",
    "invoice_id", "amount"
}

# ---------------------------------------------------------------------------
# Required schema definition
# ---------------------------------------------------------------------------

# Each entry: (key_name, expected_type_or_types)
_REQUIRED_FIELDS: list[tuple[str, Union[type, tuple]]] = [
    ("category",     str),
    ("routing_type", str),
    ("confidence",   float),
    ("entities",     dict),
    ("reply_body",   (str, type(None))),  # may be None when no reply was generated
]

_CONFIDENCE_MIN: float = 0.0
_CONFIDENCE_MAX: float = 1.0

ALLOWED_ROUTING_TYPES = {
    "product_query",
    "invoice_request",
    "payment_request",
    "general_reply",
    "manual_review",
}

# ---------------------------------------------------------------------------
# Internal checkers
# ---------------------------------------------------------------------------

def _check_is_dict(ai_result: object) -> str | None:
    """Return error string if ai_result is not a dict, else None."""
    if not isinstance(ai_result, dict):
        return f"ai_result must be dict, got {type(ai_result).__name__}"
    return None


def _check_required_keys(ai_result: dict) -> list[str]:
    """Return list of missing key names."""
    required_keys = {field for field, _ in _REQUIRED_FIELDS}
    missing = required_keys - ai_result.keys()
    return [f"missing key: '{k}'" for k in sorted(missing)]


def _check_field_types(ai_result: dict) -> list[str]:
    """Return list of type-mismatch error strings for present keys."""
    errors = []
    for key, expected_type in _REQUIRED_FIELDS:
        if key not in ai_result:
            continue  # already caught by _check_required_keys
        value = ai_result[key]
        if not isinstance(value, expected_type):
            expected_name = (
                " | ".join(t.__name__ for t in expected_type)
                if isinstance(expected_type, tuple)
                else expected_type.__name__
            )
            errors.append(
                f"'{key}' must be {expected_name}, "
                f"got {type(value).__name__} ({value!r})"
            )
    return errors


def _check_confidence_range(ai_result: dict) -> str | None:
    """Return error string if confidence is out of [0.0, 1.0] range, else None."""
    confidence = ai_result.get("confidence")
    if not isinstance(confidence, float):
        return None  # type error already captured by _check_field_types
    if not (_CONFIDENCE_MIN <= confidence <= _CONFIDENCE_MAX):
        return (
            f"'confidence' must be between {_CONFIDENCE_MIN} and {_CONFIDENCE_MAX}, "
            f"got {confidence}"
        )
    return None


def _check_category_non_empty(ai_result: dict) -> str | None:
    """Return error string if category is an empty or whitespace-only string."""
    category = ai_result.get("category")
    if not isinstance(category, str):
        return None  # type error already captured
    if not category.strip():
        return "'category' must be a non-empty string"
    return None


def _check_routing_type_valid(ai_result: dict) -> str | None:
    """Return error string if routing_type is not in the allowed set."""
    routing_type = ai_result.get("routing_type")
    if not isinstance(routing_type, str):
        return None  # type error already captured
    if routing_type not in ALLOWED_ROUTING_TYPES:
        return f"'routing_type' must be one of {sorted(list(ALLOWED_ROUTING_TYPES))}, got {routing_type!r}"
    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def validate_ai_output(ai_result: object) -> bool:
    """
    Validate the dict returned by the AI module.

    Checks performed (in order):
        1. ai_result is a dict
        2. All required keys are present:
               category, confidence, entities, reply_body
        3. Each field has the correct type:
               category   → str
               confidence → float
               entities   → dict
               reply_body → str | None
        4. confidence is within [0.0, 1.0]
        5. category is non-empty / not whitespace-only

    Args:
        ai_result: The raw return value from process_with_ai().

    Returns:
        True  — all checks pass; safe to use in the pipeline.
        False — one or more checks failed; route to manual_queue or discard.

    Note:
        This function only validates structure and types. It does NOT
        validate the semantic content of the reply or the correctness
        of extracted entities — that is the pipeline's responsibility.
    """
    valid, _ = validate_ai_output_strict(ai_result)
    return valid


def validate_ai_output_strict(ai_result: object) -> tuple[bool, list[str]]:
    """
    Same validation as validate_ai_output(), but returns every failure reason.

    Useful for logging, debugging, and unit tests.

    Args:
        ai_result: The raw return value from process_with_ai().

    Returns:
        (True,  [])             — all checks passed.
        (False, ["reason", …])  — list of human-readable failure descriptions.
    """
    errors: list[str] = []

    # ── Check 1: must be a dict ───────────────────────────────────────────
    err = _check_is_dict(ai_result)
    if err:
        # Cannot run any further checks on a non-dict
        errors.append(err)
        logger.warning("validate_ai_output failed: %s", err)
        return False, errors

    ai_result: dict  # type narrowed

    # ── Check 2: required keys present ───────────────────────────────────
    errors.extend(_check_required_keys(ai_result))

    # ── Check 3: field types ──────────────────────────────────────────────
    errors.extend(_check_field_types(ai_result))

    # ── Check 4: confidence range (only if type is correct) ──────────────
    err = _check_confidence_range(ai_result)
    if err:
        errors.append(err)

    # ── Check 5: category non-empty (only if type is correct) ────────────
    err = _check_category_non_empty(ai_result)
    if err:
        errors.append(err)

    # ── Check 5.5: routing_type valid (only if type is correct) ──────────
    err = _check_routing_type_valid(ai_result)
    if err:
        errors.append(err)

    # ── Check 6: entities internal keys ──────────────────────────────────
    entities = ai_result.get("entities")
    if isinstance(entities, dict):
        found_keys = set(entities.keys())
        missing = EXPECTED_ENTITIES_KEYS - found_keys
        extra = found_keys - EXPECTED_ENTITIES_KEYS
        
        if missing:
            errors.append(f"entities missing keys: {sorted(list(missing))}")
        if extra:
            errors.append(f"entities has unknown keys: {sorted(list(extra))}")

    if errors:
        for e in errors:
            logger.warning("validate_ai_output failed: %s", e)
        return False, errors

    return True, []


# ---------------------------------------------------------------------------
# Category-level required field rules
# ---------------------------------------------------------------------------

# Rule types:
#   "ALL"  — every listed key must be present and non-empty
#   "ANY"  — at least one listed key must be present and non-empty
#   None   — no required fields; always passes

_CATEGORY_RULES: dict[str, tuple[str, list[str]] | None] = {
    "product requirement": ("ALL", ["product_name"]),
    "invoice request":     ("ALL", ["invoice_id"]),
    "payment request":     None,
    "general inquiry":     None,
}


def _entity_present(entities: dict, key: str) -> bool:
    """Return True if key exists in entities and its value is non-empty."""
    value = entities.get(key)
    if value is None:
        return False
    return bool(str(value).strip())


def check_required_fields(category: str, entities: dict) -> bool:
    """
    Verify that entities contains the fields required for the given category.

    Rules (deterministic, no AI calls):
        Order Status        → ALL of: [order_id]
        Payment / Invoice   → ANY of: [invoice_id, amount]
        Delivery Delay      → no required fields → always True
        Complaint           → no required fields → always True
        Product/Price Query → no required fields → always True
        Unknown category    → no required fields → always True

    Args:
        category: Category string as returned by the AI module.
                  Matched case-insensitively and stripped of whitespace.
        entities: Dict of entities extracted by the AI module.
                  Missing keys and empty-string values are both treated
                  as absent — safe against KeyError.

    Returns:
        True  — all required fields are present (or none are required).
        False — one or more required fields are absent or empty.
    """
    # Defensive: handle non-string category gracefully
    if not isinstance(category, str):
        return True  # type error caught earlier by validate_ai_output

    # Defensive: handle non-dict entities gracefully
    if not isinstance(entities, dict):
        return False

    normalised = category.strip().lower()
    rule = _CATEGORY_RULES.get(normalised)  # None if unknown category

    # No rule → no required fields
    if rule is None:
        return True

    mode, fields = rule

    if mode == "ALL":
        # Every listed field must be present and non-empty
        return all(_entity_present(entities, f) for f in fields)

    if mode == "ANY":
        # At least one listed field must be present and non-empty
        return any(_entity_present(entities, f) for f in fields)

    # Unrecognised mode — fail safe
    return False


# ---------------------------------------------------------------------------
# Reply body validator
# ---------------------------------------------------------------------------

# Regex: matches any [...] or <...> placeholder token.
# Examples caught: [ORDER_ID], [Name], [DATE], <CUSTOMER>, <amount>
_PLACEHOLDER_RE = re.compile(r"\[[^\]]+\]|<[^>]+>")

_REPLY_MIN_CHARS: int = 10


def validate_reply(reply_body: object) -> bool:
    """
    Validate that a generated reply body is safe to send.

    Rules applied in order (all must pass):
        1. Not None
        2. Is a str (not bytes, int, list, etc.)
        3. Stripped length >= 10 characters
        4. Contains no unresolved placeholder tokens:
               bracket style  →  [ORDER_ID], [NAME], [DATE], [X]
               angle style    →  <CUSTOMER>, <amount>, <any>

    Args:
        reply_body: The reply text produced by the AI module.
                    Deliberately typed as `object` so non-str values
                    are rejected explicitly rather than raising TypeError.

    Returns:
        True  — reply is valid and safe to send.
        False — any rule failed; must not send, route to manual_queue.
    """
    # Rule 1: not None
    if reply_body is None:
        logger.debug("validate_reply failed: reply_body is None")
        return False

    # Rule 2: must be a string
    if not isinstance(reply_body, str):
        logger.debug(
            "validate_reply failed: expected str, got %s",
            type(reply_body).__name__,
        )
        return False

    stripped = reply_body.strip()

    # Rule 3: minimum length (after stripping whitespace)
    if len(stripped) < _REPLY_MIN_CHARS:
        logger.debug(
            "validate_reply failed: length %d < minimum %d",
            len(stripped), _REPLY_MIN_CHARS,
        )
        return False

    # Rule 4: no unresolved placeholders
    match = _PLACEHOLDER_RE.search(stripped)
    if match:
        logger.debug(
            "validate_reply failed: placeholder detected %r",
            match.group(),
        )
        return False

    return True


# ---------------------------------------------------------------------------
# validate_reply examples
# ---------------------------------------------------------------------------

# ── Valid replies ────────────────────────────────────────────────────────────
VALID_REPLIES = [
    # 1. Typical auto-reply — complete, no placeholders
    "Thank you for contacting us. Your order has been shipped and will arrive within 3 business days.",

    # 2. Short but meets minimum length, no tokens
    "We have received your complaint and will respond within 24 hours.",

    # 3. Multi-line reply — still valid
    "Hi,\n\nWe have reviewed your invoice and the payment has been processed.\n\nBest regards,\nSupport Team",
]

# ── Invalid replies ──────────────────────────────────────────────────────────
INVALID_REPLIES = [
    # 1. None — explicitly rejected
    None,

    # 2. Too short — only 5 chars after stripping
    "Hello",

    # 3. Contains bracket-style placeholder — LLM forgot to fill in ORDER_ID
    "Your order [ORDER_ID] has been confirmed and will be shipped soon.",
]

VALID_AI_OUTPUT = {
    "category":   "invoice",
    "confidence": 0.93,
    "entities":   {
        "amount":   "$500",
        "due_date": "2026-05-01",
    },
    "reply_body": "Thank you for sending the invoice. We will process it by the due date.",
}

INVALID_AI_OUTPUTS = [
    # 1. Wrong top-level type
    ["invoice", 0.93, {}, "Thanks"],

    # 2. Missing required keys
    {
        "category":   "support",
        "confidence": 0.85,
        # entities and reply_body are missing
    },

    # 3. Confidence out of range
    {
        "category":   "invoice",
        "confidence": 1.5,          # must be <= 1.0
        "entities":   {},
        "reply_body": "Thanks.",
    },

    # 4. Wrong type for confidence (int instead of float)
    {
        "category":   "invoice",
        "confidence": 1,            # int, not float
        "entities":   {},
        "reply_body": "Thanks.",
    },

    # 5. entities is a list, not a dict
    {
        "category":   "support",
        "confidence": 0.77,
        "entities":   ["item1", "item2"],
        "reply_body": "Thanks.",
    },

    # 6. category is empty string
    {
        "category":   "   ",        # whitespace only
        "confidence": 0.90,
        "entities":   {},
        "reply_body": "Thanks.",
    },
]


# ---------------------------------------------------------------------------
# CLI smoke-test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import json

    print("=== VALID INPUT ===")
    ok, reasons = validate_ai_output_strict(VALID_AI_OUTPUT)
    print(f"  Result : {'PASS' if ok else 'FAIL'}")
    print(f"  Errors : {reasons}\n")

    print("=== INVALID INPUTS ===")
    for i, bad in enumerate(INVALID_AI_OUTPUTS, start=1):
        ok, reasons = validate_ai_output_strict(bad)
        print(f"  [{i}] Result : {'PASS' if ok else 'FAIL'}")
        print(f"       Errors : {reasons}")
