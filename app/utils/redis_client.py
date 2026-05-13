import redis
import functools
import logging

logger = logging.getLogger(__name__)

REDIS_AVAILABLE = False
_client = None

try:
    _client = redis.Redis(host='localhost', port=6379, db=0, socket_connect_timeout=1)
    _client.ping()
    REDIS_AVAILABLE = True
    print("Redis connected")
except Exception:
    print("WARNING: Redis unavailable — running in fallback mode")

def allow_request(*args, **kwargs):
    if not REDIS_AVAILABLE:
        return True
    try:
        return _client.incr("rate_limit") < 1000
    except Exception:
        return True

def get_stream_length(*args, **kwargs):
    if not REDIS_AVAILABLE:
        return 0
    try:
        return _client.xlen("stream")
    except Exception:
        return 0

def push_to_queue(*args, **kwargs):
    return None

def pop_from_queue(*args, **kwargs):
    return None

def safe_redis_call(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as e:
            logger.error(f"Redis call failed: {e}")
            return None 
    return wrapper

class DummyRedis:
    def __getattr__(self, name):
        def method(*args, **kwargs):
            if name in ("incr", "incrby", "xlen"):
                return 1
            if name == "get":
                return 0
            if name in ("lrange", "xpending", "xpending_range", "xclaim"):
                return []
            return None
        return method

redis_client = _client if REDIS_AVAILABLE else DummyRedis()


