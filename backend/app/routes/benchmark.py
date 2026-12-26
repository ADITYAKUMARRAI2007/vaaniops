from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.config import settings
from app.core.errors import AppError
from app.core.ledger import now_ist_iso
from app.core.sanitize import sanitize_obj, sanitize_text
from app.core.validate import HUMAN_LABELS
from app.store.db import get_conn

router = APIRouter(prefix="/api/benchmark")

_SAFE_WAV_RE = re.compile(r"^[a-zA-Z0-9_-]+\.wav$")


class BenchmarkLabelRequest(BaseModel):
    label: str = Field(..., min_length=1, max_length=32)
    notes: str | None = Field(default=None, max_length=500)


def _benchmark_json_path() -> Path:
    return settings.repo_root / "presets" / "recorded" / "benchmark_results.json"


def _benchmark_audio_dir() -> Path:
    return settings.repo_root / "presets" / "recorded" / "benchmark_audio"


def _load_benchmark_data() -> dict:
    p = _benchmark_json_path()
    if not p.is_file():
        raise AppError("NOT_FOUND", "Benchmark dataset not found.", status_code=404)
    return sanitize_obj(json.loads(p.read_text(encoding="utf-8")))


@router.get("")
def get_benchmark() -> dict:
    data = _load_benchmark_data()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT target_id, label, notes FROM human_labels WHERE target_type = 'benchmark'"
        ).fetchall()
    labels_map = {r["target_id"]: (r["label"], r["notes"]) for r in rows}

    label_counts: Counter[str] = Counter()
    for case in data.get("cases", []):
        cid = case["case_id"]
        lbl, notes = labels_map.get(cid, (case.get("human_label", "Unlabeled"), None))
        case["human_label"] = lbl
        case["human_notes"] = sanitize_text(notes) if notes else None
        if lbl != "Unlabeled":
            label_counts[lbl] += 1

    data.setdefault("summary", {})
    data["summary"]["human_labeled_count"] = sum(label_counts.values())
    data["summary"]["by_human_label"] = dict(label_counts)
    return sanitize_obj(data)


@router.post("/{case_id}/label")
def label_benchmark_case(case_id: str, payload: BenchmarkLabelRequest) -> dict:
    if payload.label not in HUMAN_LABELS:
        raise AppError(
            "INVALID_INPUT",
            f"Unsupported human_label '{payload.label}'. Allowed: {', '.join(HUMAN_LABELS)}.",
            status_code=400,
        )
    data = _load_benchmark_data()
    valid_ids = {c["case_id"] for c in data.get("cases", [])}
    if case_id not in valid_ids:
        raise AppError("NOT_FOUND", f"Benchmark case '{case_id}' not found.", status_code=404)

    updated_at = now_ist_iso()
    notes = sanitize_text(payload.notes.strip()) if payload.notes and payload.notes.strip() else None
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO human_labels (target_type, target_id, label, notes, updated_at)
            VALUES ('benchmark', ?, ?, ?, ?)
            ON CONFLICT(target_type, target_id) DO UPDATE SET
                label = excluded.label,
                notes = excluded.notes,
                updated_at = excluded.updated_at
            """,
            (case_id, payload.label, notes, updated_at),
        )
    return {
        "case_id": case_id,
        "human_label": payload.label,
        "human_notes": notes,
        "updated_at": updated_at,
    }


@router.get("/audio/{filename}")
def get_benchmark_audio(filename: str) -> Response:
    if not _SAFE_WAV_RE.match(filename) or ".." in filename or "/" in filename or "\\" in filename:
        raise AppError("INVALID_INPUT", "Invalid audio filename.", status_code=400)
    base_dir = _benchmark_audio_dir().resolve()
    wav_path = (base_dir / filename).resolve()
    if not wav_path.is_relative_to(base_dir):
        raise AppError("INVALID_INPUT", "Invalid audio path.", status_code=400)
    if not wav_path.is_file():
        raise AppError("NOT_FOUND", f"Benchmark audio '{filename}' not found.", status_code=404)
    return Response(
        content=wav_path.read_bytes(),
        media_type="audio/wav",
        headers={
            "Cache-Control": "public, max-age=3600",
            "Accept-Ranges": "bytes",
        },
    )
