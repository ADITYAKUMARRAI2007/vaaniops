from __future__ import annotations

import re
import unicodedata

from app.core.errors import AppError

ALLOWED_LANGUAGES = {
    "bn-IN",
    "en-IN",
    "gu-IN",
    "hi-IN",
    "kn-IN",
    "ml-IN",
    "mr-IN",
    "od-IN",
    "pa-IN",
    "ta-IN",
    "te-IN",
}

ALLOWED_SPEAKERS = {
    "aparna_hi_customer",
    "rahul_hi_conversational",
    "kavya_hi_conversational",
    "ishita_hi_banking",
    "kabir_hi_conversational",
    "aayan_hi_conversational",
    "amit_hi_conversational",
    "shubh_en_narration_gentle",
    "ishita_en_customer",
    "dev_en_conversational",
}

EMOTION_TAGS = {
    "<happy>",
    "<sad>",
    "<angry>",
    "<fear>",
    "<confused>",
    "<lust>",
    "<whisper>",
    "<shout>",
}

SOUND_TAGS = {
    "[LAUGH]",
    "[CRY]",
    "[SIGH]",
    "[COUGH]",
}

ALLOWED_TAGS = EMOTION_TAGS | SOUND_TAGS
EMOTION_STATES = {"angry", "fear", "confused", "sad", "happy", "neutral"}

MAX_TTS_CHARS = 500
RECOMMENDED_TTS_CHARS = 450
MAX_SCENARIO_CHARS = 1000
MAX_AGENT_REPLY_CHARS = 800

_TAG_TOKEN_RE = re.compile(r"<[^<>\s]{1,24}>|\[[^\[\]\s]{1,24}\]")


def normalize_utf8_nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text or "").strip()


def extract_tags(text: str) -> tuple[list[str], list[str]]:
    found = _TAG_TOKEN_RE.findall(text or "")
    valid = [t for t in found if t in ALLOWED_TAGS]
    unknown = [t for t in found if t not in ALLOWED_TAGS]
    return valid, unknown


def validate_language(language: str) -> str:
    if language not in ALLOWED_LANGUAGES:
        raise AppError(
            "INVALID_INPUT",
            f"Unsupported language '{language}'. Allowed: {', '.join(sorted(ALLOWED_LANGUAGES))}.",
            status_code=400,
            retryable=False,
        )
    return language


def validate_voice(voice: str | None, fallback: str) -> str:
    chosen = (voice or fallback).strip()
    if chosen not in ALLOWED_SPEAKERS:
        raise AppError(
            "INVALID_INPUT",
            f"Unsupported voice '{chosen}'. Choose a voice from /api/presets.",
            status_code=400,
            retryable=False,
        )
    return chosen


def validate_tts_text(text: str) -> str:
    cleaned = normalize_utf8_nfc(text)
    if not cleaned:
        raise AppError("INVALID_INPUT", "TTS text cannot be empty.", status_code=400)
    if len(cleaned) > MAX_TTS_CHARS:
        raise AppError(
            "INVALID_INPUT",
            f"TTS text length ({len(cleaned)} chars) exceeds the {MAX_TTS_CHARS}-character limit including tags.",
            status_code=400,
        )
    return cleaned


def validate_scenario(scenario: str | None) -> str | None:
    if scenario is None:
        return None
    cleaned = normalize_utf8_nfc(scenario)
    if len(cleaned) > MAX_SCENARIO_CHARS:
        raise AppError(
            "INVALID_INPUT",
            f"Scenario exceeds {MAX_SCENARIO_CHARS} characters.",
            status_code=400,
        )
    return cleaned or None


def validate_agent_reply(text: str | None) -> str | None:
    if text is None:
        return None
    cleaned = normalize_utf8_nfc(text)
    if len(cleaned) > MAX_AGENT_REPLY_CHARS:
        raise AppError(
            "INVALID_INPUT",
            f"Agent reply exceeds {MAX_AGENT_REPLY_CHARS} characters.",
            status_code=400,
        )
    return cleaned or None
