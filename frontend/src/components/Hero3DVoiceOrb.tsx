import { useEffect, useMemo, useRef, useState } from "react";
import {
  AudioBusSnapshot,
  getAudioBusSnapshot,
  setAudioBusState,
  subscribeAudioBus,
  triggerHeroEmotionClip,
  VoiceMood,
} from "../audioBus";
import { BenchmarkResponse } from "../api";
import { TiltCard } from "./TiltCard";

interface Props {
  benchmark: BenchmarkResponse | null;
  pipelineRunning: boolean;
}

interface Vec3 {
  x: number;
  y: number;
  z: number;
}

interface Palette {
  core: [number, number, number];
  mid: [number, number, number];
  accent: [number, number, number];
  ring: [number, number, number];
}

const PALETTES: Record<VoiceMood, Palette> = {
  neutral: {
    core: [129, 140, 248],   // indigo-400
    mid: [56, 189, 248],     // sky-400
    accent: [192, 132, 252], // purple-400
    ring: [99, 102, 241],
  },
  angry: {
    core: [239, 68, 68],     // red-500
    mid: [249, 115, 22],     // orange-500
    accent: [251, 191, 36],  // amber-400
    ring: [249, 115, 22],
  },
  happy: {
    core: [16, 185, 129],    // emerald-500
    mid: [6, 182, 212],      // cyan-500
    accent: [56, 189, 248],  // sky-400
    ring: [20, 184, 166],
  },
  thinking: {
    core: [249, 115, 22],    // orange-500
    mid: [129, 140, 248],    // indigo-400
    accent: [56, 189, 248],  // sky-400
    ring: [249, 115, 22],
  },
};

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

function lerpRgb(
  cur: [number, number, number],
  target: [number, number, number],
  t: number
): [number, number, number] {
  return [lerp(cur[0], target[0], t), lerp(cur[1], target[1], t), lerp(cur[2], target[2], t)];
}

function rgbStr(c: [number, number, number], a: number): string {
  return `rgba(${Math.round(c[0])}, ${Math.round(c[1])}, ${Math.round(c[2])}, ${a})`;
}

// Build a subdivided icosahedron wireframe + 220-point Fibonacci acoustic shell
function build3DGeometry() {
  const phi = (1 + Math.sqrt(5)) / 2;
  const rawVerts: Vec3[] = [
    { x: -1, y: phi, z: 0 }, { x: 1, y: phi, z: 0 }, { x: -1, y: -phi, z: 0 }, { x: 1, y: -phi, z: 0 },
    { x: 0, y: -1, z: phi }, { x: 0, y: 1, z: phi }, { x: 0, y: -1, z: -phi }, { x: 0, y: 1, z: -phi },
    { x: phi, y: 0, z: -1 }, { x: phi, y: 0, z: 1 }, { x: -phi, y: 0, z: -1 }, { x: -phi, y: 0, z: 1 },
  ].map((v) => {
    const len = Math.hypot(v.x, v.y, v.z);
    return { x: v.x / len, y: v.y / len, z: v.z / len };
  });

  const faces: [number, number, number][] = [
    [0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11],
    [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
    [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9],
    [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1],
  ];

  // Subdivide once for a sleek geodesic dome (42 vertices, 120 edges)
  const verts: Vec3[] = [...rawVerts];
  const midCache = new Map<string, number>();
  function midpoint(i: number, j: number): number {
    const key = i < j ? `${i}-${j}` : `${j}-${i}`;
    const cached = midCache.get(key);
    if (cached !== undefined) return cached;
    const a = verts[i];
    const b = verts[j];
    const mx = (a.x + b.x) / 2;
    const my = (a.y + b.y) / 2;
    const mz = (a.z + b.z) / 2;
    const len = Math.hypot(mx, my, mz);
    const idx = verts.length;
    verts.push({ x: mx / len, y: my / len, z: mz / len });
    midCache.set(key, idx);
    return idx;
  }

  const edgeSet = new Set<string>();
  const edges: [number, number][] = [];
  function addEdge(a: number, b: number) {
    const key = a < b ? `${a}-${b}` : `${b}-${a}`;
    if (!edgeSet.has(key)) {
      edgeSet.add(key);
      edges.push([a, b]);
    }
  }

  for (const [a, b, c] of faces) {
    const ab = midpoint(a, b);
    const bc = midpoint(b, c);
    const ca = midpoint(c, a);
    const subFaces: [number, number, number][] = [
      [a, ab, ca],
      [b, bc, ab],
      [c, ca, bc],
      [ab, bc, ca],
    ];
    for (const [u, v, w] of subFaces) {
      addEdge(u, v);
      addEdge(v, w);
      addEdge(w, u);
    }
  }

  // Fibonacci sphere particle shell (220 points)
  const particles: (Vec3 & { phase: number; size: number })[] = [];
  const count = 220;
  const goldenAngle = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < count; i++) {
    const y = 1 - (i / (count - 1)) * 2;
    const r = Math.sqrt(Math.max(0, 1 - y * y));
    const theta = goldenAngle * i;
    particles.push({
      x: Math.cos(theta) * r,
      y,
      z: Math.sin(theta) * r,
      phase: i * 0.37,
      size: 1.15 + (i % 5) * 0.24,
    });
  }

  return { verts, edges, particles };
}

