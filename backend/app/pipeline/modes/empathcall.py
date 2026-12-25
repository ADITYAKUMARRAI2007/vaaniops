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
    EMOTION_STATES,
    RECOMMENDED_TTS_CHARS,
    validate_agent_reply,
    validate_language,
    validate_scenario,
    validate_voice,
)
from app.pipeline.normalize import strip_tags
from app.pipeline.probe import run_probe
from app.sarvam.sarvam_client import chat_json
from app.store.db import get_conn

_CLOSING_TAG_RE = re.compile(r"</[A-Za-z_]+>")
_SPACE_RE = re.compile(r"\s+")


def load_presets_data() -> dict[str, Any]:
    with settings.presets_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def get_preset_by_id(preset_id: str | None) -> dict[str, Any] | None:
    if not preset_id:
        return None
    data = load_presets_data()
    for p in data.get("presets", []):
        if p.get("preset_id") == preset_id:
            return p
    return None


def _ensure_tag_fit(line_with_tags: str, target_emotion: str) -> str:
    text = _CLOSING_TAG_RE.sub("", line_with_tags or "").strip()
    # Ensure clean spacing around tags
    text = re.sub(r"(<[a-z]+>)", r"\1 ", text)
    text = re.sub(r"(\[[A-Z]+\])", r" \1 ", text)
    text = _SPACE_RE.sub(" ", text).strip()

    tag_map = {
        "angry": "<angry>",
        "fear": "<fear>",
        "confused": "<confused>",
        "sad": "<sad>",
        "happy": "<happy>",
        "neutral": "",
    }
    expected_tag = tag_map.get(target_emotion, "")
    if expected_tag and expected_tag not in text:
        text = f"{expected_tag} {text}".strip()
    if len(text) > RECOMMENDED_TTS_CHARS:
        text = text[: RECOMMENDED_TTS_CHARS - 1].rstrip() + "।"
    return text


def _has_speakable_text(line_with_tags: str) -> bool:
    plain = strip_tags(_CLOSING_TAG_RE.sub("", line_with_tags or ""))
    letters = [ch for ch in plain if ch.isalpha()]
    return len(letters) >= 6


