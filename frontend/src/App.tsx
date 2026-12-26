import { useCallback, useEffect, useState } from "react";
import { api, BenchmarkResponse, HealthResponse, PresetsResponse, TracesResponse } from "./api";
import { BenchmarkPanel } from "./components/BenchmarkPanel";
import { PipelineLatency, PipelineStepper } from "./components/PipelineStepper";
import { TelemetryDrawer } from "./components/TelemetryDrawer";
import { CareTone } from "./modes/CareTone";
import { DubForge } from "./modes/DubForge";
import { EmpathCall } from "./modes/EmpathCall";

type Tab = "empathcall" | "dubforge" | "caretone";

export function App() {
  const [activeTab, setActiveTab] = useState<Tab>("empathcall");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [presets, setPresets] = useState<PresetsResponse | null>(null);
  const [traces, setTraces] = useState<TracesResponse | null>(null);
  const [benchmark, setBenchmark] = useState<BenchmarkResponse | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [pipelineRunning, setPipelineRunning] = useState<boolean>(false);
  const [pipelineLatency, setPipelineLatency] = useState<PipelineLatency | null>(null);

  const refreshAll = useCallback(async () => {
    try {
      const [h, t, b] = await Promise.all([
        api.getHealth(),
        api.getTraces(25),
        api.getBenchmark().catch(() => null),
      ]);
      setHealth(h);
      setTraces(t);
      if (b) setBenchmark(b);
      setLoadError(null);
    } catch {
      setLoadError("Unable to reach the VaaniOps API right now. Retrying on next action.");
    }
  }, []);

  useEffect(() => {
    api.getPresets().then(setPresets).catch(() => {});
    refreshAll();
  }, [refreshAll]);

  // Single-active-audio playback across Hero, Benchmark Matrix, Suites, and Telemetry Drawer
  useEffect(() => {
    const onPlay = (ev: Event) => {
      const target = ev.target;
      if (!(target instanceof HTMLAudioElement)) return;
      document.querySelectorAll("audio").forEach((el) => {
        if (el !== target && !el.paused) {
          el.pause();
        }
      });
      window.dispatchEvent(
        new CustomEvent("vaaniops:audio-play", { detail: { source: "dom", element: target } })
      );
    };
    document.addEventListener("play", onPlay, true);
    return () => document.removeEventListener("play", onPlay, true);
  }, []);

  const handlePipelineChange = useCallback((running: boolean, latency?: PipelineLatency | null) => {
    setPipelineRunning(running);
    if (latency !== undefined) {
      setPipelineLatency(latency);
    }
  }, []);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-title-row">
            <h1>VaaniOps</h1>
            <span className="brand-badge">Voice QA Studio</span>
          </div>
          <p>Beta Testers · Closed-Loop Indic Voice QA Studio · 6 Sarvam AI Products</p>
        </div>
        <div className="status-pills">
          <span className={`pill ${health?.status === "ok" ? "live" : "warn"}`}>
            Server: {health?.status ?? "loading"}
          </span>
          <span className="pill">
            Est. Credits Left: {health ? health.credits.remaining_estimated : "—"} / 1000
          </span>
          <span className="pill">Zero-BYOK Proxy</span>
        </div>
      </header>

      {loadError && (
        <div className="error-banner" role="alert" style={{ marginBottom: 12 }}>
          {loadError}
        </div>
      )}

      <BenchmarkPanel benchmark={benchmark} onRefresh={refreshAll} />

      <nav className="tabs" aria-label="VaaniOps Enterprise Stress-Test Suites">
        <button
          type="button"
          className={`tab-btn ${activeTab === "empathcall" ? "active" : ""}`}
          onClick={() => setActiveTab("empathcall")}
        >
          Suite 1: Emotion Transitions (EmpathCall)
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === "dubforge" ? "active" : ""}`}
          onClick={() => setActiveTab("dubforge")}
        >
          Suite 2: Brand &amp; Code-Mix Dubbing (DubForge)
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === "caretone" ? "active" : ""}`}
          onClick={() => setActiveTab("caretone")}
        >
          Suite 3: Clinical Grounding (CareTone)
        </button>
      </nav>

      <PipelineStepper
        running={pipelineRunning}
        mode={activeTab}
        stageLatency={pipelineLatency}
      />

      <main>
        {activeTab === "empathcall" && (
          <EmpathCall
            presetsData={presets}
            heroClips={benchmark?.hero_emotion_shift || []}
            onTurnComplete={refreshAll}
            onPipelineChange={handlePipelineChange}
          />
        )}
        {activeTab === "dubforge" && (
          <DubForge
            presetsData={presets}
            onRunComplete={refreshAll}
            onPipelineChange={handlePipelineChange}
          />
        )}
        {activeTab === "caretone" && (
          <CareTone
            presetsData={presets}
            onRunComplete={refreshAll}
            onPipelineChange={handlePipelineChange}
          />
        )}
      </main>

      <TelemetryDrawer traces={traces} onRefresh={refreshAll} />
    </div>
  );
}
