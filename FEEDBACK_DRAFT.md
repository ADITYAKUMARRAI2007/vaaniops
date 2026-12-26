# VaaniOps — Draft Feedback for Sarvam (not submitted)

**Form:** https://tally.so/r/EqK2bo
**Status:** Draft for Aditya's review. Nothing has been submitted.
**Model naming:** The TTS model under test is referred to only as "Sarvam's latest TTS model".

---

## 1. Summary

Thank you for early access. We built VaaniOps, a three-mode voice console (EmpathCall support roleplay, DubForge ad dubbing, CareTone discharge briefings), and used it to exercise six Sarvam products: Sarvam's latest TTS model, Saaras STT v4, Mayura v1, Sarvam 105B, Document AI and Sarvam Prism.

- **Stage 3A smoke test:** Saturday, Dec 26, 2026, ~03:14 IST. 6 live requests (5 succeeded, 1 rejected with HTTP 400), SDK `sarvamai==0.1.54a1`, no retries.
- **App runs:** Dec 26, 2026, 03:26–03:41 IST. 6 stored probes: EmpathCall hi-IN (2 live turns + 1 cached replay), DubForge hi-IN and ta-IN, CareTone hi-IN.
- **Languages:** en-IN (smoke TTS/STT), hi-IN, ta-IN. Voices: `shubh_en_narration_gentle`, `aparna_hi_customer`, `aravind_ta_ads`.
- **Credit footprint (app ledger):** 20 ledger rows, all `ok`, **12.1 estimated credits** (TTS 5.0, STT 3.0, 105B 1.6, Document AI 1.5, Mayura 0.6, Prism 0.4). These are per-stage design estimates, not reconciled with the dashboard. The smoke test's credit cost was not measured.
- **Offline tests:** 8/8 passing in `backend/tests/test_core.py`.

## 2. Method & Limitations

- Each generated clip is sent back to Saaras v4 (`verbatim` for EmpathCall and CareTone, `codemix` for DubForge). We compare the transcript with the tag-stripped input after NFC normalization, punctuation removal, native-digit mapping and Hindi number-word conversion, and compute WER/CER with a 0.25 WER flag threshold.
- Deterministic checks: WAV sanity, spoken tag leak, tag well-formedness, script match, warnings returned; for DubForge also placeholder survival, brand, SKU and INR price; for CareTone, source-span presence.
- Sarvam Prism scored CareTone grounding (`grounded`, `no_invented_dosage`). Prism is text-only, so it cannot judge audio emotion or tone. We have no control probes or human labels, so Prism probabilities are **not calibrated** by us.
- **Round-trip ASR error is not TTS error.** Saaras renders digits as spoken Hindi words and transliterates Latin words into Devanagari, and in `codemix` mode renders some Tamil words in Latin script. Several WER flags below are measurement artifacts.
- The stored EmpathCall angry-turn trace (03:26 IST) predates Hindi number-word normalization added later that morning. Its stored WER is 0.5556; recomputing with the current normalizer gives 0.2778.
- No human listening sign-off is recorded. Whether emotion and sound tags were performed as directed is unconfirmed.
- Small sample: one or two runs per case. These are reproducible observations, not rates.

## 3. Five Verified SDK/API Findings (Ranked by Severity)

### Finding 1 — Mayura transliterates ASCII placeholders into Hindi, breaking brand/SKU/price protection (High)

