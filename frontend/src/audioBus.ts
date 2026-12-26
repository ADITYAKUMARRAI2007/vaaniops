export type VoiceMood = "neutral" | "angry" | "happy" | "thinking";

export interface AudioBusSnapshot {
  playing: boolean;
  energy: number; // 0..1 normalized live amplitude
  mood: VoiceMood;
  label: string;
}

type Listener = (snap: AudioBusSnapshot) => void;

const state: AudioBusSnapshot = {
  playing: false,
  energy: 0,
  mood: "neutral",
  label: "Studio Idle · Drag to Orbit 3D Core",
};

const listeners = new Set<Listener>();

function notify() {
  for (const fn of listeners) {
    fn(state);
  }
}

export function getAudioBusSnapshot(): AudioBusSnapshot {
  return state;
}

export function subscribeAudioBus(fn: Listener): () => void {
  listeners.add(fn);
  fn(state);
  return () => {
    listeners.delete(fn);
  };
}

export function setAudioBusState(patch: Partial<AudioBusSnapshot>) {
  Object.assign(state, patch);
  notify();
}

export function setAudioBusEnergy(energy: number) {
  state.energy = Math.max(0, Math.min(1, energy));
  // High-frequency canvas loop reads state.energy directly via getAudioBusSnapshot()
}

export function triggerHeroEmotionClip(emotion: "angry" | "happy" | "neutral") {
  window.dispatchEvent(new CustomEvent("vaaniops:trigger-hero-clip", { detail: { emotion } }));
}
