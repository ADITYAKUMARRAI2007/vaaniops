import { useCallback, useEffect, useState } from "react";
import { api, BenchmarkResponse, HealthResponse, PresetsResponse, TracesResponse } from "./api";
import { BenchmarkPanel } from "./components/BenchmarkPanel";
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
    } catch {
      // Keep UI interactive if a background poll fails transiently
    }
  }, []);

  useEffect(() => {
    api.getPresets().then(setPresets).catch(() => {});
    refreshAll();
  }, [refreshAll]);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <h1>VaaniOps</h1>
          <p>Indic Voice Beta-Testing Console · Powered by Sarvam's latest TTS model</p>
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

      <main>
        {activeTab === "empathcall" && (
          <EmpathCall
            presetsData={presets}
            heroClips={benchmark?.hero_emotion_shift || []}
            onTurnComplete={refreshAll}
          />
        )}
        {activeTab === "dubforge" && <DubForge presetsData={presets} onRunComplete={refreshAll} />}
        {activeTab === "caretone" && <CareTone presetsData={presets} onRunComplete={refreshAll} />}
      </main>

      <TelemetryDrawer traces={traces} onRefresh={refreshAll} />
    </div>
  );
}
