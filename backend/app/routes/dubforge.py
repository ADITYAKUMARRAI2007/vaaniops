from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.errors import AppError
from app.core.ledger import STAGE_CREDIT_ESTIMATES

router = APIRouter(prefix="/api/dubforge")


class ProtectedTerms(BaseModel):
    brands: list[str] = Field(default_factory=list)
    skus: list[str] = Field(default_factory=list)
    inr_prices: list[str] = Field(default_factory=list)


class DubForgeRequest(BaseModel):
    preset_id: str | None = "dubforge_d2c_serum"
    document_id: str | None = None
    script: str | None = Field(default=None, max_length=2000)
    source_language: str = "en-IN"
    target_languages: list[str] = Field(default_factory=lambda: ["hi-IN", "ta-IN", "bn-IN"])
    voice: str | None = None
    direction_tags: list[str] = Field(default_factory=lambda: ["<happy>"])
    protected_terms: ProtectedTerms = Field(default_factory=ProtectedTerms)
    estimate_only: bool = True
    allow_recorded_fallback: bool = True


@router.post("/dub")
def dubforge_dub(payload: DubForgeRequest) -> dict:
    if len(payload.target_languages) > 3:
        raise AppError(
            "BATCH_TOO_LARGE",
            "DubForge allows at most 3 target languages per request to protect credits.",
            status_code=400,
            retryable=False,
        )

    n = len(payload.target_languages)
    est = round(
        STAGE_CREDIT_ESTIMATES["llm_105b"]
        + n * (STAGE_CREDIT_ESTIMATES["mayura"] + STAGE_CREDIT_ESTIMATES["tts"] + STAGE_CREDIT_ESTIMATES["stt"]),
        2,
    )
    if payload.estimate_only:
        return {
            "status": "day2_scaffold",
            "estimate": {
                "llm_calls": 1,
                "translate_calls": n,
                "tts_calls": n,
                "stt_calls": n,
                "estimated_credits": est,
                "allowed": n <= 3,
            },
            "note": "DubForge live multi-language dubbing pipeline is scheduled for Day-2 wiring. No mocked outputs are returned.",
        }

    raise AppError(
        "NOT_IMPLEMENTED",
        "DubForge live dubbing is scheduled for Day-2 wiring (Day-1 vertical slice covers EmpathCall live end-to-end). Use estimate_only=true to inspect credit estimates.",
        status_code=501,
        retryable=False,
    )
