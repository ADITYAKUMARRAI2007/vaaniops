import { useEffect, useState } from "react";

export interface PipelineLatency {
  llm_105b?: number;
  mayura?: number;
  tts?: number;
  stt?: number;
  prism?: number;
  total?: number;
}

interface Props {
  running: boolean;
  mode: "empathcall" | "dubforge" | "caretone";
  stageLatency?: PipelineLatency | null;
}

interface StageDef {
  key: string;
  label: string;
  shortRole: string;
  latencyKey?: keyof PipelineLatency;
  modes: ("empathcall" | "dubforge" | "caretone")[];
}

const STAGES: StageDef[] = [
  { key: "stt_in", label: "Saaras STT", shortRole: "Voice Input", modes: ["empathcall", "caretone"] },
  { key: "llm", label: "Sarvam 105B", shortRole: "Reasoning", latencyKey: "llm_105b", modes: ["empathcall", "dubforge", "caretone"] },
  { key: "mayura", label: "Mayura Translate", shortRole: "Entity-Safe", latencyKey: "mayura", modes: ["dubforge"] },
  { key: "tts", label: "Latest TTS + Guard", shortRole: "Expressive WAV", latencyKey: "tts", modes: ["empathcall", "dubforge", "caretone"] },
  { key: "stt_rt", label: "Saaras Round-Trip", shortRole: "Audio QA", latencyKey: "stt", modes: ["empathcall", "dubforge", "caretone"] },
  { key: "prism", label: "Prism QA", shortRole: "Grounded Judge", latencyKey: "prism", modes: ["empathcall", "caretone"] },
];

export function PipelineStepper({ running, mode, stageLatency }: Props) {
  const [activeIdx, setActiveIdx] = useState<number>(0);

  useEffect(() => {
    if (!running) {
      setActiveIdx(0);
      return;
    }
    setActiveIdx(0);
    const id = window.setInterval(() => {
      setActiveIdx((prev) => (prev + 1) % STAGES.length);
    }, 850);
    return () => window.clearInterval(id);
  }, [running]);

  const hasResult = Boolean(stageLatency && (stageLatency.total || stageLatency.tts || stageLatency.llm_105b));

  return (
    <section className={`pipeline-strip ${running ? "is-running" : ""}`} aria-label="6-Product Sarvam AI Live Pipeline">
      <div className="pipeline-head">
        <div className="pipeline-title">
          <span className={`pipeline-dot ${running ? "pulsing" : hasResult ? "done" : ""}`} aria-hidden="true" />
          <strong>Sarvam 6-Product Orchestration Flow</strong>
        </div>
        <div className="pipeline-status">
          {running ? (
            <span className="pill accent">Executing Live Multi-API Pipeline…</span>
          ) : hasResult && stageLatency?.total ? (
            <span className="pill live">Last Run Complete · {stageLatency.total}ms total</span>
          ) : (
            <span className="pill">Ready · Zero-BYOK Proxy</span>
          )}
        </div>
      </div>

      <div className="pipeline-nodes">
        {STAGES.map((stage, idx) => {
          const usedInMode = stage.modes.includes(mode);
          const ms = stage.latencyKey && stageLatency ? stageLatency[stage.latencyKey] : undefined;
          const isStepActive = running && idx === activeIdx;
          const isStepDone = running ? idx < activeIdx : Boolean(ms && ms > 0);

          return (
            <div className="pipeline-node-wrap" key={stage.key}>
              <div
                className={`pipeline-node ${isStepActive ? "active" : ""} ${isStepDone ? "done" : ""} ${usedInMode ? "in-mode" : "standby"}`}
              >
                <div className="pipeline-node-top">
                  <span className="pipeline-step-num" aria-hidden="true">
                    {isStepDone ? "✓" : idx + 1}
                  </span>
                  <span className="pipeline-node-label">{stage.label}</span>
                </div>
                <div className="pipeline-node-sub">
                  {isStepActive ? (
                    <span className="pipeline-live-txt">Running…</span>
                  ) : ms && ms > 0 ? (
                    <code className="pipeline-ms">{ms}ms</code>
                  ) : (
                    <span>{stage.shortRole}</span>
                  )}
                </div>
              </div>
              {idx < STAGES.length - 1 && (
                <div className={`pipeline-connector ${isStepDone ? "lit" : ""}`} aria-hidden="true">
                  →
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