- **Where:** DubForge hi-IN, Mayura v1, en-IN → hi-IN. Observed once (1/1 Hindi dub).
- **Exact input:** Source script `Meet GlowRoot Vitamin-C Serum (SKU GR-VC-30) — clinically tested for Indian summers, now at just ₹499!`. Protected terms `GlowRoot`, `GR-VC-30`, `₹499` were replaced before translation with placeholders `VTERM1X`, `VTERM2X`, `VTERM3X`.
- **Expected:** Mayura keeps the ASCII placeholders unchanged so they can be restored to the original terms.
- **Observed:** Mayura output, after the restore step: `<happy> वीटर्म2एक्स विटामिन-सी सीरम (एस.के.यू. वीटर्म1एक्स) लें - चिकित्सकीय रूप से भारतीय गर्मियों के लिए परीक्षण किया गया, अब केवल वीटर्म3एक्स पर!`. The placeholders came back as Devanagari `वीटर्म…एक्स`, so the case-insensitive ASCII restore did not match. Checks `placeholder_survived`, `brand_name_preserved`, `sku_preserved`, `inr_price_preserved` all failed; severity `high`; `export_ready: false`.
- **Request IDs:** Mayura `20261225_27627631-9426-4780-92c4-105542e3ba48`; TTS `20261225_7deba498-f5de-49bd-a262-0ebcb0c2a413`; STT `20261225_b6fe751b-c2c2-4b6a-bf0e-3944fd2653c7`. Probe `prb_5254b7eee4e1`, run `run_74d61e44b768`, 2026-12-26T03:37:15+05:30.
- **Evidence:** Saaras transcript: `वीटर्म 2x विटामिन सी सीरम एस.के.यू. वीटर्म 1x लेन चिकित्सकीय रूप से भारतीय गर्मियों के लिए परीक्षण किया गया, अब केवल वीटर्म 3x पर।` WER 0.3043. The same protected script dubbed to Tamil kept all three terms (Mayura `20261225_e99069b7-fa46-4679-bd43-6e7a7c653490`).
- **Reproduction:** Protect the three terms with `VTERM1X`/`VTERM2X`/`VTERM3X`, call `text.translate` with `model="mayura:v1"`, `source_language_code="en-IN"`, `target_language_code="hi-IN"`, and inspect the placeholders in `translated_text`.
- **Suggested fix / question:** Is there a supported way to mark spans as non-translatable in Mayura (for example a glossary or no-translate markup)? If not, documentation noting that Latin placeholders may be transliterated into Indic scripts would help developers. On our side we can also restore transliterated placeholder variants.

### Finding 2 — Sarvam 105B rejects `reasoning_effort="none"` although the SDK type allows it (Medium)

- **Where:** Stage 3A smoke test, `client.chat.completions`, `model="sarvam-105b"`.
- **Exact input:** `max_tokens=150`, `reasoning_effort="none"`, `response_format={"type": "json_object"}`.
- **Expected:** The SDK `ReasoningEffort` type lists `none`, `low`, `medium`, `high`, `max`, and the docstring says to set it to null to turn reasoning off, so `"none"` was expected to disable reasoning.
- **Observed:** HTTP 400 in 490 ms: `body.reasoning_effort : Input should be 'low', 'medium' or 'high'` (`invalid_request_error`). The same request with `reasoning_effort` omitted returned HTTP 200 in 1504 ms with valid JSON.
- **Request IDs:** rejected call `20261225_af477c25-7576-47cc-82e0-7adf45f59147`; successful retry `20261225_d4ada9d0-5aec-49c1-8169-b564b56929f3`.
- **Reproduction:** Send the attempt-1 payload above through the SDK with retries disabled.
- **Suggested fix / question:** Align the SDK type/docstring with the API, or accept `"none"` server-side. Is `null` the supported way to turn reasoning off? We did not test `null`.

### Finding 3 — Tamil `codemix` round-trip renders Tamil words in Latin script, inflating WER (Medium, likely measurement)

