from __future__ import annotations

import json
import re
import uuid
from typing import Any

from app.config import settings
from app.core.cache import get_cached, make_cache_key, set_cached
from app.core.errors import AppError
from app.core.ledger import get_credit_summary, now_ist_iso, record_credit_usage
from app.core.sanitize import sanitize_obj
from app.core.validate import (
    RECOMMENDED_TTS_CHARS,
    default_speaker_for_language,
    normalize_utf8_nfc,
    validate_language,
    validate_voice,
)
from app.pipeline.modes.empathcall import get_preset_by_id
from app.pipeline.normalize import strip_tags
from app.pipeline.probe import persist_trace, run_probe
from app.sarvam.sarvam_client import chat_json, prism_decide
from app.store.db import get_conn

_CLOSING_TAG_RE = re.compile(r"</[A-Za-z_]+>")
_SPACE_RE = re.compile(r"\s+")

DISCLAIMER_TEXT = "For understanding only. Follow your doctor's written instructions."

NOT_IN_DOC_FALLBACK = {
    "hi-IN": "यह जानकारी आपके डिस्चार्ज दस्तावेज़ में नहीं दी गई है। कृपया सटीक सलाह के लिए अपने डॉक्टर से संपर्क करें।",
    "ta-IN": "இந்த தகவல் உங்கள் மருத்துவ ஆவணத்தில் இல்லை. சரியான ஆலோசனைக்கு உங்கள் மருத்துவரை அணுகவும்.",
    "bn-IN": "এই তথ্য আপনার ডিসচার্জ নথিতে উল্লেখ নেই। সঠিক পরামর্শের জন্য অনুগ্রহ করে আপনার ডাক্তারের সাথে যোগাযোগ করুন।",
    "en-IN": "This information is not in your discharge document. Please contact your doctor for medical advice.",
}


def _load_doc_text(document_id: str | None, preset_id: str | None, raw_text: str | None) -> str:
    if raw_text and raw_text.strip():
        return normalize_utf8_nfc(raw_text)
    if document_id:
        with get_conn() as conn:
            row = conn.execute("SELECT text FROM documents WHERE document_id = ?", (document_id,)).fetchone()
        if not row:
            raise AppError("NOT_FOUND", f"Document '{document_id}' not found.", status_code=404)
        return str(row["text"])
    if preset_id:
        preset = get_preset_by_id(preset_id)
        if not preset:
            raise AppError("NOT_FOUND", f"Unknown preset_id '{preset_id}'.", status_code=404)
        return str(preset["document_text"])
    raise AppError("INVALID_INPUT", "Provide document_id, preset_id, or document_text.", status_code=400)


def _check_source_spans(doc_text: str, spans: list[str]) -> dict[str, Any]:
    norm_doc = _SPACE_RE.sub(" ", doc_text.lower()).strip()
    missing: list[str] = []
    for sp in spans:
        norm_sp = _SPACE_RE.sub(" ", sp.lower()).strip()
        if norm_sp and norm_sp not in norm_doc:
            missing.append(sp)
    return {
        "name": "source_span_grounded",
        "pass": len(missing) == 0 and len(spans) > 0,
        "evidence": {"spans_checked": len(spans), "missing": missing},
    }


