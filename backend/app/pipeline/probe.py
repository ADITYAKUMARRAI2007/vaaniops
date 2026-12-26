from __future__ import annotations

import json
import uuid
from typing import Any

from app.config import TTS_MODEL_PUBLIC_LABEL, settings
from app.core.cache import get_cached, make_cache_key, set_cached
from app.core.ledger import now_ist_iso, record_credit_usage
from app.core.sanitize import sanitize_obj
from app.core.validate import extract_tags, validate_language, validate_tts_text, validate_voice
from app.pipeline.checks import (
    check_audio_sanity,
    check_language_script_match,
    check_spoken_tag_leak,
    check_tag_wellformed,
    check_unknown_tag_guard,
    check_warning_returned,
    sanitize_unknown_tags,
    check_wer_cer,
    derive_taxonomy_and_severity,
)
from app.pipeline.normalize import compute_wer_cer, strip_tags
from app.sarvam.sarvam_client import stt_transcribe, tts_convert
from app.store.db import get_conn


def save_audio_clip(audio_bytes: bytes, mime: str, duration_ms: int) -> str:
    audio_ref = f"aud_{uuid.uuid4().hex[:12]}"
    settings.audio_dir.mkdir(parents=True, exist_ok=True)
    file_path = settings.audio_dir / f"{audio_ref}.wav"
    file_path.write_bytes(audio_bytes)
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO audio (audio_ref, mime, file_path, duration_ms, bytes_len, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (audio_ref, mime, str(file_path), duration_ms, len(audio_bytes), now_ist_iso()),
        )
    return audio_ref


def persist_trace(session_id: str, trace: dict[str, Any]) -> None:
    sanitized = sanitize_obj(trace)
    failed = 1 if any(not c.get("pass", True) for c in sanitized.get("checks", [])) else 0
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO traces
            (probe_id, run_id, session_id, mode, language, source, severity, failed, created_at, trace_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sanitized["probe_id"],
                sanitized["run_id"],
                session_id,
                sanitized["mode"],
                sanitized["language"],
                sanitized["source"],
                sanitized["severity"],
                failed,
                sanitized["timestamp"],
                json.dumps(sanitized, ensure_ascii=False),
            ),
        )


