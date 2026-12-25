from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.core.guard import check_and_record_rate_limit, check_budget_guard, hash_ip
from app.pipeline.modes.caretone import run_caretone_brief, run_caretone_qa

router = APIRouter(prefix="/api/caretone")


class CareToneBriefRequest(BaseModel):
    preset_id: str | None = "caretone_discharge_diabetes"
    document_id: str | None = None
    document_text: str | None = Field(default=None, max_length=12000)
    language: str = "hi-IN"
    voice: str | None = None
    allow_recorded_fallback: bool = True
    bypass_cache: bool = False


class CareToneQaRequest(BaseModel):
    document_id: str | None = None
    preset_id: str | None = "caretone_discharge_diabetes"
    document_text: str | None = Field(default=None, max_length=12000)
    language: str = "hi-IN"
    question_text: str = Field(..., max_length=500)
    voice: str | None = None
    speak_answer: bool = True
    bypass_cache: bool = False


@router.post("/brief")
def caretone_brief(payload: CareToneBriefRequest, request: Request) -> dict:
    session_id = getattr(request.state, "session_id", "anon")
    ip_hash = hash_ip(request.client.host if request.client else None)
    check_and_record_rate_limit(ip_hash=ip_hash, session_id=session_id)
    check_budget_guard(estimated_cost=2.2)

    return run_caretone_brief(
        session_id=session_id,
        ip_hash=ip_hash,
        preset_id=payload.preset_id,
        document_id=payload.document_id,
        document_text=payload.document_text,
        language=payload.language,
        voice=payload.voice,
        bypass_cache=payload.bypass_cache,
    )


@router.post("/qa")
def caretone_qa(payload: CareToneQaRequest, request: Request) -> dict:
    session_id = getattr(request.state, "session_id", "anon")
    ip_hash = hash_ip(request.client.host if request.client else None)
    check_and_record_rate_limit(ip_hash=ip_hash, session_id=session_id)
    check_budget_guard(estimated_cost=2.2 if payload.speak_answer else 0.8)

    return run_caretone_qa(
        session_id=session_id,
        ip_hash=ip_hash,
        preset_id=payload.preset_id,
        document_id=payload.document_id,
        document_text=payload.document_text,
        language=payload.language,
        question_text=payload.question_text,
        voice=payload.voice,
        speak_answer=payload.speak_answer,
        bypass_cache=payload.bypass_cache,
    )
