import json
from pathlib import Path

DATA_PATH = Path("app/data/order_data.json")

def get_order_status(order_id: str) -> dict:
    with open(DATA_PATH, "r") as f:
        data = json.load(f)

    return data.get(order_id, {
        "status": "Not Found",
        "estimated_delivery": None,
        "tracking_number": None,
        "carrier": None
    })
