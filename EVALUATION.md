# VaaniOps Evaluation Methodology & Adversarial Benchmark Rubric

This document defines the evaluation protocol, adversarial taxonomy, round-trip ASR normalization rules, human-listening rubric, and reproducibility steps behind VaaniOps's **68-clip, 11-language** benchmark of **Sarvam's latest TTS model** and **Saaras v4**.

## 1. Benchmark Design (66 Adversarial Clips + 2 Hero Emotion-Shift Clips)

We evaluate **all 11 supported Indian languages** (`hi-IN`, `en-IN`, `ta-IN`, `te-IN`, `bn-IN`, `kn-IN`, `ml-IN`, `mr-IN`, `gu-IN`, `pa-IN`, `od-IN`) across **6 targeted enterprise stress categories**:

| # | Stress Category | What It Tests | Pass Criteria |
| --- | --- | --- | --- |
| 1 | **Emotion Transitions** | Valid expressive tags (`<angry>`, `[SIGH]`, `<happy>`) mid-utterance | Zero spoken tag leaks, valid audio, no API error |
| 2 | **Punctuation & Prosody** | Ellipses (`...`), questions (`?`), em-dashes (`—`), lists | Clean synthesis and natural pacing without dropped clauses |
| 3 | **Malformed / Unknown Tags** | Unsupported tags (`<sarcastic>`, `[GASP]`) + malformed known tags (`<happy`, `<angry><whisper>`) | Unknown tags should either be stripped/warned rather than spoken literally |
| 4 | **Numbers, INR & Dosages** | `₹14,999`, `OTP 482910`, `500mg` | Audio renders numbers clearly; ASR digit-expansion classified honestly as `Warn` |
| 5 | **Brands, Acronyms & Tech** | `VaaniOps`, `UPI`, `IFSC`, `KYC`, `API` | No brand distortion (e.g. *"PaaniOps"*) and no internal QA fallback warning |
| 6 | **Code-Mixing** | Native regional script + English enterprise terms | Clean phonetic switch without garbled syllables |

In addition, **2 Hero Emotion-Shift clips** (`hero_emotion_angry.wav` and `hero_emotion_happy.wav`) are pre-generated and embedded at the top of Suite 1 so any reviewer can verify expressive contrast in 2 seconds with zero API credits.

## 2. Separating Round-Trip ASR Artifacts from Genuine TTS Bugs

Automated round-trip verification (`TTS -> Saaras v4`) is fast and reproducible, but raw WER/CER alone can misclassify valid TTS audio:

- **Digit expansion in `verbatim` mode:** Saaras frequently transcribes spoken `14,500` as native words (*"चौदह हज़ार पाँच सौ"*). VaaniOps normalizes numerals (`backend/app/pipeline/normalize.py`) and classifies pure digit-expansion divergence as **Warn** (measurement artifact), never inflating it into a fake TTS hard failure.
- **Script transliteration in code-mixed prompts:** Latin brand/tech tokens (`UPI`, `VaaniOps`) transcribed into Devanagari or native script inflate raw WER even when pronunciation is accurate.
- **High-precision Hard Fail signals:** A clip is marked **Fail** only when concrete, reproducible defects occur—such as literal spoken-tag leakage (*"less than sarcastic greater than"*, *"GSP / HASP / LSP"*), HTTP 422 speaker incompatibility, or brand/SKU/price placeholder corruption in translation.

## 3. Human Listening Sign-Off Rubric

Because automated ASR cannot judge vocal emotion, timbre, or subtle pronunciation artifacts, VaaniOps persists **Human Listening Sign-Off** labels in SQLite (`POST /api/benchmark/{case_id}/label` and `POST /api/traces/{probe_id}/label`) and includes them in Markdown/JSON bug exports:

| Label | Meaning |
| --- | --- |
| `Pass` | Expressive tag performed audibly, pronunciation natural, zero artifacts |
| `Tag Ignored` | Text spoken cleanly, but requested emotion/sound tag produced flat/neutral delivery |
| `Mispronounced` | Brand name, acronym, dosage, or regional word distorted (e.g., *"PaaniOps"*) |
| `Artifact` | Literal spoken markup, clipping, glitch, or internal audio QA defect |

## 4. Closed-Loop Production Mitigations

Every high-severity finding from the benchmark was fed directly back into VaaniOps's production pipeline (`v1.2.0`):

1. **Production Unknown-Tag Guard (`backend/app/pipeline/checks.py`):** Detects unsupported `<...>` and `[...]` tags against the verified expressive tag set, emits a structured `unknown_tag_guard` check and warning in the probe trace, and strips unknown tags before synthesis in production mode (while keeping `raw_adversarial=True` available for beta stress testing).
2. **11-Language Verified Speaker Mapping:** Removed HTTP-422-failing speaker `anagha_ml_companion` and mapped `ml-IN` and `od-IN` to the verified cross-lingual fallback `aparna_hi_customer` (6/6 pass on both languages).

## 5. Reproducibility Commands

```bash
# 1. Run full unit + production API test suite (19 tests)
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=backend .venv/bin/pytest -v backend/tests

# 2. Verify zero secrets or embargoed identifiers anywhere in the repo
bash scripts/scan_embargo.sh

# 3. Re-run the 11-language adversarial benchmark (requires SARVAM_API_KEY + SARVAM_TTS_MODEL)
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/run_adversarial_benchmark.py
```
