# VaaniOps — Stage 3A Live SDK & API Smoke Test Report

**Date:** Saturday, Dec 26, 2026, ~03:14 IST (response header `date`: Fri, 25 Dec 2026 21:44 GMT)
**Scope:** one minimal live call per Sarvam API, no SDK retries (`request_options={"max_retries": 0}`).
**Embargo:** Sarvam's latest TTS model is referred to only by that name. Its identifier is read at runtime from `$SARVAM_TTS_MODEL` and is never written here. The API key is never written here.
**Script:** `scripts/smoke_test.py` (sanitized machine output saved outside the repo at `/tmp/vaaniops_smoke_results.json`; first-run output kept at `/tmp/vaaniops_smoke_results_run1.json`).

## 1. Environment

| Item | Observed |
| --- | --- |
| Python | 3.13.5 |
| sarvamai | 0.1.54a1 (installed in `.venv`) |
| Other installed | fastapi 0.168.5, uvicorn 0.58.0, httpx 0.29.0, python-dotenv 1.2.4, pydantic 2.14.4 |
| `SARVAM_API_KEY` | present in environment (value never printed) |
| `SARVAM_TTS_MODEL` | not preset in the environment; supplied inline at runtime only, chosen in memory as the expressive ("pro", limited-access) literal from the SDK `TextToSpeechModel` type |
| Base URL (SDK default) | `https://api.sarvam.ai`; auth header `api-subscription-key` |
| Git | workspace is not a git repository yet |

## 2. Call summary (all live)

| API | SDK call | HTTP | Latency (ms) | Request id |
| --- | --- | --- | --- | --- |
| TTS — Sarvam's latest TTS model | `client.text_to_speech.convert` | 200 | 2779 | `20261225_1fce6817-9275-45ab-bdaa-03885a2db480` |
| Saaras STT (round trip of the TTS clip) | `client.speech_to_text.transcribe` | 200 | 838 | `20261225_81b0a681-8847-419d-a80f-873a09285fae` |
| Mayura Translate | `client.text.translate` | 200 | 1048 | `20261225_1cc8c0dc-5ddb-4cf6-bf85-7ce0efdd806e` |
| Sarvam 105B chat, attempt 1 | `client.chat.completions` with `reasoning_effort="none"` | **400** | 490 | `20261225_af477c25-7576-47cc-82e0-7adf45f59147` |
| Sarvam 105B chat, attempt 2 (corrective, `reasoning_effort` omitted) | `client.chat.completions` | 200 | 1504 | `20261225_d4ada9d0-5aec-49c1-8169-b564b56929f3` |
| Document AI capabilities | `client.doc_ai.get_capabilities` | 200 | 408 | `2e6dcb44-3541-4189-8485-8379c5d7421d` |

Latencies are single wall-clock measurements from this box, client-side, including network. They are not p95 values.

Total live requests: 6 (5 successful, 1 rejected with 400 before generation). The 105B call was made twice because the first request was rejected for a parameter value; see section 4.4. No other call was repeated.

## 3. Verified SDK signatures (from installed package)

- Client: `SarvamAI(api_subscription_key=..., timeout=...)`. Sub-clients present include `text_to_speech`, `speech_to_text`, `text`, `chat`, `doc_ai`, `document_intelligence`, `decisions`.
- TTS: `client.text_to_speech.convert(*, text, language_code, speaker=..., pitch=..., pace=..., loudness=..., speech_sample_rate=..., enable_preprocessing=..., model=..., output_audio_codec=..., temperature=..., dict_id=..., enable_cached_responses=..., request_options=...)`.
  - `TextToSpeechModel` literals: `bulbul:v3` plus two non-public literals (one "flash", one "pro"). The SDK docstring describes the "pro" literal as the expressive model that performs emotion tags such as `<happy>` and sound tags such as `[LAUGH]`, limited to 500 characters including tags, limited access per account (422 without access), and advises a client timeout above 60 seconds. That "pro" literal is what was passed as `$SARVAM_TTS_MODEL`.
  - Languages: bn-IN, en-IN, gu-IN, hi-IN, kn-IN, ml-IN, mr-IN, od-IN, pa-IN, ta-IN, te-IN.
  - Codecs: mp3, linear16, mulaw, alaw, opus, flac, aac, wav (default wav).
  - Docstring: speakers are not shared between models; a mismatched speaker returns 400 listing valid speakers. Default speaker for the expressive model: `shubh_en_narration_gentle`.
