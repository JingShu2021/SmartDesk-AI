"""Unit tests for the shared LLM retry/fallback helper."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from src.llm_utils import LLMUnavailableError, invoke_with_retry


def test_invoke_with_retry_succeeds_on_first_try():
    runnable = MagicMock()
    runnable.invoke.return_value = "ok"

    result = invoke_with_retry(runnable, "input")

    assert result == "ok"
    assert runnable.invoke.call_count == 1


def test_invoke_with_retry_recovers_after_transient_failures():
    runnable = MagicMock()
    runnable.invoke.side_effect = [ConnectionError("boom"), ConnectionError("boom"), "ok"]

    result = invoke_with_retry(runnable, "input", base_delay=0.001)

    assert result == "ok"
    assert runnable.invoke.call_count == 3


def test_invoke_with_retry_raises_llm_unavailable_after_exhausting_attempts():
    runnable = MagicMock()
    runnable.invoke.side_effect = ConnectionError("still down")

    with pytest.raises(LLMUnavailableError):
        invoke_with_retry(runnable, "input", max_attempts=3, base_delay=0.001)

    assert runnable.invoke.call_count == 3
