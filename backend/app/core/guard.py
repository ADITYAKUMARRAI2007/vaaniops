from __future__ import annotations

import hashlib
import time
from pathlib import Path

from app.config import settings
from app.core.errors import AppError
from app.core.ledger import get_credit_summary
from app.store.db import get_conn


def hash_ip(ip: str | None) -> str:
    raw = (ip or "unknown").strip()
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def check_and_record_rate_limit(
    *,
    ip_hash: str,
    session_id: str,
    limit_per_min: int | None = None,
    session_cap: int | None = None,
    db_path: Path | None = None,
) -> None:
    now = time.time()
    window_start = now - 60.0
    session_window_start = now - 3600.0
    ip_limit = limit_per_min if limit_per_min is not None else settings.rate_limit_per_min
    sess_limit = session_cap if session_cap is not None else settings.session_cap

    with get_conn(db_path) as conn:
        # Prune stale entries older than 1 hour
        conn.execute("DELETE FROM rate_limits WHERE ts < ?", (session_window_start,))

        ip_count = conn.execute(
            "SELECT COUNT(*) AS c FROM rate_limits WHERE key = ? AND ts >= ?",
            (f"ip:{ip_hash}", window_start),
        ).fetchone()["c"]
        if ip_count >= ip_limit:
            raise AppError(
                "RATE_LIMITED",
                "Rate limit reached for live calls. Please wait a moment and try again.",
                status_code=429,
                retryable=True,
            )

        sess_count = conn.execute(
            "SELECT COUNT(*) AS c FROM rate_limits WHERE key = ? AND ts >= ?",
            (f"sess:{session_id}", session_window_start),
        ).fetchone()["c"]
        if sess_count >= sess_limit:
            raise AppError(
                "RATE_LIMITED",
                "Session live-call cap reached to protect hackathon credits.",
                status_code=429,
                retryable=False,
            )

        conn.execute("INSERT INTO rate_limits (key, ts) VALUES (?, ?)", (f"ip:{ip_hash}", now))
        conn.execute("INSERT INTO rate_limits (key, ts) VALUES (?, ?)", (f"sess:{session_id}", now))


def check_budget_guard(estimated_cost: float = 2.0, db_path: Path | None = None) -> None:
    summary = get_credit_summary(db_path=db_path)
    if (summary["estimated_used"] or 0.0) + estimated_cost > settings.total_credit_cap:
        raise AppError(
            "BUDGET_EXHAUSTED",
            "Total hackathon credit safety cap reached. Cached runs remain available.",
            status_code=429,
            retryable=False,
        )
    if (summary["today_used_estimated"] or 0.0) + estimated_cost > settings.daily_credit_cap:
        raise AppError(
            "BUDGET_EXHAUSTED",
            "Daily credit safety cap reached. Cached runs remain available.",
            status_code=429,
            retryable=False,
        )
