"""Shared test isolation.

Two independent things get isolated here:

1. Process-wide `@lru_cache`d singletons (get_settings, get_checkpointer,
   get_kb_store, get_cache_store, get_embeddings) — a single compiled instance
   is reused across Streamlit reruns in production, but left unmanaged in
   tests that same caching leaks state between tests: a SQLite checkpoint file
   or Chroma collection from one test is silently reused by the next, and
   cached Settings/store objects can outlive the tmp directory they pointed
   at.

2. The developer's *real* `.env` file. `src.config.get_settings()` calls
   `load_dotenv()` and Pydantic's `Settings` model also reads `env_file=".env"`
   directly — both independently pull in whatever is actually in the repo's
   `.env` (real Jira/SMTP/OpenAI values once someone's done real setup work,
   per this project's chat history). Without neutralizing both of those, tests
   that don't explicitly override a given field silently inherit whatever the
   developer's local `.env` happens to contain that day — e.g.
   `JIRA_REQUESTER_EMAIL_FIELD` defaults to `"customfield_10050"` in code, but
   a test asserting that default broke the moment the real `.env` was updated
   with an actual field ID during Jira setup. Tests must be fully deterministic
   regardless of local `.env` contents.

This autouse fixture gives every test function its own SQLite + Chroma paths,
a real-.env-free settings environment (every field pinned to a known test
value), and clears every relevant cache before and after — so tests are
isolated regardless of which other tests ran in the same process, and
regardless of what's sitting in the repo's `.env` file.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

# Every Settings field (src/config.py), pinned to match that class's own
# defaults — not arbitrary "test-looking" values — so no test ever depends on
# what's actually in the developer's .env file, and existing tests written
# against the documented defaults (e.g. JIRA_PROJECT_KEY="SMARTDESK",
# JIRA_REQUESTER_EMAIL_FIELD="customfield_10050") keep passing. Paths are
# overridden per-test below with a fresh tmp_path.
_TEST_ENV = {
    "OPENAI_API_KEY": "test-openai-key",
    "ORG_EMAIL_DOMAIN": "example.com",
    "JIRA_BASE_URL": "https://test.atlassian.net",
    "JIRA_EMAIL": "bot@example.com",
    "JIRA_API_TOKEN": "test-jira-token",
    "JIRA_PROJECT_KEY": "SMARTDESK",
    "JIRA_REQUESTER_EMAIL_FIELD": "customfield_10050",
    "SMTP_HOST": "",
    "SMTP_PORT": "587",
    "SMTP_USER": "",
    "SMTP_PASSWORD": "",
    "SMTP_FROM_ADDRESS": "SMARTDESK@example.com",
    "OTP_EXPIRY_MINUTES": "10",
    "OTP_MAX_ATTEMPTS_PER_HOUR": "5",
}


@pytest.fixture(autouse=True)
def _isolated_app_state(monkeypatch, tmp_path):
    import src.config as config_module
    import src.graph.checkpointer as checkpointer_module
    import src.rag.vectorstore as vectorstore_module

    for key, value in _TEST_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("SQLITE_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CHROMA_PERSIST_DIR", str(tmp_path / "chroma"))

    def _clear_all_caches():
        config_module.get_settings.cache_clear()
        checkpointer_module.get_checkpointer.cache_clear()
        vectorstore_module.get_embeddings.cache_clear()
        vectorstore_module.get_kb_store.cache_clear()
        vectorstore_module.get_cache_store.cache_clear()

    # Neutralize load_dotenv() so it can never pull the real .env's values in
    # for a field this fixture didn't already pin above.
    with patch("src.config.load_dotenv", return_value=None):
        _clear_all_caches()
        yield
        _clear_all_caches()
