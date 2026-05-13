import os
import sys

from dotenv import load_dotenv

load_dotenv()

CONFIDENCE_THRESHOLD = 0.80
MAX_WORKERS = 3
AI_TIMEOUT = 10
RATE_LIMIT = 5
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
PROMPT_VERSION = "v1.1"

assert CONFIDENCE_THRESHOLD <= 1, "CONFIDENCE_THRESHOLD must be <= 1"
assert MAX_WORKERS > 0, "MAX_WORKERS must be positive"
assert REDIS_HOST is not None, "REDIS_HOST must be defined"

if not ANTHROPIC_API_KEY:
    sys.stderr.write("FATAL: ANTHROPIC_API_KEY not set. Add it to .env (see .env.example).\n")
    raise ValueError("ANTHROPIC_API_KEY not set")

MODEL_NAME = "claude-haiku-4-5-20251001"
TEST_MODE = True
