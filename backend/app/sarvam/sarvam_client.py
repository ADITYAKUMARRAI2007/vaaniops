from __future__ import annotations

import base64
import io
import json
import os
import struct
import time
import wave
from dataclasses import dataclass
from typing import Any

from sarvamai import SarvamAI
from sarvamai.core.api_error import ApiError

from app.config import settings
from app.core.errors import AppError
from app.core.sanitize import sanitize_obj, sanitize_text


@dataclass
class ChatJsonResult:
    data: dict[str, Any]
    raw_content: str
    request_id: str | None
    latency_ms: int
    usage: dict[str, Any] | None


@dataclass
class TtsResult:
    audio_bytes: bytes
    audio_mime: str
    duration_ms: int
    sample_rate: int
    request_id: str | None
    warnings: list[str]
    latency_ms: int


@dataclass
class TranslateResult:
    translated_text: str
    source_language_code: str | None
    request_id: str | None
    latency_ms: int


@dataclass
class PrismResult:
    answers: dict[str, float]
    request_id: str | None
    latency_ms: int


@dataclass
class DocParseResult:
    text: str
    pages: int
    job_id: str | None
    request_id: str | None
    latency_ms: int


@dataclass
class SttResult:
    transcript: str
    language_code: str | None
    request_id: str | None
    latency_ms: int


def _make_client(timeout: float = 75.0) -> SarvamAI:
    api_key = settings.sarvam_api_key
    if not api_key:
        raise AppError(
            "UPSTREAM_AUTH",
            "Server Sarvam API configuration is missing.",
            status_code=502,
            retryable=False,
        )
    return SarvamAI(api_subscription_key=api_key, timeout=timeout)


def _map_api_error(exc: ApiError, stage: str) -> AppError:
    status = getattr(exc, "status_code", None) or 502
    body = getattr(exc, "body", None)
    req_id = None
    msg = f"Upstream {stage} error."
    if isinstance(body, dict):
        err = body.get("error") if isinstance(body.get("error"), dict) else body
        req_id = err.get("request_id")
        if err.get("message"):
            msg = str(err["message"])
    elif body:
        msg = str(body)[:300]

    msg = sanitize_text(msg)
    if status in (401, 403):
        return AppError(
            "UPSTREAM_AUTH",
            "Upstream authentication failed on server proxy.",
            status_code=502,
            retryable=False,
            request_id=req_id,
        )
    if status in (400, 422):
        return AppError(
            "UPSTREAM_REJECTED",
            f"Upstream rejected {stage} request: {msg}",
            status_code=422,
            retryable=False,
            request_id=req_id,
        )
    if status == 429:
        return AppError(
            "RATE_LIMITED",
            "Upstream rate limit reached. Please retry shortly.",
            status_code=429,
            retryable=True,
            request_id=req_id,
        )
    return AppError(
        "UPSTREAM_ERROR",
        f"Upstream {stage} returned HTTP {status}: {msg}",
        status_code=502,
        retryable=status >= 500,
        request_id=req_id,
    )


def _parse_wav_info(wav_bytes: bytes) -> tuple[int, int]:
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            duration_ms = int(round((frames / rate) * 1000)) if rate > 0 else 0
            return duration_ms, rate
    except Exception:
        return 0, 22050


def _strip_wav_non_audio_chunks(wav_bytes: bytes) -> bytes:
    """Keep only RIFF/WAVE fmt and data chunks so no unexpected metadata chunk can leak."""
    if len(wav_bytes) < 12 or wav_bytes[:4] != b"RIFF" or wav_bytes[8:12] != b"WAVE":
        return wav_bytes
    pos = 12
    kept = bytearray()
    while pos + 8 <= len(wav_bytes):
        chunk_id = wav_bytes[pos : pos + 4]
        chunk_size = struct.unpack("<I", wav_bytes[pos + 4 : pos + 8])[0]
        chunk_end = pos + 8 + chunk_size
        pad = chunk_size % 2
        if chunk_end > len(wav_bytes):
            return wav_bytes
        if chunk_id in (b"fmt ", b"data"):
            kept.extend(wav_bytes[pos : chunk_end + pad])
        pos = chunk_end + pad
    if not kept:
        return wav_bytes
    total_size = 4 + len(kept)
    return b"RIFF" + struct.pack("<I", total_size) + b"WAVE" + bytes(kept)


