import uuid
import json
import logging
import time
import signal
import sys
from app.queue.stream_queue import (
    init_group, read, ack, claim_stuck_messages, acquire_lock, STREAM, move_to_dead_letter, enqueue
)
from app.services.pipeline import _process_single_email
from app.utils.redis_client import redis_client

WORKER_ID = f"worker-{uuid.uuid4()}"

logger = logging.getLogger(__name__)

is_shutting_down = False

def shutdown_handler(signum, frame):
    global is_shutting_down
    logger.info(f"Worker {WORKER_ID} received shutdown signal. Finishing current job...")
    is_shutting_down = True

try:
    signal.signal(signal.SIGINT, shutdown_handler)
    signal.signal(signal.SIGTERM, shutdown_handler)
except ValueError:
    pass  # Not in main thread

def heartbeat():
    try:
        redis_client.set(f"worker:{WORKER_ID}", int(time.time()), ex=30)
    except Exception:
        pass

def get_active_workers():
    try:
        keys = redis_client.keys("worker:*")
        return len(keys)
    except Exception:
        return 0

def increment_attempt(email_id):
    key = f"attempts:{email_id}"
    try:
        count = redis_client.incr(key)
        if count == 1:
            redis_client.expire(key, 3600)
        return count
    except Exception:
        return 1

def get_attempt(email_id):
    try:
        val = redis_client.get(f"attempts:{email_id}")
        return int(val) if val else 0
    except Exception:
        return 0

def should_increment_attempt(email_id):
    key = f"attempt_ts:{email_id}"
    now = int(time.time())
    try:
        last = redis_client.get(key)
        if last and (now - int(last)) < 5:
            return False
        redis_client.set(key, now, ex=3600)
        return True
    except Exception:
        return True

def start_worker():
    global is_shutting_down
    init_group()
    counters = {"auto_sent": 0, "manual_queue": 0, "failed": 0}
    print(f"[{WORKER_ID}] Worker started. Waiting for emails on stream...")
    
    while not is_shutting_down:
        try:
            heartbeat()
            
            # STEP 1 - recover stuck messages
            stuck = claim_stuck_messages(WORKER_ID)
            
            if stuck:
                messages = [(STREAM, stuck)]
            else:
                messages = read(WORKER_ID)
            
            if not messages:
                continue
                
            for stream, msgs in messages:
                for msg_id, data in msgs:
                    email = json.loads(data["data"])
                    email_id = email.get("email_id")
                    
                    if not acquire_lock(email_id):
                        from app.db.database import SessionLocal
                        from app.models import Email, EmailStatus
                        db = SessionLocal()
                        try:
                            record = db.query(Email).filter(Email.email_id == email_id).first()
                            if record and record.status in (EmailStatus.auto_sent, EmailStatus.sending):
                                ack(msg_id)
                        finally:
                            db.close()
                        continue
                        
                    if should_increment_attempt(email_id):
                        attempts = increment_attempt(email_id)
                    else:
                        attempts = get_attempt(email_id)
                    
                    if attempts > 5:
                        move_to_dead_letter(email)
                        ack(msg_id)
                        continue
                        
                    try:
                        # Process the email.
                        _process_single_email(email, counters)
                        ack(msg_id)
                    except Exception as e:
                        logger.error(f"Worker crash/failure processing msg {msg_id}: {e}")
                        # DO NOT ack -> message stays pending
                        pass
        except Exception as e:
            logger.error(f"Stream read error: {e}")
            time.sleep(1)
            
    print(f"[{WORKER_ID}] Worker shut down cleanly.")
    sys.exit(0)

if __name__ == "__main__":
    start_worker()
