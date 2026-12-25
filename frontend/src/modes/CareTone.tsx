export function CareTone() {
  return (
    <div className="card">
      <div className="row between" style={{ marginBottom: 10 }}>
        <h2 style={{ margin: 0 }}>CareTone — Grounded Discharge Voice Briefing</h2>
        <span className="pill warn">Day-2 Wiring (No Mocked Output)</span>
      </div>
      <p style={{ color: "var(--muted)", fontSize: "0.9rem" }}>
        Planned pipeline: <strong>Sarvam Document AI</strong> PDF extraction → <strong>Sarvam 105B</strong> plain-language mother-tongue briefing with strict source spans → <strong>Sarvam's latest TTS model</strong> → <strong>Saaras v4</strong> round-trip check → <strong>Sarvam Prism</strong> grounding probability check.
      </p>
      <p style={{ color: "var(--muted)", fontSize: "0.85rem", marginBottom: 0 }}>
        Safety rule: CareTone never fabricates dosages or diagnoses and always flags text-only grounding vs audio listening review transparently.
      </p>
    </div>
  );
}
