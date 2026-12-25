from __future__ import annotations

import io
import re
import struct
import wave
from typing import Any

from app.core.validate import extract_tags

# Words that indicate an emotion/sound tag was literally spoken aloud by TTS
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
    "hi-IN": (0x0900, 0x097F),  # Devanagari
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
            # Skip if the word genuinely appeared in the reference text itself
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


def check_wer_cer(wer: float, cer: float, threshold: float = 0.25) -> dict[str, Any]:
    return {
        "name": "wer_cer",
        "pass": wer <= threshold,
        "evidence": {
            "wer": wer,
            "cer": cer,
            "threshold": threshold,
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
    # Allow code-mixed terms (UPI, ID, OTP, SMS) in hi-IN by requiring >= 0.45 native script
    passed = ratio >= (0.45 if language != "en-IN" else 0.70)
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

    wer_chk = by_name.get("wer_cer")
    if wer_chk and not wer_chk["pass"]:
        taxonomy.append("word_drop")

    script_chk = by_name.get("language_script_match")
    if script_chk and not script_chk["pass"]:
        taxonomy.append("script_mismatch")

    warn_chk = by_name.get("warning_returned")
    if warn_chk and not warn_chk["pass"]:
        taxonomy.append("warning_returned")

    if "empty_audio" in taxonomy:
        severity = "critical"
    elif "spoken_tag_leak" in taxonomy or "truncated_audio" in taxonomy:
        severity = "high"
    elif "word_drop" in taxonomy or "script_mismatch" in taxonomy or "clipped_audio" in taxonomy:
        severity = "medium"
    elif "warning_returned" in taxonomy:
        severity = "low"
    else:
        severity = "none"

    return taxonomy, severity
