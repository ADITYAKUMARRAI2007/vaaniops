from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.config import settings
from app.store.db import get_conn

IST = timezone(timedelta(hours=5, minutes=30))

# Estimated per-call Indus credits (design estimates until reconciled against Indus dashboard)
STAGE_CREDIT_ESTIMATES: dict[str, float] = {
    "llm_105b": 0.4,
    "tts": 1.0,
    "stt": 0.5,
    "mayura": 0.3,
    "prism": 0.2,
    "doc_ai": 1.5,
}


def now_ist_iso() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


def today_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d")


def record_credit_usage(
    *,
    session_id: str,
    ip_hash: str,
    stage: str,
    status: str,
    request_id: str | None = None,
    estimated_credits: float | None = None,
    db_path: Path | None = None,
) -> float:
    cost = STAGE_CREDIT_ESTIMATES.get(stage, 0.5) if estimated_credits is None else float(estimated_credits)
    if status != "ok":
        cost = 0.0
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO credit_ledger (ts, day_ist, session_id, ip_hash, stage, estimated_credits, status, request_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (now_ist_iso(), today_ist(), session_id, ip_hash, stage, cost, status, request_id),
        )
    return cost


def get_credit_summary(db_path: Path | None = None) -> dict[str, float | None]:
    with get_conn(db_path) as conn:
        total_row = conn.execute(
            "SELECT COALESCE(SUM(estimated_credits), 0.0) AS s FROM credit_ledger"
        ).fetchone()
        today_row = conn.execute(
            "SELECT COALESCE(SUM(estimated_credits), 0.0) AS s FROM credit_ledger WHERE day_ist = ?",
            (today_ist(),),
        ).fetchone()
    total_used = round(float(total_row["s"]), 2)
    today_used = round(float(today_row["s"]), 2)
    return {
        "budget_total": 1000.0,
        "estimated_used": total_used,
        "remaining_estimated": round(max(0.0, 1000.0 - total_used), 2),
        "today_used_estimated": today_used,
        "today_remaining_estimated": round(max(0.0, settings.daily_credit_cap - today_used), 2),
        "reconciled_balance": None,
    }
