from __future__ import annotations

from fastapi import APIRouter

from app.pipeline.modes.empathcall import load_presets_data

router = APIRouter(prefix="/api")


@router.get("/presets")
def get_presets() -> dict:
    return load_presets_data()
