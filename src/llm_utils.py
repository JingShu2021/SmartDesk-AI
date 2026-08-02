"""Shared LLM call resilience.

Jira/SMTP calls already catch and gracefully report failures at their own
call sites (src/tickets/service.py, src/identity/verification.py). LLM calls
(router classification, RAG generation) had no such handling — an OpenAI
outage or transient error would raise all the way up and crash the request
instead of degrading gracefully. This module gives every LLM call site the 
same retry-then-raise behavior; callers turn the final `LLMUnavailableError` 
into a user-facing fallback message rather than letting it propagate as a stack trace.
"""

from __future__ import annotations

import time
from typing import Any


class LLMUnavailableError(Exception):
    """Raised after exhausting retries on a transient LLM/API failure."""


def invoke_with_retry(
    runnable: Any, input_: Any, max_attempts: int = 3, base_delay: float = 0.5
) -> Any:
    """Retry a `.invoke(input_)` call with exponential backoff; if every
    attempt fails, raise LLMUnavailableError so the caller can return a graceful
    fallback response instead of crashing."""
    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            return runnable.invoke(input_)
        except Exception as exc:  # noqa: BLE001 — any transient API failure should retry
            last_exc = exc
            if attempt < max_attempts - 1:
                time.sleep(base_delay * (2**attempt))
    raise LLMUnavailableError(str(last_exc)) from last_exc
