"""
Retry Utility
-------------
Provides call_with_retry(): a generic wrapper that executes any callable
with automatic retries, exponential backoff, and optional DB failure recording.

Usage (plain):
    result = call_with_retry(my_fn, arg1, kwarg=val)

Usage (with DB failure tracking):
    result = call_with_retry(
        my_fn, arg1,
        email_id="abc123",
        db=db_session,
    )
"""

import logging
import time
import traceback
from typing import Any, Callable, Optional, TypeVar

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Delay (seconds) before each successive retry: attempt 1 → 1s, 2 → 2s, 3 → 4s
_BACKOFF_SCHEDULE: tuple[float, ...] = (1.0, 2.0, 4.0)

# Exception types considered "retryable" API/network errors.
# Extend this tuple as new integrations are added.
_RETRYABLE_EXCEPTIONS: tuple[type[Exception], ...] = (
    OSError,           # network-level I/O failures
    TimeoutError,      # connection / read timeouts
    ConnectionError,   # socket-level disconnects
)

# Lazy import guard for googleapiclient — only present if installed
try:
    from googleapiclient.errors import HttpError as _GoogleHttpError
    _RETRYABLE_EXCEPTIONS = _RETRYABLE_EXCEPTIONS + (_GoogleHttpError,)
except ImportError:
    pass

# Lazy import guard for httpx — only present if installed
try:
    import httpx as _httpx
    _RETRYABLE_EXCEPTIONS = _RETRYABLE_EXCEPTIONS + (
        _httpx.TimeoutException,
        _httpx.NetworkError,
    )
except ImportError:
    pass

T = TypeVar("T")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _mark_db_failed(
    email_id: str,
    db: Session,
    error_message: str,
) -> None:
    """
    Write status=failed + error_message to the DB for the given email.

    Imports are deferred to avoid circular dependency between utils and services.

    Args:
        email_id:      Gmail message ID of the email that failed.
        db:            Active SQLAlchemy Session.
        error_message: Human-readable error detail to persist.
    """
    try:
        # Deferred import prevents circular: utils → services → models → utils
        from app.services.email_store import update_status   # noqa: PLC0415
        from app.models import EmailStatus                   # noqa: PLC0415

        updated = update_status(
            email_id = email_id,
            status   = EmailStatus.failed,
            db       = db,
            error    = error_message,
        )
        if updated:
            logger.info(
                "DB status set to 'failed' for email_id=%s.", email_id
            )
        else:
            logger.warning(
                "Could not set failed status — email_id=%s not found in DB.",
                email_id,
            )
    except Exception as db_exc:  # pragma: no cover
        # Never let a DB write failure mask the original error
        logger.error(
            "Failed to write 'failed' status to DB for email_id=%s: %s",
            email_id, db_exc,
        )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def call_with_retry(
    fn:       Callable[..., T],
    *args:    Any,
    email_id: Optional[str] = None,
    db:       Optional[Session] = None,
    max_retries: int = 3,
    backoff:  tuple[float, ...] = _BACKOFF_SCHEDULE,
    **kwargs: Any,
) -> Optional[T]:
    """
    Call ``fn(*args, **kwargs)`` with automatic retries and exponential backoff.

    Retry behaviour:
        - Retries only on exceptions in ``_RETRYABLE_EXCEPTIONS``
          (network/API errors). Non-retryable exceptions propagate immediately.
        - After each failed attempt, waits backoff[attempt] seconds before
          the next try. Default schedule: 1 s → 2 s → 4 s.
        - If all attempts are exhausted, returns None.

    DB integration (optional):
        When both ``email_id`` and ``db`` are supplied, the function writes
        status=failed + the last error message to the database after the final
        failed attempt.

    Args:
        fn:          Any callable to invoke. Must accept *args and **kwargs.
        *args:       Positional arguments forwarded to ``fn``.
        email_id:    Gmail message ID for DB failure tracking. Optional.
        db:          Active SQLAlchemy Session for DB failure tracking. Optional.
        max_retries: Total number of attempts (default 3).
                     Set to 1 to disable retries (single attempt only).
        backoff:     Tuple of wait times (seconds) between attempts.
                     Element i is used after failure on attempt i+1.
                     If shorter than max_retries-1, the last value is reused.
        **kwargs:    Keyword arguments forwarded to ``fn``.

    Returns:
        Return value of ``fn`` on success, or ``None`` after all attempts fail.

    Raises:
        Non-retryable exceptions (anything not in ``_RETRYABLE_EXCEPTIONS``)
        are re-raised immediately without retry.

    Example:
        # Plain usage
        result = call_with_retry(fetch_emails, max_results=5)

        # With DB failure tracking
        result = call_with_retry(
            call_ai_api,
            prompt,
            email_id=email.email_id,
            db=db,
        )
    """
    last_error: Optional[Exception] = None
    last_error_str: str = ""

    for attempt in range(1, max_retries + 1):
        try:
            result = fn(*args, **kwargs)
            if attempt > 1:
                logger.info(
                    "call_with_retry: '%s' succeeded on attempt %d/%d.",
                    fn.__name__, attempt, max_retries,
                )
            return result

        except _RETRYABLE_EXCEPTIONS as exc:
            last_error = exc
            last_error_str = (
                f"[{type(exc).__name__}] {exc}\n"
                f"{traceback.format_exc()}"
            )

            logger.warning(
                "call_with_retry: '%s' failed on attempt %d/%d — %s: %s",
                fn.__name__,
                attempt,
                max_retries,
                type(exc).__name__,
                exc,
            )

            if attempt < max_retries:
                # Determine sleep duration — clamp to last backoff value if
                # the schedule is shorter than the number of remaining retries
                sleep_secs = backoff[min(attempt - 1, len(backoff) - 1)]
                logger.info(
                    "Waiting %.1fs before retry %d/%d...",
                    sleep_secs, attempt + 1, max_retries,
                )
                time.sleep(sleep_secs)

        except Exception:
            # Non-retryable error — surface immediately
            logger.error(
                "call_with_retry: '%s' raised a non-retryable error — propagating.",
                fn.__name__,
            )
            raise

    # ── All attempts exhausted ─────────────────────────────────────────────
    logger.error(
        "call_with_retry: '%s' failed after %d attempt(s). Last error: %s",
        fn.__name__,
        max_retries,
        last_error,
    )

    # ── DB failure recording ───────────────────────────────────────────────
    if email_id and db:
        summary = (
            f"Failed after {max_retries} attempt(s) in '{fn.__name__}'. "
            f"Last error: {type(last_error).__name__}: {last_error}"
        )
        _mark_db_failed(
            email_id      = email_id,
            db            = db,
            error_message = summary,
        )

    return None
