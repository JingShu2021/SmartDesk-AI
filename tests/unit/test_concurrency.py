"""Regression test for concurrent employees without significant
degradation and the WAL-mode fix in src/db.py.

Without `busy_timeout` + best-effort WAL-mode setup, concurrent first-time
connections to a fresh SQLite file raised `sqlite3.OperationalError: database
is locked` under even moderate thread counts (observed directly at 20-25
concurrent connections during development) — a real risk given every audit
log write and OTP issue/check opens a fresh connection (src/db.py
get_connection is not cached, by design, since the checkpointer's connection
is the one long-lived exception).
"""

from __future__ import annotations

import concurrent.futures

from src.audit.logger import get_audit_log, log_action
from src.identity import store
from src.models.schemas import AuditAction


def test_concurrent_audit_writes_do_not_lock_the_database():
    def worker(i: int) -> None:
        log_action(f"user{i}@example.com", AuditAction.KB_ANSWER, target=f"q{i}", outcome="success")

    with concurrent.futures.ThreadPoolExecutor(max_workers=25) as executor:
        list(executor.map(worker, range(100)))

    assert len(get_audit_log()) == 100


def test_concurrent_otp_issue_and_check_do_not_lock_the_database():
    def worker(i: int) -> str:
        email = f"user{i}@example.com"
        code = store.issue_code(email)
        return store.check_code(email, code)

    with concurrent.futures.ThreadPoolExecutor(max_workers=25) as executor:
        results = list(executor.map(worker, range(100)))

    assert all(r == "ok" for r in results)