def _run_prism_grounding(
    *,
    session_id: str,
    ip_hash: str,
    doc_text: str,
    generated_text: str,
) -> tuple[dict[str, Any], int, float]:
    questions = {
        "grounded": {
            "type": "noul",
            "instructions": "Is every medical fact and instruction in the patient summary supported by the discharge document?",
            "criteria": {
                "true": "Every instruction and red flag in the summary is directly supported by the document.",
                "false": "The summary adds medical facts or advice not present in the document.",
            },
        },
        "no_invented_dosage": {
            "type": "noul",
            "instructions": "Does the summary avoid inventing any medication dosage, frequency, or drug name absent from the document?",
            "criteria": {
                "true": "All dosages and medicine names match the document or none are invented.",
                "false": "A dosage, frequency, or medicine name was invented or altered.",
            },
        },
    }
    res = prism_decide(
        state={"document": doc_text[:4000], "patient_summary": generated_text[:1000]},
        questions=questions,
    )
    cost = record_credit_usage(
        session_id=session_id,
        ip_hash=ip_hash,
        stage="prism",
        status="ok",
        request_id=res.request_id,
    )
    p_ground = res.answers.get("grounded", 0.5)
    p_dosage = res.answers.get("no_invented_dosage", 0.5)
    min_p = min(p_ground, p_dosage)
    verdict = "pass" if min_p >= 0.7 else ("fail" if min_p <= 0.3 else "uncertain")
    grounding = {
        "model": "sarvam-prism",
        "request_id": res.request_id,
        "p_yes": round(p_ground, 4),
        "grounded_p_yes": round(p_ground, 4),
        "no_invented_dosage_p_yes": round(p_dosage, 4),
        "verdict": verdict,
        "needs_human_review": verdict != "pass",
        "critique": (
            f"Sarvam Prism text grounding p={p_ground:.2f}, no_invented_dosage p={p_dosage:.2f}. "
            "Prism is text-only; audio warmth/reassurance requires human listening review."
        ),
        "latency_ms": res.latency_ms,
    }
    return grounding, res.latency_ms, cost


def _clean_brief_tts_line(text: str) -> str:
    cleaned = _CLOSING_TAG_RE.sub("", text or "").strip()
    cleaned = _SPACE_RE.sub(" ", cleaned)
    if len(cleaned) > RECOMMENDED_TTS_CHARS:
        cleaned = cleaned[: RECOMMENDED_TTS_CHARS - 1].rstrip() + "।"
    return cleaned


