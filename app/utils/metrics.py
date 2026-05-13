from app.utils.redis_client import redis_client
import logging
import time

logger = logging.getLogger(__name__)

def record_metric(event_type, metadata=None):
    if metadata is None:
        metadata = {}

    timestamp = int(time.time() // 60)  # per-minute bucket

    if event_type == "email_processed":
        # Record total
        key_total = f"metrics:total_emails:{timestamp}"
        redis_client.incrby(key_total, 1)
        redis_client.expire(key_total, 86400)

        # Record status
        status = metadata.get("status")
        if status in ("auto_sent", "manual_queue", "failed"):
            key_status = f"metrics:{status}:{timestamp}"
            redis_client.incrby(key_status, 1)
            redis_client.expire(key_status, 86400)

        # Record confidence
        conf = metadata.get("confidence")
        if conf is not None:
            redis_client.lpush("confidence_list", conf)

def get_metric_series(metric):
    now = int(time.time() // 60)
    data = []

    for i in range(60):  # last hour
        key = f"metrics:{metric}:{now - i}"
        val = redis_client.get(key) or 0
        data.append(int(val))

    return list(reversed(data))

def get_metrics():
    # Since metrics are now time-series, getting absolute totals would require summing all buckets.
    # We will compute the sum over the last hour.
    auto_sent = sum(get_metric_series("auto_sent"))
    manual_queue = sum(get_metric_series("manual_queue"))
    failed = sum(get_metric_series("failed"))
    total_emails = sum(get_metric_series("total_emails"))
    
    confidences = redis_client.lrange("confidence_list", 0, 1000)

    if confidences:
        avg_conf = sum(map(float, confidences)) / max(len(confidences), 1)
    else:
        avg_conf = 0.0

    return {
        "auto_sent_last_hour": auto_sent,
        "manual_queue_last_hour": manual_queue,
        "failed_last_hour": failed,
        "total_emails_last_hour": total_emails,
        "avg_confidence": avg_conf
    }
