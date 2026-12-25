from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.core.guard import check_and_record_rate_limit, check_budget_guard, hash_ip
from app.pipeline.modes.empathcall import run_empathcall_turn

router = APIRouter(prefix="/api/empathcall")


class HistoryTurn(BaseModel):
    role: Literal["customer", "agent"]
    text: str = Field(..., max_length=1000)


class AgentReplyInput(BaseModel):
    text: str | None = Field(default=None, max_length=800)
    audio_ref: str | None = None


class EmpathCallTurnRequest(BaseModel):
    session_id: str | None = None
    preset_id: str | None = "empathcall_upi_fraud_hi"
    document_id: str | None = None
    scenario: str | None = Field(default=None, max_length=1000)
    language: str = "hi-IN"
    voice: str | None = None
    history: list[HistoryTurn] = Field(default_factory=list)
    agent_reply: AgentReplyInput | None = None
    emotion_state: str = "angry"
    allow_recorded_fallback: bool = True
    bypass_cache: bool = False


@router.post("/turn")
def empathcall_turn(payload: EmpathCallTurnRequest, request: Request) -> dict:
    session_id = payload.session_id or getattr(request.state, "session_id", "anon")
    ip_hash = hash_ip(request.client.host if request.client else None)

    check_and_record_rate_limit(ip_hash=ip_hash, session_id=session_id)
    check_budget_guard(estimated_cost=2.0)

    return run_empathcall_turn(
        session_id=session_id,
        ip_hash=ip_hash,
        preset_id=payload.preset_id,
        scenario=payload.scenario,
        language=payload.language,
        voice=payload.voice,
        history=[h.model_dump() for h in payload.history],
        agent_reply_text=payload.agent_reply.text if payload.agent_reply else None,
        emotion_state=payload.emotion_state,
        bypass_cache=payload.bypass_cache,
    )