def chat_json(
    *,
    messages: list[dict[str, str]],
    max_tokens: int = 350,
    temperature: float = 0.4,
) -> ChatJsonResult:
    """Call sarvam-105b with JSON output. STRICTLY omits reasoning_effort (verified 400 if 'none')."""
    client = _make_client(timeout=45.0)
    t0 = time.perf_counter()
    try:
        resp = client.chat.completions(
            model="sarvam-105b",
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            response_format={"type": "json_object"},
            request_options={"max_retries": 0},
        )
    except ApiError as exc:
        raise _map_api_error(exc, "sarvam-105b") from exc
    except Exception as exc:
        raise AppError(
            "UPSTREAM_ERROR",
            f"Sarvam 105B call failed: {sanitize_text(str(exc))}",
            status_code=502,
            retryable=True,
        ) from exc

    latency_ms = int(round((time.perf_counter() - t0) * 1000))
    req_id = getattr(resp, "id", None)
    content = ""
    if getattr(resp, "choices", None):
        content = resp.choices[0].message.content or ""

    try:
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            raise ValueError("Expected JSON object")
    except Exception as exc:
        raise AppError(
            "MODEL_OUTPUT_INVALID",
            "Sarvam 105B returned non-JSON output.",
            status_code=502,
            retryable=True,
            request_id=req_id,
        ) from exc

    usage_dict = None
    if getattr(resp, "usage", None) is not None:
        usage_dict = {
            "prompt_tokens": getattr(resp.usage, "prompt_tokens", None),
            "completion_tokens": getattr(resp.usage, "completion_tokens", None),
            "total_tokens": getattr(resp.usage, "total_tokens", None),
        }

    return ChatJsonResult(
        data=sanitize_obj(parsed),
        raw_content=sanitize_text(content),
        request_id=sanitize_text(req_id) if req_id else None,
        latency_ms=latency_ms,
        usage=usage_dict,
    )


def tts_convert(
    *,
    text: str,
    language_code: str,
    speaker: str,
) -> TtsResult:
    """Call Sarvam's latest TTS model strictly from SARVAM_TTS_MODEL env var."""
    model_id = os.environ.get("SARVAM_TTS_MODEL", "").strip()
    if not model_id:
        raise AppError(
            "UPSTREAM_AUTH",
            "SARVAM_TTS_MODEL is not configured on the server.",
            status_code=502,
            retryable=False,
        )

    client = _make_client(timeout=75.0)
    t0 = time.perf_counter()
    try:
        resp = client.text_to_speech.convert(
            text=text,
            language_code=language_code,
            speaker=speaker,
            model=model_id,
            output_audio_codec="wav",
            request_options={"max_retries": 0},
        )
    except ApiError as exc:
        raise _map_api_error(exc, "tts") from exc
    except Exception as exc:
        raise AppError(
            "UPSTREAM_ERROR",
            f"TTS call failed: {sanitize_text(str(exc))}",
            status_code=502,
            retryable=True,
        ) from exc

    latency_ms = int(round((time.perf_counter() - t0) * 1000))
    req_id = getattr(resp, "request_id", None)
    audios = getattr(resp, "audios", None) or []
    if not audios:
        raise AppError(
            "UPSTREAM_ERROR",
            "TTS response contained no audio clips.",
            status_code=502,
            retryable=True,
            request_id=req_id,
        )

    raw_bytes = base64.b64decode(audios[0])
    clean_bytes = _strip_wav_non_audio_chunks(raw_bytes)
    duration_ms, sample_rate = _parse_wav_info(clean_bytes)

    raw_warnings = getattr(resp, "warnings", None)
    warnings_list: list[str] = []
    if isinstance(raw_warnings, list):
        warnings_list = [sanitize_text(str(w)) for w in raw_warnings if w is not None]
    elif raw_warnings:
        warnings_list = [sanitize_text(str(raw_warnings))]

    return TtsResult(
        audio_bytes=clean_bytes,
        audio_mime="audio/wav",
        duration_ms=duration_ms,
        sample_rate=sample_rate,
        request_id=sanitize_text(req_id) if req_id else None,
        warnings=warnings_list,
        latency_ms=latency_ms,
    )


