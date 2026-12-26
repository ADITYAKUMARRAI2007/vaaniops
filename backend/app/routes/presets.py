from __future__ import annotations

import json
import re

from fastapi import APIRouter

from app.config import settings
from app.core.errors import AppError
from app.core.sanitize import sanitize_obj
from app.pipeline.modes.empathcall import load_presets_data

router = APIRouter(prefix="/api")

_SAFE_PRESET_ID_RE = re.compile(r"^[a-zA-Z0-9_]{1,64}$")


@router.get("/presets")
def get_presets() -> dict:
    return load_presets_data()


@router.get("/presets/{preset_id}/recorded")
def get_recorded_preset(preset_id: str) -> dict:
    if not _SAFE_PRESET_ID_RE.match(preset_id):
        raise AppError("NOT_FOUND", "Invalid preset_id.", status_code=404)
    base_dir = (settings.repo_root / "presets" / "recorded").resolve()
    rec_path = (base_dir / f"{preset_id}.json").resolve()
    if not rec_path.is_relative_to(base_dir) or not rec_path.is_file():
        raise AppError(
            "NOT_FOUND",
            f"No recorded fallback run available for preset '{preset_id}'.",
            status_code=404,
        )
    data = json.loads(rec_path.read_text(encoding="utf-8"))
    return sanitize_obj(data)
