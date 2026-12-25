from __future__ import annotations

import json

from fastapi import APIRouter

from app.config import settings
from app.core.errors import AppError
from app.core.sanitize import sanitize_obj
from app.pipeline.modes.empathcall import load_presets_data

router = APIRouter(prefix="/api")


@router.get("/presets")
def get_presets() -> dict:
    return load_presets_data()


@router.get("/presets/{preset_id}/recorded")
def get_recorded_preset(preset_id: str) -> dict:
    if not preset_id.replace("_", "").isalnum():
        raise AppError("NOT_FOUND", "Invalid preset_id.", status_code=404)
    rec_path = settings.repo_root / "presets" / "recorded" / f"{preset_id}.json"
    if not rec_path.exists():
        raise AppError(
            "NOT_FOUND",
            f"No recorded fallback run available for preset '{preset_id}'.",
            status_code=404,
        )
    data = json.loads(rec_path.read_text(encoding="utf-8"))
    return sanitize_obj(data)
