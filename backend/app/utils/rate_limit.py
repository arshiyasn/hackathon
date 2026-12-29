"""Lightweight thread-safe in-memory sliding-window rate limiter."""

import threading
import time
from collections import defaultdict, deque
from functools import wraps

from flask import current_app, jsonify, request

_LOCK = threading.Lock()
_REQUEST_LOG: dict[str, deque[float]] = defaultdict(deque)


def reset_rate_limits() -> None:
    """Clear stored timestamps (useful for tests)."""
    with _LOCK:
        _REQUEST_LOG.clear()


def rate_limit(max_requests: int = 20, window_seconds: int = 60, key_prefix: str = ""):
    """Limit requests per client IP + route within a sliding time window."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if current_app.config.get("TESTING") and not current_app.config.get(
                "ENFORCE_RATE_LIMIT_IN_TESTS"
            ):
                return fn(*args, **kwargs)

            client_ip = (request.headers.get("X-Forwarded-For") or request.remote_addr or "local").split(",")[0].strip()
            bucket_key = f"{key_prefix or request.endpoint}:{client_ip}"
            now = time.monotonic()
            cutoff = now - window_seconds

            with _LOCK:
                dq = _REQUEST_LOG[bucket_key]
                while dq and dq[0] <= cutoff:
                    dq.popleft()
                if len(dq) >= max_requests:
                    retry_after = max(1, int(window_seconds - (now - dq[0])))
                    return (
                        jsonify(
                            {
                                "error": f"Too many requests. Please try again in {retry_after} seconds.",
                                "retry_after_seconds": retry_after,
                            }
                        ),
                        429,
                    )
                dq.append(now)
            return fn(*args, **kwargs)

        return wrapper

    return decorator
