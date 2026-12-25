# VaaniOps — 3-in-1 Expressive Voice AI Operating Studio for Bharat Enterprises

**Track:** Beta Testers (Early Preview) — Sarvam Year-End Hackathon (Dec 25–30, 2026 IST)
**Owner:** Aditya Kumar Rai (`ADITYAKUMARRAI2007`)
**Strict Embargo Rule:** NEVER mention the internal preview TTS model name or preview documentation URL in any public repo, code, UI, README, demo video, or social post. Always refer to it publicly as **"Sarvam's latest TTS model"** and load the model identifier strictly from the server-side environment variable `SARVAM_TTS_MODEL`.

## 1. Core Thesis (X-Validated Against Sarvam's Target Verticals)
One unified, 100% Sarvam-native expressive voice engine powering **three high-impact Indian business verticals** directly aligned with Sarvam's December 2026 enterprise & accessibility priorities — plus an always-on **Beta Telemetry & Reproducible Bug Drawer** that turns every real run into engineering feedback for Sarvam's TTS team.

## 2. Three Unified Enterprise Modes (One Shared Backend Engine)
1. **Mode 1 — EmpathCall (BFSI / EdTech Counselling / Support Escalation)**
   - Upload a company SOP/policy PDF (Document AI) or pick a curated preset (e.g., Angry UPI Fraud Customer, EdTech Counselling Objection).
   - AI customer speaks in any of 11 Indian languages using real emotion & sound tags (`<angry>`, `<fear>`, `<confused>`, `[SIGH]`, `<shout>`) via Sarvam's latest TTS model.
   - Human agent/judge replies by voice (Saaras STT) or text; Sarvam 105B + Prism grades empathy & policy compliance; customer's emotional state shifts live (`<angry>` -> `<confused>` -> `<happy>` + `[LAUGH]`).
   - Mayura switches the entire scenario across 10+ Indian languages in one click.

2. **Mode 2 — DubForge (D2C / Retail / Enterprise Keynote & Ad Dubbing + Brand-Name QA)**
   - Upload a product brochure, flyer, or keynote script PDF (Document AI) or pick a curated preset.
   - Sarvam 105B + Mayura adapts it into emotion-directed voiceovers across 11 Indian languages while preserving brand names, product SKUs, and INR prices.
   - Sarvam's latest TTS model renders expressive reads (`<happy>`, `<whisper>`, `[LAUGH]`).
   - Saaras STT runs automatic round-trip **Brand-Name & Number Pronunciation QA**, flagging mangled product names, prices, or literal spoken-tag leaks before export.

3. **Mode 3 — CareTone (Healthcare & Sarvam Empower Discharge Voice Companion)**
   - Upload a hospital discharge summary / prescription PDF (Document AI) or pick a curated preset.
   - Sarvam 105B + Mayura translates dense clinical English into calm, reassuring mother-tongue voice briefings across 11 Indian languages (Sarvam's latest TTS model) with clear red-flag emphasis.
   - Patients/caregivers ask follow-up questions by voice (Saaras STT) and hear calm, verified guidance grounded strictly in the uploaded document.

4. **Always-On Beta Telemetry & Reproducible Bug Drawer (Shared Across All 3 Modes)**
   - Every TTS/STT call logs real latency, `request_id`, API `warnings`, round-trip STT screening diff, and binary pass/fail tag/pronunciation flags.
   - One-click export of neutral, reproducible Markdown/JSON engineering bug reports (exact payload, `request_id`, observed vs expected) for Sarvam's product feedback form.

## 3. Non-Negotiable Winning Guardrails
- **100% Sarvam-Native AI Stack:** Zero competitor LLMs/TTS/STT/OCR APIs.
- **Zero-BYOK Judge Proxy:** Judges test live in <10 seconds with zero login and zero API key via server-side rate-limited proxy (+ clearly labeled recorded fallback only if daily quota is exhausted).
- **Zero Mocks / Zero Fabricated Metrics:** Every audio clip, latency, and `request_id` is live and real.
- **Strict Compliance:** Zero secrets, zero embargoed model names, zero private preview doc URLs anywhere in git history, UI, README, or social posts.
