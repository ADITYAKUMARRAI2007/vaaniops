from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.core.errors import AppError
from app.core.guard import check_and_record_rate_limit, check_budget_guard, hash_ip
from app.core.ledger import STAGE_CREDIT_ESTIMATES
from app.core.validate import MAX_DUB_LANGUAGES
from app.pipeline.modes.dubforge import run_dubforge_dub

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
    target_languages: list[str] = Field(default_factory=lambda: ["hi-IN", "ta-IN"])
    voice: str | None = None
    direction_tags: list[str] = Field(default_factory=lambda: ["<happy>"])
    protected_terms: ProtectedTerms = Field(default_factory=ProtectedTerms)
    stt_mode: Literal["codemix", "verbatim"] = "codemix"
    estimate_only: bool = False
    allow_recorded_fallback: bool = True
    bypass_cache: bool = False


@router.post("/dub")
def dubforge_dub(payload: DubForgeRequest, request: Request) -> dict:
    if len(payload.target_languages) > MAX_DUB_LANGUAGES:
        raise AppError(
            "BATCH_TOO_LARGE",
            f"DubForge allows at most {MAX_DUB_LANGUAGES} target languages per request to protect credits.",
            status_code=400,
            retryable=False,
        )

    n = len(payload.target_languages)
    est = round(
        n * (STAGE_CREDIT_ESTIMATES["mayura"] + STAGE_CREDIT_ESTIMATES["tts"] + STAGE_CREDIT_ESTIMATES["stt"]),
        2,
    )
    if payload.estimate_only:
        return {
            "status": "estimate",
            "estimate": {
                "llm_calls": 0,
                "translate_calls": n,
                "tts_calls": n,
                "stt_calls": n,
                "estimated_credits": est,
                "allowed": 1 <= n <= MAX_DUB_LANGUAGES,
            },
            "note": "Zero credits spent for this pre-flight estimate.",
        }

    session_id = getattr(request.state, "session_id", "anon")
    ip_hash = hash_ip(request.client.host if request.client else None)
    check_and_record_rate_limit(ip_hash=ip_hash, session_id=session_id)
    check_budget_guard(estimated_cost=max(1.5, est))

    return run_dubforge_dub(
        session_id=session_id,
        ip_hash=ip_hash,
        preset_id=payload.preset_id,
        document_id=payload.document_id,
        script=payload.script,
        source_language=payload.source_language,
        target_languages=payload.target_languages,
        voice=payload.voice,
        direction_tags=payload.direction_tags,
        brands=payload.protected_terms.brands,
        skus=payload.protected_terms.skus,
        inr_prices=payload.protected_terms.inr_prices,
        stt_mode=payload.stt_mode,
        bypass_cache=payload.bypass_cache,
    )