- **Where:** DubForge ta-IN, Saaras v4 `codemix`.
- **Exact input (TTS):** `<happy> GlowRoot வைட்டமின்-சி சீரம் (SKU GR-VC-30) - இந்திய கோடைக்காலங்களுக்கு மருத்துவ ரீதியாகச் சோதிக்கப்பட்ட, இப்போது ₹499-இல் மட்டுமே கிடைக்கிறது!`
- **Expected:** A transcript close to the Tamil script, keeping GlowRoot, GR-VC-30 and ₹499.
- **Observed:** `Glowroot Vitamin C serum, SKUGR VC30, இந்திய கோடை காலங்களுக்கு மருத்துவ ரீதியாகச் சோதிக்கப்பட்ட, இப்போது ₹499-இல் மட்டுமே கிடைக்கிறது.` WER 0.5 (flagged), CER 0.1525. Brand, SKU, INR price and tag-leak checks passed; `export_ready: true`.
- **Request IDs:** STT `20261225_79452974-29db-4a19-b01c-9bc87cefc220`; TTS `20261225_a1b78ab1-360f-448b-be78-46bd7c4fcaac`; Mayura `20261225_e99069b7-fa46-4679-bd43-6e7a7c653490`. Probe `prb_3b0712847679`, 2026-12-26T03:37:23+05:30.
- **Evidence:** `normalized_hyp` begins `glowroot vitamin c serum skugr vc30`. The SKU is also joined to the word "SKU" in the transcript.
- **Reproduction:** Generate the Tamil line with Sarvam's latest TTS model, speaker `aravind_ta_ads`, then transcribe with Saaras v4 `mode="codemix"`, `language_code="ta-IN"`.
- **Suggested fix / question:** Is Latin-script output for Tamil words expected in `codemix` mode? If `verbatim` keeps Tamil script, we will use it for Tamil round-trip QA. Guidance on which mode suits pronunciation QA of code-mixed ads would help.

### Finding 4 — Hindi round-trip writes digits and Latin words in spoken/Devanagari form, inflating WER (Low, measurement)

- **Where:** EmpathCall hi-IN, Saaras v4 `verbatim`.
- **Exact input (TTS):** `<angry> मुझे 14500 रुपये का unauthorized UPI debit दिखा रहा है और मैं 15 मिनट से लाइन पर हूँ! [SIGH]`
- **Expected:** A transcript comparable to the reference after normalization.
- **Observed:** `मुझे चौदह हज़ार पाँच सौ रुपये का अनऑथराइज़्ड यू पी आई डेबिट दिखा रहा है और मैं पंद्रह मिनट से लाइन पर हूँ।` Stored WER 0.5556, CER 0.6418; stored taxonomy `word_drop`, severity `medium`. No tag leak; TTS warnings `[]`.
- **Request IDs:** STT `20261225_ae0cfb10-89fd-4ec4-952c-72eb838dcdf4`; TTS `20261225_076c46f5-f555-49fa-94e6-bf244a672036`. Probe `prb_fa6e388ac53b`, 2026-12-26T03:26:42+05:30.
- **Evidence:** With current Hindi number-word normalization, WER is 0.2778 and CER 0.3284; the remaining gap is the transliterated English phrase. The current checker marks this as a transliteration/spoken-number suspect.
- **Reproduction:** Transcribe the clip with Saaras v4 `mode="verbatim"`, `language_code="hi-IN"`, and compare with the reference.
- **Suggested fix / question:** Would an inverse-text-normalized output option (digits instead of number words, original Latin spelling for English terms) be feasible? It would make automated round-trip QA much more reliable. We are treating this as an evaluation limitation, not a TTS defect.

### Finding 5 — No request ID captured from Sarvam Prism responses (Low, observability)

- **Where:** CareTone briefing and follow-up, `client.decisions.create`, `model="sarvam-prism"`.
- **Expected:** A request identifier, as TTS, STT, Mayura and 105B return, so a grounding verdict can be traced.
- **Observed:** Both Prism ledger rows (2026-12-26T03:40:20+05:30 and 03:40:28+05:30, status `ok`) store `request_id` as `null`, and the stored grounding object has `"request_id": null`. The scores themselves were returned: grounded p=0.9706, no invented dosage p=0.9652, latency 1362 ms.
- **Request IDs:** none available for Prism. Related CareTone IDs: 105B `20261225_60dfa115-1030-4ba4-9079-f86ed447989f`, TTS `20261225_39db4315-fc77-4994-831a-ee12603376c7`.
- **Reproduction:** Call `decisions.create` and inspect the response body and headers for a request identifier.
- **Suggested fix / question:** Our client reads `request_id` or `id` from the response body. Does Prism return a request ID in the body or only in the `x-request-id` header? If it is header-only, we will read it there; if it is absent, a request ID would make Prism verdicts easier to report.