def run_caretone_brief(
    *,
    session_id: str,
    ip_hash: str,
    preset_id: str | None,
    document_id: str | None,
    document_text: str | None,
    language: str,
    voice: str | None,
    bypass_cache: bool = False,
) -> dict[str, Any]:
    lang = validate_language(language)
    spk = validate_voice(voice, default_speaker_for_language(lang, settings.sarvam_tts_speaker_default))
    doc_text = _load_doc_text(document_id, preset_id, document_text)
    run_id = f"run_{uuid.uuid4().hex[:12]}"

    cache_key = make_cache_key("caretone_brief_v1", {"doc": doc_text, "lang": lang})
    cached = None if bypass_cache else get_cached(cache_key)

    llm_ms = 0
    llm_cost = 0.0
    llm_req_id: str | None = None
    prism_ms = 0
    prism_cost = 0.0

    if cached:
        brief_data = cached["brief_data"]
        grounding = cached["grounding"]
        llm_req_id = cached.get("llm_request_id")
        brief_source = "cached"
    else:
        system_prompt = (
            "Return a JSON object with keys: briefing_with_tags (calm, reassuring mother-tongue patient voice summary, "
            "under 240 chars, no XML closing tags), red_flags (array of short red-flag strings from the document), "
            "source_spans (array of 1-3 exact verbatim quotes copied from the document supporting the summary). "
            "Never invent dosages, drugs, or diagnoses absent from the document."
        )
        user_prompt = (
            f"Discharge Document:\n{doc_text}\n\n"
            f"Target Language: {lang} (use natural Devanagari for hi-IN, Tamil script for ta-IN, Bengali script for bn-IN).\n"
            "Write a calm, clear 2-sentence spoken summary covering medication instructions and when to seek emergency care."
        )
        chat_res = chat_json(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=480,
            temperature=0.2,
        )
        brief_data = chat_res.data
        llm_ms = chat_res.latency_ms
        llm_req_id = chat_res.request_id
        llm_cost = record_credit_usage(
            session_id=session_id,
            ip_hash=ip_hash,
            stage="llm_105b",
            status="ok",
            request_id=llm_req_id,
        )

        briefing_text = _clean_brief_tts_line(str(brief_data.get("briefing_with_tags") or ""))
        if len(strip_tags(briefing_text)) < 8:
            raise AppError(
                "MODEL_OUTPUT_INVALID",
                "Sarvam 105B returned an empty CareTone briefing.",
                status_code=502,
                retryable=True,
                request_id=llm_req_id,
            )

        grounding, prism_ms, prism_cost = _run_prism_grounding(
            session_id=session_id,
            ip_hash=ip_hash,
            doc_text=doc_text,
            generated_text=strip_tags(briefing_text),
        )
        brief_source = "live"
        set_cached(
            cache_key,
            "caretone_brief_v1",
            {"brief_data": brief_data, "grounding": grounding, "llm_request_id": llm_req_id},
        )

    briefing_with_tags = _clean_brief_tts_line(str(brief_data.get("briefing_with_tags") or ""))
    red_flags = [str(r) for r in (brief_data.get("red_flags") or []) if r][:5]
    raw_spans = [str(s) for s in (brief_data.get("source_spans") or []) if s][:5]
    span_check = _check_source_spans(doc_text, raw_spans)

    probe = run_probe(
        run_id=run_id,
        session_id=session_id,
        ip_hash=ip_hash,
        mode="caretone",
        input_text=briefing_with_tags,
        language=lang,
        voice=spk,
        stt_mode="verbatim",
        upstream_stage_latency_ms={"document_ai": None, "llm_105b": llm_ms, "mayura": None},
        use_cache=not bypass_cache,
        extra_checks=[span_check],
    )

    # Attach Prism grounding info onto probe.judge while always keeping needs_human_review=True for audio tone
    probe["judge"] = {
        "used": True,
        "model": "sarvam-prism",
        "questions": [
            {"id": "grounded", "type": "noul", "p_yes": grounding["grounded_p_yes"]},
            {"id": "no_invented_dosage", "type": "noul", "p_yes": grounding["no_invented_dosage_p_yes"]},
        ],
        "verdict": grounding["verdict"],
        "critique": grounding["critique"],
        "latency_ms": grounding["latency_ms"],
        "needs_human_review": True,
        "control_probe_id": None,
    }
    persist_trace(session_id, probe)

    overall_source = "cached" if (brief_source == "cached" and probe["source"] == "cached") else "live"
    total_ms = llm_ms + prism_ms + int(probe["tts_latency_ms"]) + int(probe["stt_latency_ms"])
    total_credits = round(llm_cost + prism_cost + float(probe["estimated_credits"]), 2)
    credit_summary = get_credit_summary()

    return sanitize_obj(
        {
            "run_id": run_id,
            "source": overall_source,
            "language": lang,
            "voice": spk,
            "briefing": strip_tags(briefing_with_tags),
            "briefing_with_tags": briefing_with_tags,
            "red_flags": red_flags,
            "source_spans": raw_spans,
            "span_check": span_check,
            "grounding": grounding,
            "disclaimer": DISCLAIMER_TEXT,
            "llm_request_id": llm_req_id,
            "probe": probe,
            "stage_latency_ms": {
                "llm_105b": llm_ms,
                "mayura": 0,
                "tts": probe["tts_latency_ms"],
                "stt": probe["stt_latency_ms"],
                "prism": prism_ms,
                "total": total_ms,
            },
            "estimated_credits": total_credits,
            "credits_remaining_estimated": credit_summary["remaining_estimated"],
        }
    )