- STT: `client.speech_to_text.transcribe(*, file, model=..., mode=..., language_code=..., with_timestamps=..., timestamp_granularity=..., input_audio_codec=..., keyterms=..., request_options=...)`. Model literals: `saaras:v3`, `saaras:v4` (docstring: v4 is default/latest). Modes: transcribe, translate, verbatim, translit, codemix.
- Translate: `client.text.translate(*, input, source_language_code, target_language_code, speaker_gender=..., mode=..., model=..., output_script=..., numerals_format=..., request_options=...)`. Model literals: `mayura:v1`, `sarvam-translate:v1`.
- Chat: `client.chat.completions(*, messages, model, temperature=..., top_p=..., reasoning_effort=..., max_tokens=..., stream=..., ..., response_format=..., request_options=...)`. Model literals accepted by this endpoint per docstring: `sarvam-105b`, `sarvam-105b-conversations`. SDK `ReasoningEffort` literal includes `none`, `low`, `medium`, `high`, `max`; the live API rejected `none` (see 4.4).
- Document AI: `client.doc_ai` methods: `parse`, `extract`, `classify`, `split`, `create_upload_url`, `get_status`, `get_results`, `get_download_url`, `get_capabilities`. `parse` returns `{job_id, status, run_id}` and is asynchronous (poll status, then results). Legacy `client.document_intelligence` also exists (`initialise`, `create_job`, `get_upload_links`, `start`, `get_status`, `get_download_links`).

Every successful response also carried an `x-request-id` response header.

## 4. Observed results per API

### 4.1 TTS — Sarvam's latest TTS model

Request: `text="<happy> Namaste! Your order is confirmed. [LAUGH]"`, `language_code="en-IN"`, `speaker="shubh_en_narration_gentle"`, `model=os.environ["SARVAM_TTS_MODEL"]`. Codec and sample rate left at defaults.

- HTTP 200 in 2779 ms. The account has access to Sarvam's latest TTS model.
- Response keys: `audios`, `request_id`, `warnings`. No extra fields.
- `request_id`: `20261225_1fce6817-9275-45ab-bdaa-03885a2db480` (same value as the `x-request-id` header).
- `warnings`: `null`.
- `audios`: list of 1 base64 string (235,260 chars). Decoded to 176,444 bytes.
- Container: WAV (RIFF/WAVE), PCM (`audio_format_code` 1), 16-bit, mono, 22,050 Hz, duration 4.00 s. Confirmed with `file` and `ffprobe`. Saved to `/tmp/vaaniops_smoke_tts.wav`.
- WAV chunks present: `fmt `, `data` only. The audio bytes do not contain the preview model identifier (checked in memory).
- Not verified: listening. Nobody has listened to the clip, so whether `<happy>` and `[LAUGH]` were performed as directed is unconfirmed. The round-trip transcript (4.2) shows the tags were not spoken as words.

### 4.2 Saaras STT — round trip

Request: `file=/tmp/vaaniops_smoke_tts.wav`, `model="saaras:v4"`, `mode="transcribe"`, `language_code="en-IN"`.

- HTTP 200 in 838 ms.
- Response keys: `language_code`, `request_id`, `transcript`. No extra fields. `language_probability`, `timestamps`, `words`, `segments` were absent (not requested / language was specified).
- `request_id`: `20261225_81b0a681-8847-419d-a80f-873a09285fae` (matches `x-request-id` header).
- `transcript`: `Namaste, your order is confirmed.`
- `language_code`: `en-IN`.
- No `warnings` field exists on the STT response.
- Tag leak check: transcript contains none of "happy", "laugh", "laughter". So neither tag was transcribed as a spoken word in `transcribe` mode.
- The WAV produced by TTS was accepted directly.

### 4.3 Mayura Translate

Request: `input="Your order has been confirmed and will arrive tomorrow."`, `source_language_code="en-IN"`, `target_language_code="hi-IN"`, `model="mayura:v1"`.

