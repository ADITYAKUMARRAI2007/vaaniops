from __future__ import annotations

import io
import os
import wave
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.errors import AppError
from app.core.guard import check_and_record_rate_limit
from app.core.sanitize import sanitize_obj, sanitize_text
from app.main import app
from app.pipeline.checks import check_audio_sanity, check_language_script_match, check_spoken_tag_leak
from app.pipeline.normalize import compute_wer_cer, strip_tags
from app.store.db import init_db


def test_sanitizer_scrubs_secrets_and_model_variants(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SARVAM_API_KEY", "sk_test_supersecret_9999")
    monkeypatch.setenv("SARVAM_TTS_MODEL", "demo_internal_v9")

    raw = (
        "Key=sk_test_supersecret_9999 model=demo_internal_v9 slug=demo-internal-v9 "
        "Header api-subscription-key: abcd1234efgh5678 "
        "Docs https://example.invalid/preview-sarvam/guide"
    )
    cleaned = sanitize_text(raw)
    assert "sk_test_supersecret_9999" not in cleaned
    assert "demo_internal_v9" not in cleaned
    assert "demo-internal-v9" not in cleaned
    assert "abcd1234efgh5678" not in cleaned
    assert "example.invalid/preview-sarvam" not in cleaned
    fern_host = ".".join(["demo", "docs", "buildwithfern", "com"])
    fern = sanitize_text(f"See https://{fern_host}/api-reference/tts")
    assert "buildwithfern.com" not in fern
    assert "[redacted-url]" in fern
    assert "Sarvam's latest TTS model" in cleaned

    nested = sanitize_obj({"err": "failed on demo-internal-v9", "list": ["sk_test_supersecret_9999"]})
    assert "demo-internal-v9" not in nested["err"]
    assert nested["list"] == ["[redacted]"]


def test_spoken_tag_leak_detector() -> None:
    # Clean transcript: tags performed, not spoken
    res_clean = check_spoken_tag_leak(
        ["<angry>", "[SIGH]"],
        "मेरा पैसा अभी तक वापस नहीं आया!",
        "मेरा पैसा अभी तक वापस नहीं आया",
    )
    assert res_clean["pass"] is True
    assert res_clean["evidence"]["found_tokens"] == []

    # Leaked English tag word
    res_leak_en = check_spoken_tag_leak(
        ["<angry>", "[SIGH]"],
        "मेरा पैसा अभी तक वापस नहीं आया!",
        "angry मेरा पैसा अभी तक वापस नहीं आया sigh",
    )
    assert res_leak_en["pass"] is False
    assert any("angry" in tok for tok in res_leak_en["evidence"]["found_tokens"])
    assert any("sigh" in tok for tok in res_leak_en["evidence"]["found_tokens"])

    # Leaked Hindi transliterated tag word
    res_leak_hi = check_spoken_tag_leak(
        ["<happy>", "[LAUGH]"],
        "आपका ऑर्डर कन्फर्म हो गया है।",
        "हैप्पी आपका ऑर्डर कन्फर्म हो गया है लाफ",
    )
    assert res_leak_hi["pass"] is False
    assert len(res_leak_hi["evidence"]["found_tokens"]) >= 2


def test_normalization_and_wer_cer() -> None:
    ref = strip_tags("<angry> मेरा ₹१४,५०० वापस करो! [SIGH]")
    assert "<angry>" not in ref and "[SIGH]" not in ref
    n_ref, n_hyp, wer, cer = compute_wer_cer("मेरा १४५०० वापस करो।", "मेरा 14500 वापस करो")
    assert n_ref == n_hyp
    assert wer == 0.0
    assert cer == 0.0


def test_audio_sanity_and_script_match() -> None:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(22050)
        wf.writeframes(b"\x00\x01" * 22050)  # 1 second quiet PCM
    chk = check_audio_sanity(buf.getvalue(), 1000, "मेरा पैसा वापस करो")
    assert chk["pass"] is True

    scr = check_language_script_match("hi-IN", "मेरा UPI पैसा वापस करो")
    assert scr["pass"] is True


def test_rate_limiter_enforces_ip_window(tmp_path: Path) -> None:
    db_file = tmp_path / "rl.db"
    init_db(db_path=db_file, audio_dir=tmp_path / "audio")
    check_and_record_rate_limit(ip_hash="ip1", session_id="s1", limit_per_min=2, session_cap=10, db_path=db_file)
    check_and_record_rate_limit(ip_hash="ip1", session_id="s1", limit_per_min=2, session_cap=10, db_path=db_file)
    with pytest.raises(AppError) as exc_info:
        check_and_record_rate_limit(ip_hash="ip1", session_id="s1", limit_per_min=2, session_cap=10, db_path=db_file)
    assert exc_info.value.error_code == "RATE_LIMITED"
    assert exc_info.value.status_code == 429


def test_api_health_presets_scaffolds_and_export() -> None:
    with TestClient(app) as client:
        r_health = client.get("/health")
        assert r_health.status_code == 200
        body = r_health.json()
        assert body["status"] == "ok"
        assert body["service"] == "vaaniops"
        assert set(body["env"].keys()) == {"SARVAM_API_KEY", "SARVAM_TTS_MODEL", "SARVAM_TTS_SPEAKER_DEFAULT"}
        # Never expose raw values
        for v in body["env"].values():
            assert v in ("present", "missing")

        r_presets = client.get("/api/presets")
        assert r_presets.status_code == 200
        assert any(p["preset_id"] == "empathcall_upi_fraud_hi" for p in r_presets.json()["presets"])

        r_est = client.post("/api/dubforge/dub", json={"estimate_only": True, "target_languages": ["hi-IN", "ta-IN"]})
        assert r_est.status_code == 200
        assert r_est.json()["estimate"]["tts_calls"] == 2

        r_dub_batch = client.post("/api/dubforge/dub", json={"estimate_only": True, "target_languages": ["hi-IN", "ta-IN", "bn-IN", "te-IN", "mr-IN"]})
        assert r_dub_batch.status_code == 400
        assert r_dub_batch.json()["error_code"] == "BATCH_TOO_LARGE"

        r_doc = client.post("/api/documents/ingest", data={"mode": "caretone", "language": "en-IN", "text": "Take Metformin 500 mg after meals. Price ₹499 SKU GR-VC-30."})
        assert r_doc.status_code == 200
        doc_body = r_doc.json()
        assert doc_body["document_id"].startswith("doc_")
        assert "₹499" in doc_body["detected_entities"]["inr_prices"]
        assert "GR-VC-30" in doc_body["detected_entities"]["skus"]

        r_exp = client.post("/api/reports/export", json={"format": "both", "include_passed": True})
        assert r_exp.status_code == 200
        exp = r_exp.json()
        assert "markdown" in exp and "json" in exp
        assert "Sarvam's latest TTS model" in exp["markdown"]


def test_dubforge_checks_and_hindi_numeral_taxonomy() -> None:
    from app.pipeline.checks import (
        check_brand_name_preserved,
        check_inr_price_preserved,
        check_sku_preserved,
        check_wer_cer,
        derive_taxonomy_and_severity,
    )
    from app.pipeline.normalize import extract_numbers, hindi_number_words_to_digits

    assert hindi_number_words_to_digits("चौदह हज़ार पाँच सौ रुपये") == "14500 रुपये"
    assert 499 in extract_numbers("अब सिर्फ चार सौ निन्यानबे रुपये में")

    assert check_brand_name_preserved(["GlowRoot"], "मिलिए GlowRoot Vitamin-C Serum से")["pass"] is True
    assert check_brand_name_preserved(["GlowRoot"], "मिलिए ग्लोरूट सीरम से")["pass"] is True
    assert check_sku_preserved(["GR-VC-30"], "SKU GR VC 30 अभी उपलब्ध है")["pass"] is True
    assert check_inr_price_preserved(["₹499"], "अब सिर्फ चार सौ निन्यानबे रुपये में")["pass"] is True
    assert check_inr_price_preserved(["₹499"], "अब सिर्फ 999 रुपये में")["pass"] is False

    # Red-Team polish #2: spoken Hindi numbers / Latin->Devanagari transliteration maps to stt_suspect, not word_drop
    wer_translit = check_wer_cer(
        0.55,
        0.60,
        reference_text="मुझे 14500 का unauthorized UPI debit दिखा",
        transcript="मुझे चौदह हज़ार पाँच सौ का अनऑथराइज़्ड यू पी आई डेबिट दिखा",
    )
    tax, sev = derive_taxonomy_and_severity([wer_translit])
    assert "stt_suspect" in tax
    assert "word_drop" not in tax
    assert sev == "low"

    # Genuine word drop (same script, no transliteration) still maps to word_drop
    wer_drop = check_wer_cer(
        0.60,
        0.55,
        reference_text="अब मुझे थोड़ी राहत महसूस हो रही है",
        transcript="अब मुझे राहत है",
    )
    tax2, sev2 = derive_taxonomy_and_severity([wer_drop])
    assert "word_drop" in tax2
    assert sev2 == "medium"


def test_recorded_fallback_presets_and_audio() -> None:
    with TestClient(app) as client:
        h = client.get("/health").json()
        assert h["recorded_presets"] >= 3

        for pid in ("empathcall_upi_fraud_hi", "dubforge_d2c_serum", "caretone_discharge_diabetes"):
            r = client.get(f"/api/presets/{pid}/recorded")
            assert r.status_code == 200, f"Missing recorded preset {pid}"
            body = r.json()
            assert body["source"] == "recorded"
            # Verify first audio_ref serves a valid RIFF/WAVE clip
            if "probe" in body and body["probe"]:
                ref = body["probe"]["audio_ref"]
            else:
                ref = body["results"][0]["probe"]["audio_ref"]
            aud = client.get(f"/api/audio/{ref}")
            assert aud.status_code == 200
            assert "audio/wav" in aud.headers.get("content-type", "")
            assert aud.content[:4] == b"RIFF" and aud.content[8:12] == b"WAVE"


def test_startup_seeds_recorded_traces_idempotently_and_health_version(tmp_path: Path) -> None:
    import app.config as config_mod
    import app.store.db as db_mod

    db_file = tmp_path / "seed.db"
    original = config_mod.settings
    patched = config_mod.Settings(**{**original.__dict__, "db_path": db_file, "audio_dir": tmp_path / "audio", "data_dir": tmp_path})
    # Route modules imported settings by name; patch every module that holds it.
    import sys

    holders = [m for m in list(sys.modules.values()) if getattr(m, "settings", None) is original]
    for m in holders:
        m.settings = patched
    try:
        from app.store.seed import seed_recorded_traces

        init_db()
        with TestClient(app) as client:
            h = client.get("/health").json()
            assert h["version"] == "1.0.0"
            assert h["db"]["traces"] > 0
            seeded = h["db"]["traces"]

            t = client.get("/api/traces").json()
            assert len(t["items"]) == seeded
            assert {i["source"] for i in t["items"]} == {"recorded"}
            assert {i["mode"] for i in t["items"]} == {"empathcall", "dubforge", "caretone"}
            for item in t["items"]:
                aud = client.get(f"/api/audio/{item['audio_ref']}")
                assert aud.status_code == 200
                assert aud.content[:4] == b"RIFF"

            exp = client.post("/api/reports/export", json={"format": "markdown", "include_passed": True}).json()
            assert exp["finding_count"] == seeded

        # Restart: seeding again must not duplicate or overwrite.
        assert seed_recorded_traces() == 0
        with TestClient(app) as client:
            assert client.get("/health").json()["db"]["traces"] == seeded
    finally:
        for m in holders:
            m.settings = original


def test_benchmark_endpoint_audio_and_human_labels(tmp_path: Path) -> None:
    import sys
    import app.config as config_mod

    db_file = tmp_path / "bench.db"
    original = config_mod.settings
    patched = config_mod.Settings(**{**original.__dict__, "db_path": db_file, "audio_dir": tmp_path / "audio", "data_dir": tmp_path})
    holders = [m for m in list(sys.modules.values()) if getattr(m, "settings", None) is original]
    for m in holders:
        m.settings = patched
    try:
        init_db()
        with TestClient(app) as client:
            r = client.get("/api/benchmark")
            assert r.status_code == 200
            data = r.json()
            assert data["summary"]["total_clips"] == 66
            assert data["summary"]["languages_tested"] == 11
            assert len(data["hero_emotion_shift"]) == 2

            # Verify hero audio wav serves cleanly
            hero_url = data["hero_emotion_shift"][0]["audio_url"]
            wav = client.get(hero_url)
            assert wav.status_code == 200
            assert "audio/wav" in wav.headers.get("content-type", "")
            assert wav.content[:4] == b"RIFF"

            # Label a benchmark case and verify persistence
            cid = data["cases"][0]["case_id"]
            lr = client.post(f"/api/benchmark/{cid}/label", json={"label": "Mispronounced", "notes": "Checked audio"})
            assert lr.status_code == 200
            assert lr.json()["human_label"] == "Mispronounced"

            r2 = client.get("/api/benchmark").json()
            c0 = next(c for c in r2["cases"] if c["case_id"] == cid)
            assert c0["human_label"] == "Mispronounced"
            assert r2["summary"]["human_labeled_count"] == 1

            # Label a seeded trace and verify Export Markdown/JSON includes human_label
            traces = client.get("/api/traces").json()["items"]
            assert len(traces) > 0
            pid = traces[0]["probe_id"]
            tlr = client.post(f"/api/traces/{pid}/label", json={"label": "Tag Ignored"})
            assert tlr.status_code == 200
            assert tlr.json()["human_label"] == "Tag Ignored"

            exp = client.post("/api/reports/export", json={"format": "both", "include_passed": True}).json()
            assert "Tag Ignored" in exp["markdown"]
            f0 = next(f for f in exp["json"]["findings"] if pid in f["finding_id"])
            assert f0["human_label"] == "Tag Ignored"
            assert f0["listening_confirmed"] is True

            # Invalid label returns 400
            bad = client.post(f"/api/traces/{pid}/label", json={"label": "InvalidLabel"})
            assert bad.status_code == 400
    finally:
        for m in holders:
            m.settings = original
