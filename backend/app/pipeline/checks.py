from __future__ import annotations

import io
import re
import struct
import wave
from typing import Any

from app.core.validate import extract_tags
from app.pipeline.normalize import (
    extract_numbers,
    has_latin_to_indic_transliteration,
    normalize_for_comparison,
)

_SPOKEN_TAG_LEAK_WORDS: dict[str, list[str]] = {
    "<happy>": ["happy", "हैप्पी", "हॅपी"],
    "<sad>": ["sad", "सैड"],
    "<angry>": ["angry", "एंग्री", "ऐंग्री"],
    "<fear>": ["fear", "फीयर", "फियर"],
    "<confused>": ["confused", "कन्फ्यूज्ड", "कन्फ्यूज़्ड"],
    "<lust>": ["lust", "लस्ट"],
    "<whisper>": ["whisper", "व्हिस्पर", "विस्पर"],
    "<shout>": ["shout", "शाउट"],
    "[LAUGH]": ["laugh", "laughter", "लाफ", "लाफ़"],
    "[CRY]": ["cry", "क्राई", "क्राय"],
    "[SIGH]": ["sigh", "साई", "साय"],
    "[COUGH]": ["cough", "कॉफ", "कफ"],
}

_BRACKET_WORDS = ["bracket", "angle bracket", "square bracket", "ब्रैकेट"]

_SCRIPT_RANGES: dict[str, tuple[int, int]] = {
    "hi-IN": (0x0900, 0x097F),
    "mr-IN": (0x0900, 0x097F),
    "bn-IN": (0x0980, 0x09FF),
    "pa-IN": (0x0A00, 0x0A7F),
    "gu-IN": (0x0A80, 0x0AFF),
    "od-IN": (0x0B00, 0x0B7F),
    "ta-IN": (0x0B80, 0x0BFF),
    "te-IN": (0x0C00, 0x0C7F),
    "kn-IN": (0x0C80, 0x0CFF),
    "ml-IN": (0x0D00, 0x0D7F),
}

# Common transliteration hints for curated brands
_BRAND_VARIANTS: dict[str, list[str]] = {
    "glowroot": ["glowroot", "glow root", "ग्लोरूट", "ग्लो रूट", "க்ளோரூட்", "গ্লোরুট"],
    "vaaniops": ["vaaniops", "vaani ops", "वाणीऑप्स", "वाणी ऑप्स"],
    "sarvam": ["sarvam", "सर्वम", "सर्वम्", "சர்வம்", "সর্বম"],
}


def check_audio_sanity(audio_bytes: bytes, duration_ms: int, reference_text: str) -> dict[str, Any]:
    bytes_len = len(audio_bytes)
    is_riff = bytes_len >= 44 and audio_bytes[:4] == b"RIFF" and audio_bytes[8:12] == b"WAVE"
    clip_ratio = 0.0
    if is_riff:
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                if wf.getsampwidth() == 2:
                    frames = wf.readframes(wf.getnframes())
                    n_samples = len(frames) // 2
                    if n_samples > 0:
                        samples = struct.unpack(f"<{n_samples}h", frames)
                        clipped = sum(1 for s in samples if s >= 32760 or s <= -32760)
                        clip_ratio = round(clipped / n_samples, 5)
        except Exception:
            pass

    chars_per_sec = (len(reference_text) / (duration_ms / 1000.0)) if duration_ms > 0 else 999.0
    truncated_suspect = duration_ms > 0 and chars_per_sec > 45.0
    passed = is_riff and bytes_len > 1000 and duration_ms >= 300 and clip_ratio < 0.01 and not truncated_suspect

    return {
        "name": "audio_sanity",
        "pass": passed,
        "evidence": {
            "is_valid_wav": is_riff,
            "bytes": bytes_len,
            "duration_ms": duration_ms,
            "chars_per_sec": round(chars_per_sec, 2),
            "clip_ratio": clip_ratio,
            "truncated_suspect": truncated_suspect,
        },
    }


def check_spoken_tag_leak(tags: list[str], reference_text: str, transcript: str) -> dict[str, Any]:
    ref_lower = reference_text.lower()
    hyp_lower = transcript.lower()
    found: list[str] = []

    for tag in tags:
        candidates = _SPOKEN_TAG_LEAK_WORDS.get(tag, [])
        for word in candidates:
            if word in ref_lower:
                continue
            pattern = r"(?<!\w)" + re.escape(word) + r"(?!\w)"
            if re.search(pattern, hyp_lower, flags=re.IGNORECASE):
                found.append(f"{tag}->{word}")

    for bw in _BRACKET_WORDS:
        if bw not in ref_lower and bw in hyp_lower:
            found.append(f"bracket->{bw}")

    if "<" in transcript or ">" in transcript or "[" in transcript or "]" in transcript:
        found.append("literal_tag_symbol")

    return {
        "name": "spoken_tag_leak",
        "pass": len(found) == 0,
        "evidence": {
            "tags_checked": tags,
            "found_tokens": found,
            "transcript_excerpt": transcript[:200],
        },
    }


