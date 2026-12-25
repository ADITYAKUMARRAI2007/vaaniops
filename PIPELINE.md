# Hackathon Squad Automated Winning Pipeline (6 Stages)

Applies to all hackathon/buildathon sprints for Aditya Kumar Rai. Completely separate from Project OpenCRE-2027.

## Core Rules (Non-Negotiable)
1. **Zero Fabrication:** Never invent metrics, test results, API responses, or screenshots. Every claim in README, UI, or feedback reports must come from real, logged runs.
2. **Human Approval Gate:** Never auto-post to X, LinkedIn, Discord, Luma, Tally, or push public repos/submissions without Aditya's explicit confirmation.
3. **Sarvam Beta Testers Embargo Rule:** In ALL public text (UI copy, README, social posts, demo video), refer to the preview model strictly as **"Sarvam's latest TTS model"**. Never publish the internal preview model identifier or preview docs URL publicly (keep model IDs in `.env` / server-side config).
4. **Judge-Ready Live Link Rule:** Live web demos MUST work end-to-end without requiring judges to paste their own API key (use a rate-limited server-side proxy + pre-computed verified benchmark runs).
5. **Sarvam Depth Rule:** Keep Sarvam AI models at the core of every workflow—do not substitute external LLMs for core generation/scoring.

## Stages
- **Stage 1 — Track & Gap Intel (Hackathon Scout):** Audit live leaderboard, Discord/community chatter, judging criteria, and track crowding. Output: `intel/TRACK_AUDIT.md`.
- **Stage 2 — Idea Selection & Spec (Product & AI Architect):** Lock architecture, Sarvam product wiring (5–6 genuine APIs), 10 Indian languages, rate limits, and Day 1–4 milestones. Output: `PROJECT_SPEC.md`.
- **Stage 3 — API & Credits Verification (Full-Stack Builder):** Verify Indus API key, 1,000 credits, `sarvamai==0.1.54a1` SDK, and live round-trip calls for every wired Sarvam API before building UI.
- **Stage 4 — Daily Ship Loop (Full-Stack Builder):** Commit daily to public GitHub repo (Dec 26–29), deploy working live app, and prepare daily checkpoint update.
- **Stage 5 — Red-Team QA & Eval Pass (Red-Team & QA Engineer):** Run end-to-end tests across all 10 languages, verify zero-API-key judge flow, check audio playback, verify `request_id`/`warnings` logging, and sign off `QA_VERIFICATION.md`.
- **Stage 6 — Demo, Feedback & Final Submission (Demo & Growth Lead):** Write polished `README.md`, 90-second demo script/recording checklist, daily social build logs (tagging `@SarvamAI` `@SarvamForDevs` `#SarvamYearEndHackathon`), and export structured engineering bug report for Sarvam's Tally product feedback form (`https://tally.so/r/EqK2bo`).
