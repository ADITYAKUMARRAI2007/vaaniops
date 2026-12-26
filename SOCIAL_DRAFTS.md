# VaaniOps — Ready-to-Post X (Twitter) Build-in-Public Drafts

> **Note:** Review and post manually from your X account, then paste each live post URL into the **Add a social post** form at `https://www.sarvam.ai/year-end-hackathon#update` (+4 leaderboard points per post, up to 5/day). All drafts below are embargo-clean and backed by exact `request_id`s.

---

## Post 1 — The 11-Language Adversarial Benchmark Hook (Highest Signal)

Stress-tested @SarvamAI's latest TTS model across 68 live clips & all 11 Indian languages for #SarvamYearEndHackathon — every clip verified round-trip with Saaras v4 + request_ids.

Scorecard: 24 Pass · 31 Warn · 11 Hard Fail (18 verified edge cases):
1. 11/11 languages read unknown tags (<sarcastic>, [GASP]) aloud literally with zero warning
2. ml-IN speaker anagha_ml_companion returns HTTP 422 (fixed via cross-lingual fallback)
3. 6/66 clips hit internal QA fallback warnings (bn-IN read "VaaniOps" as "PaaniOps")

Try live (no API key): https://vaaniops-7hbs.onrender.com
Repo: https://github.com/ADITYAKUMARRAI2007/vaaniops
@SarvamForDevs

---

## Post 2 — Closed-Loop Engineering Fix (Beta Testers Angle)

Found a reproducible edge case in @SarvamForDevs's latest TTS model: malformed known tags (<happy, <angry><whisper>) auto-repair with clean warnings, but unknown tags (<sarcastic>, [GASP]) leak straight into speech across all 11 Indian languages with 0 warnings.

So in VaaniOps v1.2.0 we built a Production Unknown-Tag Guard that catches & strips unsupported tags before synthesis—while keeping raw adversarial mode for QA + 1-click Markdown bug exports with request_ids.

Live zero-BYOK console: https://vaaniops-7hbs.onrender.com
Code: https://github.com/ADITYAKUMARRAI2007/vaaniops
#SarvamYearEndHackathon @SarvamAI

---

## Post 3 — 6 Sarvam Products in One Zero-BYOK Studio

Built VaaniOps for #SarvamYearEndHackathon using 6 @SarvamAI products live behind a zero-BYOK proxy (no login or key needed to test):

- Latest TTS model: expressive <angry> -> <happy> customer & ad voiceovers
- Saaras v4: round-trip audio QA across 11 languages
- Sarvam 105B: empathy roleplay + discharge briefings
- Mayura v1: multilingual ad dubbing with brand/INR checks
- Document AI + Sarvam Prism: PDF ingestion & clinical grounding

Hear the 2-second emotion shift + inspect all 68 benchmark clips: https://vaaniops-7hbs.onrender.com
GitHub: https://github.com/ADITYAKUMARRAI2007/vaaniops
@SarvamForDevs