def sanitize_unknown_tags(text: str, *, raw_adversarial: bool = False) -> tuple[str, list[str]]:
    """Detect unknown <...>/[...] tags that TTS would verbalize literally.

    In normal production mode (raw_adversarial=False), strips unknown tags before synthesis
    while preserving all supported expressive emotion and sound tags.
    """
    _, unknown = extract_tags(text)
    if not unknown or raw_adversarial:
        return text, unknown
    cleaned = text
    for tok in dict.fromkeys(unknown):
        cleaned = cleaned.replace(tok, " ")
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned, unknown


def check_unknown_tag_guard(unknown_tags: list[str], *, stripped: bool) -> dict[str, Any]:
    return {
        "name": "unknown_tag_guard",
        "pass": len(unknown_tags) == 0,
        "evidence": {
            "unknown_tags": unknown_tags,
            "stripped_before_tts": stripped and len(unknown_tags) > 0,
            "mitigation": (
                "Stripped unknown tags before TTS synthesis to prevent literal verbalization."
                if stripped and unknown_tags
                else ("Raw adversarial bypass enabled; unknown tags passed through." if unknown_tags else "None needed.")
            ),
        },
    }


def check_tag_wellformed(input_text: str) -> dict[str, Any]:
    valid, unknown = extract_tags(input_text)
    return {
        "name": "tag_wellformed_input",
        "pass": len(unknown) == 0,
        "evidence": {
            "valid_tags": valid,
            "unknown_tags": unknown,
        },
    }


def check_wer_cer(
    wer: float,
    cer: float,
    reference_text: str = "",
    transcript: str = "",
    threshold: float = 0.25,
) -> dict[str, Any]:
    translit_suspect = has_latin_to_indic_transliteration(reference_text, transcript)
    return {
        "name": "wer_cer",
        "pass": wer <= threshold,
        "evidence": {
            "wer": wer,
            "cer": cer,
            "threshold": threshold,
            "transliteration_or_spoken_number_suspect": translit_suspect,
        },
    }


def check_language_script_match(language: str, transcript: str) -> dict[str, Any]:
    letters = [ch for ch in transcript if ch.isalpha()]
    if not letters:
        return {
            "name": "language_script_match",
            "pass": False,
            "evidence": {"language": language, "expected_ratio": 0.0, "letter_count": 0},
        }

    if language == "en-IN":
        matched = sum(1 for ch in letters if "a" <= ch.lower() <= "z")
    elif language in _SCRIPT_RANGES:
        lo, hi = _SCRIPT_RANGES[language]
        matched = sum(1 for ch in letters if lo <= ord(ch) <= hi)
    else:
        matched = len(letters)

    ratio = round(matched / len(letters), 3)
    # In codemix mode brands/SKUs stay Latin, so >= 0.35 native script is reasonable for Indic ads
    passed = ratio >= (0.35 if language != "en-IN" else 0.70)
    return {
        "name": "language_script_match",
        "pass": passed,
        "evidence": {
            "language": language,
            "expected_ratio": ratio,
            "letter_count": len(letters),
        },
    }


def check_warning_returned(tts_warnings: list[str]) -> dict[str, Any]:
    return {
        "name": "warning_returned",
        "pass": len(tts_warnings) == 0,
        "evidence": {"warnings": tts_warnings},
    }


def check_placeholder_survived(expected_terms: list[str], translated_text: str) -> dict[str, Any]:
    missing = [t for t in expected_terms if t and t.lower() not in translated_text.lower()]
    return {
        "name": "placeholder_survived",
        "pass": len(missing) == 0,
        "evidence": {"expected": expected_terms, "missing": missing},
    }


def check_brand_name_preserved(brands: list[str], transcript: str) -> dict[str, Any]:
    if not brands:
        return {"name": "brand_name_preserved", "pass": True, "evidence": {"brands": [], "missing": []}}
    norm_hyp = normalize_for_comparison(transcript)
    compact_hyp = norm_hyp.replace(" ", "")
    missing: list[str] = []
    matched: list[str] = []
    for brand in brands:
        b_norm = normalize_for_comparison(brand)
        variants = set(_BRAND_VARIANTS.get(b_norm.replace(" ", ""), []))
        variants.add(b_norm)
        variants.add(b_norm.replace(" ", ""))
        if any(v and (v in norm_hyp or v.replace(" ", "") in compact_hyp) for v in variants):
            matched.append(brand)
        else:
            missing.append(brand)
    return {
        "name": "brand_name_preserved",
        "pass": len(missing) == 0,
        "evidence": {"brands": brands, "matched": matched, "missing": missing},
    }


