import { useState } from "react";
import { api, ApiClientError, DubForgeResponse, PresetsResponse } from "../api";
import { PipelineLatency } from "../components/PipelineStepper";
import { SourceBadge } from "../components/SourceBadge";

interface Props {
  presetsData: PresetsResponse | null;
  onRunComplete: () => void;
  onPipelineChange?: (running: boolean, latency?: PipelineLatency | null) => void;
}

const TARGET_LANG_OPTIONS = [
  { code: "hi-IN", label: "Hindi (hi-IN)" },
  { code: "ta-IN", label: "Tamil (ta-IN)" },
  { code: "bn-IN", label: "Bengali (bn-IN)" },
  { code: "te-IN", label: "Telugu (te-IN)" },
  { code: "mr-IN", label: "Marathi (mr-IN)" },
  { code: "kn-IN", label: "Kannada (kn-IN)" },
  { code: "gu-IN", label: "Gujarati (gu-IN)" },
  { code: "ml-IN", label: "Malayalam (ml-IN)" },
];

const DIRECTION_TAGS = ["<happy>", "<sad>", "<angry>", "<whisper>", "<shout>", "[LAUGH]", "[SIGH]"];

export function DubForge({ presetsData, onRunComplete, onPipelineChange }: Props) {
  const dubPreset = (presetsData?.presets || []).find((p) => p.mode === "dubforge");
  const [script, setScript] = useState<string>(
    dubPreset?.document_text ||
      "Meet GlowRoot Vitamin-C Serum (SKU GR-VC-30) — clinically tested for Indian summers, now at just ₹499!"
  );
  const [brandsText, setBrandsText] = useState<string>("GlowRoot");
  const [skusText, setSkusText] = useState<string>("GR-VC-30");
  const [pricesText, setPricesText] = useState<string>("₹499");
  const [langs, setLangs] = useState<string[]>(["hi-IN", "ta-IN"]);
  const [selectedTags, setSelectedTags] = useState<string[]>(["<happy>"]);
  const [sttMode, setSttMode] = useState<"codemix" | "verbatim">("codemix");
  const [estimate, setEstimate] = useState<{
    translate_calls: number;
    tts_calls: number;
    stt_calls: number;
    estimated_credits: number;
  } | null>(null);
  const [result, setResult] = useState<DubForgeResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  function parseList(raw: string): string[] {
    return raw
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
  }

  function toggleLang(code: string) {
    setLangs((prev) =>
      prev.includes(code)
        ? prev.filter((c) => c !== code)
        : prev.length < 4
        ? [...prev, code]
        : prev
    );
  }

  function toggleTag(tag: string) {
    setSelectedTags((prev) =>
      prev.includes(tag) ? prev.filter((t) => t !== tag) : [...prev, tag]
    );
  }

  async function handleLoadRecorded() {
    if (loading) return;
    setLoading(true);
    onPipelineChange?.(true);
    setError(null);
    try {
      const rec = await api.getRecordedPreset<DubForgeResponse>("dubforge_d2c_serum");
      setResult(rec);
      onPipelineChange?.(false, rec.stage_latency_ms);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.payload.message : "Failed to load recorded DubForge run.");
      onPipelineChange?.(false);
    } finally {
      setLoading(false);
    }
  }

  async function handleEstimate() {
    setError(null);
    try {
      const res = await api.estimateDubForge(langs);
      setEstimate(res.estimate);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.payload.message : "Failed to estimate credits.");
    }
  }

  async function handleRunDub() {
    if (loading || langs.length === 0 || !script.trim()) return;
    setLoading(true);
    onPipelineChange?.(true);
    setError(null);
    try {
      const res = await api.runDubForge({
        preset_id: null,
        script: script.trim(),
        source_language: "en-IN",
        target_languages: langs,
        direction_tags: selectedTags,
        protected_terms: {
          brands: parseList(brandsText),
          skus: parseList(skusText),
          inr_prices: parseList(pricesText),
        },
        stt_mode: sttMode,
      });
      setResult(res);
      onPipelineChange?.(false, res.stage_latency_ms);
      onRunComplete();
    } catch (e) {
      if (e instanceof ApiClientError) {
        setError(`[${e.status} ${e.payload.error_code}] ${e.payload.message}`);
      } else {
        setError("DubForge live dubbing failed.");
      }
      onPipelineChange?.(false);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="card">
        <div className="row between" style={{ marginBottom: 10 }}>
          <div>
            <h2 style={{ margin: 0 }}>DubForge — Multi-Language D2C Ad Dubbing &amp; Entity QA</h2>
            <p style={{ margin: "4px 0 0", color: "var(--muted)", fontSize: "0.86rem" }}>
              Mayura v1 (placeholder-protected) → Sarvam's latest TTS model → Saaras v4 ({sttMode}) → Brand, SKU, INR Price &amp; Tag-Leak QA.
            </p>
          </div>
          <span className="pill live">Live · Max 4 Languages</span>
        </div>

        <div style={{ marginBottom: 12 }}>
          <label htmlFor="dub-script">Source Script (English, max 2000 chars; TTS voiceover trimmed ≤ 450 chars)</label>
          <textarea
            id="dub-script"
            rows={3}
            value={script}
            disabled={loading}
            onChange={(e) => setScript(e.target.value)}
          />
          <div className={`char-counter ${script.length > 2000 ? "over" : ""}`}>
            {script.length} / 2000 chars
          </div>
        </div>

        <div className="grid-2" style={{ marginBottom: 12 }}>
          <div>
            <label htmlFor="dub-brands">Protected Brand Names (comma-separated)</label>
            <input
              id="dub-brands"
              type="text"
              value={brandsText}
              disabled={loading}
              onChange={(e) => setBrandsText(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="dub-skus">Protected Product SKUs</label>
            <input
              id="dub-skus"
              type="text"
              value={skusText}
              disabled={loading}
              onChange={(e) => setSkusText(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="dub-prices">Protected INR Prices</label>
            <input
              id="dub-prices"
              type="text"
              value={pricesText}
              disabled={loading}
              onChange={(e) => setPricesText(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="dub-stt-mode">Saaras Round-Trip Mode</label>
            <select
              id="dub-stt-mode"
              value={sttMode}
              disabled={loading}
              onChange={(e) => setSttMode(e.target.value as "codemix" | "verbatim")}
            >
              <option value="codemix">codemix (preserves Latin brands/SKUs)</option>
              <option value="verbatim">verbatim (strict spoken-word audit)</option>
            </select>
          </div>
        </div>

        <div style={{ marginBottom: 10 }}>
          <label>Target Languages ({langs.length} / 4 selected)</label>
          <div className="row">
            {TARGET_LANG_OPTIONS.map((opt) => (
              <button
                key={opt.code}
                type="button"
                className={`tab-btn ${langs.includes(opt.code) ? "active" : ""}`}
                style={{ padding: "6px 11px", fontSize: "0.82rem" }}
                disabled={loading || (!langs.includes(opt.code) && langs.length >= 4)}
                onClick={() => toggleLang(opt.code)}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        <div style={{ marginBottom: 12 }}>
          <label>Expressive Direction Tags</label>
          <div className="row">
            {DIRECTION_TAGS.map((tag) => (
              <button
                key={tag}
                type="button"
                className={`tab-btn ${selectedTags.includes(tag) ? "active" : ""}`}
                style={{ padding: "5px 10px", fontSize: "0.8rem" }}
                disabled={loading}
                onClick={() => toggleTag(tag)}
              >
                {tag}
              </button>
            ))}
          </div>
        </div>

        <div className="row">
          <button
            type="button"
            className="btn"
            disabled={loading || langs.length === 0 || !script.trim() || script.length > 2000}
            onClick={handleRunDub}
          >
            {loading ? `Dubbing ${langs.length} Language(s)...` : `Run Live DubForge (${langs.length} lang)`}
          </button>
          <button type="button" className="btn btn-secondary" disabled={loading} onClick={handleLoadRecorded}>
            Load Verified Recorded Run (0 Credits)
          </button>
          <button type="button" className="btn btn-secondary" disabled={loading || langs.length === 0} onClick={handleEstimate}>
            Pre-Flight Credit Estimate (0 Credits)
          </button>
          {estimate && (
            <span className="pill">
              Est. {estimate.estimated_credits} credits ({estimate.translate_calls} Mayura + {estimate.tts_calls} TTS + {estimate.stt_calls} STT)
            </span>
          )}
        </div>
      </div>

      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}

      {result && (
        <div>
          <div className="row between" style={{ marginBottom: 10 }}>
            <div className="row">
              <strong>DubForge Run {result.run_id}</strong>
              <SourceBadge source={result.source} />
            </div>
            <span style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
              Total: {result.stage_latency_ms.total} ms · Est. credits: {result.estimated_credits}
            </span>
          </div>

          {result.results.map((item) => (
            <div className="turn-card" key={item.probe.probe_id}>
              <div className="row between">
                <div className="row">
                  <strong>{item.language}</strong>
                  <span className="pill">{item.voice}</span>
                  <SourceBadge source={item.probe.source} />
                  <span className={`pill ${item.export_ready ? "live" : "fail"}`}>
                    {item.export_ready ? "Export Ready" : "QA Flagged"}
                  </span>
                  {item.probe.judge.needs_human_review && (
                    <span className="pill warn">Audio Emotion: Needs Listening Review</span>
                  )}
                </div>
                <div className="row">
                  <span className={`pill ${item.qa.brand_name_preserved.pass ? "live" : "fail"}`}>
                    Brand: {item.qa.brand_name_preserved.pass ? "Pass" : "Fail"}
                  </span>
                  <span className={`pill ${item.qa.sku_preserved.pass ? "live" : "fail"}`}>
                    SKU: {item.qa.sku_preserved.pass ? "Pass" : "Fail"}
                  </span>
                  <span className={`pill ${item.qa.inr_price_preserved.pass ? "live" : "fail"}`}>
                    INR Price: {item.qa.inr_price_preserved.pass ? "Pass" : "Fail"}
                  </span>
                  <span className={`pill ${item.qa.spoken_tag_leak.pass ? "live" : "fail"}`}>
                    Tag Leak: {item.qa.spoken_tag_leak.pass ? "None" : "Detected"}
                  </span>
                </div>
              </div>

              <div style={{ marginTop: 10 }}>
                <label>Translated Script (with Expressive Tags)</label>
                <div className="indic-text">{item.translated_script}</div>
              </div>

              <div>
                <label>Generated Dubbed Audio (Click Play)</label>
                <audio controls preload="metadata" src={`/api/audio/${item.probe.audio_ref}`}>
                  Audio not supported.
                </audio>
              </div>

              <div>
                <label>Saaras v4 Round-Trip Transcript ({item.probe.stt_mode})</label>
                <div className="indic-text">{item.probe.transcript || "(empty)"}</div>
              </div>

              <div className="meta-grid">
                <div className="meta-item">Mayura Req ID: <code>{item.translate_request_id || "—"}</code></div>
                <div className="meta-item">TTS Req ID: <code>{item.probe.tts_request_id || "—"}</code></div>
                <div className="meta-item">STT Req ID: <code>{item.probe.stt_request_id || "—"}</code></div>
                <div className="meta-item">
                  Latency: <code>Mayura {item.translate_latency_ms}ms · TTS {item.probe.tts_latency_ms}ms · STT {item.probe.stt_latency_ms}ms</code>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