## 4. What Worked Well

- **Access and stability:** all 5 TTS calls, 6 STT calls, 2 Mayura calls, 4 105B calls, 2 Prism calls and 1 Document AI parse in the app ledger succeeded.
- **Tags were not spoken as words:** `spoken_tag_leak` passed on every stored probe, including `<angry>`, `[SIGH]` and `<happy>`.
- **Clean happy turn:** EmpathCall `<happy>` turn matched exactly after normalization (WER 0.0, CER 0.0), TTS 1398 ms.
- **Tamil entity preservation:** the Tamil dub kept GlowRoot, GR-VC-30 and ₹499 and was marked Export Ready.
- **Document AI parse:** a 1-page discharge PDF was parsed (job `01a2af41-3527-7330-89a6-44e3908a1052`) into `Take Metformin 500 mg twice daily after meals. Visit ER if sugar below 70.`
- **Grounded briefing:** CareTone hi-IN passed all checks (WER 0.0952), both cited source spans were found in the document, and Prism returned high grounding probabilities.
- **Consistent request IDs:** successful TTS, STT, Mayura and 105B responses carried a `request_id` matching the `x-request-id` header, which made tracing easy.
- **Structured 105B output:** `response_format={"type": "json_object"}` returned valid JSON.

## 5. Repro Instructions

1. Clone the repository https://github.com/ADITYAKUMARRAI2007/vaaniops and follow the README quickstart.
2. Create `.env` from `.env.example` and set `SARVAM_API_KEY` and `SARVAM_TTS_MODEL` locally. Never commit them.
3. Start the app and open **DubForge (Live)** with the default GlowRoot script, Hindi and Tamil selected, then click **Run Live DubForge (2 lang)**. The Hindi card shows the placeholder finding; the Tamil card shows the WER flag.
4. For Finding 2, send a Sarvam 105B chat completion with `reasoning_effort="none"` and retries disabled.
5. Use **Beta Telemetry & Reproducible Bug Drawer → Export JSON** after live runs in the same browser session to get inputs, transcripts, checks and request IDs. The export labels the model as "Sarvam's latest TTS model" and scrubs secrets.
6. Run `bash scripts/scan_embargo.sh` to confirm no secret or preview identifier is present before sharing any output.


---

## 6. 11-Language Adversarial TTS Stress Benchmark (Dec 26, 2026 IST)

Following the initial 6-probe app smoke runs, we executed a 66-clip adversarial stress benchmark (+2 hero emotion-shift clips = 68 clips total, ~33.8 estimated credits) across **all 11 supported Indian languages** (`hi-IN`, `en-IN`, `ta-IN`, `te-IN`, `kn-IN`, `ml-IN`, `bn-IN`, `mr-IN`, `gu-IN`, `pa-IN`, `od-IN`) and **6 failure categories** using `scripts/run_adversarial_benchmark.py`.

- **Scorecard:** 24 Pass · 31 Warn (ASR transliteration / number-word expansion / internal QA fallback) · 11 Hard Fail (11/11 unknown-tag spoken aloud) + 1 HTTP 422 speaker incompatibility = **18 verified edge cases with `request_id`s**.

### Finding 6 — Unknown angle-bracket tags (`<sarcastic>`) spoken literally as "less than ... greater than" and `[GASP]` spelled as acronym across 11/11 languages (High)

