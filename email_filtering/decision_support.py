from typing import Any, Dict

from email_filtering.validators import check_required_fields, validate_reply


def decide_action(ai_result: Dict[str, Any]) -> Dict[str, str]:
    if ai_result.get("routing_type") == "payment_request":
        return {"action": "manual_queue", "reason": "payment_requires_manual_review"}

    return {"action": "auto_send", "reason": "auto_processed"}



if __name__ == "__main__":
    valid_validation = {"valid": True, "errors": []}
    invalid_validation = {"valid": False, "errors": ["invalid_structure"]}

    valid_case = {
        "category": "Order Status",
        "confidence": 0.92,
        "entities": {
            "order_id": "#1234",
            "invoice_id": None,
            "date_mentioned": None,
            "amount": None,
            "supplier_name": None,
        },
        "reply_body": "Your order #1234 is currently being processed and will be updated shortly.",
    }

    low_confidence_case = {
        "category": "Order Status",
        "confidence": 0.5,
        "entities": {
            "order_id": "#1234",
            "invoice_id": None,
            "date_mentioned": None,
            "amount": None,
            "supplier_name": None,
        },
        "reply_body": "Your order #1234 is currently being processed and will be updated shortly.",
    }

    others_case = {
        "category": "Others",
        "confidence": 0.95,
        "entities": {
            "order_id": None,
            "invoice_id": None,
            "date_mentioned": None,
            "amount": None,
            "supplier_name": None,
        },
        "reply_body": "Thank you for your message. We will review and get back to you.",
    }

    missing_fields_case = {
        "category": "Order Status",
        "confidence": 0.9,
        "entities": {
            "order_id": None,
            "invoice_id": None,
            "date_mentioned": None,
            "amount": None,
            "supplier_name": None,
        },
        "reply_body": "Your order is being processed and will be updated shortly.",
    }

    invalid_reply_case = {
        "category": "Order Status",
        "confidence": 0.9,
        "entities": {
            "order_id": "#1234",
            "invoice_id": None,
            "date_mentioned": None,
            "amount": None,
            "supplier_name": None,
        },
        "reply_body": "Hello [NAME], your order [ORDER_ID] is being processed.",
    }

    invalid_structure_case = {
        "category": "Order Status",
        "confidence": 0.9,
        "entities": {},
        "reply_body": "Your order is being processed and will be updated shortly.",
    }

    test_cases = [
        ("valid_case", valid_case, valid_validation),
        ("low_confidence_case", low_confidence_case, valid_validation),
        ("others_case", others_case, valid_validation),
        ("missing_fields_case", missing_fields_case, valid_validation),
        ("invalid_reply_case", invalid_reply_case, valid_validation),
        ("invalid_structure_case", invalid_structure_case, invalid_validation),
    ]

    for name, ai_result, validation_result in test_cases:
        decision = decide_action(ai_result, validation_result)
        print(f"{name}: {decision}")
