#!/usr/bin/env python3
"""VaaniOps Stage 3A live smoke test.

Runs ONE minimal live call per Sarvam API (no retries, no loops).
Reads SARVAM_API_KEY and SARVAM_TTS_MODEL strictly from the environment.
Never prints or writes the API key or the preview TTS model identifier:
all output passes through a sanitizer that replaces both with labels.

Usage:
  .venv/bin/python scripts/smoke_test.py [--only tts,stt,translate,chat,docai]

Sanitized results are written to /tmp/vaaniops_smoke_results.json (outside the repo).
Decoded TTS audio is written to /tmp/vaaniops_smoke_tts.<ext>.
"""
import argparse
import base64
import json
import os
import sys
import time
import typing

from sarvamai import SarvamAI

RESULTS_PATH = "/tmp/vaaniops_smoke_results.json"
TTS_LABEL = "Sarvam's latest TTS model"


def _preview_literals():
    """Preview TTS identifiers known to the installed SDK, held in memory only."""
    try:
        from sarvamai.types.text_to_speech_model import TextToSpeechModel
        lits = [a for a in typing.get_args(typing.get_args(TextToSpeechModel)[0]) if isinstance(a, str)]
        return [l for l in lits if l != "bulbul:v3"]
    except Exception:
        return []


_SECRETS = []
for _v in (os.environ.get("SARVAM_API_KEY"), os.environ.get("SARVAM_TTS_MODEL")):
    if _v:
        _SECRETS.append(_v)
_SECRETS.extend(_preview_literals())


def sanitize(obj):
    s = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, default=str)
    for sec in _SECRETS:
        if not sec:
            continue
        s = s.replace(sec, "<SARVAM_TTS_MODEL>" if sec != os.environ.get("SARVAM_API_KEY") else "[REDACTED_KEY]")
        slug = sec.replace(":", "-")
        if slug != sec:
            s = s.replace(slug, "<SARVAM_TTS_MODEL>")
    return s


def log(*parts):
    print(sanitize(" ".join(p if isinstance(p, str) else json.dumps(p, ensure_ascii=False, default=str) for p in parts)))


def dump_model(m):
    if m is None:
        return None
    if hasattr(m, "model_dump"):
        return m.model_dump(mode="json")
    if hasattr(m, "dict"):
        return m.dict()
    return str(m)


def err_info(e):
    info = {"exception": type(e).__name__, "message": str(e)[:800]}
    for attr in ("status_code", "body", "headers"):
        if hasattr(e, attr):
            v = getattr(e, attr)
            if attr == "headers" and v is not None:
                v = {k: v[k] for k in v if k.lower() in ("x-request-id", "retry-after", "content-type")}
            info[attr] = v
    return json.loads(sanitize(info))


def interesting_headers(h):
    keep = {}
    for k, v in dict(h).items():
        kl = k.lower()
        if "request" in kl or "ratelimit" in kl or "rate-limit" in kl or kl in ("retry-after", "content-type", "x-sarvam-request-id"):
            keep[kl] = v
    return keep


def magic(b: bytes):
    if b[:4] == b"RIFF" and b[8:12] == b"WAVE":
        return "wav"
    if b[:3] == b"ID3" or (len(b) > 1 and b[0] == 0xFF and (b[1] & 0xE0) == 0xE0):
        return "mp3"
    if b[:4] == b"OggS":
        return "ogg"
    if b[:4] == b"fLaC":
        return "flac"
    if len(b) > 8 and b[4:8] == b"ftyp":
        return "mp4/aac"
    return "unknown"


def wav_info(b: bytes):
    import struct
    if not (b[:4] == b"RIFF" and b[8:12] == b"WAVE"):
        return None
    pos = 12
    info = {}
    while pos + 8 <= len(b):
        cid = b[pos:pos + 4]
        size = struct.unpack("<I", b[pos + 4:pos + 8])[0]
        if cid == b"fmt ":
            fmt, ch, sr, br, ba, bits = struct.unpack("<HHIIHH", b[pos + 8:pos + 24])
            info.update({"audio_format_code": fmt, "channels": ch, "sample_rate": sr, "bits_per_sample": bits})
        if cid == b"data":
            info["data_bytes"] = size
            if info.get("sample_rate") and info.get("channels") and info.get("bits_per_sample"):
                info["duration_s"] = round(size / (info["sample_rate"] * info["channels"] * info["bits_per_sample"] / 8), 3)
        pos += 8 + size + (size & 1)
    # list chunks that may carry metadata (check for embedded identifiers later via sanitizer)
    info["chunk_ids"] = []
    pos = 12
    while pos + 8 <= len(b):
        cid = b[pos:pos + 4]
        size = struct.unpack("<I", b[pos + 4:pos + 8])[0]
        info["chunk_ids"].append(cid.decode("latin-1"))
        pos += 8 + size + (size & 1)
    return info


