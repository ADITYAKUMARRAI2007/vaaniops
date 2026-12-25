from __future__ import annotations

import json
from collections import Counter

from fastapi import APIRouter, Query, Request

from app.core.errors import AppError
from app.core.sanitize import sanitize_obj
from app.store.db import get_conn

router = APIRouter(prefix="/api/traces")


@router.get("")
def list_traces(
    request: Request,
    mode: str | None = None,
    language: str | None = None,
    source: str | None = None,
    failed_only: bool = False,
    all_sessions: bool = False,
    limit: int = Query(default=25, ge=1, le=100),
) -> dict:
    session_id = getattr(request.state, "session_id", "anon")
    clauses: list[str] = []
    params: list[object] = []

    if not all_sessions:
        clauses.append("(session_id = ? OR source = 'recorded')")
        params.append(session_id)
    if mode:
        clauses.append("mode = ?")
        params.append(mode)
    if language:
        clauses.append("language = ?")
        params.append(language)
    if source:
        clauses.append("source = ?")
        params.append(source)
    if failed_only:
        clauses.append("failed = 1")

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = f"SELECT trace_json FROM traces {where_sql} ORDER BY created_at DESC LIMIT ?"
    params.append(limit)

    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()

    items = []
    tax_counter: Counter[str] = Counter()
    failed_count = 0

    for row in rows:
        t = sanitize_obj(json.loads(row["trace_json"]))
        failed_checks = [c["name"] for c in t.get("checks", []) if not c.get("pass", True)]
        if failed_checks:
            failed_count += 1
        for tax in t.get("failure_taxonomy", []):
            tax_counter[tax] += 1
        items.append(
            {
                "probe_id": t["probe_id"],
                "run_id": t["run_id"],
                "mode": t["mode"],
                "timestamp": t["timestamp"],
                "language": t["language"],
                "voice": t["voice"],
                "source": t["source"],
                "tts_request_id": t.get("tts_request_id"),
                "stt_request_id": t.get("stt_request_id"),
                "tts_latency_ms": t.get("tts_latency_ms", 0),
                "stt_latency_ms": t.get("stt_latency_ms", 0),
                "warnings_count": len(t.get("tts_warnings") or []),
                "tts_warnings": t.get("tts_warnings") or [],
                "wer": t.get("wer", 0.0),
                "cer": t.get("cer", 0.0),
                "failed_checks": failed_checks,
                "severity": t.get("severity", "none"),
                "audio_ref": t.get("audio_ref"),
                "needs_human_review": bool((t.get("judge") or {}).get("needs_human_review", False)),
            }
        )

    return {
        "items": items,
        "next_cursor": None,
        "summary": {
            "probes": len(items),
            "failed": failed_count,
            "by_taxonomy": dict(tax_counter),
        },
    }


@router.get("/{probe_id}")
def get_trace(probe_id: str) -> dict:
    with get_conn() as conn:
        row = conn.execute("SELECT trace_json FROM traces WHERE probe_id = ?", (probe_id,)).fetchone()
    if not row:
        raise AppError("NOT_FOUND", f"Trace '{probe_id}' not found.", status_code=404)
    return sanitize_obj(json.loads(row["trace_json"]))
