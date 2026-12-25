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
    ALLOWED_TAGS,
    MAX_DUB_LANGUAGES,
    MAX_DUB_SCRIPT_CHARS,
    RECOMMENDED_TTS_CHARS,
    default_speaker_for_language,
    normalize_utf8_nfc,
    validate_language,
    validate_voice,
)
from app.pipeline.checks import (
    check_brand_name_preserved,
    check_inr_price_preserved,
    check_placeholder_survived,
    check_sku_preserved,
    derive_taxonomy_and_severity,
)
from app.pipeline.modes.empathcall import get_preset_by_id
from app.pipeline.probe import persist_trace, run_probe
from app.sarvam.sarvam_client import translate_text
from app.store.db import get_conn


def _protect_tokens(text: str, terms: list[str]) -> tuple[str, dict[str, str]]:
    """Replace protected terms with stable ASCII placeholders before Mayura translation."""
    mapping: dict[str, str] = {}
    out = text
    # Sort longest-first to avoid partial replacement
    uniq = sorted({t.strip() for t in terms if t and t.strip()}, key=len, reverse=True)
    for idx, term in enumerate(uniq, start=1):
        token = f"VTERM{idx}X"
        pattern = re.compile(re.escape(term), re.IGNORECASE)
        if pattern.search(out):
            out = pattern.sub(token, out)
            mapping[token] = term
    return out, mapping


def _restore_tokens(text: str, mapping: dict[str, str]) -> str:
    out = text
    for token, original in mapping.items():
        out = re.sub(re.escape(token), original, out, flags=re.IGNORECASE)
    return out


def _compose_tagged_tts_line(translated: str, direction_tags: list[str]) -> str:
    valid_dirs = [t for t in direction_tags if t in ALLOWED_TAGS]
    emotion_prefix = [t for t in valid_dirs if t.startswith("<")]
    sound_suffix = [t for t in valid_dirs if t.startswith("[")]

    line = translated.strip()
    if emotion_prefix and not any(t in line for t in emotion_prefix):
        line = f"{emotion_prefix[0]} {line}"
    if sound_suffix and not any(t in line for t in sound_suffix):
        line = f"{line} {sound_suffix[0]}"

    if len(line) > RECOMMENDED_TTS_CHARS:
        # Trim body while keeping prefix tag
        line = line[: RECOMMENDED_TTS_CHARS - 1].rstrip()
    return line


def _load_document_text(document_id: str | None) -> str | None:
    if not document_id:
        return None
    with get_conn() as conn:
        row = conn.execute("SELECT text FROM documents WHERE document_id = ?", (document_id,)).fetchone()
    if not row:
        raise AppError("NOT_FOUND", f"Document '{document_id}' not found.", status_code=404)
    return str(row["text"])