def metadata_contains_preview_id(b: bytes) -> bool:
    for sec in _preview_literals() + [os.environ.get("SARVAM_TTS_MODEL") or ""]:
        if sec and (sec.encode() in b or sec.replace(":", "-").encode() in b):
            return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="tts,stt,translate,chat,docai")
    args = ap.parse_args()
    only = set(x.strip() for x in args.only.split(","))

    api_key = os.environ.get("SARVAM_API_KEY")
    tts_model = os.environ.get("SARVAM_TTS_MODEL")
    if not api_key:
        sys.exit("SARVAM_API_KEY is not set")
    if "tts" in only and not tts_model:
        sys.exit("SARVAM_TTS_MODEL is not set")

    client = SarvamAI(api_subscription_key=api_key, timeout=120.0)
    no_retry = {"max_retries": 0}
    results = {"sdk": {}, "calls": {}}
    import importlib.metadata as md
    results["sdk"] = {"sarvamai": md.version("sarvamai"), "python": sys.version.split()[0]}

    audio_path = None

    # (a) TTS: Sarvam's latest TTS model
    if "tts" in only:
        text = "<happy> Namaste! Your order is confirmed. [LAUGH]"
        r = {"api": "TTS (" + TTS_LABEL + ")", "input_text": text, "language_code": "en-IN",
             "speaker": "shubh_en_narration_gentle", "model": "$SARVAM_TTS_MODEL"}
        t0 = time.perf_counter()
        try:
            raw = client.text_to_speech.with_raw_response.convert(
                text=text, language_code="en-IN", speaker="shubh_en_narration_gentle",
                model=tts_model, request_options=no_retry)
            r["latency_ms"] = round((time.perf_counter() - t0) * 1000)
            r["http_status"] = raw.status_code
            r["headers_of_interest"] = interesting_headers(raw.headers)
            resp = raw.data
            d = dump_model(resp)
            r["response_keys"] = sorted(d.keys())
            r["extra_fields"] = json.loads(sanitize(getattr(resp, "model_extra", None) or {}))
            r["request_id"] = d.get("request_id")
            r["warnings"] = json.loads(sanitize(d.get("warnings")))
            audios = d.get("audios") or []
            r["audios_count"] = len(audios)
            b = base64.b64decode(audios[0]) if audios else b""
            ext = magic(b)
            r["audio_container"] = ext
            r["audio_bytes"] = len(b)
            r["base64_chars"] = len(audios[0]) if audios else 0
            r["wav_info"] = wav_info(b)
            r["audio_metadata_contains_preview_model_id"] = metadata_contains_preview_id(b)
            audio_path = "/tmp/vaaniops_smoke_tts." + (ext if ext != "unknown" else "bin")
            with open(audio_path, "wb") as f:
                f.write(b)
            r["saved_audio"] = audio_path
            r["ok"] = True
        except Exception as e:
            r["latency_ms"] = round((time.perf_counter() - t0) * 1000)
            r["ok"] = False
            r["error"] = err_info(e)
        results["calls"]["tts"] = r
        log("TTS:", r)

    # (b) Saaras STT round-trip
    if "stt" in only:
        if audio_path is None:
            import glob
            cands = sorted(glob.glob("/tmp/vaaniops_smoke_tts.*"))
            audio_path = cands[0] if cands else None
        r = {"api": "Saaras STT", "model": "saaras:v4", "mode": "transcribe", "language_code": "en-IN", "file": audio_path}
        if not audio_path:
            r["ok"] = False
            r["error"] = "no TTS audio available; skipped to avoid a wasted call"
        else:
            t0 = time.perf_counter()
            try:
                with open(audio_path, "rb") as f:
                    raw = client.speech_to_text.with_raw_response.transcribe(
                        file=f, model="saaras:v4", mode="transcribe", language_code="en-IN",
                        request_options=no_retry)
                r["latency_ms"] = round((time.perf_counter() - t0) * 1000)
                r["http_status"] = raw.status_code
                r["headers_of_interest"] = interesting_headers(raw.headers)
                resp = raw.data
                d = dump_model(resp)
                r["response_keys"] = sorted(d.keys())
                r["extra_fields"] = json.loads(sanitize(getattr(resp, "model_extra", None) or {}))
                r["response"] = json.loads(sanitize(d))
                tr = (d.get("transcript") or "").lower()
                r["tag_words_in_transcript"] = [w for w in ("happy", "laugh", "laughter") if w in tr]
                r["ok"] = True
            except Exception as e:
                r["latency_ms"] = round((time.perf_counter() - t0) * 1000)
                r["ok"] = False
                r["error"] = err_info(e)
        results["calls"]["stt"] = r
        log("STT:", r)

    # (c) Mayura translate
    if "translate" in only:
        r = {"api": "Mayura Translate", "model": "mayura:v1", "source_language_code": "en-IN",
             "target_language_code": "hi-IN", "input": "Your order has been confirmed and will arrive tomorrow."}
        t0 = time.perf_counter()
        try:
            raw = client.text.with_raw_response.translate(
                input=r["input"], source_language_code="en-IN", target_language_code="hi-IN",
                model="mayura:v1", request_options=no_retry)
            r["latency_ms"] = round((time.perf_counter() - t0) * 1000)
            r["http_status"] = raw.status_code
            r["headers_of_interest"] = interesting_headers(raw.headers)
            resp = raw.data
            d = dump_model(resp)
            r["response_keys"] = sorted(d.keys())
            r["extra_fields"] = json.loads(sanitize(getattr(resp, "model_extra", None) or {}))
            r["response"] = json.loads(sanitize(d))
            r["ok"] = True
        except Exception as e:
            r["latency_ms"] = round((time.perf_counter() - t0) * 1000)
            r["ok"] = False
            r["error"] = err_info(e)
        results["calls"]["translate"] = r
        log("TRANSLATE:", r)

    # (d) Sarvam 105B structured JSON
    if "chat" in only:
        r = {"api": "Sarvam 105B chat", "model": "sarvam-105b", "max_tokens": 150, "reasoning_effort": "omitted (API default)",
             "response_format": {"type": "json_object"}}
        t0 = time.perf_counter()
        try:
            raw = client.chat.with_raw_response.completions(
                model="sarvam-105b",
                messages=[
                    {"role": "system", "content": "Reply with JSON only, keys: intent (string), emotion (string)."},
                    {"role": "user", "content": "Customer says: My order is late!"},
                ],
                max_tokens=150,
                response_format={"type": "json_object"},
                request_options=no_retry,
            )
            r["latency_ms"] = round((time.perf_counter() - t0) * 1000)
            r["http_status"] = raw.status_code
            r["headers_of_interest"] = interesting_headers(raw.headers)
            resp = raw.data
            d = dump_model(resp)
            r["response_keys"] = sorted(d.keys())
            r["extra_fields"] = json.loads(sanitize(getattr(resp, "model_extra", None) or {}))
            r["response"] = json.loads(sanitize(d))
            content = ((d.get("choices") or [{}])[0].get("message") or {}).get("content")
            try:
                json.loads(content)
                r["content_is_valid_json"] = True
            except Exception:
                r["content_is_valid_json"] = False
            r["ok"] = True
        except Exception as e:
            r["latency_ms"] = round((time.perf_counter() - t0) * 1000)
            r["ok"] = False
            r["error"] = err_info(e)
        results["calls"]["chat"] = r
        log("CHAT:", r)

    # (e) Document AI availability: capabilities endpoint (no document job submitted)
    if "docai" in only:
        r = {"api": "Document AI capabilities", "sdk_method": "client.doc_ai.get_capabilities()"}
        t0 = time.perf_counter()
        try:
            raw = client.doc_ai.with_raw_response.get_capabilities(request_options=no_retry)
            r["latency_ms"] = round((time.perf_counter() - t0) * 1000)
            r["http_status"] = raw.status_code
            r["headers_of_interest"] = interesting_headers(raw.headers)
            resp = raw.data
            d = dump_model(resp)
            r["response_keys"] = sorted(d.keys())
            r["extra_fields"] = json.loads(sanitize(getattr(resp, "model_extra", None) or {}))
            r["response"] = json.loads(sanitize(d))
            r["ok"] = True
        except Exception as e:
            r["latency_ms"] = round((time.perf_counter() - t0) * 1000)
            r["ok"] = False
            r["error"] = err_info(e)
        results["calls"]["docai"] = r
        log("DOCAI:", r)

    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        f.write(sanitize(results))
    log("results written to", RESULTS_PATH)


if __name__ == "__main__":
    main()
