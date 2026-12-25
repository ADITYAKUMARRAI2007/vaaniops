from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.errors import AppError

router = APIRouter(prefix="/api/caretone")


class CareToneBriefRequest(BaseModel):
    preset_id: str | None = "caretone_discharge_diabetes"
    document_id: str | None = None
    language: str = "hi-IN"
    voice: str | None = None
    allow_recorded_fallback: bool = True


class CareToneQaRequest(BaseModel):
    document_id: str | None = None
    preset_id: str | None = "caretone_discharge_diabetes"
    language: str = "hi-IN"
    question_text: str | None = None
    voice: str | None = None
    speak_answer: bool = True


@router.post("/brief")
def caretone_brief(_: CareToneBriefRequest) -> dict:
    raise AppError(
        "NOT_IMPLEMENTED",
        "CareTone live Document AI + grounded voice briefing is scheduled for Day-2 wiring. No mocked outputs are returned.",
        status_code=501,
        retryable=False,
    )


@router.post("/qa")
def caretone_qa(_: CareToneQaRequest) -> dict:
    raise AppError(
        "NOT_IMPLEMENTED",
        "CareTone grounded Q&A is scheduled for Day-2 wiring. No mocked outputs are returned.",
        status_code=501,
        retryable=False,
    )
