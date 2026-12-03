"""
JWT Token Utilities — professional implementation using python-jose.

Fail-fast in production if JWT_SECRET_KEY is not set; in dev/test a
random per-process fallback is used with a warning (prevents forgeable
default `techcommerce-secret-key-change-in-production` tokens).
"""
import logging
import os
import secrets
from datetime import UTC, datetime, timedelta
from typing import Optional

from jose import JWTError, jwt

logger = logging.getLogger(__name__)

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours

_SECRET_ENV = os.getenv("JWT_SECRET_KEY")
if _SECRET_ENV:
    SECRET_KEY = _SECRET_ENV
else:
    # Require explicit secret in production; allow ephemeral fallback elsewhere
    # so `pytest` and local dev don't crash, but still warn loudly.
    _is_prod = os.getenv("ENV", "").lower() == "production" or os.getenv("ENVIRONMENT", "").lower() == "production"
    if _is_prod:
        raise RuntimeError(
            "JWT_SECRET_KEY is not set in production. Refusing to start with an insecure default. "
            "Set JWT_SECRET_KEY in your environment (see .env.example)."
        )
    SECRET_KEY = secrets.token_urlsafe(32)
    logger.warning(
        "JWT_SECRET_KEY is not set — using an ephemeral random key for this process. "
        "Tokens will not survive restarts. Set JWT_SECRET_KEY for stable auth (see .env.example)."
    )


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Create a signed JWT."""
    to_encode = data.copy()
    now = datetime.now(UTC)
    expire = now + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire, "iat": now})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str) -> Optional[dict]:
    """Verify and decode a token. Returns payload or None."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


def decode_token_user_id(token: str) -> Optional[int]:
    """Extract user_id from token."""
    data = verify_token(token)
    if data is None:
        return None
    return data.get("user_id")
