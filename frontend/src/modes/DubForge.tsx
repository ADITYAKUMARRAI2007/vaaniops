import { useState } from "react";
import { api, ApiClientError } from "../api";

export function DubForge() {
  const [langs, setLangs] = useState<string[]>(["hi-IN", "ta-IN", "bn-IN"]);
  const [estimate, setEstimate] = useState<{
    llm_calls: number;
    translate_calls: number;
    tts_calls: number;
    stt_calls: number;
    estimated_credits: number;
    allowed: boolean;
  } | null>(null);
  const [note, setNote] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  function toggleLang(code: string) {
    setLangs((prev) =>
      prev.includes(code) ? prev.filter((c) => c !== code) : prev.length < 3 ? [...prev, code] : prev
    );
  }

  async function runEstimate() {
    setError(null);
    try {
      const res = await api.estimateDubForge(langs);
      setEstimate(res.estimate);
      setNote(res.note);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.payload.message : "Failed to estimate");
    }
  }

  return (
    <div className="card">
      <div className="row between" style={{ marginBottom: 10 }}>
        <h2 style={{ margin: 0 }}>DubForge — D2C Ad Dubbing &amp; Brand/SKU/INR QA</h2>
        <span className="pill warn">Day-2 Wiring (No Mocked Output)</span>
      </div>
      <p style={{ color: "var(--muted)", fontSize: "0.9rem" }}>
        Planned pipeline: <strong>Sarvam 105B</strong> script adaptation → <strong>Mayura</strong> translation with protected placeholders → <strong>Sarvam's latest TTS model</strong> → <strong>Saaras v4 (codemix)</strong> QA checking brand names, SKUs, and INR prices.
      </p>
      <div className="row" style={{ marginBottom: 12 }}>
        {["hi-IN", "ta-IN", "bn-IN", "te-IN", "mr-IN"].map((code) => (
          <button
            key={code}
            type="button"
            className={`tab-btn ${langs.includes(code) ? "active" : ""}`}
            onClick={() => toggleLang(code)}
          >
            {code}
          </button>
        ))}
      </div>
      <button type="button" className="btn btn-secondary" disabled={langs.length === 0} onClick={runEstimate}>
        Check Pre-Flight Credit Estimate (0 Credits Spent)
      </button>
      {error && <div className="error-banner" style={{ marginTop: 10 }}>{error}</div>}
      {estimate && (
        <div className="turn-card" style={{ marginTop: 12 }}>
          <strong>Pre-Flight Estimate ({langs.join(", ")}):</strong>{" "}
          {estimate.llm_calls} LLM + {estimate.translate_calls} Mayura + {estimate.tts_calls} TTS + {estimate.stt_calls} STT ≈{" "}
          <strong>{estimate.estimated_credits} est. credits</strong>
          <div style={{ color: "var(--muted)", fontSize: "0.84rem", marginTop: 4 }}>{note}</div>
        </div>
      )}
    </div>
  );
}
