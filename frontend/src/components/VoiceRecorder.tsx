import { useRef, useState } from "react";
import { api, ApiClientError } from "../api";

interface Props {
  language: string;
  disabled?: boolean;
  onTranscript: (text: string) => void;
  onError: (msg: string) => void;
}

export function VoiceRecorder({ language, disabled, onTranscript, onError }: Props) {
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  async function toggleMic() {
    if (recording) {
      mediaRecorderRef.current?.stop();
      setRecording(false);
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      onError("Browser microphone API is unavailable here. Please use audio file upload or type your reply.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mimeType = MediaRecorder.isTypeSupported("audio/webm") ? "audio/webm" : "";
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        const ext = (recorder.mimeType || "audio/webm").includes("ogg") ? "ogg" : "webm";
        const file = new File([blob], `mic-recording.${ext}`, { type: blob.type });
        setTranscribing(true);
        try {
          const res = await api.transcribeAudio(file, language);
          onTranscript(res.transcript);
        } catch (err) {
          onError(err instanceof ApiClientError ? err.payload.message : "Saaras voice transcription failed.");
        } finally {
          setTranscribing(false);
        }
      };
      mediaRecorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch {
      onError("Microphone permission denied or no mic found. You can still upload an audio file or type text.");
    }
  }

  async function handleFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setTranscribing(true);
    try {
      const res = await api.transcribeAudio(file, language);
      onTranscript(res.transcript);
    } catch (err) {
      onError(err instanceof ApiClientError ? err.payload.message : "Audio file transcription failed.");
    } finally {
      setTranscribing(false);
      e.target.value = "";
    }
  }

  return (
    <div className="row">
      <button
        type="button"
        className={`btn ${recording ? "" : "btn-secondary"}`}
        style={{ fontSize: "0.82rem", padding: "6px 12px" }}
        disabled={disabled || transcribing}
        onClick={toggleMic}
      >
        {transcribing ? "Transcribing (Saaras)..." : recording ? "Stop Mic Recording" : "Record Voice (Mic)"}
      </button>
      <label style={{ margin: 0, cursor: "pointer" }}>
        <span className="pill">Upload Audio Clip</span>
        <input
          type="file"
          accept="audio/*"
          style={{ display: "none" }}
          disabled={disabled || recording || transcribing}
          onChange={handleFile}
        />
      </label>
    </div>
  );
}
