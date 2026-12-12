"""Simple in-memory rate limiter for OTP and Admin login protection."""

from collections import defaultdict
from functools import wraps
import time
from flask import jsonify, request

_buckets = defaultdict(list)


def rate_limit(max_requests: int = 10, window_seconds: int = 60, key_prefix: str = "global"):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            client_ip = request.remote_addr or "unknown"
            key = f"{key_prefix}:{client_ip}"
            now = time.time()
            _buckets[key] = [ts for ts in _buckets[key] if now - ts < window_seconds]
            if len(_buckets[key]) >= max_requests:
                return (
                    jsonify(
                        {
                            "error": "Too many requests. Please wait a moment and try again.",
                            "retry_after_seconds": window_seconds,
                        }
                    ),
                    429,
                )
            _buckets[key].append(now)
            return fn(*args, **kwargs)

        return wrapper

    return decorator
