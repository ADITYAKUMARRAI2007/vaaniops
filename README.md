# VaaniOps

**VaaniOps is a three-mode Indic voice studio (support roleplay, ad dubbing, discharge briefings) that checks every clip from Sarvam's latest TTS model with a Saaras round-trip and exports reproducible bug reports with request IDs.**

- **Live demo:** https://vaaniops-7hbs.onrender.com
- **Preview video:** [15-second live preview clip; full 90-second demo video coming Dec 28](https://drive.google.com/file/d/1ZQkEh1ZPPF-3iIq5_aJarAPSSZbPBw-e/view?usp=drivesdk)
- **Source:** https://github.com/ADITYAKUMARRAI2007/vaaniops

| Mode | Who it is for | What happens |
| --- | --- | --- |
| **Suite 1: Emotion Transitions (EmpathCall)** | BFSI / support training | 1-click **Hear the Emotion Shift** hero audio pair at top + 11-language live AI customer opening `<angry>` and shifting dynamically (`<angry>` → `<happy>`) based on agent empathy. |
| **Suite 2: Brand & Code-Mix Dubbing (DubForge)** | D2C / ad dubbing | An English ad script is translated by Mayura into up to 4 Indian languages, voiced with direction tags, then checked for brand, SKU, INR price and spoken-tag leaks. |
| **Suite 3: Clinical Grounding (CareTone)** | Healthcare discharge | A discharge PDF is read by Document AI, Sarvam 105B writes a grounded mother-tongue briefing, Sarvam Prism scores grounding, and patients can ask follow-up questions by text or voice. |

Every run lands in the shared **Beta Telemetry & Reproducible Bug Drawer** at the bottom of the page.

## Why it matters

Teams shipping Indian-language voice need to know not just that audio was generated, but whether the emotion tag was performed, whether "GlowRoot" and "₹499" survived translation, and whether a patient briefing stayed faithful to the discharge note. VaaniOps turns each of those questions into a logged check with the exact input, the Saaras transcript, latency and the Sarvam `request_id`, so a failure can be reproduced by Sarvam's engineers instead of described from memory.

## Try it in 60 seconds

No login and no API key. The server holds the key (zero-BYOK proxy) and rate-limits live calls.

1. Open the live URL. The **EmpathCall (Live)** tab is selected.
2. Click **Start EmpathCall (Live)**, or click **Load Verified Recorded Run (0 Credits)** to replay the saved run.
3. Press play on **Turn 1**. The customer line starts with `<angry>`.
4. Click **Use Suggested Reply 1**, then **Send Agent Reply (Live)**. **Turn 2** shows the emotion change and the agent assessment.
5. Open **DubForge (Live)** and click **Run Live DubForge (2 lang)** (Hindi and Tamil are preselected), or **Load Verified Recorded Run (0 Credits)**.
6. Open **CareTone (Live)** and click **Generate Live Mother-Tongue Briefing**, or **Load Verified Recorded Run (0 Credits)**. Optionally upload a discharge PDF with **Upload PDF / TXT**.
7. In **Beta Telemetry & Reproducible Bug Drawer**, click **Export Markdown** or **Export JSON**, then **Download**.

Each result card shows a **LIVE**, **CACHED** or **RECORDED** badge, TTS/STT request IDs, stage latency, WER/CER and TTS warnings.

## How Sarvam AI powers VaaniOps

| Sarvam product | Real job in the app | Verified evidence |
| --- | --- | --- |
| **Sarvam's latest TTS model** | Voices the EmpathCall customer, DubForge voiceovers and CareTone briefings, with emotion/sound tags | 5 TTS calls in the ledger; e.g. TTS `20261225_076c46f5-f555-49fa-94e6-bf244a672036` |
| **Saaras STT (v4)** | Round-trip check of every generated clip (`verbatim` in EmpathCall/CareTone, `codemix` in DubForge); transcribes mic or uploaded agent/patient audio | 6 STT calls; e.g. STT `20261225_ae0cfb10-89fd-4ec4-952c-72eb838dcdf4` |
| **Mayura (v1)** | Translates the DubForge script from English into each target language, with brand/SKU/price placeholders | Mayura hi-IN `20261225_27627631-9426-4780-92c4-105542e3ba48`, ta-IN `20261225_e99069b7-fa46-4679-bd43-6e7a7c653490` |
| **Sarvam 105B** | Writes the customer's next line and emotion, assesses the agent's empathy and SOP compliance, writes the CareTone briefing and Q&A answers | 105B `20261225_af2cd6a2-6529-4f47-9bf0-f911203da628` (agent assessment), `20261225_60dfa115-1030-4ba4-9079-f86ed447989f` (briefing) |
| **Sarvam Document AI** | Parses an uploaded discharge PDF into text for CareTone | Document AI job `01a2af41-3527-7330-89a6-44e3908a1052` (document `doc_208f49a42241`, 1 page) |
| **Sarvam Prism** | Text-only grounding probabilities for CareTone (`grounded`, `no_invented_dosage`) | Briefing: grounded p=0.9706, no invented dosage p=0.9652. No Prism request ID was captured (stored as `null`). |

## Architecture

```mermaid
flowchart LR
  J[Judge browser<br/>no API key] --> UI[React + Vite UI<br/>EmpathCall · DubForge · CareTone<br/>Telemetry Drawer]
  UI --> API[FastAPI zero-BYOK proxy<br/>rate limit · session cap · credit caps · cache]
  API --> E[EmpathCall<br/>105B → TTS → Saaras]
  API --> D[DubForge<br/>Mayura → TTS → Saaras → brand/SKU/INR QA]
  API --> C[CareTone<br/>Document AI → 105B → Prism → TTS → Saaras]
  E --> S[(Sarvam APIs<br/>key stays server-side)]
  D --> S
  C --> S
  E --> DB[(SQLite telemetry<br/>traces · runs · credit ledger)]
  D --> DB
  C --> DB
  DB --> X[Markdown / JSON bug export]
  R[Recorded verified runs<br/>presets/recorded · 0 credits] -. Load Verified Recorded Run .-> UI
```

The recorded fallback is a manual button in each mode. Live calls are not switched to recorded runs automatically; if a rate limit or credit cap is hit, the API returns an error and the judge can load the recorded run.

## Verified Telemetry & Findings

All figures below come from `data/vaaniops.db` and `SMOKE_TEST_REPORT.md`. Runs were made on **Saturday, Dec 26, 2026, 03:14–03:41 IST**.

- **Tests:** `backend/tests/test_core.py`: **10 passed** (including `/api/benchmark`, hero WAV playback, and SQLite Human Listening Sign-Off persistence + Markdown/JSON export).
- **Credit ledger:** 20 ledger rows, all `ok`, **12.1 estimated credits** total (TTS 5 calls / 5.0, STT 6 / 3.0, 105B 4 / 1.6, Mayura 2 / 0.6, Prism 2 / 0.4, Document AI 1 / 1.5). These are design estimates per stage, not reconciled against the Sarvam dashboard.
- **Stored probes:** 6 traces (5 live, 1 cached replay of the first EmpathCall turn). 4 are flagged by at least one check.

| Probe | Mode / language | Result | TTS request ID | STT request ID |
| --- | --- | --- | --- | --- |
| `prb_fa6e388ac53b` | EmpathCall hi-IN, `<angry>` `[SIGH]` | WER 0.5556 flagged; no tag leak; TTS 2537 ms | `20261225_076c46f5-f555-49fa-94e6-bf244a672036` | `20261225_ae0cfb10-89fd-4ec4-952c-72eb838dcdf4` |
| `prb_9f0b745966fb` | EmpathCall hi-IN, `<happy>` | All checks pass; WER 0.0; TTS 1398 ms | `20261225_29838b9d-2dcb-4531-9bc5-f99b4a427ae3` | `20261225_b4278461-ca5c-4ab0-a42a-cd488f83b787` |
| `prb_5254b7eee4e1` | DubForge hi-IN | **High:** brand, SKU and ₹499 replaced by transliterated placeholders (`वीटर्म2एक्स`, `वीटर्म1एक्स`, `वीटर्म3एक्स`) | `20261225_7deba498-f5de-49bd-a262-0ebcb0c2a413` | `20261225_b6fe751b-c2c2-4b6a-bf0e-3944fd2653c7` |
| `prb_3b0712847679` | DubForge ta-IN | Brand, SKU, price kept (**Export Ready**); WER 0.5 flagged, CER 0.1525 | `20261225_a1b78ab1-360f-448b-be78-46bd7c4fcaac` | `20261225_79452974-29db-4a19-b01c-9bc87cefc220` |
| `prb_97a56e0cb95e` | CareTone hi-IN | All checks pass; WER 0.0952; source spans 2/2 found; Prism pass | `20261225_39db4315-fc77-4994-831a-ee12603376c7` | `20261225_b3aeaf88-0dfd-405a-b003-3ce9d7b6585a` |

`prb_4172c1220d5a` is the cached replay of `prb_fa6e388ac53b` (0 credits) and is not counted as a separate observation.

Stage 3A smoke test (Dec 26, 2026, ~03:14 IST) also found that Sarvam 105B rejects `reasoning_effort="none"` with HTTP 400 (request `20261225_af477c25-7576-47cc-82e0-7adf45f59147`), although the SDK type lists `none`.

Sample sizes are small: one or two live runs per mode, Hindi and Tamil only for generated audio in the app, plus one English smoke clip. Treat these as reproducible case reports, not accuracy rates.


## 11-Language Adversarial TTS Benchmark (66 Clips + 2 Hero Showcase Clips)

Executed on **Saturday, Dec 26, 2026 IST** via `scripts/run_adversarial_benchmark.py` against **Sarvam's latest TTS model** + round-trip **Saaras v4 (`verbatim`)** across **all 11 Indian languages** and **6 targeted stress categories** (~33.8 estimated credits total, leaving 950+ credits for live judges). Full interactive matrix, inline audio playback for 13 saved WAV clips, and SQLite-backed **Human Listening Sign-Off** (`Pass / Tag Ignored / Mispronounced / Artifact`) are live at `GET /api/benchmark` and in the top scorecard banner.

| Category | Clips | Pass | Warn | Fail | Key Verified Observation |
| --- | --- | --- | --- | --- | --- |
| **Emotion Transitions** (`<angry>`, `[SIGH]`, `<happy>`) | 11 | 11 | 0 | 0 | Zero spoken tag leaks across all 11 languages |
| **Punctuation & Prosody** (`...`, `?`, `—`, lists) | 11 | 11 | 0 | 0 | Clean prosody across all 11 languages (including `ml-IN` WER `0.0`) |
| **Malformed / Unknown Tags** (`<sarcastic>`, `<angry><whisper>`, `[GASP]`, `<happy`) | 11 | 0 | 0 | 11 | **11/11 hard fail:** `<sarcastic>` spoken literally as *"less than sarcastic greater than"* and `[GASP]` spelled out as *"GSP / HASP / LSP"* with zero unknown-tag warning; known `<happy` and `<angry><whisper>` auto-repaired cleanly with structured warnings |
| **Numbers, INR & Dosages** (`₹14,999`, `OTP 482910`, `500mg`) | 11 | 0 | 11 | 0 | TTS pronounced numbers cleanly; Saaras `verbatim` expanded digits into native words (measurement artifact, honestly classified as Warn) |
| **Brands, Acronyms & Tech** (`VaaniOps`, `UPI`, `IFSC`, `KYC`, `API`) | 11 | 1 | 10 | 0 | 3 languages (`te-IN`, `bn-IN`, `od-IN`) triggered internal audio QA warning; `bn-IN` mispronounced `VaaniOps` as *"PaaniOps"* (`20261226_47196ecb-da3c-46ab-94cf-550a99ac9c38`) |
| **Code-Mixing** (regional + English switches) | 11 | 1 | 10 | 0 | Audio generated cleanly across all 11 languages; Latin-to-Indic transliteration inflates raw WER |

### Top New Verified Findings on Sarvam's Latest TTS Model (with Request IDs)

1. **Unknown angle-bracket & sound tags leak verbatim into speech across 11/11 languages (High):** `<sarcastic>` was spoken literally as *"Less than sarcastic, greater than"* in English and phonetic transliterations across all 10 Indic languages, while `[GASP]` was read as *"GSP / HASP / LSP"* — with zero warning for either unknown tag. Meanwhile, unclosed `<happy` and conflicting `<angry><whisper>` were cleanly auto-repaired with explicit `warnings`. Sample request IDs: `en-IN` `20261226_d6c3c112-efec-4049-802b-2b0f9ab7ba18`, `hi-IN` `20261226_2fd0004c-3f1a-4628-ae7d-b6999b1fdaea`, `kn-IN` `20261226_8a287662-6c51-4ae0-b324-3858362c81b6`, `mr-IN` `20261226_531ee145-dff6-40f8-aa75-df52994c8654`, `od-IN` `20261226_3be403a5-eb11-4f4e-986c-c73633a589f7`.
2. **Malayalam speaker `anagha_ml_companion` rejected with HTTP 422; zero dedicated `_ml_` or `_od_` speakers (High):** Calling `ml-IN` with `anagha_ml_companion` returned HTTP 422 (`20261226_9c5b7b6c-e1d4-48ed-a733-80fa814d4a55`), and the API's compatibility list contains zero `_ml_` or `_od_` speakers. Retesting with cross-lingual fallback `aparna_hi_customer` succeeded 6/6 on `ml-IN` and 6/6 on `od-IN`.
3. **Internal audio QA fallback warning on 6/66 clips (Medium):** Six clips (`hi-IN`, `mr-IN`, `od-IN` malformed tags; `te-IN`, `bn-IN`, `od-IN` brand/acronym prompts) returned `"Some of the audio could not be quality-checked, so it may contain mistakes."` — in `bn-IN` (`20261226_47196ecb-da3c-46ab-94cf-550a99ac9c38`), `VaaniOps` was mispronounced as *"PaaniOps"*.

### Closed-Loop Production Mitigations (v1.2.0)
- **Production Unknown-Tag Guard (`backend/app/pipeline/checks.py`):** Because our 11-language benchmark proved Sarvam's latest TTS model verbalizes unsupported `<...>` / `[...]` tags literally with zero API warning, VaaniOps detects unknown tags against the supported expressive tag set, surfaces a structured `unknown_tag_guard` check + warning in every probe trace, and strips unknown tags before TTS synthesis in production mode (while retaining a `raw_adversarial=True` bypass for stress testing).
- **11-Language Verified Speaker Mapping:** Removed HTTP-422-failing speaker `anagha_ml_companion` from selectable speakers and mapped all 11 supported Indian languages (`hi-IN` through `od-IN`) to verified working speakers.
- **Production Hardening:** SQLite WAL + `busy_timeout=5000` + `foreign_keys=ON`, strict HTTP security & audio `Cache-Control` headers, resolved-path traversal guards on all file endpoints, single-active-audio playback, and GitHub Actions CI.

## Honest Limitations

- **Round-trip ASR error is not TTS error.** Saaras writes numbers as Hindi words ("14500" → "चौदह हज़ार पाँच सौ") and transliterates Latin words ("unauthorized UPI debit" → "अनऑथराइज़्ड यू पी आई डेबिट"). The stored EmpathCall WER of 0.5556 predates Hindi-numeral normalization; recomputing with the current normalizer gives 0.2778, still above the 0.25 threshold because of transliteration. The Tamil WER of 0.5 is largely Tamil source words rendered in Latin script by `codemix` STT.
- **Judge calibration is not established.** Prism is text-only, was used on the CareTone briefing only, and has no control probes or human labels behind its probabilities. Empathy and SOP scores come from Sarvam 105B. Every audio emotion/tone result is marked "Needs Listening Review"; no human listening sign-off is recorded.
- **Recorded fallback vs live quota.** Recorded runs are real earlier live runs (stamped 2026-12-26T03:38:00+05:30) and cost 0 credits, but they replay fixed inputs. Live calls are limited to 12 per minute per IP, 30 per session per hour, and estimated caps of 150 credits/day and 900 total.
- **Scope built vs spec.** EmpathCall now supports all 11 Indian languages (with `aparna_hi_customer` cross-lingual fallback for `ml-IN` and `od-IN`), and all 11 languages were stress-tested across 66 adversarial benchmark clips.
- **Human Listening Sign-Off & Export.** Both the 11-language Adversarial Matrix and the Beta Telemetry Drawer support SQLite-persisted Human Listening Sign-Off (`Pass`, `Tag Ignored`, `Mispronounced`, `Artifact`), and **Export Markdown/JSON** includes both live and seeded recorded traces along with human labels.
- **Deployment.** Live on Render at https://vaaniops-7hbs.onrender.com with startup trace seeding and `/health` monitoring.

## Quickstart (Local)

Requires Python 3.11+ and Node.js. From the repository root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cp .env.example .env
# Edit .env: set SARVAM_API_KEY and SARVAM_TTS_MODEL (server-side only)

cd frontend && npm ci && npm run build && cd ..

cd backend && ../.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
# open http://127.0.0.1:8000
```

Frontend development with hot reload: run `npm run dev` in `frontend/` (port 5173, proxies `/api` and `/health` to port 8000).

Tests and embargo scan:

```bash
cd backend && ../.venv/bin/python -m pytest -q tests
cd .. && bash scripts/scan_embargo.sh
```

Without `SARVAM_API_KEY` or `SARVAM_TTS_MODEL`, `/health` reports those modes as `disabled`; the **Load Verified Recorded Run (0 Credits)** buttons still work.

## Deploy (Render)

No `render.yaml` is committed, so create the web service manually:

- **Build command:** `pip install -r backend/requirements.txt && cd frontend && npm ci && npm run build`
- **Start command:** `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health check path:** `/health`
- **Environment variables** (Render dashboard only): `SARVAM_API_KEY`, `SARVAM_TTS_MODEL`, and optionally `SARVAM_TTS_SPEAKER_DEFAULT`, `VAANIOPS_DAILY_CREDIT_CAP`, `VAANIOPS_TOTAL_CREDIT_CAP`, `VAANIOPS_RATE_LIMIT_PER_MIN`, `VAANIOPS_SESSION_CAP`.
- **Persistent disk (recommended):** mount at `/data` and set `VAANIOPS_DATA_DIR=/data`. Without it, SQLite traces and audio are lost on redeploy; the committed files in `presets/recorded/` remain available.

## Technical Reference

### Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Status, IST time, trace count, env presence (never values), estimated credits, recorded preset count |
| GET | `/api/presets` | Languages, voices, tags, curated presets |
| GET | `/api/presets/{preset_id}/recorded` | Saved verified run for a preset (0 credits) |
| POST | `/api/documents/ingest` | Multipart PDF (Document AI), `.txt`/`.md`, or text; returns `document_id` |
| POST | `/api/empathcall/turn` | Start a call or send an agent reply |
| POST | `/api/dubforge/dub` | Dub into 1–4 languages; `estimate_only: true` returns a credit estimate |
| POST | `/api/caretone/brief` | Grounded mother-tongue briefing |
| POST | `/api/caretone/qa` | Grounded follow-up question answering |
| POST | `/api/audio/transcribe` | Saaras transcription of mic/uploaded audio |
| GET | `/api/audio/{audio_ref}` | WAV playback |
| GET | `/api/traces`, `/api/traces/{probe_id}` | Probe list and full trace (with `human_label`) |
| POST | `/api/traces/{probe_id}/label` | Persist Human Listening Sign-Off (`Pass`, `Tag Ignored`, `Mispronounced`, `Artifact`) |
| GET | `/api/benchmark`, `/api/benchmark/audio/{file}` | 11-language adversarial benchmark scorecard, matrix & WAV playback |
| POST | `/api/benchmark/{case_id}/label` | Persist Human Listening Sign-Off on a benchmark case |
| POST | `/api/reports/export` | `format`: `markdown`, `json` or `both`; optional `probe_ids`, `include_passed` |

Errors return `{"error_code", "message", "request_id", "retryable"}`, e.g. `RATE_LIMITED`, `BUDGET_EXHAUSTED`, `BATCH_TOO_LARGE`.

### Telemetry schema (SQLite `data/vaaniops.db`)

- `traces`: `probe_id`, `run_id`, `session_id`, `mode`, `language`, `source`, `severity`, `failed`, `created_at`, `trace_json`.
- `trace_json` includes `input_text`, `reference_text`, `tags`, `tts_request_id`, `tts_warnings`, `tts_latency_ms`, `audio_ref`, `audio_duration_ms`, `stt_request_id`, `stt_mode`, `transcript`, `wer`, `cer`, `checks[]`, `judge`, `stages[]`, `failure_taxonomy`, `severity`.
- `runs`: `run_id`, `session_id`, `mode`, `route`, `source`, `created_at`, `response_json`.
- `credit_ledger`: `ts`, `day_ist`, `session_id`, `ip_hash`, `stage`, `estimated_credits`, `status`, `request_id`.
- `documents`: `document_id`, `session_id`, `mode`, `text`, `pages`, `job_id`, `created_at`.
- `audio`: `audio_ref`, `mime`, `file_path`, `duration_ms`, `bytes_len`, `created_at`.
- `cache`, `rate_limits`: response cache and rate-limit windows.

## Submission & Feedback Links

- 90-second demo script and recording checklist: [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md)
- Draft engineering feedback for Sarvam (5 verified findings): [`FEEDBACK_DRAFT.md`](FEEDBACK_DRAFT.md)
- Stage 3A live smoke test: [`SMOKE_TEST_REPORT.md`](SMOKE_TEST_REPORT.md)
