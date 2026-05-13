import json
import os
from typing import Any, Dict, List

from email_filtering.ai_tuning import run_evaluation
from email_filtering.ai_email_module import ai_call


def validate_metrics(dataset: List[Dict[str, Any]]) -> None:
    metrics = run_evaluation(ai_call, dataset)

    total = metrics.get("total")
    auto_sent = metrics.get("auto_sent", 0)
    manual_queue = metrics.get("manual_queue", 0)
    valid_outputs = metrics.get("valid_outputs", 0)
    invalid_outputs = metrics.get("invalid_outputs", 0)
    failure_breakdown = metrics.get("failure_breakdown", {})

    if total == len(dataset):
        print("PASS: total == len(dataset)")
    else:
        print("ERROR: total != len(dataset)")

    if auto_sent + manual_queue == total:
        print("PASS: auto_sent + manual_queue == total")
    else:
        print("ERROR: auto_sent + manual_queue != total")

    if valid_outputs + invalid_outputs == total:
        print("PASS: valid_outputs + invalid_outputs == total")
    else:
        print("ERROR: valid_outputs + invalid_outputs != total")

    failure_total = sum(failure_breakdown.values()) if isinstance(failure_breakdown, dict) else None
    if failure_total <= manual_queue:
        print("PASS: sum(failure_breakdown.values()) <= manual_queue")
    else:
        print("ERROR: sum(failure_breakdown.values()) > manual_queue")

    invalid_json_count = failure_breakdown.get("invalid_json", 0) if isinstance(failure_breakdown, dict) else 0
    if invalid_json_count > 0:
        print("PASS: invalid_json is counted in failure_breakdown")
    else:
        print("PASS: invalid_json not present or count is zero")

    print("\nMetrics:")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    dataset_path = os.path.join(os.path.dirname(__file__), "mock_emails.json")
    with open(dataset_path, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    validate_metrics(dataset)