def stt_transcribe(
    *,
    audio_bytes: bytes,
    filename: str = "clip.wav",
    mime_type: str = "audio/wav",
    language_code: str = "hi-IN",
    mode: str = "verbatim",
) -> SttResult:
    """Call Saaras v4 STT. Note: response has request_id, transcript, language_code (no warnings field)."""
    client = _make_client(timeout=45.0)
    t0 = time.perf_counter()
    try:
        kwargs: dict[str, Any] = {
            "file": (filename, audio_bytes, mime_type),
            "model": "saaras:v4",
            "mode": mode,
            "request_options": {"max_retries": 0},
        }
        if language_code and language_code != "unknown":
            kwargs["language_code"] = language_code
        resp = client.speech_to_text.transcribe(**kwargs)
    except ApiError as exc:
        raise _map_api_error(exc, "saaras-stt") from exc
    except Exception as exc:
        raise AppError(
            "UPSTREAM_ERROR",
            f"Saaras STT call failed: {sanitize_text(str(exc))}",
            status_code=502,
            retryable=True,
        ) from exc

    latency_ms = int(round((time.perf_counter() - t0) * 1000))
    req_id = getattr(resp, "request_id", None)
    transcript = getattr(resp, "transcript", "") or ""
    lang = getattr(resp, "language_code", None)

    return SttResult(
        transcript=sanitize_text(transcript),
        language_code=lang,
        request_id=sanitize_text(req_id) if req_id else None,
        latency_ms=latency_ms,
    )


def translate_text(
    *,
    text: str,
    source_language_code: str,
    target_language_code: str,
) -> TranslateResult:
    """Call Mayura v1 Translate."""
    client = _make_client(timeout=45.0)
    t0 = time.perf_counter()
    try:
        resp = client.text.translate(
            input=text,
            source_language_code=source_language_code,
            target_language_code=target_language_code,
            model="mayura:v1",
            request_options={"max_retries": 0},
        )
    except ApiError as exc:
        raise _map_api_error(exc, "mayura-translate") from exc
    except Exception as exc:
        raise AppError(
            "UPSTREAM_ERROR",
            f"Mayura translate call failed: {sanitize_text(str(exc))}",
            status_code=502,
            retryable=True,
        ) from exc

    latency_ms = int(round((time.perf_counter() - t0) * 1000))
    req_id = getattr(resp, "request_id", None)
    translated = getattr(resp, "translated_text", "") or ""
    src_lang = getattr(resp, "source_language_code", source_language_code)

    return TranslateResult(
        translated_text=sanitize_text(translated),
        source_language_code=src_lang,
        request_id=sanitize_text(req_id) if req_id else None,
        latency_ms=latency_ms,
    )


def prism_decide(
    *,
    state: dict[str, Any],
    questions: dict[str, dict[str, Any]],
) -> PrismResult:
    """Call sarvam-prism via client.decisions.create for calibrated binary (noul) probabilities."""
    client = _make_client(timeout=35.0)
    t0 = time.perf_counter()
    try:
        resp = client.decisions.create(
            model="sarvam-prism",
            state=state,
            questions=questions,
            request_options={"max_retries": 0},
        )
    except ApiError as exc:
        raise _map_api_error(exc, "sarvam-prism") from exc
    except Exception as exc:
        raise AppError(
            "UPSTREAM_ERROR",
            f"Sarvam Prism call failed: {sanitize_text(str(exc))}",
            status_code=502,
            retryable=True,
        ) from exc

    latency_ms = int(round((time.perf_counter() - t0) * 1000))
    answers_out: dict[str, float] = {}
    raw_answers = getattr(resp, "answers", None) or {}
    if isinstance(raw_answers, dict):
        for q_id, ans_obj in raw_answers.items():
            val = getattr(ans_obj, "noul", None)
            if val is None and isinstance(ans_obj, dict):
                val = ans_obj.get("noul")
            if val is not None:
                answers_out[q_id] = round(float(val), 4)

    req_id = getattr(resp, "request_id", None) or getattr(resp, "id", None)
    return PrismResult(
        answers=answers_out,
        request_id=sanitize_text(req_id) if req_id else None,
        latency_ms=latency_ms,
    )