- **Where:** Sarvam's latest TTS model, `malformed_tags` category across all 11 languages (11/11 = 100% failure rate).
- **Exact input (en-IN):** `<sarcastic> Oh brilliant support! <angry><whisper> Testing nested tags and [GASP] unclosed <happy text.`
- **Observed:**
  - Known malformed/conflicting tags were handled gracefully with structured warnings: `"'<happy' was resolved to '<happy>'"` and `"conflicting tags '<angry> <whisper>' resolved to '<whisper>'"`.
  - However, unknown `<sarcastic>` emitted **zero warning** and was verbalized literally as *"Less than sarcastic, greater than"* in English and phonetic transliterations in all 10 Indic languages (e.g., Hindi `लेस देन सार्कास्टिक ग्रेटर देन`, Tamil `லெஸ் தென் சார்காஸ்டிக் கிரேட்டர் தென்`, Kannada `ಲೆಸ್ ದೆನ್ ಸಾರ್ಕಾಸ್ಟಿಕ್ ಗ್ರೇಟರ್ ದೆನ್`).
  - Unknown `[GASP]` was spoken aloud as an acronym (*"GSP"*, *"H A S P"*, *"L S P"*).
- **Sample Request IDs:** `en-IN` `20261226_d6c3c112-efec-4049-802b-2b0f9ab7ba18`, `hi-IN` `20261226_2fd0004c-3f1a-4628-ae7d-b6999b1fdaea`, `ta-IN` `20261226_62d13a34-89cd-432b-ac50-797cfb5ae8a2`, `kn-IN` `20261226_8a287662-6c51-4ae0-b324-3858362c81b6`, `mr-IN` `20261226_531ee145-dff6-40f8-aa75-df52994c8654`, `od-IN` `20261226_3be403a5-eb11-4f4e-986c-c73633a589f7`.
- **Suggested fix:** Strip or reject unknown `<...>` / `[...]` tokens with a structured warning (matching the existing auto-repair warning mechanism for known tags) rather than passing `<` and `>` to the symbol-to-word normalizer.

### Finding 7 — Zero dedicated `_ml_` or `_od_` speakers in Sarvam's latest TTS model; `anagha_ml_companion` returns HTTP 422 (High)

- **Where:** `ml-IN` TTS calls with speaker `anagha_ml_companion`.
- **Observed:** HTTP 422 rejection (`20261226_9c5b7b6c-e1d4-48ed-a733-80fa814d4a55`). Inspecting the error's compatible-speaker list showed zero `_ml_` or `_od_` speakers. Retesting `ml-IN` and `od-IN` with cross-lingual fallback `aparna_hi_customer` succeeded 6/6 in both languages (including `0.0` WER on Malayalam punctuation/prosody).
- **Suggested fix:** Publish native Malayalam and Odia speakers for Sarvam's latest TTS model, or document the recommended cross-lingual fallback speaker when `language_code` is `ml-IN` or `od-IN`.

### Finding 8 — Internal audio QA fallback warning on 6/66 clips, correlating with brand mispronunciation in Bengali (Medium)

- **Where:** `hi-IN`, `mr-IN`, `od-IN` (`malformed_tags`) and `te-IN`, `bn-IN`, `od-IN` (`brands_acronyms_tech`).
- **Observed:** API returned `warnings: ["Some of the audio could not be quality-checked, so it may contain mistakes."]`. In `bn-IN` (`20261226_47196ecb-da3c-46ab-94cf-550a99ac9c38`), `VaaniOps` was transcribed as `পানিওপসে` (*"PaaniOps"*).
- **Sample Request IDs:** `bn-IN` `20261226_47196ecb-da3c-46ab-94cf-550a99ac9c38`, `te-IN` `20261226_181a30ee-99de-4862-bf46-3886f1acd3ae`, `od-IN` `20261226_66a94792-7847-4e97-b0b1-6ff69da07cf5`.
