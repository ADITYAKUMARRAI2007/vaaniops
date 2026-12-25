# VaaniOps — 90-Second Live Demo Script

Live demo first, not slides. Keep the app open before the recording starts. Button names below match the current UI (`frontend/src`).

- **Live URL:** `[PLACEHOLDER: live Render URL, pending deployment]`
- **Repository:** `[PLACEHOLDER: public repository URL, pending publication]`
- **Reference run:** verified local runs from Dec 26, 2026, 03:26–03:41 IST. A fresh live run will produce new request IDs and slightly different latencies; read what is on screen.

Before recording, decide: live runs or **Load Verified Recorded Run (0 Credits)**. If you use recorded runs, say "recorded verified run" out loud. Never call a recorded run live.

---

## 0:00–0:08 · Hook (live app already open, EmpathCall tab)

**Screen:** VaaniOps header: "Indic Voice Beta-Testing Console · Powered by Sarvam's latest TTS model", pills **Zero-BYOK Proxy** and **Est. Credits Left**.

**Say:** "VaaniOps is a voice studio for Indian businesses that checks every clip from Sarvam's latest TTS model and turns problems into bug reports with request IDs. No API key needed."

## 0:08–0:35 · EmpathCall: emotion shift

**Screen actions:**
1. Preset **Angry UPI Fraud Customer (Hindi)** is selected. Click **Start EmpathCall (Live)**.
2. On **Turn 1**, point to the badge `<angry> → <angry>` and the line `<angry> मुझे 14500 रुपये का unauthorized UPI debit दिखा रहा है और मैं 15 मिनट से लाइन पर हूँ! [SIGH]`. Press play.
3. Point to **TTS Warnings: none**, **No Tag Leak**, stage latency, **TTS Request ID** and **STT Request ID**.
4. Click **Use Suggested Reply 1**, then **Send Agent Reply (Live)**.
5. On **Turn 2**, point to `<angry> → <happy>`, the **Agent Reply Assessment (105B)** empathy and SOP pills, and press play.

**Say:** "An angry Hindi customer reports an unauthorized UPI debit. Listen. Saaras transcribes the clip back, and no tag was spoken as a word. The WER flag here comes mostly from Saaras writing numbers as words, not from dropped speech. Now the agent apologizes and promises a chargeback. The customer comes back happy."

**Verified reference (Dec 26, 03:26 IST):** Turn 1 TTS `20261225_076c46f5-f555-49fa-94e6-bf244a672036`, TTS 2537 ms, stored WER 0.5556. Turn 2 TTS `20261225_29838b9d-2dcb-4531-9bc5-f99b4a427ae3`, TTS 1398 ms, WER 0.0, empathy pass (0.8), SOP policy pass (0.9).

## 0:35–0:55 · DubForge: Tamil pass and the Hindi placeholder bug

**Screen actions:**
1. Click **DubForge (Live)**. Hindi and Tamil are preselected; protected terms are GlowRoot, GR-VC-30, ₹499.
2. Click **Run Live DubForge (2 lang)** (or **Load Verified Recorded Run (0 Credits)**).
3. On the **ta-IN** card, show **Export Ready** and Brand / SKU / INR Price **Pass**. Press play briefly.
4. On the **hi-IN** card, show **QA Flagged**, Brand / SKU / INR Price **Fail**, and the translated script containing `वीटर्म2एक्स`, `वीटर्म1एक्स`, `वीटर्म3एक्स`. Point to **Mayura Req ID**.

**Say:** "DubForge dubs one ad into several languages and checks that the brand, SKU and price survive. Tamil passed. Hindi failed: Mayura turned our protection placeholders into Devanagari, so GlowRoot, the SKU and 499 rupees were lost. That is a real, reproducible finding."

**Verified reference (03:37 IST):** Tamil Mayura `20261225_e99069b7-fa46-4679-bd43-6e7a7c653490`; Hindi Mayura `20261225_27627631-9426-4780-92c4-105542e3ba48`.

## 0:55–1:12 · CareTone: Document AI + Prism grounded briefing

**Screen actions:**
1. Click **CareTone (Live)**. If a sample discharge PDF is ready, click **Upload PDF / TXT** and wait for the **Ingested doc_…** pill. Otherwise keep the preset discharge text.
2. Click **Generate Live Mother-Tongue Briefing** (or **Load Verified Recorded Run (0 Credits)**; the recorded run used the preset text).
3. Show **Prism Grounded: 97%**, **No Invented Dosage: 97%**, **Red Flags Highlighted**, **Cited Source Spans (verified in document)**. Press play briefly.

**Say:** "CareTone reads a discharge summary, here through Document AI, and speaks a calm Hindi briefing. Prism checks that it stays grounded in the document and invents no dosage. The audio tone still needs a human listen."

**Verified reference (03:40 IST):** Document AI job `01a2af41-3527-7330-89a6-44e3908a1052`; 105B `20261225_60dfa115-1030-4ba4-9079-f86ed447989f`; TTS `20261225_39db4315-fc77-4994-831a-ee12603376c7`; grounded p=0.9706, no invented dosage p=0.9652.

## 1:12–1:25 · Beta Telemetry & Bug Export Drawer

**Screen actions:**
1. Scroll to **Beta Telemetry & Reproducible Bug Drawer**. Show the probe rows with TTS/STT latency, request IDs, WER, failed checks.
2. Click **Export Markdown**. Show the **Sanitized Export** preview with request IDs, input, expected and Saaras transcript. Optionally click **Download .md**.

**Say:** "Every run is logged. One click exports a sanitized report with the exact input, what we expected, what Saaras heard, and the request IDs, ready for Sarvam's engineers."

**Note:** the export includes only probes from the current browser session. Run the modes live in this session before exporting; recorded runs loaded from files are not exported.

## 1:25–1:30 · Close

**Screen:** Header with the live URL visible in the address bar.

**Say:** "VaaniOps: three real voice workflows, checked end to end. Try it at [live URL]. Code at [repo]."

---

## Recording Checklist

- [ ] Record against the real deployment, not localhost, once the Render URL exists.
- [ ] Capture system audio so every clip is audible; play each clip with a click (playback is user-gesture only).
- [ ] Zoom the browser (about 125–150%) so Hindi/Tamil text, request IDs and badges are readable.
- [ ] Add captions, including transliteration or translation of the Hindi lines.
- [ ] Before recording, run `bash scripts/scan_embargo.sh` and confirm it passes.
- [ ] Check that no preview model ID or preview docs URL is visible anywhere: UI text, address bar, terminal, browser network tab, response JSON, exported report, or `.env` on screen. The model is only ever "Sarvam's latest TTS model".
- [ ] Hide bookmarks, notifications and unrelated tabs.
- [ ] If recorded runs are shown, say so; keep LIVE / RECORDED badges visible.
- [ ] Rehearse at least twice with a timer; keep each segment within its window.
- [ ] Keep a backup recording, and a backup recorded-run take in case live quota or rate limits interrupt.
- [ ] Watch the full take once before sharing; confirm audio, captions and the closing URL.
- [ ] Do not publish until Aditya approves.