def run_probe(
    *,
    run_id: str,
    session_id: str,
    ip_hash: str,
    mode: str,
    input_text: str,
    language: str,
    voice: str,
    stt_mode: str = "verbatim",
    upstream_stage_latency_ms: dict[str, int | None] | None = None,
    use_cache: bool = True,
    extra_checks: list[dict[str, Any]] | None = None,
    raw_adversarial: bool = False,
) -> dict[str, Any]:
    lang = validate_language(language)
    spk = validate_voice(voice, settings.sarvam_tts_speaker_default)
    cleaned_input = validate_tts_text(input_text)
    valid_tags, _ = extract_tags(cleaned_input)
    tts_input_text, unknown_tags = sanitize_unknown_tags(cleaned_input, raw_adversarial=raw_adversarial)
    reference_text = strip_tags(tts_input_text)

    cache_key = make_cache_key(
        "probe_v1",
        {
            "text": cleaned_input,
            "language": lang,
            "voice": spk,
            "stt_mode": stt_mode,
        },
    )

    if use_cache:
        cached = get_cached(cache_key)
        if cached:
            # Verify cached audio file still exists on disk
            audio_ref = cached.get("audio_ref")
            if audio_ref and (settings.audio_dir / f"{audio_ref}.wav").exists():
                cloned = sanitize_obj(dict(cached))
                cloned["probe_id"] = f"prb_{uuid.uuid4().hex[:12]}"
                cloned["run_id"] = run_id
                cloned["mode"] = mode
                cloned["timestamp"] = now_ist_iso()
                cloned["source"] = "cached"
                cloned["estimated_credits"] = 0.0
                if upstream_stage_latency_ms:
                    cloned["upstream_stage_latency_ms"] = upstream_stage_latency_ms
                persist_trace(session_id, cloned)
                return cloned

    stages: list[dict[str, Any]] = []
    tts_res = tts_convert(text=tts_input_text, language_code=lang, speaker=spk)
    tts_cost = record_credit_usage(
        session_id=session_id,
        ip_hash=ip_hash,
        stage="tts",
        status="ok",
        request_id=tts_res.request_id,
    )
    stages.append(
        {
            "stage": "tts",
            "attempt": 1,
            "status": "ok",
            "latency_ms": tts_res.latency_ms,
            "upstream_status": 200,
            "request_id": tts_res.request_id,
            "error_code": None,
        }
    )

    audio_ref = save_audio_clip(tts_res.audio_bytes, tts_res.audio_mime, tts_res.duration_ms)

    stt_res = stt_transcribe(
        audio_bytes=tts_res.audio_bytes,
        filename=f"{audio_ref}.wav",
        mime_type=tts_res.audio_mime,
        language_code=lang,
        mode=stt_mode,
    )
    stt_cost = record_credit_usage(
        session_id=session_id,
        ip_hash=ip_hash,
        stage="stt",
        status="ok",
        request_id=stt_res.request_id,
    )
    stages.append(
        {
            "stage": "stt",
            "attempt": 1,
            "status": "ok",
            "latency_ms": stt_res.latency_ms,
            "upstream_status": 200,
            "request_id": stt_res.request_id,
            "error_code": None,
        }
    )

    norm_ref, norm_hyp, wer, cer = compute_wer_cer(reference_text, stt_res.transcript)

    checks = [
        check_audio_sanity(tts_res.audio_bytes, tts_res.duration_ms, reference_text),
        check_spoken_tag_leak(valid_tags, reference_text, stt_res.transcript),
        check_tag_wellformed(cleaned_input),
        check_unknown_tag_guard(unknown_tags, stripped=not raw_adversarial),
        check_wer_cer(wer, cer, reference_text=reference_text, transcript=stt_res.transcript),
        check_language_script_match(lang, stt_res.transcript),
        check_warning_returned(tts_res.warnings),
    ]
    if extra_checks:
        checks.extend(extra_checks)
    taxonomy, severity = derive_taxonomy_and_severity(checks)

    has_tags = len(valid_tags) > 0
    judge_block = {
        "used": False,
        "model": "sarvam-prism",
        "questions": [],
        "verdict": "not_run",
        "critique": (
            "Audio emotion/tag delivery requires human listening review because Sarvam Prism is text-only."
            if has_tags
            else "Deterministic checks completed; no emotion tags to review."
        ),
        "latency_ms": 0,
        "needs_human_review": has_tags,
        "control_probe_id": None,
    }

    trace: dict[str, Any] = {
        "probe_id": f"prb_{uuid.uuid4().hex[:12]}",
        "run_id": run_id,
        "mode": mode,
        "timestamp": now_ist_iso(),
        "language": lang,
        "voice": spk,
        "tts_model_label": TTS_MODEL_PUBLIC_LABEL,
        "input_text": cleaned_input,
        "reference_text": reference_text,
        "tags": valid_tags,
        "tts_request_id": tts_res.request_id,
        "tts_warnings": (
            list(tts_res.warnings)
            + (
                [f"VaaniOps Unknown-Tag Guard stripped unsupported tag(s) before TTS: {', '.join(unknown_tags)}"]
                if unknown_tags and not raw_adversarial
                else []
            )
        ),
        "unknown_tags_stripped": unknown_tags if not raw_adversarial else [],
        "tts_latency_ms": tts_res.latency_ms,
        "audio_ref": audio_ref,
        "audio_mime": tts_res.audio_mime,
        "audio_duration_ms": tts_res.duration_ms,
        "stt_request_id": stt_res.request_id,
        "stt_mode": stt_mode,
        "stt_latency_ms": stt_res.latency_ms,
        "transcript": stt_res.transcript,
        "normalized_ref": norm_ref,
        "normalized_hyp": norm_hyp,
        "wer": wer,
        "cer": cer,
        "checks": checks,
        "judge": judge_block,
        "stages": stages,
        "upstream_stage_latency_ms": upstream_stage_latency_ms
        or {"document_ai": None, "llm_105b": None, "mayura": None},
        "source": "live",
        "cache_key": cache_key,
        "recorded_at": None,
        "estimated_credits": round(tts_cost + stt_cost, 2),
        "failure_taxonomy": taxonomy,
        "severity": severity,
        "app_version": settings.app_version,
    }

    sanitized_trace = sanitize_obj(trace)
    if use_cache:
        set_cached(cache_key, "probe_v1", sanitized_trace)
    persist_trace(session_id, sanitized_trace)
    return sanitized_trace