- HTTP 200 in 1048 ms.
- Response keys: `request_id`, `source_language_code`, `translated_text`.
- `request_id`: `20261225_1cc8c0dc-5ddb-4cf6-bf85-7ce0efdd806e` (matches `x-request-id` header).
- `translated_text`: `आपके आदेश की पुष्टि हो गई है और कल आ जाएगा।`
- `source_language_code`: `en-IN`.
- No `warnings` field.

### 4.4 Sarvam 105B chat completion

Attempt 1: `model="sarvam-105b"`, `max_tokens=150`, `reasoning_effort="none"`, `response_format={"type": "json_object"}`.

- HTTP 400 in 490 ms, `BadRequestError`.
- Error body: `{"error": {"message": "body.reasoning_effort : Input should be 'low', 'medium' or 'high'", "code": "invalid_request_error", "request_id": "20261225_af477c25-7576-47cc-82e0-7adf45f59147"}}`.
- Quirk: the SDK type and docstring allow `reasoning_effort="none"` (and say "set to null to turn reasoning off"), but the live API rejects `"none"`.

Attempt 2 (one corrective call): same request with `reasoning_effort` omitted.

- HTTP 200 in 1504 ms.
- Response keys: `choices`, `created`, `id`, `model`, `object`, `service_tier`, `system_fingerprint`, `usage`. There is no `request_id` field; `id` = `20261225_d4ada9d0-5aec-49c1-8169-b564b56929f3`, equal to the `x-request-id` header. A second header, `x-model-x-request-id`, had a different value (`1f87aae8-a121-4c8e-a8ed-42da8aadb8af`).
- `model`: `sarvam-105b`. `object`: `chat.completion`. `created`: 1798235057.
- `choices[0]`: `finish_reason="stop"`, `index=0`, `logprobs=null`, `message.role="assistant"`, `message.refusal=null`, `message.reasoning_content=null`, `message.tool_calls=null`.
- `message.content`: `{\n  "intent": "report_issue",\n  "emotion": "frustrated"\n}` — valid JSON.
- `usage`: `prompt_tokens=38`, `completion_tokens=23`, `total_tokens=61`, `completion_tokens_details.reasoning_tokens=0`, `prompt_tokens_details.cached_tokens=0`.
- `service_tier`: null. `system_fingerprint`: null.
- JSON-schema structured output (`response_format.type="json_schema"`) was not tested; only `json_object` was.

### 4.5 Document AI / Vision availability

`client.doc_ai.get_capabilities()` — a read-only capability check; no document job was submitted, to save credits.

- HTTP 200 in 408 ms. `x-request-id`: `2e6dcb44-3541-4189-8485-8379c5d7421d` (UUID form, unlike the date-prefixed ids of the other APIs).
- Response keys: `$schema`, `api_contract`, `features`, `input_formats`, `inspection_policies`, `limits`, `operations`, `reasoning_input_modes`, `retention_seconds`, `review_timeout_hours_max`, `split_methods`.
- `api_contract`: `v1`. `operations`: `["split", "classify"]`. The SDK docstring says this endpoint describes what the account offers for Split and Classify, so the absence of `parse` here does not by itself show Parse is unavailable.
- `input_formats` includes `application/pdf`, JPEG, PNG, TIFF, DOCX, and others.
- `limits`: `max_source_pages=500`, `max_source_bytes=536870912`, `max_categories=20`, `max_segments=1000`, `max_inline_result_bytes=1048576`.
- `retention_seconds`: 691200. `review_timeout_hours_max`: 72. `reasoning_input_modes`: auto, text_only. `split_methods`: semantic.
- Not verified live: `doc_ai.parse` job creation, status polling, and results shape. That needs a real parse job (credit cost unknown).

## 5. Quirks and caveats

1. `reasoning_effort="none"` is in the SDK type but rejected by the live 105B API with 400. Omit the parameter or pass null instead; null was not tested.
2. TTS `warnings` was `null` for valid tags, so the warning shape for bad tags is still unknown.
3. STT response had no `language_probability` when `language_code` was given, matching the SDK docstring.
4. Request ids for TTS, STT, Translate and 105B are date-prefixed (`20261225_...`); Document AI returned a bare UUID.
5. Credit balance and per-call credit cost were not measured; no balance endpoint was called.
6. Rate-limit headers were not present among the headers inspected; 429 behavior untested.
7. Audio was not listened to by a human.