def run_empathcall_turn(
    *,
    session_id: str,
    ip_hash: str,
    preset_id: str | None,
    scenario: str | None,
    language: str,
    voice: str | None,
    history: list[dict[str, str]],
    agent_reply_text: str | None,
    emotion_state: str,
    bypass_cache: bool = False,
) -> dict[str, Any]:
    preset = get_preset_by_id(preset_id)
    if preset_id and preset is None:
        raise AppError("NOT_FOUND", f"Unknown preset_id '{preset_id}'.", status_code=404)

    lang = validate_language(language or (preset["language"] if preset else "hi-IN"))
    default_voice = (preset.get("voice") if preset else None) or settings.sarvam_tts_speaker_default
    spk = validate_voice(voice, default_voice)
    custom_scenario = validate_scenario(scenario)
    reply_text = validate_agent_reply(agent_reply_text)
    current_emotion = emotion_state if emotion_state in EMOTION_STATES else (
        preset.get("initial_emotion", "angry") if preset else "angry"
    )

    effective_scenario = custom_scenario or (preset["scenario"] if preset else None)
    if not effective_scenario:
        raise AppError(
            "INVALID_INPUT",
            "Provide either a preset_id or a custom scenario.",
            status_code=400,
        )
    sop_text = (
        preset["document_text"]
        if preset
        else "SOP §1: Acknowledge customer frustration, verify transaction details, and give a clear resolution timeline."
    )

    is_opening = reply_text is None and len(history) == 0
    run_id = f"run_{uuid.uuid4().hex[:12]}"

    llm_cache_key = make_cache_key(
        "empathcall_105b_v3",
        {
            "preset_id": preset_id,
            "scenario": effective_scenario,
            "language": lang,
            "history": history[-6:],
            "agent_reply": reply_text,
            "emotion_state": current_emotion,
        },
    )

    llm_cached = None if bypass_cache else get_cached(llm_cache_key)
    llm_source = "cached" if llm_cached else "live"
    llm_latency_ms = 0
    llm_cost = 0.0
    llm_request_id: str | None = None

    if llm_cached:
        llm_data = llm_cached["data"]
        llm_request_id = llm_cached.get("request_id")
    else:
        if is_opening:
            system_prompt = (
                "Return a JSON object with keys: line_with_tags, emotion_state, sop_refs. "
                "Do not use XML closing tags like </angry>. Allowed prefix tags: <angry>, <fear>, <confused>, <sad>, <happy>. "
                "Allowed sound tags: [SIGH], [LAUGH], [CRY], [COUGH]."
            )
            user_prompt = (
                f"Scenario: {effective_scenario}\n"
                f"SOP: {sop_text}\n"
                f"Language: {lang} (use natural Devanagari script for hi-IN; everyday words like UPI are fine).\n"
                f"Current emotion: {current_emotion}.\n"
                f"Write 1-2 short spoken sentences (under 200 chars) as the customer's opening line starting with <{current_emotion}> and ending with [SIGH]. "
                "Also set emotion_state and sop_refs (array of relevant SOP sections)."
            )
        else:
            hist_str = "\n".join(f"{h['role'].upper()}: {h['text']}" for h in history[-4:])
            system_prompt = (
                "Return a JSON object with keys: empathy_score (0.0 to 1.0), policy_score (0.0 to 1.0), "
                "assessment_critique (1 short English sentence), next_emotion_state (angry, confused, happy, sad, fear, or neutral), "
                "line_with_tags (1-2 short spoken sentences in the target language), sop_refs (array of strings). "
                "Do not use XML closing tags like </confused> or </happy>."
            )
            user_prompt = (
                f"Scenario: {effective_scenario}\n"
                f"SOP: {sop_text}\n"
                f"Conversation so far:\n{hist_str}\n"
                f"Support Agent Reply: {reply_text}\n"
                f"Customer's previous emotion: {current_emotion}.\n"
                "Evaluate whether the agent was empathetic (empathy_score) and followed the SOP (policy_score). "
                "If the agent was empathetic and gave a clear SOP timeline, shift next_emotion_state from angry to confused or happy "
                "(or from confused to happy with [LAUGH]). If unhelpful or rude, stay angry. "
                f"Write line_with_tags in {lang} (Devanagari for hi-IN, under 200 chars) starting with <next_emotion_state>."
            )

        chat_res = chat_json(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=450,
            temperature=0.3,
        )
        llm_data = chat_res.data
        llm_latency_ms = chat_res.latency_ms
        llm_request_id = chat_res.request_id
        llm_cost = record_credit_usage(
            session_id=session_id,
            ip_hash=ip_hash,
            stage="llm_105b",
            status="ok",
            request_id=llm_request_id,
        )

        raw_line = str(llm_data.get("line_with_tags") or "")
        if not _has_speakable_text(raw_line):
            raise AppError(
                "MODEL_OUTPUT_INVALID",
                "Sarvam 105B returned an empty or non-speakable customer line.",
                status_code=502,
                retryable=True,
                request_id=llm_request_id,
            )
        set_cached(llm_cache_key, "empathcall_105b_v3", {"data": llm_data, "request_id": llm_request_id})

    if is_opening:
        next_emotion = str(llm_data.get("emotion_state") or current_emotion).lower()
        if next_emotion not in EMOTION_STATES:
            next_emotion = current_emotion
        line_with_tags = _ensure_tag_fit(str(llm_data.get("line_with_tags") or ""), next_emotion)
        sop_refs = [str(s) for s in (llm_data.get("sop_refs") or []) if s][:4]
        agent_assessment = None
    else:
        next_emotion = str(llm_data.get("next_emotion_state") or "confused").lower()
        if next_emotion not in EMOTION_STATES:
            next_emotion = "confused"
        line_with_tags = _ensure_tag_fit(str(llm_data.get("line_with_tags") or ""), next_emotion)
        sop_refs = [str(s) for s in (llm_data.get("sop_refs") or []) if s][:4]

        def _score_verdict(val: Any) -> dict[str, Any]:
            try:
                p = max(0.0, min(1.0, float(val)))
            except Exception:
                p = 0.5
            verdict = "pass" if p >= 0.7 else ("fail" if p <= 0.3 else "uncertain")
            return {"p_yes": round(p, 2), "verdict": verdict}

        emp = _score_verdict(llm_data.get("empathy_score", 0.5))
        pol = _score_verdict(llm_data.get("policy_score", 0.5))
        agent_assessment = {
            "agent_reply_text": reply_text,
            "empathy": emp,
            "policy_compliance": pol,
            "needs_human_review": (emp["verdict"] == "uncertain" or pol["verdict"] == "uncertain"),
            "critique": str(llm_data.get("assessment_critique") or "Evaluated against SOP excerpt via sarvam-105b."),
            "llm_request_id": llm_request_id,
        }

    probe = run_probe(
        run_id=run_id,
        session_id=session_id,
        ip_hash=ip_hash,
        mode="empathcall",
        input_text=line_with_tags,
        language=lang,
        voice=spk,
        stt_mode="verbatim",
        upstream_stage_latency_ms={"document_ai": None, "llm_105b": llm_latency_ms, "mayura": None},
        use_cache=not bypass_cache,
    )

    overall_source = "cached" if (llm_source == "cached" and probe["source"] == "cached") else "live"
    total_latency_ms = llm_latency_ms + int(probe["tts_latency_ms"]) + int(probe["stt_latency_ms"])
    total_credits = round(llm_cost + float(probe["estimated_credits"]), 2)
    credit_summary = get_credit_summary()

    response_payload: dict[str, Any] = {
        "run_id": run_id,
        "source": overall_source,
        "language": lang,
        "customer": {
            "line": strip_tags(line_with_tags),
            "line_with_tags": line_with_tags,
            "emotion_state": next_emotion,
            "emotion_transition": {"from": current_emotion, "to": next_emotion},
            "sop_refs": sop_refs,
            "llm_request_id": llm_request_id,
        },
        "agent_assessment": agent_assessment,
        "probe": probe,
        "stage_latency_ms": {
            "llm_105b": llm_latency_ms,
            "mayura": 0,
            "tts": probe["tts_latency_ms"],
            "stt": probe["stt_latency_ms"],
            "prism": 0,
            "total": total_latency_ms,
        },
        "estimated_credits": total_credits,
        "credits_remaining_estimated": credit_summary["remaining_estimated"],
    }

    sanitized_response = sanitize_obj(response_payload)
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO runs (run_id, session_id, mode, route, source, created_at, response_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                session_id,
                "empathcall",
                "/api/empathcall/turn",
                overall_source,
                now_ist_iso(),
                json.dumps(sanitized_response, ensure_ascii=False),
            ),
        )

    return sanitized_response
