import { useRef, useState } from "react";
import { api, BenchmarkResponse, HumanLabel } from "../api";
import { TiltCard } from "./TiltCard";

interface Props {
  benchmark: BenchmarkResponse | null;
  onRefresh: () => void;
}

const HUMAN_LABELS: HumanLabel[] = [
  "Unlabeled",
  "Pass",
  "Tag Ignored",
  "Mispronounced",
  "Artifact",
];

export function BenchmarkPanel({ benchmark, onRefresh }: Props) {
  const [expanded, setExpanded] = useState(false);
  const [langFilter, setLangFilter] = useState<string>("all");
  const [catFilter, setCatFilter] = useState<string>("all");
  const [verdictFilter, setVerdictFilter] = useState<string>("all");
  const [audioOnly, setAudioOnly] = useState<boolean>(false);
  const [savingId, setSavingId] = useState<string | null>(null);
  const [labelError, setLabelError] = useState<string | null>(null);
  const matrixRef = useRef<HTMLDivElement | null>(null);

  if (!benchmark) return null;

  const s = benchmark.summary;
  const edgeCases = s.verified_edge_cases ?? s.fail;
  const labeledCount = s.human_labeled_count ?? 0;

  const hasActiveFilter =
    langFilter !== "all" || catFilter !== "all" || verdictFilter !== "all" || audioOnly;

  const filteredCases = benchmark.cases.filter((c) => {
    if (langFilter !== "all" && c.language !== langFilter) return false;
    if (catFilter !== "all" && c.category !== catFilter) return false;
    if (verdictFilter !== "all" && c.verdict !== verdictFilter) return false;
    if (audioOnly && !c.audio_url) return false;
    return true;
  });

  function scrollToMatrix() {
    window.requestAnimationFrame(() => {
      window.setTimeout(() => {
        matrixRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 40);
    });
  }

  function applyQuickFilter(opts: {
    lang?: string;
    cat?: string;
    verdict?: string;
    audio?: boolean;
  }) {
    setLangFilter(opts.lang ?? "all");
    setCatFilter(opts.cat ?? "all");
    setVerdictFilter(opts.verdict ?? "all");
    setAudioOnly(opts.audio ?? false);
    setExpanded(true);
    scrollToMatrix();
  }

  function resetFilters() {
    setLangFilter("all");
    setCatFilter("all");
    setVerdictFilter("all");
    setAudioOnly(false);
  }

  async function handleLabelChange(caseId: string, label: HumanLabel) {
    setSavingId(caseId);
    setLabelError(null);
    try {
      await api.labelBenchmarkCase(caseId, label);
      onRefresh();
    } catch {
      setLabelError("Failed to save human listening label.");
    } finally {
      setSavingId(null);
    }
  }

  const finding1Active = expanded && catFilter === "malformed_tags" && verdictFilter === "fail" && langFilter === "all";
  const finding2Active = expanded && langFilter === "ml-IN" && catFilter === "all";
  const finding3Active = expanded && catFilter === "brands_acronyms_tech" && verdictFilter === "warn" && langFilter === "all";

  return (
    <section className="scorecard-banner" aria-label="11-Language Adversarial TTS Benchmark Scorecard">
      <div className="row between" style={{ gap: 12 }}>
        <div>
          <div className="scorecard-headline">
            {s.total_clips} Adversarial Clips · {s.languages_tested} Indian Languages · {edgeCases} Verified Edge Cases (with request IDs)
          </div>
          <div className="scorecard-sub">
            Stress-tested against {benchmark.model_label} + {benchmark.stt_model_label} across 6 failure categories ·{" "}
            <span className="pill live">{s.pass} Pass</span>{" "}
            <span className="pill warn">{s.warn} Warn</span>{" "}
            <span className="pill fail">{s.fail} Hard Fail</span>{" "}
            <span className="pill accent">Human Signed-Off: {labeledCount}</span>
          </div>
        </div>
        <button
          type="button"
          className="btn"
          onClick={() => setExpanded((v) => !v)}
        >
          {expanded ? "Hide 11-Language Matrix" : "Inspect 11-Language Adversarial Matrix"}
        </button>
      </div>

      {/* Interactive 11-Language Visual Heatmap Strip */}
      <div className="lang-heatmap-wrap" aria-label="Interactive 11-Language Pass Warn Fail Heatmap">
        <div className="lang-heatmap-label">
          <span>11-Language Live Heatmap</span>
          <span className="lang-heatmap-hint">Click any language tile to inspect its traces</span>
        </div>
        <div className="lang-heatmap-strip">
          {benchmark.by_language.map((l) => {
            const total = Math.max(1, l.total);
            const pPct = (l.pass / total) * 100;
            const wPct = (l.warn / total) * 100;
            const fPct = (l.fail / total) * 100;
            const isSelected = expanded && langFilter === l.language;
            return (
              <button
                key={l.language}
                type="button"
                className={`lang-tile ${isSelected ? "selected" : ""}`}
                onClick={() => applyQuickFilter({ lang: l.language })}
                title={`${l.name} (${l.language}): ${l.pass} Pass, ${l.warn} Warn, ${l.fail} Fail — click to filter`}
              >
                <div className="lang-tile-head">
                  <span className="lang-code">{l.language}</span>
                  <span className="lang-count">{l.total}</span>
                </div>
                <div className="lang-name">{l.name}</div>
                <div className="lang-mini-bar" aria-hidden="true">
                  {l.pass > 0 && <span className="bar-pass" style={{ width: `${pPct}%` }} />}
                  {l.warn > 0 && <span className="bar-warn" style={{ width: `${wPct}%` }} />}
                  {l.fail > 0 && <span className="bar-fail" style={{ width: `${fPct}%` }} />}
                </div>
                <div className="lang-tile-stats">
                  <span className="stat-p">{l.pass}P</span>
                  <span className="stat-w">{l.warn}W</span>
                  <span className="stat-f">{l.fail}F</span>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Clickable Top 3 Verified Sarvam Beta Findings */}
      <div className="findings-strip" aria-label="Top 3 Verified Sarvam Beta Findings">
        <TiltCard
          as="button"
          type="button"
          maxTilt={5}
          className={`finding-mini finding-clickable ${finding1Active ? "active" : ""}`}
          onClick={() => applyQuickFilter({ cat: "malformed_tags", verdict: "fail" })}
        >
          <div className="finding-mini-head">
            <span className="pill fail">High</span>
            <strong>11/11 Unknown Tags Spoken Literally</strong>
          </div>
          <p>
            <code>&lt;sarcastic&gt;</code> &amp; <code>[GASP]</code> read aloud with 0 warnings →
            mitigated by Production Unknown-Tag Guard.
          </p>
          <div className="finding-cta">Filter 11 hard fails in matrix →</div>
        </TiltCard>

        <TiltCard
          as="button"
          type="button"
          maxTilt={5}
          className={`finding-mini finding-clickable ${finding2Active ? "active" : ""}`}
          onClick={() => applyQuickFilter({ lang: "ml-IN" })}
        >
          <div className="finding-mini-head">
            <span className="pill fail">422</span>
            <strong>ml-IN Speaker Gap + Cross-Lingual Fix</strong>
          </div>
          <p>
            <code>anagha_ml_companion</code> fails 422 (0 <code>_ml_</code>/<code>_od_</code> speakers) →
            patched via <code>aparna_hi_customer</code> (6/6 pass).
          </p>
          <div className="finding-cta">Inspect ml-IN traces in matrix →</div>
        </TiltCard>

        <TiltCard
          as="button"
          type="button"
          maxTilt={5}
          className={`finding-mini finding-clickable ${finding3Active ? "active" : ""}`}
          onClick={() => applyQuickFilter({ cat: "brands_acronyms_tech", verdict: "warn" })}
        >
          <div className="finding-mini-head">
            <span className="pill warn">6/66</span>
            <strong>Internal Audio QA Fallback Warnings</strong>
          </div>
          <p>
            6 clips flagged unverified (<code>bn-IN</code> read <em>VaaniOps</em> as <em>"PaaniOps"</em>) →
            logged with <code>request_id</code> &amp; WAV.
          </p>
          <div className="finding-cta">Inspect QA warnings in matrix →</div>
        </TiltCard>
      </div>

      {expanded && (
        <div className="matrix-drawer" ref={matrixRef}>
          {benchmark.speaker_compatibility_finding && (
            <div className="finding-callout">
              <strong>Speaker Compatibility Finding ({benchmark.speaker_compatibility_finding.language}):</strong>{" "}
              {benchmark.speaker_compatibility_finding.summary}{" "}
              <code>req: {benchmark.speaker_compatibility_finding.request_id}</code>
            </div>
          )}

          <div className="category-strip">
            {benchmark.by_category.map((cat) => {
              const active = catFilter === cat.category;
              return (
                <button
                  type="button"
                  className={`cat-chip cat-chip-btn ${active ? "active" : ""}`}
                  key={cat.category}
                  onClick={() => setCatFilter(active ? "all" : cat.category)}
                >
                  <div className="cat-chip-title">{cat.label}</div>
                  <div className="row" style={{ gap: 6, marginTop: 4 }}>
                    <span className="pill live">{cat.pass}P</span>
                    <span className="pill warn">{cat.warn}W</span>
                    <span className="pill fail">{cat.fail}F</span>
                  </div>
                </button>
              );
            })}
          </div>

          <div className="table-wrap" style={{ marginBottom: 14 }}>
            <table>
              <thead>
                <tr>
                  <th>Language</th>
                  <th>Speaker</th>
                  <th>Pass / Warn / Fail</th>
                  <th>Avg TTS Latency</th>
                  <th>Avg Round-Trip WER</th>
                </tr>
              </thead>
              <tbody>
                {benchmark.by_language.map((l) => (
                  <tr key={l.language} className={langFilter === l.language ? "row-highlight" : ""}>
                    <td><strong>{l.name}</strong> ({l.language})</td>
                    <td><code>{l.speaker}</code></td>
                    <td>
                      <span className="pill live">{l.pass}P</span>{" "}
                      <span className="pill warn">{l.warn}W</span>{" "}
                      <span className="pill fail">{l.fail}F</span>
                    </td>
                    <td>{l.avg_tts_latency_ms} ms</td>
                    <td>{l.avg_wer !== null ? `${(l.avg_wer * 100).toFixed(1)}%` : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="matrix-filters">
            <div>
              <label htmlFor="bench-lang">Language</label>
              <select id="bench-lang" value={langFilter} onChange={(e) => setLangFilter(e.target.value)}>
                <option value="all">All 11 Languages</option>
                {benchmark.by_language.map((l) => (
                  <option key={l.language} value={l.language}>{l.name} ({l.language})</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="bench-cat">Category</label>
              <select id="bench-cat" value={catFilter} onChange={(e) => setCatFilter(e.target.value)}>
                <option value="all">All 6 Categories</option>
                {benchmark.by_category.map((c) => (
                  <option key={c.category} value={c.category}>{c.label}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="bench-verdict">Verdict</label>
              <select id="bench-verdict" value={verdictFilter} onChange={(e) => setVerdictFilter(e.target.value)}>
                <option value="all">All Verdicts</option>
                <option value="fail">Hard Fail ({s.fail})</option>
                <option value="warn">Warn ({s.warn})</option>
                <option value="pass">Pass ({s.pass})</option>
              </select>
            </div>
            <label className="checkbox-inline" style={{ alignSelf: "end", paddingBottom: 8 }}>
              <input
                type="checkbox"
                checked={audioOnly}
                onChange={(e) => setAudioOnly(e.target.checked)}
              />{" "}
              Saved Audio Only ({s.saved_audio_clips - s.hero_clips})
            </label>
          </div>

          {hasActiveFilter && (
            <div className="active-filter-bar" role="status">
              <div className="row" style={{ gap: 6 }}>
                <span className="pill accent">Active Filter</span>
                {langFilter !== "all" && <span className="pill">Lang: {langFilter}</span>}
                {catFilter !== "all" && <span className="pill">Category: {catFilter}</span>}
                {verdictFilter !== "all" && <span className="pill">Verdict: {verdictFilter.toUpperCase()}</span>}
                {audioOnly && <span className="pill">Audio Only</span>}
              </div>
              <button type="button" className="btn btn-secondary btn-compact" onClick={resetFilters}>
                ✕ Reset Filters
              </button>
            </div>
          )}

          {labelError && <div className="error-banner">{labelError}</div>}

          <div style={{ fontSize: "0.82rem", color: "var(--muted)", margin: "6px 0 8px" }}>
            Showing {filteredCases.length} of {benchmark.cases.length} cases · Human Listening Sign-Off labels persist to SQLite.
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Lang / Category</th>
                  <th>Verdict &amp; Issues</th>
                  <th>Request IDs &amp; Latency</th>
                  <th>Prompt vs Saaras Transcript</th>
                  <th>Audio</th>
                  <th>Human Listening Sign-Off</th>
                </tr>
              </thead>
              <tbody>
                {filteredCases.map((c) => (
                  <tr key={c.case_id}>
                    <td>
                      <strong>{c.language}</strong>
                      <div style={{ color: "var(--muted)", fontSize: "0.78rem" }}>{c.category_label}</div>
                      <code style={{ fontSize: "0.72rem" }}>{c.speaker}</code>
                    </td>
                    <td>
                      <span className={`pill ${c.verdict === "pass" ? "live" : c.verdict === "warn" ? "warn" : "fail"}`}>
                        {c.verdict.toUpperCase()}
                      </span>
                      {c.issues.length > 0 && (
                        <div style={{ marginTop: 4, fontSize: "0.74rem", color: "var(--muted)" }}>
                          {c.issues.join(" · ")}
                        </div>
                      )}
                      {c.tts_warnings.length > 0 && (
                        <div style={{ marginTop: 4, fontSize: "0.72rem", color: "#fbbf24" }}>
                          API warnings: {c.tts_warnings.join(" | ")}
                        </div>
                      )}
                    </td>
                    <td>
                      <div><code>TTS: {c.tts_request_id || "—"}</code></div>
                      <div><code>STT: {c.stt_request_id || "—"}</code></div>
                      <div style={{ color: "var(--muted)", fontSize: "0.76rem" }}>
                        {c.tts_latency_ms}ms · WER {c.wer !== null ? `${(c.wer * 100).toFixed(0)}%` : "—"}
                      </div>
                    </td>
                    <td style={{ maxWidth: 320 }}>
                      <div style={{ fontSize: "0.78rem" }}><strong>In:</strong> {c.input_text}</div>
                      <div style={{ fontSize: "0.78rem", color: "var(--muted)", marginTop: 4 }}>
                        <strong>STT:</strong> {c.transcript || "—"}
                      </div>
                    </td>
                    <td>
                      {c.audio_url ? (
                        <audio controls preload="none" src={c.audio_url} style={{ width: 170, height: 32 }} />
                      ) : (
                        <span style={{ color: "var(--muted)", fontSize: "0.78rem" }}>—</span>
                      )}
                    </td>
                    <td>
                      <select
                        className="label-select"
                        aria-label={`Human label for ${c.case_id}`}
                        value={c.human_label || "Unlabeled"}
                        disabled={savingId === c.case_id}
                        onChange={(e) => handleLabelChange(c.case_id, e.target.value as HumanLabel)}
                      >
                        {HUMAN_LABELS.map((lbl) => (
                          <option key={lbl} value={lbl}>{lbl}</option>
                        ))}
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}