## 6. Discrepancies vs ARCHITECTURE.md Section 5

`ARCHITECTURE.md` exists (62,218 bytes). Checked against section 5.4 (Stage 3 Verification Checklist) and the section 2.1 product table it references.

| Architecture says | Observed | Status |
| --- | --- | --- |
| Stage 3 smoke script `scripts/smoke_sarvam.py`, notes in `STAGE3_API_NOTES.md` | This stage was asked to produce `scripts/smoke_test.py` and `SMOKE_TEST_REPORT.md` | Naming difference only |
| TTS `convert(text, language_code, speaker, model=SARVAM_TTS_MODEL, pace, output_audio_codec)` | Signature matches; call succeeded with text, language_code, speaker, model | Confirmed |
| TTS response `request_id`, `audios[]`, `warnings` | Exactly those three keys; `warnings` null | Confirmed |
| TTS audio WAV by default | WAV, PCM 16-bit mono 22,050 Hz | Confirmed |
| Account access to latest TTS model (422 without access) | HTTP 200 | Confirmed: access granted |
| Speaker mismatch returns 400; valid speaker list to confirm | `shubh_en_narration_gentle` accepted; full valid list and mismatch error not tested | Partially confirmed |
| 500-char limit, 12 tags, tag case, 11 languages, p95 latency | Not tested (one short en-IN call only) | Still unverified |
| Whether warnings or audio metadata contain the model identifier | `warnings` was null; WAV bytes and chunks do not contain it | Partially confirmed (audio clean; warnings unknown) |
| Saaras `transcribe(file, model="saaras:v4", mode=..., language_code=...)` | Works with `saaras:v4`, `mode="transcribe"` | Confirmed |
| Saaras response `request_id`, `transcript`, `language_code`, `language_probability` | `request_id`, `transcript`, `language_code` present; `language_probability` absent because a language was specified | Partial discrepancy: `language_probability` is conditional |
| Saaras accepts TTS WAV directly | Yes | Confirmed |
| Which mode exposes spoken tag leaks; 30 s limit | Not tested (only `transcribe`) | Still unverified |
| 105B `chat.completions(..., response_format=..., reasoning_effort=..., max_tokens=...)` | Works with `model="sarvam-105b"`, `max_tokens=150`, `response_format={"type":"json_object"}`; `reasoning_effort="none"` rejected with 400 | Discrepancy: do not send `reasoning_effort="none"` |
| 105B JSON schema structured output | Only `json_object` tested; it returned valid JSON | Still unverified for `json_schema` |
| 105B response `id` usable as request id | `id` equals `x-request-id` header | Confirmed |
| Mayura `translate(..., model="mayura:v1", ...)` | Works | Confirmed |
| Mayura response `request_id`, `translated_text`, `source_language_code` | Exactly those keys | Confirmed |
| Mayura limits, placeholder/tag survival | Not tested | Still unverified |
| Document AI `doc_ai.parse` → `get_status` → `get_results` | Only `get_capabilities` called (200). Parse job flow not exercised. Capabilities lists operations `split`, `classify` only, which the SDK describes as Split/Classify scope | Still unverified for Parse |
| Prism `decisions.create` | Out of scope for this smoke run; not called | Still unverified |
| Credit balance = 1,000, per-call cost, 429 behavior | Not measured | Still unverified |

## 7. Compliance scan

Scanned `scripts/smoke_test.py`, this report, the sanitized result files, and the decoded WAV for the API key value and for both non-public TTS model literals (and their hyphenated slug forms), using the runtime values in memory. Result (Dec 26, 2026, IST):

- `scripts/smoke_test.py`: no API key, no preview model identifier, no preview docs URL.
- `SMOKE_TEST_REPORT.md`: no API key, no preview model identifier, no preview docs URL.
- `/tmp/vaaniops_smoke_results.json` and `/tmp/vaaniops_smoke_results_run1.json`: clean.
- `/tmp/vaaniops_smoke_tts.wav`: clean.
- The only URL in the script and report is `https://api.sarvam.ai` (public API base). The word "preview" appears only in generic phrases such as "preview model identifier".