function rotate3D(v: Vec3, rx: number, ry: number): Vec3 {
  const cy = Math.cos(ry);
  const sy = Math.sin(ry);
  const x1 = v.x * cy - v.z * sy;
  const z1 = v.x * sy + v.z * cy;
  const cx = Math.cos(rx);
  const sx = Math.sin(rx);
  const y2 = v.y * cx - z1 * sx;
  const z2 = v.y * sx + z1 * cx;
  return { x: x1, y: y2, z: z2 };
}

export function Hero3DVoiceOrb({ benchmark, pipelineRunning }: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [busSnap, setBusSnap] = useState<AudioBusSnapshot>(getAudioBusSnapshot);
  const [isDragging, setIsDragging] = useState(false);

  // Orbit rotation & pointer parallax refs
  const rotRef = useRef({ x: 0.28, y: 0.45, vx: 0.0012, vy: 0.0042 });
  const dragRef = useRef<{ active: boolean; lastX: number; lastY: number }>({
    active: false,
    lastX: 0,
    lastY: 0,
  });
  const hoverRef = useRef({ x: 0, y: 0 });
  const curPaletteRef = useRef<Palette>({
    core: [...PALETTES.neutral.core],
    mid: [...PALETTES.neutral.mid],
    accent: [...PALETTES.neutral.accent],
    ring: [...PALETTES.neutral.ring],
  });

  const geometry = useMemo(() => build3DGeometry(), []);

  useEffect(() => {
    return subscribeAudioBus((snap) => setBusSnap({ ...snap }));
  }, []);

  const effectiveMood: VoiceMood = pipelineRunning ? "thinking" : busSnap.mood;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let rafId = 0;
    let running = true;

    const draw = (nowMs: number) => {
      if (!running) return;
      const rect = canvas.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        const dpr = Math.min(window.devicePixelRatio || 1, 2);
        const w = Math.round(rect.width * dpr);
        const h = Math.round(rect.height * dpr);
        if (canvas.width !== w || canvas.height !== h) {
          canvas.width = w;
          canvas.height = h;
        }
        const g = canvas.getContext("2d");
        if (g) {
          g.setTransform(dpr, 0, 0, dpr, 0, 0);
          const cw = rect.width;
          const ch = rect.height;
          const cx = cw / 2;
          const cy = ch / 2;
          const baseR = Math.min(cw, ch) * 0.34;
          const focal = baseR * 3.6;
          const t = nowMs * 0.001;

          const liveSnap = getAudioBusSnapshot();
          const mood: VoiceMood = pipelineRunning ? "thinking" : liveSnap.mood;
          const targetPal = PALETTES[mood];
          const cp = curPaletteRef.current;
          cp.core = lerpRgb(cp.core, targetPal.core, 0.08);
          cp.mid = lerpRgb(cp.mid, targetPal.mid, 0.08);
          cp.accent = lerpRgb(cp.accent, targetPal.accent, 0.08);
          cp.ring = lerpRgb(cp.ring, targetPal.ring, 0.08);

          const liveEnergy = liveSnap.playing
            ? Math.max(0.18, liveSnap.energy)
            : pipelineRunning
            ? 0.42 + 0.16 * Math.sin(t * 5.2)
            : 0.08 + 0.05 * Math.sin(t * 1.9);

          // Advance 3D orbit
          if (!dragRef.current.active && !prefersReduced) {
            rotRef.current.y += rotRef.current.vy + liveEnergy * 0.006;
            rotRef.current.x += rotRef.current.vx;
            rotRef.current.vy = lerp(rotRef.current.vy, 0.0042, 0.03);
            rotRef.current.vx = lerp(rotRef.current.vx, 0.0008, 0.03);
          }

          const rx = rotRef.current.x + hoverRef.current.y * 0.25;
          const ry = rotRef.current.y + hoverRef.current.x * 0.25;

          g.clearRect(0, 0, cw, ch);

          // 1. Volumetric outer aura bloom
          const auraR = baseR * (1.42 + liveEnergy * 0.28);
          const aura = g.createRadialGradient(cx, cy, baseR * 0.15, cx, cy, auraR);
          aura.addColorStop(0, rgbStr(cp.core, 0.34 + liveEnergy * 0.18));
          aura.addColorStop(0.45, rgbStr(cp.mid, 0.18 + liveEnergy * 0.1));
          aura.addColorStop(0.8, rgbStr(cp.accent, 0.05));
          aura.addColorStop(1, "rgba(0,0,0,0)");
          g.fillStyle = aura;
          g.beginPath();
          g.arc(cx, cy, auraR, 0, Math.PI * 2);
          g.fill();

          // 2. Three tilted 3D orbital acoustic rings (back half + front half)
          const ringConfigs = [
            { rMult: 1.24 + liveEnergy * 0.12, tiltX: 1.15, tiltY: 0.35 + t * 0.25, alpha: 0.32 },
            { rMult: 1.34 + liveEnergy * 0.16, tiltX: -0.95, tiltY: -0.5 - t * 0.2, alpha: 0.22 },
            { rMult: 1.12 + liveEnergy * 0.08, tiltX: 0.55, tiltY: 1.1 + t * 0.15, alpha: 0.26 },
          ];
          for (const rc of ringConfigs) {
            const steps = 64;
            g.beginPath();
            for (let i = 0; i <= steps; i++) {
              const a = (i / steps) * Math.PI * 2;
              const p0: Vec3 = {
                x: Math.cos(a) * rc.rMult,
                y: Math.sin(a) * rc.rMult,
                z: 0,
              };
              const pr = rotate3D(p0, rc.tiltX + rx * 0.45, rc.tiltY + ry * 0.45);
              const scale = focal / (focal - pr.z * baseR);
              const sx = cx + pr.x * baseR * scale;
              const sy = cy + pr.y * baseR * scale;
              if (i === 0) g.moveTo(sx, sy);
              else g.lineTo(sx, sy);
            }
            g.strokeStyle = rgbStr(cp.ring, rc.alpha + liveEnergy * 0.18);
            g.lineWidth = 1.1;
            g.stroke();
          }

          // 3. Inner plasma sphere core with specular highlight
          const coreR = baseR * (0.64 + liveEnergy * 0.14);
          const coreGrad = g.createRadialGradient(
            cx - coreR * 0.28,
            cy - coreR * 0.28,
            coreR * 0.08,
            cx,
            cy,
            coreR
          );
          coreGrad.addColorStop(0, "rgba(255, 255, 255, 0.82)");
          coreGrad.addColorStop(0.28, rgbStr(cp.accent, 0.62));
          coreGrad.addColorStop(0.68, rgbStr(cp.core, 0.42));
          coreGrad.addColorStop(1, "rgba(8, 12, 20, 0)");
          g.fillStyle = coreGrad;
          g.beginPath();
          g.arc(cx, cy, coreR, 0, Math.PI * 2);
          g.fill();

          // 4. Transform & project geodesic icosahedron vertices with audio-reactive harmonic displacement
          const projVerts = geometry.verts.map((v, idx) => {
            const wave =
              Math.sin(v.x * 3.4 + t * 3.2 + idx * 0.2) *
              Math.cos(v.y * 3.1 - t * 2.6) *
              (0.05 + liveEnergy * 0.24);
            const rMult = 0.94 + wave + liveEnergy * 0.12;
            const displaced: Vec3 = { x: v.x * rMult, y: v.y * rMult, z: v.z * rMult };
            const pr = rotate3D(displaced, rx, ry);
            const scale = focal / (focal - pr.z * baseR);
            return {
              sx: cx + pr.x * baseR * scale,
              sy: cy + pr.y * baseR * scale,
              z: pr.z,
              scale,
            };
          });

          // Draw wireframe edges sorted back-to-front
          const sortedEdges = geometry.edges
            .map(([a, b]) => ({
              a: projVerts[a],
              b: projVerts[b],
              avgZ: (projVerts[a].z + projVerts[b].z) * 0.5,
            }))
            .sort((e1, e2) => e1.avgZ - e2.avgZ);

          for (const e of sortedEdges) {
            const depthNorm = (e.avgZ + 1.2) / 2.4;
            const alpha = Math.max(0.07, Math.min(0.68, 0.1 + depthNorm * 0.44 + liveEnergy * 0.16));
            g.strokeStyle = depthNorm > 0.55 ? rgbStr(cp.mid, alpha) : rgbStr(cp.core, alpha * 0.85);
            g.lineWidth = 0.75 + depthNorm * 0.75;
            g.beginPath();
            g.moveTo(e.a.sx, e.a.sy);
            g.lineTo(e.b.sx, e.b.sy);
            g.stroke();
          }

          // 5. Transform & draw 220-point Fibonacci acoustic particle shell sorted by depth
          const projParticles = geometry.particles
            .map((p) => {
              const pulse =
                Math.sin(p.phase + t * (2.6 + liveEnergy * 3.5)) * (0.04 + liveEnergy * 0.22);
              const rMult = 1.03 + pulse + liveEnergy * 0.14;
              const pr = rotate3D({ x: p.x * rMult, y: p.y * rMult, z: p.z * rMult }, rx, ry);
              const scale = focal / (focal - pr.z * baseR);
              return {
                sx: cx + pr.x * baseR * scale,
                sy: cy + pr.y * baseR * scale,
                z: pr.z,
                size: p.size * scale,
              };
            })
            .sort((a, b) => a.z - b.z);

          for (const pt of projParticles) {
            const depthNorm = Math.max(0, Math.min(1, (pt.z + 1.2) / 2.4));
            const alpha = 0.16 + depthNorm * 0.78;
            const col = depthNorm > 0.65 ? cp.accent : depthNorm > 0.35 ? cp.mid : cp.core;
            g.fillStyle = rgbStr(col, alpha);
            g.beginPath();
            g.arc(pt.sx, pt.sy, Math.max(0.8, pt.size * (0.75 + depthNorm * 0.55)), 0, Math.PI * 2);
            g.fill();
          }
        }
      }

      if (!prefersReduced) {
        rafId = window.requestAnimationFrame(draw);
      }
    };

    draw(performance.now());
    return () => {
      running = false;
      if (rafId) window.cancelAnimationFrame(rafId);
    };
  }, [geometry, pipelineRunning]);

  function handlePointerDown(e: React.PointerEvent<HTMLCanvasElement>) {
    dragRef.current = { active: true, lastX: e.clientX, lastY: e.clientY };
    setIsDragging(true);
    e.currentTarget.setPointerCapture(e.pointerId);
  }

  function handlePointerMove(e: React.PointerEvent<HTMLCanvasElement>) {
    const rect = e.currentTarget.getBoundingClientRect();
    if (rect.width > 0 && rect.height > 0) {
      hoverRef.current = {
        x: ((e.clientX - rect.left) / rect.width - 0.5) * 2,
        y: ((e.clientY - rect.top) / rect.height - 0.5) * 2,
      };
    }
    if (dragRef.current.active) {
      const dx = e.clientX - dragRef.current.lastX;
      const dy = e.clientY - dragRef.current.lastY;
      dragRef.current.lastX = e.clientX;
      dragRef.current.lastY = e.clientY;
      rotRef.current.y += dx * 0.011;
      rotRef.current.x += dy * 0.011;
      rotRef.current.vy = dx * 0.0025;
      rotRef.current.vx = dy * 0.0025;
    }
  }

  function handlePointerUp(e: React.PointerEvent<HTMLCanvasElement>) {
    dragRef.current.active = false;
    setIsDragging(false);
    try {
      e.currentTarget.releasePointerCapture(e.pointerId);
    } catch {
      // ignore if not captured
    }
  }

  function handleMoodTrigger(mood: "angry" | "happy" | "neutral") {
    if (mood === "neutral") {
      document.querySelectorAll("audio").forEach((el) => {
        if (!el.paused) el.pause();
      });
      setAudioBusState({
        playing: false,
        energy: 0,
        mood: "neutral",
        label: "Studio Idle · Drag to Orbit 3D Core",
      });
      return;
    }
    triggerHeroEmotionClip(mood);
  }

  const s = benchmark?.summary;

  return (
    <TiltCard as="section" className="hero-3d-stage" maxTilt={3.2} aria-label="VaaniOps 3D Voice Core Studio Hero">
      <div className="hero-3d-grid">
        <div className="hero-3d-copy">
          <div className="hero-kicker">
            <span className="hero-kicker-dot" aria-hidden="true" />
            <span>SARVAM BETA TESTERS · LIVE 3D ACOUSTIC QA ENGINE</span>
          </div>
          <h2 className="hero-display-title">
            Closed-Loop Expressive <span className="hero-gradient-text">Indic Voice QA</span> Across 11 Languages
          </h2>
          <p className="hero-lead">
            Stress-testing <strong>Sarvam&apos;s latest TTS model</strong> end-to-end with{" "}
            <strong>Saaras v4</strong> round-trip verification, <strong>Sarvam 105B</strong>,{" "}
            <strong>Mayura</strong>, <strong>Document AI</strong>, and <strong>Prism</strong> — capturing
            reproducible edge cases with verified <code>request_id</code>s and playable WAV proof.
          </p>

          <div className="hero-kpi-row">
            <div className="hero-kpi">
              <div className="hero-kpi-val">{s ? s.total_clips : 66}</div>
              <div className="hero-kpi-lbl">Adversarial Clips</div>
            </div>
            <div className="hero-kpi">
              <div className="hero-kpi-val">{s ? s.languages_tested : 11}</div>
              <div className="hero-kpi-lbl">Indian Languages</div>
            </div>
            <div className="hero-kpi">
              <div className="hero-kpi-val hero-kpi-accent">{s ? (s.verified_edge_cases ?? s.fail) : 18}</div>
              <div className="hero-kpi-lbl">Verified Edge Cases</div>
            </div>
            <div className="hero-kpi">
              <div className="hero-kpi-val hero-kpi-green">6</div>
              <div className="hero-kpi-lbl">Live Sarvam APIs</div>
            </div>
          </div>

          <div className="hero-mood-controls" aria-label="Interactive 3D Voice Core Emotion Triggers">
            <span className="hero-mood-label">Test 3D Acoustic Core:</span>
            <button
              type="button"
              className={`mood-pill mood-angry ${effectiveMood === "angry" ? "active" : ""}`}
              onClick={() => handleMoodTrigger("angry")}
            >
              ▶ &lt;angry&gt; Frustrated
            </button>
            <button
              type="button"
              className={`mood-pill mood-happy ${effectiveMood === "happy" ? "active" : ""}`}
              onClick={() => handleMoodTrigger("happy")}
            >
              ▶ &lt;happy&gt; Relieved
            </button>
            <button
              type="button"
              className={`mood-pill mood-neutral ${effectiveMood === "neutral" ? "active" : ""}`}
              onClick={() => handleMoodTrigger("neutral")}
            >
              ◌ Studio Idle
            </button>
          </div>
        </div>

        <div className="hero-3d-orb-col">
          <div className={`orb-stage-shell mood-${effectiveMood}`}>
            <canvas
              ref={canvasRef}
              className={`orb-3d-canvas ${isDragging ? "dragging" : ""}`}
              aria-label="Interactive 3D audio-reactive voice orb — drag to rotate"
              onPointerDown={handlePointerDown}
              onPointerMove={handlePointerMove}
              onPointerUp={handlePointerUp}
              onPointerLeave={() => {
                hoverRef.current = { x: 0, y: 0 };
              }}
            />
            <div className="orb-hud-badge">
              <span className={`orb-hud-dot mood-${effectiveMood}`} aria-hidden="true" />
              <span className="orb-hud-text">
                {pipelineRunning
                  ? "6-Product Pipeline Running…"
                  : busSnap.playing
                  ? `Live Audio Reactive · ${busSnap.label}`
                  : "Interactive 3D Core · Drag to Orbit"}
              </span>
            </div>
          </div>
        </div>
      </div>
    </TiltCard>
  );
}
