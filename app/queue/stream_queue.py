from app.utils.redis_client import redis_client, safe_redis_call
import json
import logging

logger = logging.getLogger(__name__)

STREAM = "email_stream"
GROUP = "workers"

@safe_redis_call
def init_group():
    try:
        redis_client.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
    except Exception:
        pass

@safe_redis_call
def enqueue(email):
    return redis_client.xadd(STREAM, {
        "data": json.dumps(email)
    })

def read(worker_id):
    try:
        return redis_client.xreadgroup(
            GROUP,
            worker_id,
            {STREAM: ">"}, 
            count=1,
            block=5000
        )
    except Exception as e:
        logger.error(f"Redis read error: {e}")
        return None

@safe_redis_call
def ack(message_id):
    return redis_client.xack(STREAM, GROUP, message_id)

@safe_redis_call
def move_to_dead_letter(email):
    return redis_client.lpush("dead_letter_queue", json.dumps(email))

@safe_redis_call
def get_stream_length():
    return redis_client.xlen(STREAM)

@safe_redis_call
def get_pending():
    return redis_client.xpending(STREAM, GROUP)

def claim_stuck_messages(worker_id, min_idle=60000):
    try:
        pending = redis_client.xpending_range(
            STREAM,
            GROUP,
            min="-",
            max="+",
            count=10
        )

        claimed = []
        if pending:
            for msg in pending:
                msg_id = msg["message_id"]
                idle = msg["time_since_delivered"]

                if idle > min_idle:
                    result = redis_client.xclaim(
                        STREAM,
                        GROUP,
                        worker_id,
                        min_idle_time=min_idle,
                        message_ids=[msg_id]
                    )
                    if result:
                        claimed.extend(result)
        return claimed
    except Exception as e:
        logger.error(f"Redis claim stuck messages error: {e}")
        return []

import hashlib

def lock_key(email_id):
    shard = int(hashlib.md5(email_id.encode()).hexdigest(), 16) % 10
    return f"lock:{email_id}:{shard}"

def acquire_lock(email_id):
    try:
        return redis_client.set(
            lock_key(email_id),
            "1",
            nx=True,
            ex=300
        )
    except Exception:
        return None

def refresh_lock(email_id):
    try:
        redis_client.expire(lock_key(email_id), 300)
    except Exception:
        pass

@safe_redis_call
def view_dead_letter_queue():
    items = redis_client.lrange("dead_letter_queue", 0, -1)
    return [json.loads(i) for i in items] if items else []

@safe_redis_call
def replay_dead_letter(limit=10, error_filter=None):
    items = redis_client.lrange("dead_letter_queue", 0, -1)
    if not items:
        return
        
    replayed = 0
    for item in items:
        if replayed >= limit:
            break
            
        email = json.loads(item)
        if error_filter and email.get("error_message") != error_filter:
            continue
            
        redis_client.lrem("dead_letter_queue", 1, item)
        enqueue(email)
        replayed += 1