def doc_ai_parse_pdf(
    *,
    pdf_bytes: bytes,
    filename: str = "document.pdf",
    language: str = "en-IN",
    max_wait_s: float = 25.0,
) -> DocParseResult:
    """Call Sarvam Document AI parse -> get_status -> get_results for a PDF."""
    client = _make_client(timeout=45.0)
    t0 = time.perf_counter()
    try:
        start_resp = client.doc_ai.parse(
            file=[(filename, pdf_bytes, "application/pdf")],
            language=language,
            output_format="md",
            request_options={"max_retries": 0},
        )
    except ApiError as exc:
        err = _map_api_error(exc, "doc-ai-parse")
        raise AppError(
            "DOC_PARSE_FAILED",
            f"Document AI parse rejected: {err.message}",
            status_code=422,
            retryable=False,
            request_id=err.request_id,
        ) from exc
    except Exception as exc:
        raise AppError(
            "DOC_PARSE_FAILED",
            f"Document AI parse failed: {sanitize_text(str(exc))}",
            status_code=422,
            retryable=True,
        ) from exc

    job_id = getattr(start_resp, "job_id", None) or getattr(start_resp, "id", None)
    req_id = getattr(start_resp, "request_id", None)
    if not job_id:
        raise AppError("DOC_PARSE_FAILED", "Document AI did not return a job_id.", status_code=422)

    deadline = time.perf_counter() + max_wait_s
    final_status = "pending"
    while time.perf_counter() < deadline:
        st = client.doc_ai.get_status(job_id, request_options={"max_retries": 0})
        final_status = str(getattr(st, "status", "") or getattr(st, "state", "")).lower()
        if final_status in ("completed", "succeeded", "done", "success"):
            break
        if final_status in ("failed", "error", "cancelled", "rejected"):
            raise AppError(
                "DOC_PARSE_FAILED",
                f"Document AI job '{job_id}' ended with status '{final_status}'.",
                status_code=422,
                request_id=req_id,
            )
        time.sleep(1.0)

    if final_status not in ("completed", "succeeded", "done", "success"):
        raise AppError(
            "UPSTREAM_TIMEOUT",
            f"Document AI job '{job_id}' did not complete within {int(max_wait_s)}s (last status: {final_status}).",
            status_code=504,
            retryable=True,
            request_id=req_id,
        )

    try:
        res = client.doc_ai.get_results(job_id, format="json", request_options={"max_retries": 0})
    except ApiError as exc:
        err = _map_api_error(exc, "doc-ai-results")
        raise AppError("DOC_PARSE_FAILED", f"Document AI get_results failed: {err.message}", status_code=422, request_id=err.request_id) from exc
    except Exception as exc:
        raise AppError("DOC_PARSE_FAILED", f"Document AI get_results error: {sanitize_text(str(exc))}", status_code=422, request_id=req_id) from exc

    extracted_chunks: list[str] = []
    pages_count = 1
    docs_obj = getattr(res, "documents", None)
    if isinstance(docs_obj, list) and docs_obj:
        pages_count = 0
        for doc in docs_obj:
            doc_pages = getattr(doc, "pages", None) or []
            pages_count += len(doc_pages) or int(getattr(doc, "page_count", 1) or 1)
            for pg in doc_pages:
                blocks = getattr(pg, "blocks", None) or []
                if blocks:
                    for blk in blocks:
                        btxt = getattr(blk, "text", None) or getattr(blk, "content", None) or (blk.get("text") if isinstance(blk, dict) else None)
                        if isinstance(btxt, str) and btxt.strip():
                            extracted_chunks.append(btxt.strip())
                else:
                    ptxt = getattr(pg, "text", None) or getattr(pg, "markdown", None)
                    if isinstance(ptxt, str) and ptxt.strip():
                        extracted_chunks.append(ptxt.strip())
    if not extracted_chunks:
        dumped = res.model_dump() if hasattr(res, "model_dump") else {}
        extracted_chunks.append(json.dumps(dumped, ensure_ascii=False)[:4000])

    latency_ms = int(round((time.perf_counter() - t0) * 1000))
    return DocParseResult(
        text=sanitize_text("\n\n".join(extracted_chunks)),
        pages=pages_count,
        job_id=sanitize_text(str(job_id)),
        request_id=sanitize_text(req_id) if req_id else None,
        latency_ms=latency_ms,
    )
