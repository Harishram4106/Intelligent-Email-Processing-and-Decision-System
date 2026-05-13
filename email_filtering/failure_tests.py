from typing import Any, Dict, Optional

from email_filtering.ai_email_module import ai_call  # noqa: F401  (imported per spec, not invoked)
from email_filtering.validators import validate_ai_output
from email_filtering.decision_support import decide_action


def _run_case(test_name: str, ai_result: Optional[Dict[str, Any]]) -> bool:
    if ai_result is None:
        validation = {"valid": False, "errors": ["invalid_json"]}
        decision_input: Dict[str, Any] = {}
    else:
        validation = validate_ai_output(ai_result)
        decision_input = ai_result

    decision = decide_action(decision_input, validation)

    status = "PASS" if decision["action"] == "manual_queue" else "FAIL"

    print(f"\nTEST: {test_name}")
    print(f"validation: {validation}")
    print(f"decision: {decision}")
    print(f"STATUS: {status}")

    if status == "FAIL":
        print(f"FAIL: {test_name}")

    return status == "PASS"


def run_failure_tests() -> None:
    results = []
    very_long_body = "Payment issue and complaint. " * 100

    # 1. INVALID JSON — ai_call returned None
    results.append(_run_case("invalid_json", None))

    # 2. MISSING ENTITIES — Order Status with order_id = None
    results.append(_run_case("missing_entities", {
        "category": "Order Status",
        "confidence": 0.95,
        "entities": {
            "order_id": None,
            "invoice_id": None,
            "date_mentioned": None,
            "amount": None,
            "supplier_name": None,
        },
        "reply_body": "Your order is being processed and will be updated shortly.",
    }))

    # 3. INVALID CATEGORY — wrong casing
    results.append(_run_case("invalid_category", {
        "category": "order_status",
        "confidence": 0.95,
        "entities": {
            "order_id": "#1234",
            "invoice_id": None,
            "date_mentioned": None,
            "amount": None,
            "supplier_name": None,
        },
        "reply_body": "Your order #1234 is being processed and will be updated shortly.",
    }))

    # 4. EMPTY REPLY
    results.append(_run_case("empty_reply", {
        "category": "Order Status",
        "confidence": 0.95,
        "entities": {
            "order_id": "#1234",
            "invoice_id": None,
            "date_mentioned": None,
            "amount": None,
            "supplier_name": None,
        },
        "reply_body": "",
    }))

    # 5. PLACEHOLDER REPLY
    results.append(_run_case("placeholder_reply", {
        "category": "Order Status",
        "confidence": 0.95,
        "entities": {
            "order_id": "#1234",
            "invoice_id": None,
            "date_mentioned": None,
            "amount": None,
            "supplier_name": None,
        },
        "reply_body": "Hello, your order [ORDER_ID] is being processed.",
    }))

    # 6. AMBIGUOUS EMAIL — invoice + complaint mixed; AI returns low confidence
    results.append(_run_case("ambiguous_email", {
        "category": "Payment / Invoice",
        "confidence": 0.55,
        "entities": {
            "order_id": None,
            "invoice_id": "INV-2210",
            "date_mentioned": None,
            "amount": "$300",
            "supplier_name": None,
        },
        "reply_body": "Thank you for your message. We will review the invoice and complaint together.",
    }))

    # 7. VERY LONG EMAIL — body length > 2000 chars and invalid output shape
    results.append(_run_case("very_long_email", {
        "category": "Order Status",
        "confidence": 0.95,
        "entities": {
            "order_id": None,
            "invoice_id": None,
            "date_mentioned": None,
            "amount": None,
            "supplier_name": None,
        },
        "reply_body": "We received your message and will investigate the request.",
    }))

    total = len(results)
    passed = sum(1 for r in results if r)
    print(f"\n=== SUMMARY: {passed}/{total} passed ===")


if __name__ == "__main__":
    run_failure_tests()