def check_sku_preserved(skus: list[str], transcript: str) -> dict[str, Any]:
    if not skus:
        return {"name": "sku_preserved", "pass": True, "evidence": {"skus": [], "missing": []}}
    norm_hyp = normalize_for_comparison(transcript)
    compact_hyp = re.sub(r"[^a-z0-9]", "", norm_hyp)
    missing: list[str] = []
    matched: list[str] = []
    for sku in skus:
        parts = [p for p in re.split(r"[^A-Za-z0-9]+", sku.lower()) if p]
        compact_sku = "".join(parts)
        # Match either full compact alphanumeric or every sub-token (digits/letters) in transcript
        if compact_sku and (compact_sku in compact_hyp or all(p in norm_hyp or p in compact_hyp for p in parts)):
            matched.append(sku)
        else:
            missing.append(sku)
    return {
        "name": "sku_preserved",
        "pass": len(missing) == 0,
        "evidence": {"skus": skus, "matched": matched, "missing": missing},
    }


def check_inr_price_preserved(inr_prices: list[str], transcript: str) -> dict[str, Any]:
    if not inr_prices:
        return {"name": "inr_price_preserved", "pass": True, "evidence": {"expected_values": [], "parsed_values": []}}
    expected_vals: list[int] = []
    for p in inr_prices:
        expected_vals.extend(extract_numbers(p))
    parsed_vals = extract_numbers(transcript)
    missing = [v for v in expected_vals if v not in parsed_vals]
    return {
        "name": "inr_price_preserved",
        "pass": len(missing) == 0,
        "evidence": {
            "expected_prices": inr_prices,
            "expected_values": expected_vals,
            "parsed_values": parsed_vals,
            "missing_values": missing,
        },
    }


def derive_taxonomy_and_severity(checks: list[dict[str, Any]]) -> tuple[list[str], str]:
    taxonomy: list[str] = []
    by_name = {c["name"]: c for c in checks}

    audio = by_name.get("audio_sanity")
    if audio and not audio["pass"]:
        ev = audio["evidence"]
        if ev.get("bytes", 0) <= 1000 or not ev.get("is_valid_wav"):
            taxonomy.append("empty_audio")
        elif ev.get("truncated_suspect"):
            taxonomy.append("truncated_audio")
        elif ev.get("clip_ratio", 0.0) >= 0.01:
            taxonomy.append("clipped_audio")

    leak = by_name.get("spoken_tag_leak")
    if leak and not leak["pass"]:
        taxonomy.append("spoken_tag_leak")

    brand = by_name.get("brand_name_preserved")
    if brand and not brand["pass"]:
        taxonomy.append("brand_mangled")

    sku = by_name.get("sku_preserved")
    if sku and not sku["pass"]:
        taxonomy.append("sku_mangled")

    price = by_name.get("inr_price_preserved")
    if price and not price["pass"]:
        taxonomy.append("price_mangled")

    wer_chk = by_name.get("wer_cer")
    if wer_chk and not wer_chk["pass"]:
        # Red-Team polish #2: distinguish spoken-form Hindi numbers & Latin->Indic transliteration from genuine word_drop
        if wer_chk.get("evidence", {}).get("transliteration_or_spoken_number_suspect"):
            taxonomy.append("stt_suspect")
        else:
            taxonomy.append("word_drop")

    script_chk = by_name.get("language_script_match")
    if script_chk and not script_chk["pass"]:
        taxonomy.append("script_mismatch")

    warn_chk = by_name.get("warning_returned")
    if warn_chk and not warn_chk["pass"]:
        taxonomy.append("warning_returned")

    if "empty_audio" in taxonomy:
        severity = "critical"
    elif any(t in taxonomy for t in ("spoken_tag_leak", "truncated_audio", "price_mangled", "brand_mangled", "sku_mangled")):
        severity = "high"
    elif any(t in taxonomy for t in ("word_drop", "script_mismatch", "clipped_audio")):
        severity = "medium"
    elif any(t in taxonomy for t in ("stt_suspect", "warning_returned")):
        severity = "low"
    else:
        severity = "none"

    return taxonomy, severity
