import json
import os
import time
import re
import logging
from typing import Any, Dict, List, Optional

from app.config import AI_TIMEOUT, MODEL_NAME, PROMPT_VERSION
from app.services.claude_client import client
from app.utils.validators import (
    validate_ai_output_strict,
    check_required_fields,
    validate_reply,
)


logger = logging.getLogger(__name__)

EXPECTED_TOP_LEVEL_KEYS = {"category", "routing_type", "confidence", "entities", "reply_body"}
EXPECTED_ENTITIES_KEYS = {
    "product_name", "quantity",
    "invoice_id", "amount"
}

# ---------- MODEL META ----------

MODEL_VERSION = MODEL_NAME

# Circuit breaker now uses Redis

# PROMPT VERSION: v1.0
# LAST UPDATED: 2026-04-28
# DESCRIPTION:
# - Optimized via ai_tuning loop
# - Enforces strict JSON output
# - Includes entity extraction + reply rules

FINAL_PROMPT_TEMPLATE = """
You are an email classification AI for a supplier management system.

Analyze this email and return ONLY a valid JSON object. No text before or after. No markdown. No explanation.

Email Subject: {subject}
Email Body: {body}
Sender: {sender}

STRICT CLASSIFICATION RULES:
- If email mentions: payment, transfer, refund, credited, debited, transaction, wire → routing_type = "payment_request"
- If email asks: how many, quantity, requirement, stock, units, inventory → routing_type = "product_query"
- If email mentions: invoice, INV-, send invoice, billing → routing_type = "invoice_request"
- All other emails → routing_type = "general_reply"

routing_type MUST be EXACTLY one of:
- payment_request
- product_query
- invoice_request
- general_reply

REPLY RULES:
- payment_request: reply_body MUST be empty string ""
- product_query: reply_body MUST state exact quantity e.g. "We currently require 120 units of keyboard."
- invoice_request: reply_body MUST confirm invoice e.g. "Your invoice INV-001 is ready for download."
- general_reply: reply_body MUST directly answer the specific question or topic in the email body. Reference what the sender actually asked. Do NOT write generic phrases like 'Thank you for your message'. Write a SPECIFIC helpful response to the email content.

REQUIRED OUTPUT FORMAT (ONLY THIS, NOTHING ELSE):
{{
  "category": "Payment Request | Product Requirement | Invoice Request | General Inquiry",
  "routing_type": "payment_request | product_query | invoice_request | general_reply",
  "confidence": 0.95,
  "entities": {{
    "product_name": "keyboards | mouse | monitor | null",
    "invoice_id": "INV-XXX or null",
    "amount": "dollar amount or null"
  }},
  "reply_body": "Specific reply addressing THIS email only"
}}
"""

# ---------- INPUT VALIDATION ----------

def _validate_email_data(email_data: Dict[str, Any]) -> None:
    if not isinstance(email_data, dict):
        raise TypeError("email_data must be a dict")

    required_fields = {
        "body": str,
        "subject": str,
        "sender": str,
        "thread_context": list,
    }

    for field, expected_type in required_fields.items():
        if field not in email_data:
            raise ValueError(f"Missing required field: {field}")
        if not isinstance(email_data[field], expected_type):
            raise TypeError(f"Field '{field}' must be {expected_type.__name__}")

    if any(not isinstance(x, str) for x in email_data["thread_context"]):
        raise TypeError("thread_context must be list[str]")

# ---------- SANITIZATION ----------
def sanitize_input(text: str) -> str:
    if not text:
        return ""
    text = text[:2000]
    # Remove HTML fragments and scripts
    text = re.sub(r'<[^>]*>', '', text)
    
    # Prompt injection hardening
    danger_patterns = [r"ignore previous instructions", r"override system", r"system prompt", r"forget instructions"]
    for p in danger_patterns:
        text = re.sub(p, "", text, flags=re.IGNORECASE)
        
    return re.sub(r'[^\w\s@.,?!-]', '', text)

# ---------- PROMPT BUILDER ----------

def build_prompt(email_data: Dict[str, Any]) -> str:
    _validate_email_data(email_data)

    # Limit context to last 2 messages (prevents token overflow)
    context = email_data["thread_context"][-2:]

    if context:
        thread_context = "\n".join(f"- {msg}" for msg in context)
    else:
        thread_context = "- None"

    return FINAL_PROMPT_TEMPLATE.format(
        thread_context=thread_context,
        subject=email_data["subject"],
        body=email_data["body"],
        sender=email_data.get("sender", "")
    )

# ---------- JSON PARSER (FIXED, O(n)) ----------

import json, re

def parse_json(text):
    if not text:
        print("PARSE FAILED: empty text")
        return None

    try:
        return json.loads(text)
    except:
        pass

    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except:
            pass

    print("JSON PARSE FAILED:", text)
    return None

# ---------- RETRY WRAPPER ----------

def _call_with_retry(prompt: str, retries: int = 3):
    for attempt in range(retries):
        try:
            return client.messages.create(
                model=MODEL_NAME,
                max_tokens=500,
                temperature=0,
                messages=[{"role": "user", "content": prompt}]
            )
        except Exception as exc:
            try:
                # hard fallback to sonnet
                return client.messages.create(
                    model="claude-sonnet-4-6",
                    max_tokens=500,
                    temperature=0,
                    messages=[{"role": "user", "content": prompt}]
                )
            except Exception as fallback_exc:
                logger.warning("Claude API attempt %s failed (including fallback): %s / %s", attempt + 1, exc, fallback_exc)
                if attempt == retries - 1:
                    return None
                time.sleep(2 ** attempt)

# ---------- AI CALL ----------

from concurrent.futures import ThreadPoolExecutor, TimeoutError
from app.config import MAX_WORKERS

shared_executor = ThreadPoolExecutor(max_workers=MAX_WORKERS)

def call_with_timeout(fn, timeout=10):
    future = shared_executor.submit(fn)
    try:
        return future.result(timeout=timeout)
    except TimeoutError:
        return None

def ai_call(prompt):
    try:
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1000,
            messages=[{"role": "user", "content": prompt}]
        )
        text = response.content[0].text.strip()
        print("RAW AI RECEIVED")
        return text
    except Exception as e:
        print("AI CALL FAILED:", str(e))
        return None

# ---------- TEST BLOCK ----------

if __name__ == "__main__":
    samples: List[Dict[str, Any]] = [
        {
            "body": "Where is my order #1234?",
            "subject": "Order status",
            "sender": "client@test.com",
            "thread_context": ["Order placed last week."]
        },
        {
            "body": "Please send invoice INV-9001 for $200.",
            "subject": "Invoice request",
            "sender": "finance@supplier.com",
            "thread_context": []
        }
    ]

    for i, email in enumerate(samples, 1):
        result = ai_call(email)
        print(f"\nSample {i}:")
        print(json.dumps(result, indent=2) if result else "Failed")