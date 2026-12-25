from __future__ import annotations

import logging
import os
import re
from typing import Any

from app.config import TTS_MODEL_PUBLIC_LABEL

logger = logging.getLogger("vaaniops.sanitize")

_AUTH_HEADER_RE = re.compile(
    r"(?i)(api-subscription-key|authorization|bearer)\s*[:=]?\s*[A-Za-z0-9._\-]{8,}"
)
_PREVIEW_URL_RE = re.compile(
    r"""https?://[^\s"'<>]*(?:preview[^\s"'<>]*sarvam|sarvam[^\s"'<>]*preview|docs\.buildwithfern\.com)[^\s"'<>]*""",
    re.IGNORECASE,
)


def warn_if_tts_model_unset() -> None:
    if not os.environ.get("SARVAM_TTS_MODEL", "").strip():
        logger.warning(
            "SARVAM_TTS_MODEL is unset; live TTS calls will fail fast and runtime model-ID scrubbing has no model value to match."
        )


def _runtime_sensitive_model_variants() -> list[str]:
    model = os.environ.get("SARVAM_TTS_MODEL", "").strip()
    if not model:
        return []
    variants = {
        model,
        model.replace("_", "-"),
        model.replace("-", "_"),
        model.replace(":", "-"),
        model.replace(":", "_"),
    }
    return sorted((v for v in variants if v), key=len, reverse=True)


def sanitize_text(text: str) -> str:
    if not isinstance(text, str) or not text:
        return text

    out = text
    api_key = os.environ.get("SARVAM_API_KEY", "").strip()
    if api_key and len(api_key) >= 6:
        out = out.replace(api_key, "[redacted]")

    for variant in _runtime_sensitive_model_variants():
        out = re.sub(re.escape(variant), TTS_MODEL_PUBLIC_LABEL, out, flags=re.IGNORECASE)

    out = _AUTH_HEADER_RE.sub(r"\1: [redacted]", out)
    out = _PREVIEW_URL_RE.sub("[redacted-url]", out)
    return out


def sanitize_obj(value: Any) -> Any:
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, list):
        return [sanitize_obj(item) for item in value]
    if isinstance(value, tuple):
        return [sanitize_obj(item) for item in value]
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for k, v in value.items():
            key_str = sanitize_text(str(k)) if isinstance(k, str) else k
            cleaned[key_str] = sanitize_obj(v)
        return cleaned
    return value
