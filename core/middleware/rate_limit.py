"""
Simple in-memory rate limiting middleware for auth and search endpoints.
Professional-grade would use Redis; this is process-local but prevents
brute force in single-instance and is safe to skip in tests.
"""
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

# Config: max requests per window per IP per path prefix
LIMITS = {
    "/api/v1/auth/login": (5, 60),       # 5 per minute
    "/api/v1/auth/register": (3, 60),
    "/api/v1/auth/forgot-password": (3, 60),
    "/api/v1/auth/reset-password": (5, 60),
    "/api/v1/catalog/search": (30, 60),
    "/api/v1/catalog/autocomplete": (60, 60),
    "/api/v1/catalog/ai-search": (30, 60),
}

# In-memory store: { (ip, path): deque[timestamps] }
_buckets: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def check_rate_limit(request: Request) -> None:
    """Call inside endpoint dependencies. Raises 429 if over limit."""
    # Don't rate-limit in pytest
    import os as _os
    if _os.getenv("PYTEST_CURRENT_TEST"):
        return
    path = request.url.path
    # Find matching limit (prefix match)
    matched = None
    for prefix, cfg in LIMITS.items():
        if path.startswith(prefix):
            matched = (prefix, cfg)
            break
    if not matched:
        return
    prefix, (max_req, window) = matched
    ip = request.client.host if request.client else "unknown"
    key = (ip, prefix)
    now = time.time()
    bucket = _buckets[key]
    # Evict old
    while bucket and bucket[0] <= now - window:
        bucket.popleft()
    if len(bucket) >= max_req:
        raise HTTPException(status_code=429, detail="Too many requests — please try again later.")
    bucket.append(now)
