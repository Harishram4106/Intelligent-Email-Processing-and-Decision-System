import time
from app.utils.redis_client import redis_client

RATE_LIMIT = 5  # per second

def allow_request():
    key = f"rate_limit:{int(time.time())}"

    current = redis_client.incr(key)

    if current == 1:
        redis_client.expire(key, 1)

    return current <= RATE_LIMIT
