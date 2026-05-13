import re
from typing import Any, Dict, List


REQUIRED_TOP_LEVEL_KEYS = ["category", "routing_type", "confidence", "entities", "reply_body"]

ALLOWED_ROUTING_TYPES = {
    "product_query",
    "invoice_request",
    "payment_request",
    "general_reply",
    "manual_review",
}
REQUIRED_ENTITY_KEYS = [
    "product_name",
    "quantity",
    "invoice_id",
    "amount",
]
PLACEHOLDER_PATTERN = re.compile(r"\[.*?\]")


def validate_structure(ai_result: Any) -> bool:
    if not isinstance(ai_result, dict):
        return False
    for key in REQUIRED_TOP_LEVEL_KEYS:
        if key not in ai_result:
            return False
    if isinstance(ai_result["confidence"], bool):
        return False
    if not isinstance(ai_result["confidence"], float):
        return False
    if not (0 <= ai_result["confidence"] <= 1):
        return False
    if not isinstance(ai_result["entities"], dict):
        return False
    if not isinstance(ai_result["reply_body"], str):
        return False
    if not isinstance(ai_result["category"], str):
        return False
    if ai_result.get("routing_type") not in ALLOWED_ROUTING_TYPES:
        return False
    return True


def validate_entities(entities: Any) -> bool:
    if not isinstance(entities, dict):
        return False
    for key in REQUIRED_ENTITY_KEYS:
        if key not in entities:
            return False
        value = entities[key]
        if value is not None and not isinstance(value, str):
            return False
    return True


def check_required_fields(category: str, entities: Dict[str, Any]) -> bool:
    if not isinstance(entities, dict):
        return False

    if category == "Product Requirement":
        return bool(entities.get("product_name"))
    if category == "Invoice Request":
        return bool(entities.get("invoice_id"))
    if category == "Payment Request":
        return True
    if category == "General Inquiry":
        return True
    return False


def validate_reply(reply_body: Any) -> bool:
    if reply_body is None:
        return False
    if not isinstance(reply_body, str):
        return False
    if len(reply_body) < 10:
        return False
    if PLACEHOLDER_PATTERN.search(reply_body):
        return False
    return True


def validate_confidence(confidence: Any) -> bool:
    if isinstance(confidence, bool):
        return False
    if not isinstance(confidence, float):
        return False
    return 0 <= confidence <= 1


def validate_ai_output(ai_result: Any) -> Dict[str, Any]:
    errors: List[str] = []

    structure_ok = validate_structure(ai_result)
    if not structure_ok:
        errors.append("invalid_structure")

    entities = ai_result.get("entities") if isinstance(ai_result, dict) else None
    if not validate_entities(entities):
        errors.append("invalid_entities")

    confidence = ai_result.get("confidence") if isinstance(ai_result, dict) else None
    if not validate_confidence(confidence):
        errors.append("invalid_confidence")

    reply_body = ai_result.get("reply_body") if isinstance(ai_result, dict) else None
    if not validate_reply(reply_body):
        errors.append("invalid_reply")

    return {"valid": len(errors) == 0, "errors": errors}


if __name__ == "__main__":
    valid_output = {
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

    missing_keys_output = {
        "category": "Order Status",
        "entities": {
            "order_id": "#1234",
            "invoice_id": None,
            "date_mentioned": None,
            "amount": None,
            "supplier_name": None,
        },
        "reply_body": "Your order is being processed.",
    }

    invalid_confidence_output = {
        "category": "Order Status",
        "confidence": 1.5,
        "entities": {
            "order_id": "#1234",
            "invoice_id": None,
            "date_mentioned": None,
            "amount": None,
            "supplier_name": None,
        },
        "reply_body": "Your order is being processed shortly.",
    }

    missing_entity_keys_output = {
        "category": "Order Status",
        "confidence": 0.5,
        "entities": {
            "order_id": "#1234",
            "invoice_id": None,
        },
        "reply_body": "Your order is being processed shortly.",
    }

    placeholder_reply_output = {
        "category": "Order Status",
        "confidence": 0.7,
        "entities": {
            "order_id": "#1234",
            "invoice_id": None,
            "date_mentioned": None,
            "amount": None,
            "supplier_name": None,
        },
        "reply_body": "Hello [NAME], your order [ORDER_ID] is being processed.",
    }

    test_cases = [
        ("valid_output", valid_output),
        ("missing_keys_output", missing_keys_output),
        ("invalid_confidence_output", invalid_confidence_output),
        ("missing_entity_keys_output", missing_entity_keys_output),
        ("placeholder_reply_output", placeholder_reply_output),
    ]

    for name, case in test_cases:
        result = validate_ai_output(case)
        print(f"{name}: {result}")

    print("\nrequired_fields checks:")
    print("Order Status with order_id:", check_required_fields("Order Status", valid_output["entities"]))
    print("Order Status without order_id:", check_required_fields("Order Status", {
        "order_id": None, "invoice_id": None, "date_mentioned": None, "amount": None, "supplier_name": None,
    }))
    print("Payment / Invoice with amount:", check_required_fields("Payment / Invoice", {
        "order_id": None, "invoice_id": None, "date_mentioned": None, "amount": "$100", "supplier_name": None,
    }))
    print("Others:", check_required_fields("Others", valid_output["entities"]))
