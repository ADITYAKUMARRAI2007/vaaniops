from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from app.core.ledger import now_ist_iso
from app.core.sanitize import sanitize_obj
from app.store.db import get_conn


def make_cache_key(stage: str, payload: dict[str, Any]) -> str:
    canonical = json.dumps({"stage": stage, "payload": payload}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def get_cached(cache_key: str, db_path: Path | None = None) -> dict[str, Any] | None:
    with get_conn(db_path) as conn:
        row = conn.execute(
            "SELECT response_json FROM cache WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
        if not row:
            return None
        conn.execute("UPDATE cache SET hits = hits + 1 WHERE cache_key = ?", (cache_key,))
    return json.loads(row["response_json"])


def set_cached(
    cache_key: str,
    stage: str,
    data: dict[str, Any],
    db_path: Path | None = None,
) -> None:
    sanitized = sanitize_obj(data)
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO cache (cache_key, stage, created_at, response_json, hits)
            VALUES (?, ?, ?, ?, COALESCE((SELECT hits FROM cache WHERE cache_key = ?), 0))
            """,
            (cache_key, stage, now_ist_iso(), json.dumps(sanitized, ensure_ascii=False), cache_key),
        )
