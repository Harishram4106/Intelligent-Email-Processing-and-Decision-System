import json
import os
from typing import Any, Callable, Dict, List, Optional, Tuple

import email_filtering.ai_email_module as ai_email_module
from email_filtering.ai_email_module import ai_call
from email_filtering.validators import validate_ai_output
from email_filtering.decision_support import decide_action


FAILURE_KEYS = [
    "invalid_json",
    "low_confidence",
    "missing_fields",
    "category_others",
    "invalid_reply",
]


def _empty_metrics() -> Dict[str, Any]:
    return {
        "total": 0,
        "valid_outputs": 0,
        "invalid_outputs": 0,
        "auto_sent": 0,
        "manual_queue": 0,
        "failure_breakdown": {key: 0 for key in FAILURE_KEYS},
    }


def run_evaluation(ai_call_fn: Callable[[Dict[str, Any]], Optional[Dict[str, Any]]],
                   dataset: List[Dict[str, Any]]) -> Dict[str, Any]:
    metrics = _empty_metrics()
    metrics["total"] = len(dataset)

    for email in dataset:
        ai_result = ai_call_fn(email)

        if ai_result is None:
            validation = {"valid": False, "errors": ["invalid_structure"]}
        else:
            validation = validate_ai_output(ai_result)

        if validation["valid"]:
            metrics["valid_outputs"] += 1
        else:
            metrics["invalid_outputs"] += 1

        decision = decide_action(ai_result if isinstance(ai_result, dict) else {}, validation)

        if decision["action"] == "auto_send":
            metrics["auto_sent"] += 1
        else:
            metrics["manual_queue"] += 1
            reason = decision["reason"]
            if reason in metrics["failure_breakdown"]:
                metrics["failure_breakdown"][reason] += 1

    return metrics


def analyze_failures(results: Dict[str, Any]) -> Dict[str, Any]:
    total = max(results.get("total", 0), 1)
    breakdown = results.get("failure_breakdown", {})

    major_issues: List[str] = []
    recommendations: List[str] = []

    for reason, count in breakdown.items():
        if count == 0:
            continue
        pct = round(100.0 * count / total, 1)
        major_issues.append(f"{pct}% failures due to {reason}")

        if reason == "low_confidence":
            recommendations.append("Add more few-shot examples covering ambiguous cases")
        elif reason == "missing_fields":
            recommendations.append("Strengthen entity extraction emphasis in the prompt")
        elif reason == "invalid_reply":
            recommendations.append("Add stricter reply formatting and length instructions")
        elif reason == "invalid_json":
            recommendations.append("Reinforce JSON-only output rule and forbid extra text")
        elif reason == "category_others":
            recommendations.append("Sharpen category definitions to reduce 'Others' classification")

    return {"major_issues": major_issues, "recommendations": recommendations}


def prompt_improvement_rules(results: Dict[str, Any]) -> List[Dict[str, Any]]:
    total = max(results.get("total", 0), 1)
    breakdown = results.get("failure_breakdown", {})

    rules: List[Dict[str, Any]] = []
    threshold = 0.10  # 10% of dataset

    for reason, count in breakdown.items():
        ratio = count / total
        if ratio < threshold:
            continue

        if reason == "low_confidence":
            rules.append({
                "trigger": reason,
                "ratio": round(ratio, 3),
                "action": "add_examples",
                "instruction": (
                    "Add additional few-shot examples covering ambiguous emails to "
                    "increase classification confidence."
                ),
            })
        elif reason == "missing_fields":
            rules.append({
                "trigger": reason,
                "ratio": round(ratio, 3),
                "action": "extraction_emphasis",
                "instruction": (
                    "Emphasize careful extraction of order_id, invoice_id, amount, "
                    "date_mentioned, and supplier_name. Never leave a field null if "
                    "the value is clearly present in the email."
                ),
            })
        elif reason == "invalid_reply":
            rules.append({
                "trigger": reason,
                "ratio": round(ratio, 3),
                "action": "reply_strictness",
                "instruction": (
                    "The reply_body must be at least 10 characters, professional, "
                    "and must NOT contain any placeholders such as [NAME], [ORDER_ID], "
                    "[DATE], or any text inside square brackets."
                ),
            })
        elif reason == "invalid_json":
            rules.append({
                "trigger": reason,
                "ratio": round(ratio, 3),
                "action": "json_strictness",
                "instruction": (
                    "Return ONLY a single JSON object. No markdown, no code fences, "
                    "no commentary, no extra fields beyond category, confidence, "
                    "entities, reply_body."
                ),
            })
        elif reason == "category_others":
            rules.append({
                "trigger": reason,
                "ratio": round(ratio, 3),
                "action": "category_sharpening",
                "instruction": (
                    "Only use 'Others' when none of the five primary categories fit. "
                    "Prefer the most specific category whenever possible."
                ),
            })

    return rules


