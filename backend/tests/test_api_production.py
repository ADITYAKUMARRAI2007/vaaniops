from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, load_settings
from app.core.validate import (
    ALLOWED_LANGUAGES,
    ALLOWED_SPEAKERS,
    DEFAULT_SPEAKER_BY_LANG,
    default_speaker_for_language,
    validate_voice,
)
from app.main import app
from app.pipeline.checks import check_unknown_tag_guard, sanitize_unknown_tags
from app.store import db as db_mod
from app.store.seed import seed_recorded_traces


@pytest.fixture()
def prod_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Isolated TestClient backed by a fresh temp SQLite DB with startup seeding."""
    monkeypatch.setenv("VAANIOPS_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("VAANIOPS_APP_VERSION", raising=False)
    fresh_settings: Settings = load_settings()

    import app.config as cfg_mod
    import app.main as main_mod
    import app.routes.audio as audio_mod
    import app.routes.benchmark as bench_mod
    import app.routes.health as health_mod
    import app.routes.presets as presets_mod
    import app.store.seed as seed_mod

    for mod in (cfg_mod, db_mod, main_mod, audio_mod, bench_mod, health_mod, presets_mod, seed_mod):
        if hasattr(mod, "settings"):
            monkeypatch.setattr(mod, "settings", fresh_settings)

    with TestClient(app) as client:
        yield client


def test_health_and_security_headers(prod_client: TestClient) -> None:
    res = prod_client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["version"] == "1.2.0"
    assert body["db"]["ok"] is True
    assert body["db"]["traces"] >= 5

    # Security headers middleware
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"


def test_sqlite_pragmas_enabled(prod_client: TestClient) -> None:
    with db_mod.get_conn() as conn:
        jm = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        bt = conn.execute("PRAGMA busy_timeout;").fetchone()[0]
        fk = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
    assert str(jm).lower() == "wal"
    assert int(bt) >= 5000
    assert int(fk) == 1


def test_startup_seeding_idempotent(prod_client: TestClient) -> None:
    before = prod_client.get("/health").json()["db"]["traces"]
    inserted_again = seed_recorded_traces()
    after = prod_client.get("/health").json()["db"]["traces"]
    assert inserted_again == 0
    assert after == before


def test_benchmark_endpoint_and_audio_security(prod_client: TestClient) -> None:
    res = prod_client.get("/api/benchmark")
    assert res.status_code == 200
    data = res.json()
    assert len(data["cases"]) == 66
    assert data["summary"]["languages_tested"] == 11
    assert len(data["hero_emotion_shift"]) == 2

    # Valid benchmark WAV returns 200 + Cache-Control
    wav = prod_client.get("/api/benchmark/audio/hero_emotion_angry.wav")
    assert wav.status_code == 200
    assert wav.headers.get("content-type", "").startswith("audio/wav")
    assert "max-age=3600" in wav.headers.get("cache-control", "")
    assert wav.content[:4] == b"RIFF"

    # Path traversal and missing file attempts rejected (400 or 404, never 200)
    for bad in ("../etc/passwd", "..%2F..%2Fetc%2Fpasswd", "..secret.wav", "nonexistent_clip.wav"):
        bad_res = prod_client.get(f"/api/benchmark/audio/{bad}")
        assert bad_res.status_code in (400, 404)


def test_recorded_audio_endpoint_and_traversal(prod_client: TestClient) -> None:
    traces = prod_client.get("/api/traces").json()["items"]
    assert len(traces) >= 5
    audio_ref = next(t["audio_ref"] for t in traces if t.get("audio_ref"))

    ok_res = prod_client.get(f"/api/audio/{audio_ref}")
    assert ok_res.status_code == 200
    assert "max-age=3600" in ok_res.headers.get("cache-control", "")

    for bad in ("../etc/passwd", "aud_../../etc/passwd", "bad_ref"):
        bad_res = prod_client.get(f"/api/audio/{bad}")
        assert bad_res.status_code in (400, 404)


def test_human_labels_persist_and_export(prod_client: TestClient) -> None:
    traces = prod_client.get("/api/traces").json()["items"]
    probe_id = traces[0]["probe_id"]

    # Valid trace label persists
    r1 = prod_client.post(
        f"/api/traces/{probe_id}/label",
        json={"label": "Pass", "notes": "Clear emotion transition on listening"},
    )
    assert r1.status_code == 200
    assert r1.json()["human_label"] == "Pass"

    # Invalid trace label rejected
    r_bad = prod_client.post(f"/api/traces/{probe_id}/label", json={"label": "NotAValidLabel"})
    assert r_bad.status_code in (400, 422)

    # Valid benchmark case label persists
    bench = prod_client.get("/api/benchmark").json()
    case_id = bench["cases"][0]["case_id"]
    r2 = prod_client.post(
        f"/api/benchmark/{case_id}/label",
        json={"label": "Tag Ignored", "notes": "Unknown tag spoken literally"},
    )
    assert r2.status_code == 200
    assert r2.json()["human_label"] == "Tag Ignored"

    # Invalid benchmark label rejected
    r2_bad = prod_client.post(f"/api/benchmark/{case_id}/label", json={"label": "Bogus"})
    assert r2_bad.status_code in (400, 422)

    # Export Markdown (GET) & JSON (POST) both contain persisted human labels
    md_res = prod_client.get("/api/reports/export?format=markdown")
    assert md_res.status_code == 200
    md_body = md_res.json()
    assert md_body["finding_count"] >= 5
    assert "human_label: `Pass`" in md_body["markdown"]
    assert case_id in md_body["markdown"]
    assert "Tag Ignored" in md_body["markdown"]

    json_res = prod_client.post("/api/reports/export", json={"format": "json", "include_passed": True})
    assert json_res.status_code == 200
    j_data = json_res.json()["json"]
    labeled_traces = [f for f in j_data["findings"] if f["human_label"] == "Pass"]
    assert len(labeled_traces) >= 1
    assert any(bl["case_id"] == case_id and bl["human_label"] == "Tag Ignored" for bl in j_data["benchmark_human_labels"])


def test_unknown_tag_guard_helper() -> None:
    sample = "<angry> मेरा पैसा वापस करो <sarcastic> अभी [GASP] [SIGH]"

    # Production mode strips unknown tags while preserving known tags
    cleaned, unknown = sanitize_unknown_tags(sample, raw_adversarial=False)
    assert "<angry>" in cleaned
    assert "[SIGH]" in cleaned
    assert "<sarcastic>" not in cleaned
    assert "[GASP]" not in cleaned
    assert unknown == ["<sarcastic>", "[GASP]"]

    chk = check_unknown_tag_guard(unknown, stripped=True)
    assert chk["pass"] is False
    assert chk["evidence"]["stripped_before_tts"] is True

    # Adversarial bypass preserves raw text
    raw_out, raw_unknown = sanitize_unknown_tags(sample, raw_adversarial=True)
    assert raw_out == sample
    assert raw_unknown == ["<sarcastic>", "[GASP]"]

    # Clean text passes guard
    clean_only = "<happy> आपका रिफंड मिल गया है। [LAUGH]"
    out_clean, unk_clean = sanitize_unknown_tags(clean_only, raw_adversarial=False)
    assert out_clean == clean_only
    assert unk_clean == []
    assert check_unknown_tag_guard(unk_clean, stripped=True)["pass"] is True


def test_all_11_language_defaults_valid_and_no_422_speaker() -> None:
    assert "anagha_ml_companion" not in ALLOWED_SPEAKERS
    assert len(ALLOWED_LANGUAGES) == 11
    for lang in sorted(ALLOWED_LANGUAGES):
        spk = default_speaker_for_language(lang, "aparna_hi_customer")
        assert spk != "anagha_ml_companion"
        assert spk in ALLOWED_SPEAKERS
        assert DEFAULT_SPEAKER_BY_LANG[lang] == spk
        assert validate_voice(spk, "aparna_hi_customer") == spk


def test_presets_and_recorded_presets(prod_client: TestClient) -> None:
    p_res = prod_client.get("/api/presets")
    assert p_res.status_code == 200
    pdata = p_res.json()
    assert len(pdata["languages"]) == 11
    assert len(pdata["presets"]) >= 3

    for preset_id in (
        "empathcall_upi_fraud_hi",
        "dubforge_d2c_serum",
        "caretone_discharge_diabetes",
    ):
        rec = prod_client.get(f"/api/presets/{preset_id}/recorded")
        assert rec.status_code == 200
        assert rec.json()
