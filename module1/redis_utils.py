# redis_utils.py

import redis
from config import REDIS_CONFIG


def get_redis_connection():
    """
    Create a Redis connection using REDIS_CONFIG.
    decode_responses=True is already set there so we get str, not bytes.
    """
    return redis.Redis(
        host=REDIS_CONFIG["host"],
        port=REDIS_CONFIG["port"],
        db=REDIS_CONFIG["db"],
        decode_responses=REDIS_CONFIG["decode_responses"],
    )
