from app.utils.redis_client import redis_client
import time

FAIL_THRESHOLD = 5
BLOCK_TIME = 30

def record_failure():
    count = redis_client.incr("ai_failures")
    if count == 1:
        redis_client.expire("ai_failures", BLOCK_TIME)

def is_open():
    return redis_client.exists("ai_failures")

def reset():
    redis_client.delete("ai_failures")