def build_improved_prompt(base_prompt: str, rules: List[Dict[str, Any]]) -> str:
    if not rules:
        return base_prompt

    addendum_lines = ["", "ADDITIONAL STRICT INSTRUCTIONS (auto-tuned):"]
    for rule in rules:
        addendum_lines.append(f"- [{rule['action']}] {rule['instruction']}")

    extra_examples = ""
    if any(rule["action"] == "add_examples" for rule in rules):
        extra_examples = """

ADDITIONAL EXAMPLES:

Email: "Please send invoice INV-9001 for $200."
Output:
{{
  "category": "Payment / Invoice",
  "confidence": 0.95,
  "entities": {{
    "order_id": null,
    "invoice_id": "INV-9001",
    "date_mentioned": null,
    "amount": "$200",
    "supplier_name": null
  }},
  "reply_body": "Thank you for your message. Invoice INV-9001 for $200 has been noted and will be processed."
}}

Email: "Shipment from Acme Corp is 5 days late."
Output:
{{
  "category": "Delivery Delay",
  "confidence": 0.9,
  "entities": {{
    "order_id": null,
    "invoice_id": null,
    "date_mentioned": null,
    "amount": null,
    "supplier_name": "Acme Corp"
  }},
  "reply_body": "We acknowledge the delay from Acme Corp and will follow up to provide a revised ETA shortly."
}}
"""

    addendum = "\n".join(addendum_lines) + extra_examples

    marker = "Context:"
    if marker in base_prompt:
        head, sep, tail = base_prompt.partition(marker)
        return head.rstrip() + "\n" + addendum + "\n\n" + sep + tail
    return base_prompt + "\n" + addendum


def _print_iteration(index: int, metrics: Dict[str, Any]) -> None:
    total = max(metrics["total"], 1)
    auto_pct = round(100.0 * metrics["auto_sent"] / total, 1)
    print(f"\nIteration {index}:")
    print(f"- total: {metrics['total']}")
    print(f"- auto_sent: {metrics['auto_sent']} ({auto_pct}%)")
    print(f"- manual_queue: {metrics['manual_queue']}")
    print(f"- valid_outputs: {metrics['valid_outputs']}")
    print(f"- invalid_outputs: {metrics['invalid_outputs']}")
    print(f"- failures: {metrics['failure_breakdown']}")


def iterative_tuning_loop(dataset: List[Dict[str, Any]],
                          max_iterations: int = 4) -> Tuple[str, Dict[str, Any]]:
    base_prompt = ai_email_module.PROMPT_TEMPLATE
    current_prompt = base_prompt
    best_prompt = base_prompt
    best_metrics: Optional[Dict[str, Any]] = None

    original_prompt = ai_email_module.PROMPT_TEMPLATE

    try:
        for i in range(1, max_iterations + 1):
            ai_email_module.PROMPT_TEMPLATE = current_prompt

            metrics = run_evaluation(ai_call, dataset)
            _print_iteration(i, metrics)

            analysis = analyze_failures(metrics)
            if analysis["major_issues"]:
                print(f"  major_issues: {analysis['major_issues']}")
                print(f"  recommendations: {analysis['recommendations']}")

            if best_metrics is None or metrics["auto_sent"] > best_metrics["auto_sent"]:
                best_metrics = metrics
                best_prompt = current_prompt

            if metrics["manual_queue"] == 0:
                break

            rules = prompt_improvement_rules(metrics)
            if not rules:
                break

            current_prompt = build_improved_prompt(base_prompt, rules)
    finally:
        ai_email_module.PROMPT_TEMPLATE = original_prompt

    print("\nFinal:")
    print("- Best prompt length:", len(best_prompt))
    print("- Final metrics:", best_metrics)

    return best_prompt, best_metrics or _empty_metrics()


def load_dataset(path: str) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("Dataset must be a JSON list of email dicts")
    return data


if __name__ == "__main__":
    dataset_path = os.path.join(os.path.dirname(__file__), "mock_emails.json")
    dataset = load_dataset(dataset_path)
    print(f"Loaded {len(dataset)} emails from {dataset_path}")

    best_prompt, final_metrics = iterative_tuning_loop(dataset, max_iterations=4)

    print("\n=== Best Prompt (first 500 chars) ===")
    print(best_prompt[:500])
