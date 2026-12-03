"""Error reporting helpers.

Keeps 500-response bodies safe for production: the full traceback is always
logged server-side, but only exposed to the client when DEBUG=true.

Rationale (commercial release hardening):
- The previous handler returned `traceback` + exception text in every 500
  response, leaking file paths, library versions and internal SQL details to
  unauthenticated callers.
"""
from __future__ import annotations

import os


def debug_enabled() -> bool:
    return os.getenv("DEBUG", "").strip().lower() in {"1", "true", "yes", "on"}


def safe_500_body(exc: BaseException) -> dict:
    """Build the JSON body returned for an unhandled exception."""
    if debug_enabled():
        return {
            "detail": f"{type(exc).__name__}: {exc}"[:800],
            "error": "internal_error",
        }
    return {"detail": "Internal server error", "error": "internal_error"}
