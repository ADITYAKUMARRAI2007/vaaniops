import { useState } from "react";
import {
  api,
  ApiClientError,
  CareToneBriefResponse,
  CareToneQaResponse,
  DocumentIngestResponse,
  PresetsResponse,
} from "../api";
import { PipelineLatency } from "../components/PipelineStepper";
import { SourceBadge } from "../components/SourceBadge";
import { VoiceRecorder } from "../components/VoiceRecorder";

interface Props {
  presetsData: PresetsResponse | null;
  onRunComplete: () => void;
  onPipelineChange?: (running: boolean, latency?: PipelineLatency | null) => void;
}

const CARE_LANGUAGES = [
  { code: "hi-IN", label: "Hindi (hi-IN)" },
  { code: "ta-IN", label: "Tamil (ta-IN)" },
  { code: "bn-IN", label: "Bengali (bn-IN)" },
  { code: "te-IN", label: "Telugu (te-IN)" },
  { code: "mr-IN", label: "Marathi (mr-IN)" },
  { code: "en-IN", label: "English (en-IN)" },
];

export function CareTone({ presetsData, onRunComplete, onPipelineChange }: Props) {
  const carePreset = (presetsData?.presets || []).find((p) => p.mode === "caretone");
  const [language, setLanguage] = useState<string>("hi-IN");
  const [docText, setDocText] = useState<string>(
    carePreset?.document_text ||
      "Take Metformin 500 mg twice daily after meals. Monitor fasting blood sugar every morning. Visit emergency immediately if blood sugar drops below 70 mg/dL or you experience dizziness."
  );
  const [ingestedDoc, setIngestedDoc] = useState<DocumentIngestResponse | null>(null);
  const [uploading, setUploading] = useState<boolean>(false);
  const [brief, setBrief] = useState<CareToneBriefResponse | null>(null);
  const [question, setQuestion] = useState<string>("क्या मुझे Metformin खाली पेट लेनी है?");
  const [qaResult, setQaResult] = useState<CareToneQaResponse | null>(null);
  const [loadingBrief, setLoadingBrief] = useState<boolean>(false);
  const [loadingQa, setLoadingQa] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  async function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const res = await api.ingestDocument({ mode: "caretone", language: "en-IN", file });
      setIngestedDoc(res);
      setDocText(res.text);
    } catch (err) {
      setError(err instanceof ApiClientError ? `[${err.status} ${err.payload.error_code}] ${err.payload.message}` : "Document ingest failed.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  async function handleLoadRecorded() {
    if (loadingBrief) return;
    setLoadingBrief(true);
    onPipelineChange?.(true);
    setError(null);
    try {
      const rec = await api.getRecordedPreset<CareToneBriefResponse>("caretone_discharge_diabetes");
      setBrief(rec);
      onPipelineChange?.(false, rec.stage_latency_ms);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.payload.message : "Failed to load recorded CareTone run.");
      onPipelineChange?.(false);
    } finally {
      setLoadingBrief(false);
    }
  }

  async function handleGenerateBrief() {
    if (loadingBrief || !docText.trim()) return;
    setLoadingBrief(true);
    onPipelineChange?.(true);
    setError(null);
    try {
      const res = await api.runCareToneBrief({
        preset_id: null,
        document_id: ingestedDoc?.document_id || null,
        document_text: ingestedDoc ? null : docText.trim(),
        language,
      });
      setBrief(res);
      onPipelineChange?.(false, res.stage_latency_ms);
      onRunComplete();
    } catch (err) {
      setError(err instanceof ApiClientError ? `[${err.status} ${err.payload.error_code}] ${err.payload.message}` : "CareTone briefing failed.");
      onPipelineChange?.(false);
    } finally {
      setLoadingBrief(false);
    }
  }

  async function handleAskQa() {
    if (loadingQa || !question.trim() || !docText.trim()) return;
    setLoadingQa(true);
    onPipelineChange?.(true);
    setError(null);
    try {
      const res = await api.runCareToneQa({
        preset_id: null,
        document_id: ingestedDoc?.document_id || null,
        document_text: ingestedDoc ? null : docText.trim(),
        language,
        question_text: question.trim(),
        speak_answer: true,
      });
      setQaResult(res);
      onPipelineChange?.(false, res.stage_latency_ms);
      onRunComplete();
    } catch (err) {
      setError(err instanceof ApiClientError ? `[${err.status} ${err.payload.error_code}] ${err.payload.message}` : "CareTone Q&A failed.");
      onPipelineChange?.(false);
    } finally {
      setLoadingQa(false);
    }
  }

  return (
    <div>
      <div className="card">
        <div className="row between" style={{ marginBottom: 10 }}>
          <div>
            <h2 style={{ margin: 0 }}>CareTone — Grounded Discharge Voice Briefing &amp; Q&amp;A</h2>
            <p style={{ margin: "4px 0 0", color: "var(--muted)", fontSize: "0.86rem" }}>
              Document AI (PDF/TXT) → Sarvam 105B (source-span grounded) → Sarvam Prism (faithfulness probabilities) → Sarvam's latest TTS model → Saaras v4 QA.
            </p>
          </div>
          <span className="pill live">Live · Prism Grounded</span>
        </div>

        <div className="grid-2" style={{ marginBottom: 12 }}>
          <div>
            <label htmlFor="care-lang">Patient Mother-Tongue Language</label>
            <select
              id="care-lang"
              value={language}
              disabled={loadingBrief || loadingQa}
              onChange={(e) => setLanguage(e.target.value)}
            >
              {CARE_LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label>Upload Discharge PDF (Document AI) or .TXT</label>
            <div className="row">
              <label style={{ margin: 0, cursor: "pointer" }}>
                <span className="btn btn-secondary" style={{ display: "inline-block" }}>
                  {uploading ? "Ingesting Document..." : "Upload PDF / TXT"}
                </span>
                <input
                  type="file"
                  accept=".pdf,.txt,.md,application/pdf,text/plain"
                  style={{ display: "none" }}
                  disabled={uploading || loadingBrief}
                  onChange={handleFileUpload}
                />
              </label>
              {ingestedDoc && (
                <span className="pill live">
                  Ingested {ingestedDoc.document_id} ({ingestedDoc.source})
                </span>
              )}
            </div>
          </div>
        </div>

        <div style={{ marginBottom: 12 }}>
          <label htmlFor="care-doc">Discharge Summary / Prescription Text</label>
          <textarea
            id="care-doc"
            rows={4}
            value={docText}
            disabled={loadingBrief || uploading}
            onChange={(e) => {
              setDocText(e.target.value);
              setIngestedDoc(null);
            }}
          />
        </div>

        <div className="row">
        <button
          type="button"
          className="btn"
          disabled={loadingBrief || !docText.trim()}
          onClick={handleGenerateBrief}
        >
          {loadingBrief ? "Generating Grounded Voice Briefing..." : "Generate Live Mother-Tongue Briefing"}
        </button>
        <button type="button" className="btn btn-secondary" disabled={loadingBrief} onClick={handleLoadRecorded}>
          Load Verified Recorded Run (0 Credits)
        </button>
        </div>
      </div>

      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}

      {brief && (
        <div className="turn-card">
          <div className="row between">
            <div className="row">
              <strong>Patient Voice Briefing ({brief.language})</strong>
              <SourceBadge source={brief.source} />
              <span className={`pill ${brief.grounding.verdict === "pass" ? "live" : "warn"}`}>
                Prism Grounded: {(brief.grounding.grounded_p_yes * 100).toFixed(0)}%
              </span>
              <span className={`pill ${brief.grounding.no_invented_dosage_p_yes >= 0.7 ? "live" : "fail"}`}>
                No Invented Dosage: {(brief.grounding.no_invented_dosage_p_yes * 100).toFixed(0)}%
              </span>
              <span className="pill warn">Audio Tone: Needs Listening Review</span>
            </div>
            <span style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
              Total: {brief.stage_latency_ms.total} ms · Est. credits: {brief.estimated_credits}
            </span>
          </div>

          <div style={{ marginTop: 10 }}>
            <label>Mother-Tongue Briefing</label>
            <div className="indic-text">{brief.briefing_with_tags}</div>
          </div>

          <div>
            <label>Playable Briefing Audio (Click Play)</label>
            <audio controls preload="metadata" src={`/api/audio/${brief.probe.audio_ref}`}>
              Audio not supported.
            </audio>
          </div>

          {brief.red_flags.length > 0 && (
            <div style={{ marginTop: 8 }}>
              <label>Red Flags Highlighted</label>
              <div className="row">
                {brief.red_flags.map((rf, i) => (
                  <span key={i} className="pill fail">{rf}</span>
                ))}
              </div>
            </div>
          )}

          {brief.source_spans.length > 0 && (
            <div style={{ marginTop: 8, fontSize: "0.82rem", color: "var(--muted)" }}>
              <strong>Cited Source Spans ({brief.span_check.pass ? "verified in document" : "partial match"}):</strong>{" "}
              {brief.source_spans.join(" | ")}
            </div>
          )}

          <div style={{ marginTop: 8, fontSize: "0.8rem", color: "var(--muted)" }}>
            <em>{brief.disclaimer}</em> — {brief.grounding.critique}
          </div>

          <div className="meta-grid">
            <div className="meta-item">105B Req ID: <code>{brief.llm_request_id || "—"}</code></div>
            <div className="meta-item">TTS Req ID: <code>{brief.probe.tts_request_id || "—"}</code></div>
            <div className="meta-item">STT Req ID: <code>{brief.probe.stt_request_id || "—"}</code></div>
            <div className="meta-item">Prism Latency: <code>{brief.stage_latency_ms.prism} ms</code></div>
          </div>
        </div>
      )}

      <div className="card">
        <h3>Patient / Caregiver Grounded Follow-Up Q&amp;A (Text or Voice)</h3>
        <textarea
          rows={2}
          value={question}
          disabled={loadingQa}
          placeholder="Ask a follow-up question in Hindi/Tamil/English or record your voice below..."
          onChange={(e) => setQuestion(e.target.value)}
        />
        <div className="row between" style={{ marginTop: 10 }}>
          <button
            type="button"
            className="btn"
            disabled={loadingQa || !question.trim() || !docText.trim()}
            onClick={handleAskQa}
          >
            {loadingQa ? "Answering & Checking Grounding..." : "Ask Grounded Question (Live)"}
          </button>
          <VoiceRecorder
            language={language}
            disabled={loadingQa}
            onTranscript={(t) => setQuestion(t)}
            onError={(msg) => setError(msg)}
          />
        </div>

        {qaResult && (
          <div className="turn-card" style={{ marginTop: 12 }}>
            <div className="row between">
              <div className="row">
                <strong>Grounded Answer</strong>
                <SourceBadge source={qaResult.source} />
                <span className={`pill ${qaResult.in_document ? "live" : "warn"}`}>
                  {qaResult.in_document ? "In Document" : "Not in Document (Safe Doctor Fallback)"}
                </span>
                <span className={`pill ${qaResult.grounding.verdict === "pass" ? "live" : "warn"}`}>
                  Prism Grounded: {(qaResult.grounding.grounded_p_yes * 100).toFixed(0)}%
                </span>
              </div>
              <span style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
                Total: {qaResult.stage_latency_ms.total} ms
              </span>
            </div>
            <div className="indic-text">{qaResult.answer}</div>
            {qaResult.probe && (
              <audio controls preload="metadata" src={`/api/audio/${qaResult.probe.audio_ref}`}>
                Audio not supported.
              </audio>
            )}
            <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
              <em>{qaResult.disclaimer}</em>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
