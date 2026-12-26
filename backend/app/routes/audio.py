from __future__ import annotations

import re
import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import Response

from app.config import settings
from app.core.errors import AppError
from app.core.guard import check_and_record_rate_limit, check_budget_guard, hash_ip
from app.core.ledger import record_credit_usage
from app.core.validate import validate_language
from app.sarvam.sarvam_client import stt_transcribe
from app.store.db import get_conn

router = APIRouter(prefix="/api/audio")

ALLOWED_AUDIO_MIMES = {
    "audio/wav",
    "audio/x-wav",
    "audio/webm",
    "audio/ogg",
    "audio/mp4",
    "audio/mpeg",
}
MAX_AUDIO_UPLOAD_BYTES = 5 * 1024 * 1024


_SAFE_AUDIO_REF_RE = re.compile(r"^aud_[a-zA-Z0-9]{4,32}$")


def _safe_resolve_under(candidate: Path, allowed_roots: list[Path]) -> Path | None:
    resolved = candidate.resolve()
    for root in allowed_roots:
        if resolved.is_relative_to(root.resolve()) and resolved.is_file():
            return resolved
    return None


@router.get("/{audio_ref}")
def get_audio(audio_ref: str) -> Response:
    if not _SAFE_AUDIO_REF_RE.match(audio_ref):
        raise AppError("NOT_FOUND", "Invalid audio reference.", status_code=404)

    allowed_roots = [settings.audio_dir, settings.repo_root / "presets" / "recorded"]
    with get_conn() as conn:
        row = conn.execute(
            "SELECT mime, file_path FROM audio WHERE audio_ref = ?",
            (audio_ref,),
        ).fetchone()
    mime_type = "audio/wav"
    file_path: Path | None = None
    if row:
        mime_type = row["mime"] or "audio/wav"
        file_path = _safe_resolve_under(Path(row["file_path"]), allowed_roots)
        if file_path is None:
            file_path = _safe_resolve_under(settings.audio_dir / f"{audio_ref}.wav", allowed_roots)

    if file_path is None:
        file_path = _safe_resolve_under(
            settings.repo_root / "presets" / "recorded" / f"{audio_ref}.wav",
            allowed_roots,
        )

    if file_path is None:
        raise AppError("NOT_FOUND", f"Audio clip '{audio_ref}' not found.", status_code=404)

    return Response(
        content=file_path.read_bytes(),
        media_type=mime_type,
        headers={
            "Cache-Control": "public, max-age=3600",
            "Accept-Ranges": "bytes",
        },
    )


@router.post("/transcribe")
async def transcribe_audio(
    request: Request,
    file: UploadFile = File(...),
    language: str = Form("hi-IN"),
    purpose: str = Form("empathcall_agent"),
) -> dict:
    session_id = getattr(request.state, "session_id", "anon")
    ip_hash = hash_ip(request.client.host if request.client else None)

    check_and_record_rate_limit(ip_hash=ip_hash, session_id=session_id)
    check_budget_guard(estimated_cost=0.6)

    if language != "unknown":
        validate_language(language)

    mime = (file.content_type or "audio/wav").split(";")[0].strip().lower()
    if mime not in ALLOWED_AUDIO_MIMES:
        raise AppError(
            "UNSUPPORTED_FILE",
            f"Unsupported audio MIME type '{mime}'. Upload WAV, WebM, OGG, MP4, or MP3.",
            status_code=415,
        )

    raw = await file.read()
    if not raw:
        raise AppError("INVALID_INPUT", "Uploaded audio file is empty.", status_code=400)
    if len(raw) > MAX_AUDIO_UPLOAD_BYTES:
        raise AppError("FILE_TOO_LARGE", "Audio file exceeds 5 MB limit.", status_code=413)

    stt_res = stt_transcribe(
        audio_bytes=raw,
        filename=file.filename or "upload.wav",
        mime_type=mime,
        language_code=language,
        mode="transcribe",
    )
    record_credit_usage(
        session_id=session_id,
        ip_hash=ip_hash,
        stage="stt",
        status="ok",
        request_id=stt_res.request_id,
    )

    return {
        "audio_ref": f"aud_up_{uuid.uuid4().hex[:10]}",
        "purpose": purpose,
        "transcript": stt_res.transcript,
        "language_code": stt_res.language_code or language,
        "stt_request_id": stt_res.request_id,
        "stt_latency_ms": stt_res.latency_ms,
        "source": "live",
    }
