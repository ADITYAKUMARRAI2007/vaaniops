# VaaniOps

[![VaaniOps CI](https://github.com/ADITYAKUMARRAI2007/vaaniops/actions/workflows/ci.yml/badge.svg)](https://github.com/ADITYAKUMARRAI2007/vaaniops/actions/workflows/ci.yml)
[![Live Demo](https://img.shields.io/badge/Live%20Demo-vaaniops--7hbs.onrender.com-f97316?style=flat)](https://vaaniops-7hbs.onrender.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-38bdf8.svg)](backend/requirements.txt)
[![React + TypeScript](https://img.shields.io/badge/Frontend-React%20%2B%20TypeScript-61dafb.svg)](frontend/package.json)

> **Why VaaniOps Wins Beta Testers:** **68 live clips · 11 Indian languages · 6 Sarvam AI products · 18 `request_id`-backed findings · Zero-BYOK live proxy.** Instead of another thin voice wrapper, VaaniOps stress-tests **Sarvam's latest TTS model** end-to-end across three enterprise suites, catches silent production edge cases with round-trip **Saaras v4** + **Human Listening Sign-Off**, ships closed-loop mitigations (Production Unknown-Tag Guard + 11-language speaker fallback), and exports 1-click reproducible Markdown/JSON bug reports.

- **Live Zero-BYOK App (no login or API key):** https://vaaniops-7hbs.onrender.com
- **Demo Video (83 seconds):** [VaaniOps demo for the Sarvam Year-End Hackathon](https://drive.google.com/file/d/1Y5s-VMy_O1XlFfyLmLk5a1dgUyp0DgIx/view?usp=drivesdk) · earlier [15-second preview clip](https://drive.google.com/file/d/1ZQkEh1ZPPF-3iIq5_aJarAPSSZbPBw-e/view?usp=drivesdk)
- **Evaluation Methodology & Rubric:** [`EVALUATION.md`](EVALUATION.md) · **Sarvam Beta Feedback:** [`FEEDBACK_DRAFT.md`](FEEDBACK_DRAFT.md)

---

## Live Application Screenshots

### 1. 10-Second Judge View: Benchmark Scorecard, Top 3 Verified Findings & 2-Second Emotion Shift
![VaaniOps Hero & Scorecard](docs/screenshots/hero-and-scorecard.png)

### 2. Interactive 11-Language Adversarial Matrix (66 Stress Clips · Filterable · Inline WAV · Human Sign-Off)
![VaaniOps 11-Language Adversarial Matrix](docs/screenshots/benchmark-matrix.png)

### 3. Shared Beta Telemetry & Reproducible Bug Drawer (Pre-Seeded Traces + 1-Click Markdown/JSON Export)
![VaaniOps Beta Telemetry Drawer](docs/screenshots/telemetry-drawer.png)

---

## 60-Second Judge Walkthrough

No login and no API key required—the backend holds the Sarvam key behind a rate-limited zero-BYOK proxy and pre-seeds 5 verified recorded traces on startup.

| Step | Time | Action in Live App | What You Verify |
| --- | --- | --- | --- |
| **1. Hear Emotion Shift** | **2 sec** | Click **Frustrated / Angry** then **Relieved / Warm** in the top hero bar | Instant audible expressive contrast on the same ₹14,999 UPI refund line (0 credits, real `request_id`s) |
| **2. Inspect Adversarial Matrix** | **15 sec** | Click **Inspect 11-Language Adversarial Matrix** in the top scorecard | All 66 clips across 11 Indian languages, 6 failure categories, inline WAV playback, and the 3 top Sarvam findings |
| **3. Run an Enterprise Suite** | **20 sec** | Click **Start EmpathCall (Live)**, **Run Live DubForge**, or **Load Verified Recorded Run (0 Credits)** | Live multi-API pipeline (`105B` / `Mayura` / `Document AI` / `Prism` → `TTS` → `Saaras v4`) with latency, WER/CER & tag-guard checks |
| **4. Label & Export Bug Report** | **20 sec** | Scroll to **Beta Telemetry Drawer**, set a **Human Sign-Off** label, click **Export Markdown** | SQLite-persisted human listening label + downloadable engineering bug report with exact Sarvam `request_id`s |

---

## Three Enterprise Stress-Test Suites

| Suite | Enterprise Buyer | Closed-Loop Pipeline |
| --- | --- | --- |
| **Suite 1: Emotion Transitions (EmpathCall)** | BFSI / Fintech support leads | 1-click **Hear the Emotion Shift** hero pair + 11-language live AI customer opening `<angry>` and shifting dynamically (`<angry>` → `<happy>`) based on agent empathy. |
| **Suite 2: Brand & Code-Mix Dubbing (DubForge)** | D2C / EdTech localization teams | English ad script translated by **Mayura** into up to 4 Indian languages, voiced with direction tags, then checked for brand, SKU, INR price, and spoken-tag leaks. |
| **Suite 3: Clinical Grounding (CareTone)** | Healthcare discharge teams | Discharge PDF parsed by **Document AI**, **Sarvam 105B** drafts a grounded mother-tongue briefing, **Sarvam Prism** scores grounding, and patients ask follow-up questions by text or voice. |

---

## Architecture (6-Product Closed-Loop Sarvam Pipeline)

```mermaid
flowchart LR
  J[Judge Browser<br/>Zero-BYOK · No Login] --> UI[React + Vite Studio<br/>Scorecard · 3 Suites · Telemetry Drawer]
  UI --> API[FastAPI Zero-BYOK Proxy<br/>Rate Limit · Credit Caps · Security Headers]

  API --> SA1[Saaras v4 STT<br/>Mic / Uploaded Audio]
  API --> DOC[Sarvam Document AI<br/>Discharge PDF Parse]
  SA1 --> LLM[Sarvam 105B<br/>Roleplay · Empathy · Briefing]
  DOC --> LLM
  API --> MAY[Mayura v1<br/>Multilingual Ad Translation]

  LLM --> GUARD[Production Unknown-Tag Guard<br/>+ 11-Lang Verified Speaker Map]
  MAY --> GUARD
  GUARD --> TTS[Sarvam's Latest TTS Model<br/>Expressive Emotion & Sound Tags]
  TTS --> SA2[Saaras v4 Round-Trip STT<br/>WER/CER · Spoken-Tag & Brand QA]
  LLM --> PRISM[Sarvam Prism<br/>Clinical Grounding Probabilities]

  SA2 --> DB[(SQLite WAL Telemetry<br/>Traces · Human Sign-Off · Ledger)]
  PRISM --> DB
  DB --> EXP[1-Click Markdown / JSON<br/>Reproducible Bug Export]
  REC[Verified Recorded Runs<br/>presets/recorded · 0 Credits] -. Startup Seed & Replay .-> UI
```

---

## How Sarvam AI Powers VaaniOps (6 Products Live)

| Sarvam Product | Real Job in VaaniOps | Verified Evidence (`request_id` / Job ID) |
| --- | --- | --- |
| **Sarvam's latest TTS model** | Voices EmpathCall customers, DubForge voiceovers, CareTone briefings, and all 68 benchmark clips with emotion/sound tags | 73+ live TTS calls; e.g. `20261225_076c46f5-f555-49fa-94e6-bf244a672036`, `20261226_d6c3c112-efec-4049-802b-2b0f9ab7ba18` |
| **Saaras STT (v4)** | Round-trip verification of every generated clip (`verbatim` / `codemix`) + live mic/upload transcription | 72+ live STT calls; e.g. `20261225_ae0cfb10-89fd-4ec4-952c-72eb838dcdf4` |
| **Mayura (v1)** | Translates DubForge scripts from English into target Indian languages with brand/SKU/price placeholders | hi-IN `20261225_27627631-9426-4780-92c4-105542e3ba48`, ta-IN `20261225_e99069b7-fa46-4679-bd43-6e7a7c653490` |
| **Sarvam 105B** | Generates customer turns, empathy/SOP assessments, CareTone briefings, and grounded Q&A | Assessment `20261225_af2cd6a2-6529-4f47-9bf0-f911203da628`, Briefing `20261225_60dfa115-1030-4ba4-9079-f86ed447989f` |
| **Sarvam Document AI** | Parses uploaded clinical discharge PDFs into structured text for CareTone | Job `01a2af41-3527-7330-89a6-44e3908a1052` (document `doc_208f49a42241`, 1 page) |
| **Sarvam Prism** | Text-only clinical grounding probabilities (`grounded`, `no_invented_dosage`) | Grounded `p=0.9706`, no invented dosage `p=0.9652` |

---

## 11-Language Adversarial TTS Benchmark (66 Stress Clips + 2 Hero Clips)

Executed on **Saturday, Dec 26, 2026 IST** via `scripts/run_adversarial_benchmark.py` against **Sarvam's latest TTS model** + round-trip **Saaras v4 (`verbatim`)** across **all 11 Indian languages** and **6 failure categories** (~33.8 estimated credits total, leaving 950+ credits for live judges). Full rubric in [`EVALUATION.md`](EVALUATION.md).

| Category | Clips | Pass | Warn | Fail | Key Verified Observation |
| --- | --- | --- | --- | --- | --- |
| **Emotion Transitions** (`<angry>`, `[SIGH]`, `<happy>`) | 11 | 11 | 0 | 0 | Zero spoken tag leaks across all 11 languages |
| **Punctuation & Prosody** (`...`, `?`, `—`, lists) | 11 | 11 | 0 | 0 | Clean prosody across all 11 languages (including `ml-IN` WER `0.0`) |
| **Malformed / Unknown Tags** (`<sarcastic>`, `<angry><whisper>`, `[GASP]`, `<happy`) | 11 | 0 | 0 | 11 | **11/11 hard fail:** `<sarcastic>` spoken literally as *"less than sarcastic greater than"* and `[GASP]` spelled out as *"GSP / HASP / LSP"* with zero unknown-tag warning; known `<happy` and `<angry><whisper>` auto-repaired cleanly with structured warnings |
| **Numbers, INR & Dosages** (`₹14,999`, `OTP 482910`, `500mg`) | 11 | 0 | 11 | 0 | TTS pronounced numbers cleanly; Saaras `verbatim` expanded digits into native words (honestly classified as Warn) |
| **Brands, Acronyms & Tech** (`VaaniOps`, `UPI`, `IFSC`, `KYC`, `API`) | 11 | 1 | 10 | 0 | 3 languages (`te-IN`, `bn-IN`, `od-IN`) triggered internal audio QA warning; `bn-IN` mispronounced `VaaniOps` as *"PaaniOps"* (`20261226_47196ecb-da3c-46ab-94cf-550a99ac9c38`) |
| **Code-Mixing** (regional + English switches) | 11 | 1 | 10 | 0 | Clean synthesis across all 11 languages; Latin-to-Indic transliteration inflates raw WER |

### Top Verified Findings on Sarvam's Latest TTS Model (with Request IDs)

1. **Unknown angle-bracket & sound tags leak verbatim into speech across 11/11 languages (High):** `<sarcastic>` was spoken literally as *"Less than sarcastic, greater than"* in English and phonetic transliterations across all 10 Indic languages, while `[GASP]` was read as *"GSP / HASP / LSP"*—with zero warning for either unknown tag. Meanwhile, unclosed `<happy` and conflicting `<angry><whisper>` auto-repaired cleanly with explicit `warnings`. Sample request IDs: `en-IN` `20261226_d6c3c112-efec-4049-802b-2b0f9ab7ba18`, `hi-IN` `20261226_2fd0004c-3f1a-4628-ae7d-b6999b1fdaea`, `kn-IN` `20261226_8a287662-6c51-4ae0-b324-3858362c81b6`, `mr-IN` `20261226_531ee145-dff6-40f8-aa75-df52994c8654`, `od-IN` `20261226_3be403a5-eb11-4f4e-986c-c73633a589f7`.
2. **Malayalam speaker `anagha_ml_companion` rejected with HTTP 422; zero dedicated `_ml_` or `_od_` speakers (High):** Calling `ml-IN` with `anagha_ml_companion` returned HTTP 422 (`20261226_9c5b7b6c-e1d4-48ed-a733-80fa814d4a55`), and the compatibility list contains zero `_ml_` or `_od_` speakers. Retesting with cross-lingual fallback `aparna_hi_customer` succeeded 6/6 on `ml-IN` and 6/6 on `od-IN`.
3. **Internal audio QA fallback warning on 6/66 clips (Medium):** Six clips (`hi-IN`, `mr-IN`, `od-IN` malformed tags; `te-IN`, `bn-IN`, `od-IN` brand/acronym prompts) returned `"Some of the audio could not be quality-checked, so it may contain mistakes."`—in `bn-IN` (`20261226_47196ecb-da3c-46ab-94cf-550a99ac9c38`), `VaaniOps` was mispronounced as *"PaaniOps"*.
4. **Mayura hi-IN transliterated placeholder tokens (High):** In DubForge `prb_5254b7eee4e1`, brand, SKU, and ₹499 placeholders were transliterated into Hindi (`वीटर्म2एक्स`, `वीटर्म1एक्स`, `वीटर्म3एक्स`) — TTS `20261225_7deba498-f5de-49bd-a262-0ebcb0c2a413`, STT `20261225_b6fe751b-c2c2-4b6a-bf0e-3944fd2653c7`.
5. **Sarvam 105B rejects `reasoning_effort="none"` with HTTP 400 (Medium):** Although the SDK type lists `none`, calling it returns HTTP 400 (`20261225_af477c25-7576-47cc-82e0-7adf45f59147`).

### Closed-Loop Production Mitigations (v1.2.0)

- **Production Unknown-Tag Guard (`backend/app/pipeline/checks.py`):** Detects unsupported `<...>` / `[...]` tags against the verified expressive tag set, surfaces a structured `unknown_tag_guard` check + warning in every probe trace, and strips unknown tags before TTS synthesis in production mode (while keeping `raw_adversarial=True` for beta stress testing).
- **11-Language Verified Speaker Mapping:** Removed HTTP-422-failing speaker `anagha_ml_companion` and mapped all 11 supported Indian languages (`hi-IN` through `od-IN`) to verified working speakers.
- **Production Hardening & CI:** SQLite WAL + `busy_timeout=5000` + `foreign_keys=ON`, HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), resolved-path traversal guards, single-active-audio playback, **19/19 pytest** passing, and automated GitHub Actions CI.

---

## Verified Suite Traces (Pre-Seeded in Telemetry Drawer)

| Probe | Mode / Language | Result | TTS Request ID | STT Request ID |
| --- | --- | --- | --- | --- |
| `prb_fa6e388ac53b` | EmpathCall `hi-IN`, `<angry>` `[SIGH]` | WER 0.5556 flagged; no tag leak; TTS 2537 ms | `20261225_076c46f5-f555-49fa-94e6-bf244a672036` | `20261225_ae0cfb10-89fd-4ec4-952c-72eb838dcdf4` |
| `prb_9f0b745966fb` | EmpathCall `hi-IN`, `<happy>` | All checks pass; WER 0.0; TTS 1398 ms | `20261225_29838b9d-2dcb-4531-9bc5-f99b4a427ae3` | `20261225_b4278461-ca5c-4ab0-a42a-cd488f83b787` |
| `prb_5254b7eee4e1` | DubForge `hi-IN` | **High:** brand, SKU & ₹499 placeholder transliterated | `20261225_7deba498-f5de-49bd-a262-0ebcb0c2a413` | `20261225_b6fe751b-c2c2-4b6a-bf0e-3944fd2653c7` |
| `prb_3b0712847679` | DubForge `ta-IN` | Brand, SKU, price kept (**Export Ready**); WER 0.5 | `20261225_a1b78ab1-360f-448b-be78-46bd7c4fcaac` | `20261225_79452974-29db-4a19-b01c-9bc87cefc220` |
| `prb_97a56e0cb95e` | CareTone `hi-IN` | All checks pass; WER 0.0952; source spans 2/2; Prism pass | `20261225_39db4315-fc77-4994-831a-ee12603376c7` | `20261225_b3aeaf88-0dfd-405a-b003-3ce9d7b6585a` |

---

## Honest Limitations

- **Round-trip ASR error is not always TTS error:** Saaras expands digits into native words and transliterates Latin tech tokens. VaaniOps normalizes numerals and classifies digit-expansion divergence honestly as `Warn` rather than inflating failure counts.
- **Automated judges need human listening:** Prism is text-only and empathy scores come from Sarvam 105B. VaaniOps exposes SQLite-persisted **Human Listening Sign-Off** (`Pass`, `Tag Ignored`, `Mispronounced`, `Artifact`) across both the benchmark matrix and telemetry drawer.
- **Quota & recorded fallback:** Live calls are rate-limited (12/min/IP, 30/session/hr, 150 est. credits/day, 900 total). Recorded runs replay verified earlier live runs at 0 credits and are never substituted silently.

---

## Quickstart (Local)

Requires Python 3.11+ and Node.js 20+:

```bash
python3 -m venv .venv && .venv/bin/pip install -r backend/requirements.txt
cp .env.example .env   # set SARVAM_API_KEY and SARVAM_TTS_MODEL (server-side only)
(cd frontend && npm ci && npm run build)
(cd backend && PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000)
# Open http://127.0.0.1:8000
```

Run tests and embargo/secret scan:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=backend .venv/bin/pytest -v backend/tests
bash scripts/scan_embargo.sh
```

---

## Deploy (Render)

- **Build command:** `pip install -r backend/requirements.txt && cd frontend && npm ci && npm run build`
- **Start command:** `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health check path:** `/health`
- **Environment variables (dashboard only):** `SARVAM_API_KEY`, `SARVAM_TTS_MODEL`, plus optional `VAANIOPS_DATA_DIR=/data` (if persistent disk attached).

---

## API Reference

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Status, IST time, trace count, env presence (never values), estimated credits |
| `GET` | `/api/benchmark`, `/api/benchmark/audio/{file}` | 11-language adversarial benchmark scorecard, matrix & WAV playback |
| `POST` | `/api/benchmark/{case_id}/label` | Persist Human Listening Sign-Off on a benchmark case |
| `GET` | `/api/presets`, `/api/presets/{preset_id}/recorded` | Languages, verified speakers, tags & 0-credit verified recorded runs |
| `POST` | `/api/empathcall/turn`, `/api/dubforge/dub`, `/api/caretone/brief`, `/api/caretone/qa` | Live multi-API enterprise stress-test suites |
| `POST` | `/api/documents/ingest`, `/api/audio/transcribe` | Document AI PDF parsing & Saaras mic/upload transcription |
| `GET` | `/api/traces`, `/api/traces/{probe_id}`, `POST /api/traces/{probe_id}/label` | Probe telemetry list, detail & Human Listening Sign-Off |
| `POST` | `/api/reports/export` | Downloadable Markdown / JSON reproducible bug reports |

---

## Project Documentation & Artifacts

- Evaluation methodology & adversarial taxonomy: [`EVALUATION.md`](EVALUATION.md)
- Sarvam Beta product feedback (with exact `request_id`s): [`FEEDBACK_DRAFT.md`](FEEDBACK_DRAFT.md)
- 90-second demo script & recording checklist: [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md)
- Ready-to-post build-in-public X drafts: [`SOCIAL_DRAFTS.md`](SOCIAL_DRAFTS.md)
- License: [`LICENSE`](LICENSE) (MIT)
