import { useEffect, useMemo, useRef, useState } from "react";
import { setAudioBusEnergy, setAudioBusState } from "../audioBus";
import { TiltCard } from "./TiltCard";

interface Props {
  id: string;
  src: string;
  label: string;
  emotion: string;
  text: string;
  requestId?: string | null;
  latencyMs?: number;
  durationMs?: number;
  speaker?: string;
  onError?: (msg: string) => void;
}

const BAR_COUNT = 44;

function formatTime(sec: number): string {
  if (!Number.isFinite(sec) || sec < 0) return "0:00";
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

function buildIdleEnvelope(seedStr: string, isAngry: boolean): number[] {
  let seed = 0;
  for (let i = 0; i < seedStr.length; i++) {
    seed = (seed * 31 + seedStr.charCodeAt(i)) >>> 0;
  }
  const bars: number[] = [];
  for (let i = 0; i < BAR_COUNT; i++) {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    const rand = (seed & 0xffff) / 0xffff;
    const pos = i / (BAR_COUNT - 1);
    const speechWindow = Math.sin(pos * Math.PI);
    const syllable = Math.abs(Math.sin(pos * Math.PI * (isAngry ? 7.5 : 5.2) + (isAngry ? 0.6 : 0.2)));
    const base = isAngry
      ? 0.16 + speechWindow * (0.34 + syllable * 0.42 + rand * 0.22)
      : 0.18 + speechWindow * (0.28 + syllable * 0.32 + rand * 0.16);
    bars.push(Math.min(0.96, Math.max(0.12, base)));
  }
  return bars;
}

export function AudioWaveformPlayer({
  id,
  src,
  label,
  emotion,
  text,
  requestId,
  latencyMs,
  durationMs,
  speaker,
  onError,
}: Props) {
  const isAngry = emotion === "angry";
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const ctxRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const sourceConnectedRef = useRef<boolean>(false);
  const rafRef = useRef<number | null>(null);

  const [playing, setPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(durationMs ? durationMs / 1000 : 0);

  const idleBars = useMemo(() => buildIdleEnvelope(id, isAngry), [id, isAngry]);

  // Listen for global single-active-audio events
  useEffect(() => {
    const onOtherPlay = (ev: Event) => {
      const detail = (ev as CustomEvent<{ source?: string; element?: HTMLAudioElement }>).detail;
      if (detail?.source === id || detail?.element === audioRef.current) return;
      if (audioRef.current && !audioRef.current.paused) {
        audioRef.current.pause();
      }
      setPlaying(false);
    };
    window.addEventListener("vaaniops:audio-play", onOtherPlay);
    return () => {
      window.removeEventListener("vaaniops:audio-play", onOtherPlay);
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
      if (audioRef.current && !audioRef.current.paused) {
        audioRef.current.pause();
      }
      if (ctxRef.current && ctxRef.current.state !== "closed") {
        ctxRef.current.close().catch(() => {});
      }
    };
  }, [id]);

  // Allow 3D Hero Orb emotion triggers to start/stop this verified clip directly
  useEffect(() => {
    const onTrigger = (ev: Event) => {
      const targetEmotion = (ev as CustomEvent<{ emotion?: string }>).detail?.emotion;
      if (!targetEmotion) return;
      if (targetEmotion === emotion) {
        togglePlay();
      } else if (audioRef.current && !audioRef.current.paused) {
        audioRef.current.pause();
        setPlaying(false);
      }
    };
    window.addEventListener("vaaniops:trigger-hero-clip", onTrigger);
    return () => window.removeEventListener("vaaniops:trigger-hero-clip", onTrigger);
  });

  // Draw waveform canvas (idle sculpted bars or live Web Audio / animated fallback)
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const drawFrame = (timeMs: number) => {
      const rect = canvas.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;

      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const targetW = Math.round(rect.width * dpr);
      const targetH = Math.round(rect.height * dpr);
      if (canvas.width !== targetW || canvas.height !== targetH) {
        canvas.width = targetW;
        canvas.height = targetH;
      }

      const g = canvas.getContext("2d");
      if (!g) return;
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.clearRect(0, 0, rect.width, rect.height);

      const width = rect.width;
      const height = rect.height;
      const gap = 3;
      const barW = Math.max(2, (width - gap * (BAR_COUNT - 1)) / BAR_COUNT);
      const progress = duration > 0 ? Math.min(1, Math.max(0, currentTime / duration)) : 0;

      let freqData: Uint8Array<ArrayBuffer> | null = null;
      if (playing && analyserRef.current) {
        freqData = new Uint8Array(analyserRef.current.frequencyBinCount);
        analyserRef.current.getByteFrequencyData(freqData);
        let sum = 0;
        const bins = Math.max(1, Math.floor(freqData.length * 0.65));
        for (let k = 0; k < bins; k++) sum += freqData[k];
        const norm = sum / (bins * 255);
        setAudioBusEnergy(norm > 0.02 ? Math.min(1, norm * 1.65) : 0.32 + 0.18 * Math.sin(timeMs / 130));
      } else if (playing) {
        setAudioBusEnergy(0.36 + 0.24 * Math.abs(Math.sin(timeMs / (isAngry ? 120 : 165))));
      }

      const activeGrad = g.createLinearGradient(0, height, 0, 0);
      if (isAngry) {
        activeGrad.addColorStop(0, "#dc2626");
        activeGrad.addColorStop(0.55, "#f97316");
        activeGrad.addColorStop(1, "#fbbf24");
      } else {
        activeGrad.addColorStop(0, "#059669");
        activeGrad.addColorStop(0.55, "#06b6d4");
        activeGrad.addColorStop(1, "#38bdf8");
      }

      const idlePlayedColor = isAngry ? "rgba(249, 115, 22, 0.85)" : "rgba(16, 185, 129, 0.85)";
      const idleUnplayedColor = isAngry ? "rgba(239, 68, 68, 0.28)" : "rgba(16, 185, 129, 0.28)";

      for (let i = 0; i < BAR_COUNT; i++) {
        let amp = idleBars[i];
        if (playing && !prefersReduced) {
          if (freqData && freqData.length > 0) {
            const bin = Math.min(freqData.length - 1, Math.floor((i / BAR_COUNT) * (freqData.length * 0.72)));
            const liveVal = freqData[bin] / 255;
            amp = liveVal > 0.02 ? Math.max(0.14, liveVal * 0.95) : Math.max(0.14, idleBars[i] * (0.65 + 0.35 * Math.sin(timeMs / 140 + i * 0.5)));
          } else {
            // Graceful animated fallback if AudioContext is blocked
            const pulse = 0.55 + 0.45 * Math.sin(timeMs / (isAngry ? 115 : 155) + i * 0.55);
            amp = Math.min(0.96, Math.max(0.14, idleBars[i] * pulse));
          }
        }

        const barH = Math.max(4, amp * (height - 6));
        const x = i * (barW + gap);
        const y = (height - barH) / 2;
        const barRatio = i / BAR_COUNT;

        if (playing) {
          g.fillStyle = barRatio <= progress + 0.03 ? activeGrad : idleUnplayedColor;
          if (barRatio <= progress + 0.03) {
            g.shadowColor = isAngry ? "rgba(249, 115, 22, 0.45)" : "rgba(6, 182, 212, 0.45)";
            g.shadowBlur = 6;
          } else {
            g.shadowBlur = 0;
          }
        } else {
          g.shadowBlur = 0;
          g.fillStyle = barRatio <= progress && progress > 0 ? idlePlayedColor : idleUnplayedColor;
        }

        const radius = Math.min(barW / 2, 3);
        g.beginPath();
        g.roundRect(x, y, barW, barH, radius);
        g.fill();
      }
      g.shadowBlur = 0;
    };

    drawFrame(performance.now());

    let observer: ResizeObserver | null = null;
    if (typeof ResizeObserver !== "undefined") {
      observer = new ResizeObserver(() => drawFrame(performance.now()));
      observer.observe(canvas);
    }

    if (playing && !prefersReduced) {
      const loop = (t: number) => {
        drawFrame(t);
        rafRef.current = requestAnimationFrame(loop);
      };
      rafRef.current = requestAnimationFrame(loop);
    }

    return () => {
      if (observer) observer.disconnect();
      if (rafRef.current !== null) {
        cancelAnimationFrame(rafRef.current);
        rafRef.current = null;
      }
    };
  }, [playing, currentTime, duration, idleBars, isAngry]);

  function ensureWebAudio() {
    const audio = audioRef.current;
    if (!audio || sourceConnectedRef.current) return;
    try {
      const AudioCtx =
        window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 128;
      analyser.smoothingTimeConstant = 0.78;
      const source = ctx.createMediaElementSource(audio);
      source.connect(analyser);
      analyser.connect(ctx.destination);
      ctxRef.current = ctx;
      analyserRef.current = analyser;
      sourceConnectedRef.current = true;
    } catch {
      // Graceful fallback to animated waveform bars if AudioContext is restricted
    }
  }

  async function togglePlay() {
    const audio = audioRef.current;
    if (!audio) return;

    if (!audio.paused) {
      audio.pause();
      setPlaying(false);
      return;
    }

    // Pause every other <audio> on the page
    document.querySelectorAll("audio").forEach((el) => {
      if (el !== audio && !el.paused) el.pause();
    });
    window.dispatchEvent(new CustomEvent("vaaniops:audio-play", { detail: { source: id, element: audio } }));

    ensureWebAudio();
    if (ctxRef.current && ctxRef.current.state === "suspended") {
      try {
        await ctxRef.current.resume();
      } catch {
        // Fallback animation still runs
      }
    }

    try {
      await audio.play();
      setPlaying(true);
      setAudioBusState({
        playing: true,
        energy: 0.45,
        mood: isAngry ? "angry" : "happy",
        label,
      });
    } catch {
      setPlaying(false);
      onError?.("Browser blocked audio playback; click Play again.");
    }
  }

  function handleScrub(e: React.ChangeEvent<HTMLInputElement>) {
    const next = Number(e.target.value);
    setCurrentTime(next);
    if (audioRef.current && Number.isFinite(next)) {
      audioRef.current.currentTime = next;
    }
  }

  const maxDur = duration > 0 ? duration : durationMs ? durationMs / 1000 : 1;

  return (
    <TiltCard maxTilt={4.5} className={`waveform-card ${isAngry ? "waveform-angry" : "waveform-happy"} ${playing ? "is-playing" : ""}`}>
      <audio
        ref={audioRef}
        src={src}
        preload="metadata"
        crossOrigin="anonymous"
        onLoadedMetadata={(e) => {
          const d = e.currentTarget.duration;
          if (Number.isFinite(d) && d > 0) setDuration(d);
        }}
        onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
        onEnded={() => {
          setPlaying(false);
          setCurrentTime(0);
          setAudioBusState({ playing: false, energy: 0, mood: "neutral", label: "Studio Idle · Drag to Orbit 3D Core" });
        }}
        onPause={() => {
          setPlaying(false);
          setAudioBusEnergy(0);
        }}
        onError={() => {
          setPlaying(false);
          onError?.("Failed to load hero audio clip.");
        }}
      />

      <div className="waveform-top">
        <button
          type="button"
          className={`waveform-play-btn ${isAngry ? "btn-angry" : "btn-happy"}`}
          onClick={togglePlay}
          aria-label={`${playing ? "Pause" : "Play"} ${label}`}
        >
          <span className="play-icon" aria-hidden="true">{playing ? "❚❚" : "▶"}</span>
          <span>{playing ? "Pause" : "Play"}</span>
        </button>

        <div className="waveform-label-wrap">
          <div className="waveform-title">{label}</div>
          <div className="waveform-timer">
            {formatTime(currentTime)} / {formatTime(maxDur)}
          </div>
        </div>
      </div>

      <div className="waveform-canvas-wrap">
        <canvas ref={canvasRef} className="waveform-canvas" aria-hidden="true" />
      </div>

      <input
        type="range"
        className={`waveform-scrubber ${isAngry ? "scrub-angry" : "scrub-happy"}`}
        aria-label={`Seek ${label}`}
        min={0}
        max={maxDur}
        step={0.05}
        value={Math.min(currentTime, maxDur)}
        onChange={handleScrub}
      />

      <div className="hero-clip-text">{text}</div>
      <div className="hero-clip-meta">
        <code>{requestId || "verified"}</code> · {latencyMs ?? 0}ms TTS · {speaker || "aparna_hi_customer"}
      </div>
    </TiltCard>
  );
}