def run_dubforge_dub(
    *,
    session_id: str,
    ip_hash: str,
    preset_id: str | None,
    document_id: str | None,
    script: str | None,
    source_language: str,
    target_languages: list[str],
    voice: str | None,
    direction_tags: list[str],
    brands: list[str],
    skus: list[str],
    inr_prices: list[str],
    stt_mode: str = "codemix",
    bypass_cache: bool = False,
) -> dict[str, Any]:
    if not target_languages:
        raise AppError("INVALID_INPUT", "Select at least 1 target language.", status_code=400)
    if len(target_languages) > MAX_DUB_LANGUAGES:
        raise AppError(
            "BATCH_TOO_LARGE",
            f"DubForge allows at most {MAX_DUB_LANGUAGES} target languages per request to protect credits.",
            status_code=400,
        )

    src_lang = validate_language(source_language)
    validated_targets = [validate_language(l) for l in dict.fromkeys(target_languages)]

    preset = get_preset_by_id(preset_id)
    if preset_id and preset is None:
        raise AppError("NOT_FOUND", f"Unknown preset_id '{preset_id}'.", status_code=404)

    doc_text = _load_document_text(document_id)
    raw_script = normalize_utf8_nfc(script or doc_text or (preset["document_text"] if preset else ""))
    if not raw_script:
        raise AppError("INVALID_INPUT", "Provide a script, preset_id, or document_id.", status_code=400)
    if len(raw_script) > MAX_DUB_SCRIPT_CHARS:
        raise AppError(
            "INVALID_INPUT",
            f"Script exceeds {MAX_DUB_SCRIPT_CHARS} characters.",
            status_code=400,
        )

    # Keep short voiceover line within TTS bounds
    adapted_script = raw_script[:360].strip()
    all_protected = [*brands, *skus, *inr_prices]
    run_id = f"run_{uuid.uuid4().hex[:12]}"

    results: list[dict[str, Any]] = []
    mayura_total_ms = 0
    tts_total_ms = 0
    stt_total_ms = 0
    total_credits = 0.0
    any_live = False

    for tgt_lang in validated_targets:
        spk = validate_voice(
            voice if (voice and len(validated_targets) == 1) else None,
            default_speaker_for_language(tgt_lang, settings.sarvam_tts_speaker_default),
        )

        # Protect terms before Mayura translation
        protected_input, token_map = _protect_tokens(adapted_script, all_protected)
        translate_req_id: str | None = None
        translate_ms = 0

        if tgt_lang == src_lang:
            translated_clean = adapted_script
            tr_source = "cached"
        else:
            tr_cache_key = make_cache_key(
                "mayura_dub_v1",
                {"text": protected_input, "src": src_lang, "tgt": tgt_lang},
            )
            tr_cached = None if bypass_cache else get_cached(tr_cache_key)
            if tr_cached:
                translated_raw = str(tr_cached["translated_text"])
                translate_req_id = tr_cached.get("request_id")
                tr_source = "cached"
            else:
                tr_res = translate_text(
                    text=protected_input,
                    source_language_code=src_lang,
                    target_language_code=tgt_lang,
                )
                translated_raw = tr_res.translated_text
                translate_req_id = tr_res.request_id
                translate_ms = tr_res.latency_ms
                mayura_total_ms += translate_ms
                cost = record_credit_usage(
                    session_id=session_id,
                    ip_hash=ip_hash,
                    stage="mayura",
                    status="ok",
                    request_id=translate_req_id,
                )
                total_credits += cost
                any_live = True
                tr_source = "live"
                set_cached(
                    tr_cache_key,
                    "mayura_dub_v1",
                    {"translated_text": translated_raw, "request_id": translate_req_id},
                )
            translated_clean = _restore_tokens(translated_raw, token_map)

        tagged_line = _compose_tagged_tts_line(translated_clean, direction_tags)

        probe = run_probe(
            run_id=run_id,
            session_id=session_id,
            ip_hash=ip_hash,
            mode="dubforge",
            input_text=tagged_line,
            language=tgt_lang,
            voice=spk,
            stt_mode=stt_mode,
            upstream_stage_latency_ms={"document_ai": None, "llm_105b": None, "mayura": translate_ms},
            use_cache=not bypass_cache,
        )

        # Run DubForge-specific deterministic checks & persist back to trace
        ph_chk = check_placeholder_survived(list(token_map.values()), translated_clean)
        brand_chk = check_brand_name_preserved(brands, probe["transcript"])
        sku_chk = check_sku_preserved(skus, probe["transcript"])
        price_chk = check_inr_price_preserved(inr_prices, probe["transcript"])

        existing_names = {c["name"] for c in probe["checks"]}
        for chk in (ph_chk, brand_chk, sku_chk, price_chk):
            if chk["name"] not in existing_names:
                probe["checks"].append(chk)
        taxonomy, severity = derive_taxonomy_and_severity(probe["checks"])
        probe["failure_taxonomy"] = taxonomy
        probe["severity"] = severity
        persist_trace(session_id, probe)

        if probe["source"] == "live":
            any_live = True
        tts_total_ms += int(probe["tts_latency_ms"])
        stt_total_ms += int(probe["stt_latency_ms"])
        total_credits += float(probe["estimated_credits"])

        leak_chk = next((c for c in probe["checks"] if c["name"] == "spoken_tag_leak"), {"pass": True, "evidence": {}})
        export_ready = bool(
            brand_chk["pass"] and sku_chk["pass"] and price_chk["pass"] and leak_chk["pass"]
        )

        results.append(
            {
                "language": tgt_lang,
                "voice": spk,
                "translated_script": tagged_line,
                "translate_request_id": translate_req_id,
                "translate_latency_ms": translate_ms,
                "translate_source": tr_source,
                "probe": probe,
                "qa": {
                    "placeholder_survived": ph_chk,
                    "brand_name_preserved": brand_chk,
                    "sku_preserved": sku_chk,
                    "inr_price_preserved": price_chk,
                    "spoken_tag_leak": leak_chk,
                },
                "export_ready": export_ready,
            }
        )

    overall_source = "live" if any_live else "cached"
    total_ms = mayura_total_ms + tts_total_ms + stt_total_ms
    credit_summary = get_credit_summary()

    payload = sanitize_obj(
        {
            "run_id": run_id,
            "source": overall_source,
            "adapted_script": adapted_script,
            "protected_terms": {"brands": brands, "skus": skus, "inr_prices": inr_prices},
            "results": results,
            "stage_latency_ms": {
                "llm_105b": 0,
                "mayura": mayura_total_ms,
                "tts": tts_total_ms,
                "stt": stt_total_ms,
                "prism": 0,
                "total": total_ms,
            },
            "estimated_credits": round(total_credits, 2),
            "credits_remaining_estimated": credit_summary["remaining_estimated"],
        }
    )

    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO runs (run_id, session_id, mode, route, source, created_at, response_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                session_id,
                "dubforge",
                "/api/dubforge/dub",
                overall_source,
                now_ist_iso(),
                json.dumps(payload, ensure_ascii=False),
            ),
        )
    return payload
