from __future__ import annotations

import json
import logging
from typing import Any

from app.config import settings
from app.core.sanitize import sanitize_obj
from app.store.db import get_conn

logger = logging.getLogger("vaaniops.seed")

RECORDED_PRESET_IDS = (
    "empathcall_upi_fraud_hi",
    "dubforge_d2c_serum",
    "caretone_discharge_diabetes",
)
SEED_SESSION_ID = "recorded_seed"


def _collect_probes(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Pull every probe trace out of a recorded preset payload (top-level, turns, results)."""
    found: list[dict[str, Any]] = []
    if isinstance(payload.get("probe"), dict):
        found.append(payload["probe"])
    for key in ("recorded_turns", "results"):
        for item in payload.get(key) or []:
            if isinstance(item, dict) and isinstance(item.get("probe"), dict):
                found.append(item["probe"])
    return found


def load_recorded_probes() -> list[dict[str, Any]]:
    rec_dir = settings.repo_root / "presets" / "recorded"
    probes: dict[str, dict[str, Any]] = {}
    for preset_id in RECORDED_PRESET_IDS:
        path = rec_dir / f"{preset_id}.json"
        if not path.exists():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            logger.warning("Skipping unreadable recorded preset %s", preset_id)
            continue
        for probe in _collect_probes(payload):
            probe_id = probe.get("probe_id")
            if not probe_id or probe_id in probes:
                continue
            trace = dict(probe)
            # Always mark seeded rows as recorded so the drawer shows the RECORDED badge
            # and /api/traces exposes them to every session.
            trace["source"] = "recorded"
            trace["recorded_preset_id"] = preset_id
            probes[probe_id] = trace
    return list(probes.values())


def seed_recorded_traces() -> int:
    """Insert verified recorded preset runs into traces only when the table is empty.

    Idempotent: if any trace already exists (seeded earlier or produced by a live run),
    nothing is inserted and nothing is overwritten. Returns the number of rows inserted.
    """
    with get_conn() as conn:
        existing = int(conn.execute("SELECT COUNT(*) AS c FROM traces").fetchone()["c"])
    if existing > 0:
        return 0

    recorded = load_recorded_probes()
    if not recorded:
        return 0

    inserted = 0
    with get_conn() as conn:
        # Re-check inside the write transaction so concurrent startups cannot double-seed.
        conn.execute("BEGIN IMMEDIATE")
        existing = int(conn.execute("SELECT COUNT(*) AS c FROM traces").fetchone()["c"])
        if existing > 0:
            return 0
        for trace in recorded:
            sanitized = sanitize_obj(trace)
            failed = 1 if any(not c.get("pass", True) for c in sanitized.get("checks", [])) else 0
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO traces
                (probe_id, run_id, session_id, mode, language, source, severity, failed, created_at, trace_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sanitized["probe_id"],
                    sanitized.get("run_id"),
                    SEED_SESSION_ID,
                    sanitized.get("mode"),
                    sanitized.get("language"),
                    "recorded",
                    sanitized.get("severity", "none"),
                    failed,
                    sanitized.get("timestamp") or sanitized.get("recorded_at"),
                    json.dumps(sanitized, ensure_ascii=False),
                ),
            )
            inserted += cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
    logger.info("Seeded %d recorded traces", inserted)
    return inserted
