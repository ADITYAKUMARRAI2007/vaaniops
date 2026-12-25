import { useState } from "react";
import { api, ApiClientError, EmpathCallTurnResponse, Preset, PresetsResponse } from "../api";
import { SourceBadge } from "../components/SourceBadge";
import { VoiceRecorder } from "../components/VoiceRecorder";

interface Props {
  presetsData: PresetsResponse | null;
  onTurnComplete: () => void;
}

const EMOTION_STEPS = ["angry", "confused", "happy"];

export function EmpathCall({ presetsData, onTurnComplete }: Props) {
  const empathPresets: Preset[] = (presetsData?.presets || []).filter((p) => p.mode === "empathcall");
  const [selectedPresetId, setSelectedPresetId] = useState<string>("empathcall_upi_fraud_hi");
  const [customScenario, setCustomScenario] = useState<string>("");
  const [voice, setVoice] = useState<string>("aparna_hi_customer");
  const [turns, setTurns] = useState<EmpathCallTurnResponse[]>([]);
  const [agentReply, setAgentReply] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);
  const [transcribing, setTranscribing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const activePreset = empathPresets.find((p) => p.preset_id === selectedPresetId) || empathPresets[0];
  const currentEmotion = turns.length > 0 ? turns[turns.length - 1].customer.emotion_state : (activePreset?.initial_emotion || "angry");
  const emotionTrail = turns.length === 0
    ? [activePreset?.initial_emotion || "angry"]
    : [turns[0].customer.emotion_transition.from, ...turns.map((t) => t.customer.emotion_state)];

  const scenarioOver = customScenario.length > 1000;
  const replyOver = agentReply.length > 500;

  async function handleLoadRecorded() {
    if (loading) return;
    setLoading(true);
    setError(null);
    try {
      const rec = await api.getRecordedPreset<EmpathCallTurnResponse & { recorded_turns?: EmpathCallTurnResponse[] }>("empathcall_upi_fraud_hi");
      setTurns(rec.recorded_turns && rec.recorded_turns.length > 0 ? rec.recorded_turns : [rec]);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.payload.message : "Failed to load recorded preset.");
    } finally {
      setLoading(false);
    }
  }

  async function handleStartCall() {
    if (loading || scenarioOver) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.runEmpathCallTurn({
        preset_id: customScenario.trim() ? null : selectedPresetId,
        scenario: customScenario.trim() || null,
        language: "hi-IN",
        voice,
        history: [],
        agent_reply: null,
        emotion_state: activePreset?.initial_emotion || "angry",
      });
      setTurns([res]);
      onTurnComplete();
    } catch (e) {
      if (e instanceof ApiClientError) {
        setError(`[${e.status} ${e.payload.error_code}] ${e.payload.message}`);
      } else {
        setError("Failed to start EmpathCall turn.");
      }
    } finally {
      setLoading(false);
    }
  }

  async function handleSendAgentReply() {
    if (loading || !agentReply.trim() || replyOver || turns.length === 0) return;
    setLoading(true);
    setError(null);
    try {
      const history: { role: "customer" | "agent"; text: string }[] = [];
      for (const t of turns) {
        if (t.agent_assessment?.agent_reply_text) {
          history.push({ role: "agent", text: t.agent_assessment.agent_reply_text });
        }
        history.push({ role: "customer", text: t.customer.line });
      }
      const res = await api.runEmpathCallTurn({
        preset_id: customScenario.trim() ? null : selectedPresetId,
        scenario: customScenario.trim() || null,
        language: "hi-IN",
        voice,
        history,
        agent_reply: { text: agentReply.trim() },
        emotion_state: currentEmotion,
      });
      setTurns((prev) => [...prev, res]);
      setAgentReply("");
      onTurnComplete();
    } catch (e) {
      if (e instanceof ApiClientError) {
        setError(`[${e.status} ${e.payload.error_code}] ${e.payload.message}`);
      } else {
        setError("Failed to submit agent reply.");
      }
    } finally {
      setLoading(false);
    }
  }

  async function handleAudioUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setTranscribing(true);
    setError(null);
    try {
      const res = await api.transcribeAudio(file, "hi-IN");
      setAgentReply(res.transcript);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.payload.message : "Audio transcription failed.");
    } finally {
      setTranscribing(false);
      e.target.value = "";
    }
  }

  const hiVoices = (presetsData?.voices || []).filter((v) => !v.language || v.language === "hi-IN");

  return (
    <div>
      <div className="card">
        <div className="row between" style={{ marginBottom: 10 }}>
          <div>
            <h2 style={{ margin: 0 }}>EmpathCall — Live Hindi Support Roleplay &amp; TTS QA</h2>
            <p style={{ margin: "4px 0 0", color: "var(--muted)", fontSize: "0.86rem" }}>
              Sarvam 105B → Sarvam's latest TTS model → Saaras v4 round-trip STT → deterministic tag-leak &amp; WER checks → live emotion shift.
            </p>
          </div>
          <span className="pill live">Day-1 Live Slice (hi-IN)</span>
        </div>

        <div className="grid-2">
          <div>
            <label htmlFor="preset-select">Curated Preset</label>
            <select
              id="preset-select"
              value={selectedPresetId}
              disabled={loading}
              onChange={(e) => {
                setSelectedPresetId(e.target.value);
                const p = empathPresets.find((x) => x.preset_id === e.target.value);
                if (p?.voice) setVoice(p.voice);
              }}
            >
              {empathPresets.map((p) => (
                <option key={p.preset_id} value={p.preset_id}>
                  {p.title}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="voice-select">Hindi Customer Voice</label>
            <select
              id="voice-select"
              value={voice}
              disabled={loading}
              onChange={(e) => setVoice(e.target.value)}
            >
              {hiVoices.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.label} ({v.id})
                </option>
              ))}
            </select>
          </div>
        </div>

        {activePreset && !customScenario.trim() && (
          <div style={{ marginTop: 10, fontSize: "0.84rem", color: "var(--muted)" }}>
            <strong>SOP Reference:</strong> {activePreset.document_text}
          </div>
        )}

        <div style={{ marginTop: 12 }}>
          <label htmlFor="custom-scenario">Optional Custom Scenario (overrides preset if filled)</label>
          <textarea
            id="custom-scenario"
            rows={2}
            value={customScenario}
            disabled={loading}
            placeholder="e.g., Customer's FASTag was charged twice at Mumbai-Pune expressway toll and they are frustrated..."
            onChange={(e) => setCustomScenario(e.target.value)}
          />
          <div className={`char-counter ${scenarioOver ? "over" : ""}`}>
            {customScenario.length} / 1000 chars (TTS output enforced ≤ 500 chars including tags)
          </div>
        </div>

        <div className="row" style={{ marginTop: 12 }}>
          <button type="button" className="btn btn-secondary" disabled={loading} onClick={handleLoadRecorded}>
            Load Verified Recorded Run (0 Credits)
          </button>
          <button type="button" className="btn" disabled={loading || scenarioOver} onClick={handleStartCall}>
            {loading && turns.length === 0 ? "Generating Live Turn..." : turns.length > 0 ? "Restart Call" : "Start EmpathCall (Live)"}
          </button>
          <div className="emotion-track" aria-label="Emotion progression">
            <span style={{ fontSize: "0.82rem", color: "var(--muted)" }}>Emotion Progression:</span>
            {EMOTION_STEPS.map((step, i) => {
              const reached = emotionTrail.includes(step);
              const isCurrent = currentEmotion === step;
              return (
                <span key={step} className="row" style={{ gap: 6 }}>
                  <span className={`pill ${isCurrent ? "accent" : reached ? "live" : ""}`}>
                    &lt;{step}&gt;
                  </span>
                  {i < EMOTION_STEPS.length - 1 && <span style={{ color: "var(--muted)" }}>→</span>}
                </span>
              );
            })}
          </div>
        </div>
      </div>

      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}

      {turns.map((turn, idx) => {
        const leakCheck = turn.probe.checks.find((c) => c.name === "spoken_tag_leak");
        const werCheck = turn.probe.checks.find((c) => c.name === "wer_cer");
        return (
          <div className="turn-card" key={turn.run_id}>
            <div className="row between">
              <div className="row">
                <strong>Turn {idx + 1} · Customer</strong>
                <SourceBadge source={turn.source} />
                <span className="pill accent">
                  &lt;{turn.customer.emotion_transition.from}&gt; → &lt;{turn.customer.emotion_transition.to}&gt;
                </span>
                {leakCheck && (
                  <span className={`pill ${leakCheck.pass ? "live" : "fail"}`}>
                    {leakCheck.pass ? "No Tag Leak" : "Tag Leak Detected"}
                  </span>
                )}
                {turn.probe.judge.needs_human_review && (
                  <span className="pill warn">Audio Emotion: Needs Listening Review</span>
                )}
              </div>
              <span style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
                Total: {turn.stage_latency_ms.total} ms · Est. credits: {turn.estimated_credits}
              </span>
            </div>

            {turn.agent_assessment && (
              <div style={{ marginTop: 10, padding: 10, borderRadius: 8, background: "rgba(56,189,248,0.08)", border: "1px solid var(--border)" }}>
                <div className="row" style={{ marginBottom: 4 }}>
                  <strong style={{ fontSize: "0.86rem" }}>Agent Reply Assessment (105B):</strong>
                  <span className={`pill ${turn.agent_assessment.empathy.verdict === "pass" ? "live" : "warn"}`}>
                    Empathy: {turn.agent_assessment.empathy.verdict} ({turn.agent_assessment.empathy.p_yes})
                  </span>
                  <span className={`pill ${turn.agent_assessment.policy_compliance.verdict === "pass" ? "live" : "warn"}`}>
                    SOP Policy: {turn.agent_assessment.policy_compliance.verdict} ({turn.agent_assessment.policy_compliance.p_yes})
                  </span>
                </div>
                <div style={{ fontSize: "0.84rem", color: "var(--muted)" }}>
                  <em>Agent said:</em> {turn.agent_assessment.agent_reply_text}
                </div>
                <div style={{ fontSize: "0.84rem", marginTop: 4 }}>{turn.agent_assessment.critique}</div>
              </div>
            )}

            <div style={{ marginTop: 10 }}>
              <label>Customer Line (UTF-8 Hindi + Expressive Tags Intact)</label>
              <div className="indic-text" lang="hi">
                {turn.customer.line_with_tags}
              </div>
            </div>

            <div>
              <label>Generated Audio (Click Play — User-Gesture Playback Only)</label>
              <audio controls preload="metadata" src={`/api/audio/${turn.probe.audio_ref}`}>
                Your browser does not support WAV audio playback.
              </audio>
            </div>

            <div>
              <label>Saaras v4 Round-Trip Transcript ({turn.probe.stt_mode} mode)</label>
              <div className="indic-text" lang="hi">
                {turn.probe.transcript || "(empty transcript)"}
              </div>
            </div>

            <div className="meta-grid">
              <div className="meta-item">
                TTS Request ID: <code>{turn.probe.tts_request_id || "—"}</code>
              </div>
              <div className="meta-item">
                STT Request ID: <code>{turn.probe.stt_request_id || "—"}</code>
              </div>
              <div className="meta-item">
                Stage Latency: <code>105B {turn.stage_latency_ms.llm_105b}ms · TTS {turn.stage_latency_ms.tts}ms · STT {turn.stage_latency_ms.stt}ms</code>
              </div>
              <div className="meta-item">
                WER / CER: <code>{(turn.probe.wer * 100).toFixed(1)}% / {(turn.probe.cer * 100).toFixed(1)}% ({werCheck?.pass ? "pass" : "flag"})</code>
              </div>
              <div className="meta-item">
                TTS Warnings: <code>{turn.probe.tts_warnings.length ? turn.probe.tts_warnings.join("; ") : "none"}</code>
              </div>
              <div className="meta-item">
                Audio: <code>{turn.probe.audio_mime} · {turn.probe.audio_duration_ms} ms</code>
              </div>
            </div>
          </div>
        );
      })}

      {turns.length > 0 && (
        <div className="card">
          <h3>Your Support Agent Reply (Triggers Live Emotion Shift)</h3>
          {activePreset?.suggested_agent_replies && activePreset.suggested_agent_replies.length > 0 && (
            <div className="row" style={{ marginBottom: 8 }}>
              <span style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Quick empathetic reply:</span>
              {activePreset.suggested_agent_replies.map((sug, i) => (
                <button
                  key={i}
                  type="button"
                  className="btn btn-secondary"
                  style={{ fontSize: "0.78rem", padding: "5px 10px" }}
                  disabled={loading}
                  onClick={() => setAgentReply(sug)}
                >
                  Use Suggested Reply {i + 1}
                </button>
              ))}
            </div>
          )}
          <textarea
            rows={3}
            value={agentReply}
            disabled={loading}
            placeholder="Type an empathetic Hindi/English support reply following the SOP (or upload a WAV/WebM voice clip below)..."
            onChange={(e) => setAgentReply(e.target.value)}
          />
          <div className={`char-counter ${replyOver ? "over" : ""}`}>
            {agentReply.length} / 500 chars
          </div>
          <div className="row between" style={{ marginTop: 10 }}>
            <div className="row">
              <button
                type="button"
                className="btn"
                disabled={loading || !agentReply.trim() || replyOver}
                onClick={handleSendAgentReply}
              >
                {loading ? "Evaluating & Generating Next Turn..." : "Send Agent Reply (Live)"}
              </button>
            </div>
            <VoiceRecorder
              language="hi-IN"
              disabled={loading}
              onTranscript={(t) => setAgentReply(t)}
              onError={(msg) => setError(msg)}
            />
          </div>
        </div>
      )}
    </div>
  );
}
