import { useCallback, useEffect, useState } from "react";
import { api, HealthResponse, PresetsResponse, TracesResponse } from "./api";
import { TelemetryDrawer } from "./components/TelemetryDrawer";
import { CareTone } from "./modes/CareTone";
import { DubForge } from "./modes/DubForge";
import { EmpathCall } from "./modes/EmpathCall";

type ModeTab = "empathcall" | "dubforge" | "caretone";

export function App() {
  const [activeTab, setActiveTab] = useState<ModeTab>("empathcall");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [presets, setPresets] = useState<PresetsResponse | null>(null);
  const [traces, setTraces] = useState<TracesResponse | null>(null);

  const refreshAll = useCallback(async () => {
    try {
      const [h, t] = await Promise.all([api.getHealth(), api.getTraces(25)]);
      setHealth(h);
      setTraces(t);
    } catch {
      // ignore transient poll error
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

      <nav className="tabs" aria-label="VaaniOps Modes">
        <button
          type="button"
          className={`tab-btn ${activeTab === "empathcall" ? "active" : ""}`}
          onClick={() => setActiveTab("empathcall")}
        >
          EmpathCall (Live)
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === "dubforge" ? "active" : ""}`}
          onClick={() => setActiveTab("dubforge")}
        >
          DubForge (Live)
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === "caretone" ? "active" : ""}`}
          onClick={() => setActiveTab("caretone")}
        >
          CareTone (Live)
        </button>
      </nav>

      <main>
        {activeTab === "empathcall" && (
          <EmpathCall presetsData={presets} onTurnComplete={refreshAll} />
        )}
        {activeTab === "dubforge" && <DubForge presetsData={presets} onRunComplete={refreshAll} />}
        {activeTab === "caretone" && <CareTone presetsData={presets} onRunComplete={refreshAll} />}
      </main>

      <TelemetryDrawer traces={traces} onRefresh={refreshAll} />
    </div>
  );
}
