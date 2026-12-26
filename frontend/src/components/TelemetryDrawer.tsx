import { useState } from "react";
import { api, ApiClientError, ExportReportResponse, HumanLabel, TraceListItem, TracesResponse } from "../api";

const HUMAN_LABELS: HumanLabel[] = ["Unlabeled", "Pass", "Tag Ignored", "Mispronounced", "Artifact"];
import { SourceBadge } from "./SourceBadge";

interface Props {
  traces: TracesResponse | null;
  onRefresh: () => void;
}

export function TelemetryDrawer({ traces, onRefresh }: Props) {
  const [open, setOpen] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [exportResult, setExportResult] = useState<ExportReportResponse | null>(null);
  const [exportFormat, setExportFormat] = useState<"markdown" | "json">("markdown");
  const [error, setError] = useState<string | null>(null);
  const [savingProbeId, setSavingProbeId] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const items: TraceListItem[] = traces?.items || [];

  async function handleTraceLabel(probeId: string, label: HumanLabel) {
    setSavingProbeId(probeId);
    setError(null);
    try {
      await api.labelTrace(probeId, label);
      onRefresh();
    } catch (e) {
      setError(e instanceof ApiClientError ? e.payload.message : "Failed to save human label");
    } finally {
      setSavingProbeId(null);
    }
  }

  async function handleExport(fmt: "markdown" | "json") {
    setExporting(true);
    setError(null);
    setExportFormat(fmt);
    try {
      const res = await api.exportReport(fmt, true);
      setExportResult(res);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.payload.message : "Failed to export bug report");
    } finally {
      setExporting(false);
    }
  }

  function handleDownload() {
    if (!exportResult) return;
    const isMd = exportFormat === "markdown";
    const content = isMd
      ? exportResult.markdown || ""
      : JSON.stringify(exportResult.json || {}, null, 2);
    const blob = new Blob([content], { type: isMd ? "text/markdown;charset=utf-8" : "application/json;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `vaaniops-${exportResult.report_id}.${isMd ? "md" : "json"}`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <section className="card" aria-label="Beta Telemetry and Reproducible Bug Drawer">
      <div className="row between" style={{ marginBottom: open ? 12 : 0 }}>
        <div className="row">
          <h2 style={{ margin: 0 }}>Beta Telemetry &amp; Reproducible Bug Drawer</h2>
          <span className="pill">{traces?.summary.probes ?? 0} probes</span>
          {(traces?.summary.failed ?? 0) > 0 && (
            <span className="pill fail">{traces?.summary.failed} failed</span>
          )}
        </div>
        <div className="row">
          <button
            type="button"
            className="btn btn-secondary"
            disabled={refreshing}
            onClick={async () => {
              setRefreshing(true);
              try {
                await Promise.resolve(onRefresh());
              } finally {
                setRefreshing(false);
              }
            }}
          >
            {refreshing ? "Refreshing..." : "Refresh"}
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={exporting}
            onClick={() => handleExport("markdown")}
          >
            {exporting && exportFormat === "markdown" ? "Exporting..." : "Export Markdown"}
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={exporting}
            onClick={() => handleExport("json")}
          >
            {exporting && exportFormat === "json" ? "Exporting..." : "Export JSON"}
          </button>
          <button type="button" className="btn btn-secondary" onClick={() => setOpen((v) => !v)}>
            {open ? "Hide" : "Show"}
          </button>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {open && (
        <>
          {items.length === 0 ? (
            <p style={{ color: "var(--muted)", margin: 0 }}>
              No probes recorded in this session yet. Run an EmpathCall turn to populate real request IDs, latencies, and QA checks.
            </p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Mode / Lang</th>
                    <th>Source</th>
                    <th>TTS / STT Latency</th>
                    <th>Request IDs</th>
                    <th>WER / Warnings</th>
                    <th>Checks</th>
                    <th>Audio</th>
                    <th>Human Sign-Off</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((item) => (
                    <tr key={item.probe_id}>
                      <td>
                        <strong>{item.mode}</strong>
                        <div style={{ color: "var(--muted)" }}>{item.language} · {item.voice}</div>
                      </td>
                      <td>
                        <SourceBadge source={item.source} />
                      </td>
                      <td>
                        TTS: {item.tts_latency_ms} ms
                        <div style={{ color: "var(--muted)" }}>STT: {item.stt_latency_ms} ms</div>
                      </td>
                      <td>
                        <div><code>TTS: {item.tts_request_id || "—"}</code></div>
                        <div><code>STT: {item.stt_request_id || "—"}</code></div>
                      </td>
                      <td>
                        WER {(item.wer * 100).toFixed(1)}%
                        <div style={{ color: "var(--muted)" }}>
                          Warnings: {item.warnings_count}
                        </div>
                      </td>
                      <td>
                        {item.failed_checks.length === 0 ? (
                          <span className="pill live">All Pass</span>
                        ) : (
                          <span className="pill fail">{item.failed_checks.join(", ")}</span>
                        )}
                        {item.needs_human_review && (
                          <div style={{ marginTop: 4 }}>
                            <span className="pill warn">Listening Review</span>
                          </div>
                        )}
                      </td>
                      <td>
                        {item.audio_ref ? (
                          <audio
                            controls
                            preload="none"
                            src={"/api/audio/" + item.audio_ref}
                            style={{ width: 190, height: 32 }}
                            aria-label={"Play audio for " + item.probe_id}
                          />
                        ) : (
                          "—"
                        )}
                      </td>
                      <td>
                        <select
                          className="label-select"
                          aria-label={"Human listening sign-off for " + item.probe_id}
                          value={item.human_label || "Unlabeled"}
                          disabled={savingProbeId === item.probe_id}
                          onChange={(e) => handleTraceLabel(item.probe_id, e.target.value as HumanLabel)}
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
          )}

          {exportResult && (
            <div style={{ marginTop: 14 }}>
              <div className="row between" style={{ marginBottom: 6 }}>
                <strong>
                  Sanitized Export ({exportResult.report_id} · {exportResult.finding_count} finding(s))
                </strong>
                <button type="button" className="btn btn-secondary" onClick={handleDownload}>
                  Download .{exportFormat === "markdown" ? "md" : "json"}
                </button>
              </div>
              <pre className="export-preview">
                {exportFormat === "markdown"
                  ? exportResult.markdown
                  : JSON.stringify(exportResult.json, null, 2)}
              </pre>
            </div>
          )}
        </>
      )}
    </section>
  );
}
