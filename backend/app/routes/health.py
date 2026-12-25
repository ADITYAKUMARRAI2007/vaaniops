from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.core.ledger import get_credit_summary, now_ist_iso
from app.store.db import get_conn

router = APIRouter()


@router.get("/health")
def health() -> dict:
    db_ok = True
    trace_count = 0
    try:
        with get_conn() as conn:
            row = conn.execute("SELECT COUNT(*) AS c FROM traces").fetchone()
            trace_count = int(row["c"])
    except Exception:
        db_ok = False

    env_presence = settings.env_presence()
    can_live = settings.has_api_key and settings.has_tts_model and db_ok
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "vaaniops",
        "version": settings.app_version,
        "time": now_ist_iso(),
        "db": {"ok": db_ok, "traces": trace_count},
        "env": env_presence,
        "credits": get_credit_summary(),
        "modes": {
            "empathcall": "live" if can_live else "disabled",
            "dubforge": "live" if can_live else "disabled",
            "caretone": "live" if can_live else "disabled",
        },
        "recorded_presets": len(list((settings.repo_root / "presets" / "recorded").glob("*.json"))) if (settings.repo_root / "presets" / "recorded").exists() else 0,
    }