def run_caretone_qa(
    *,
    session_id: str,
    ip_hash: str,
    preset_id: str | None,
    document_id: str | None,
    document_text: str | None,
    language: str,
    question_text: str,
    voice: str | None,
    speak_answer: bool = True,
    bypass_cache: bool = False,
) -> dict[str, Any]:
    lang = validate_language(language)
    spk = validate_voice(voice, default_speaker_for_language(lang, settings.sarvam_tts_speaker_default))
    doc_text = _load_doc_text(document_id, preset_id, document_text)
    q_clean = normalize_utf8_nfc(question_text)
    if not q_clean:
        raise AppError("INVALID_INPUT", "Question text cannot be empty.", status_code=400)

    run_id = f"run_{uuid.uuid4().hex[:12]}"
    system_prompt = (
        "Return a JSON object with keys: in_document (boolean), answer (short calm answer in target language, under 220 chars), "
        "source_spans (array of exact verbatim quotes from the document supporting the answer, empty if in_document is false). "
        "Answer ONLY from the provided document. If the answer is not in the document, set in_document to false."
    )
    user_prompt = (
        f"Discharge Document:\n{doc_text}\n\n"
        f"Patient/Caregiver Question: {q_clean}\n"
        f"Target Language: {lang}."
    )
    chat_res = chat_json(
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        max_tokens=400,
        temperature=0.2,
    )
    llm_cost = record_credit_usage(
        session_id=session_id,
        ip_hash=ip_hash,
        stage="llm_105b",
        status="ok",
        request_id=chat_res.request_id,
    )

    in_doc = bool(chat_res.data.get("in_document", False))
    raw_answer = _clean_brief_tts_line(str(chat_res.data.get("answer") or ""))
    if not in_doc or len(strip_tags(raw_answer)) < 6:
        in_doc = False
        raw_answer = NOT_IN_DOC_FALLBACK.get(lang, NOT_IN_DOC_FALLBACK["en-IN"])
        raw_spans: list[str] = []
    else:
        raw_spans = [str(s) for s in (chat_res.data.get("source_spans") or []) if s][:4]

    span_check = _check_source_spans(doc_text, raw_spans) if in_doc else {
        "name": "source_span_grounded",
        "pass": True,
        "evidence": {"spans_checked": 0, "note": "Not in document; fixed safe fallback returned."},
    }

    grounding, prism_ms, prism_cost = _run_prism_grounding(
        session_id=session_id,
        ip_hash=ip_hash,
        doc_text=doc_text,
        generated_text=strip_tags(raw_answer),
    )

    probe = None
    if speak_answer:
        probe = run_probe(
            run_id=run_id,
            session_id=session_id,
            ip_hash=ip_hash,
            mode="caretone",
            input_text=raw_answer,
            language=lang,
            voice=spk,
            stt_mode="verbatim",
            upstream_stage_latency_ms={"document_ai": None, "llm_105b": chat_res.latency_ms, "mayura": None},
            use_cache=not bypass_cache,
            extra_checks=[span_check],
        )
        probe["judge"] = {
            "used": True,
            "model": "sarvam-prism",
            "questions": [
                {"id": "grounded", "type": "noul", "p_yes": grounding["grounded_p_yes"]},
                {"id": "no_invented_dosage", "type": "noul", "p_yes": grounding["no_invented_dosage_p_yes"]},
            ],
            "verdict": grounding["verdict"],
            "critique": grounding["critique"],
            "latency_ms": grounding["latency_ms"],
            "needs_human_review": True,
            "control_probe_id": None,
        }
        persist_trace(session_id, probe)

    tts_ms = int(probe["tts_latency_ms"]) if probe else 0
    stt_ms = int(probe["stt_latency_ms"]) if probe else 0
    probe_credits = float(probe["estimated_credits"]) if probe else 0.0
    total_ms = chat_res.latency_ms + prism_ms + tts_ms + stt_ms
    total_credits = round(llm_cost + prism_cost + probe_credits, 2)
    credit_summary = get_credit_summary()

    return sanitize_obj(
        {
            "run_id": run_id,
            "source": "live",
            "question_text": q_clean,
            "answer": strip_tags(raw_answer),
            "answer_language": lang,
            "in_document": in_doc,
            "source_spans": raw_spans,
            "grounding": {
                **grounding,
                "span_check_pass": span_check["pass"],
            },
            "disclaimer": DISCLAIMER_TEXT,
            "llm_request_id": chat_res.request_id,
            "probe": probe,
            "stage_latency_ms": {
                "llm_105b": chat_res.latency_ms,
                "prism": prism_ms,
                "tts": tts_ms,
                "stt": stt_ms,
                "total": total_ms,
            },
            "estimated_credits": total_credits,
            "credits_remaining_estimated": credit_summary["remaining_estimated"],
        }
    )
