export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  version: string;
  time: string;
  db: { ok: boolean; traces: number };
  env: Record<string, "present" | "missing">;
  credits: {
    budget_total: number;
    estimated_used: number;
    remaining_estimated: number;
    today_used_estimated: number;
    today_remaining_estimated: number;
    reconciled_balance: number | null;
  };
  modes: Record<string, string>;
  recorded_presets: number;
}

export interface Preset {
  preset_id: string;
  mode: "empathcall" | "dubforge" | "caretone";
  title: string;
  language: string;
  voice: string;
  initial_emotion?: string;
  document_text: string;
  scenario: string;
  suggested_agent_replies?: string[];
  has_recorded_run: boolean;
  recorded_run_id: string | null;
}

export interface PresetsResponse {
  languages: { code: string; name: string }[];
  voices: { id: string; label: string; language?: string }[];
  tags: { emotion: string[]; sound: string[] };
  presets: Preset[];
}

export interface CheckResult {
  name: string;
  pass: boolean;
  evidence: Record<string, unknown>;
}

export interface ProbeTrace {
  probe_id: string;
  run_id: string;
  mode: string;
  timestamp: string;
  language: string;
  voice: string;
  tts_model_label: string;
  input_text: string;
  reference_text: string;
  tags: string[];
  tts_request_id: string | null;
  tts_warnings: string[];
  tts_latency_ms: number;
  audio_ref: string;
  audio_mime: string;
  audio_duration_ms: number;
  stt_request_id: string | null;
  stt_mode: string;
  stt_latency_ms: number;
  transcript: string;
  normalized_ref: string;
  normalized_hyp: string;
  wer: number;
  cer: number;
  checks: CheckResult[];
  judge: {
    used: boolean;
    model: string;
    verdict: string;
    critique: string;
    latency_ms: number;
    needs_human_review: boolean;
  };
  source: "live" | "cached" | "recorded";
  estimated_credits: number;
  failure_taxonomy: string[];
  severity: string;
}

export interface EmpathCallTurnResponse {
  run_id: string;
  source: "live" | "cached" | "recorded";
  language: string;
  customer: {
    line: string;
    line_with_tags: string;
    emotion_state: string;
    emotion_transition: { from: string; to: string };
    sop_refs: string[];
    llm_request_id?: string | null;
  };
  agent_assessment: {
    agent_reply_text: string;
    empathy: { p_yes: number; verdict: string };
    policy_compliance: { p_yes: number; verdict: string };
    needs_human_review: boolean;
    critique: string;
  } | null;
  probe: ProbeTrace;
  stage_latency_ms: {
    llm_105b: number;
    mayura: number;
    tts: number;
    stt: number;
    prism: number;
    total: number;
  };
  estimated_credits: number;
  credits_remaining_estimated: number;
}

export interface DubForgeLangResult {
  language: string;
  voice: string;
  translated_script: string;
  translate_request_id: string | null;
  translate_latency_ms: number;
  translate_source: string;
  probe: ProbeTrace;
  qa: {
    placeholder_survived: CheckResult;
    brand_name_preserved: CheckResult;
    sku_preserved: CheckResult;
    inr_price_preserved: CheckResult;
    spoken_tag_leak: CheckResult;
  };
  export_ready: boolean;
}

export interface DubForgeResponse {
  run_id: string;
  source: "live" | "cached" | "recorded";
  adapted_script: string;
  protected_terms: { brands: string[]; skus: string[]; inr_prices: string[] };
  results: DubForgeLangResult[];
  stage_latency_ms: { llm_105b: number; mayura: number; tts: number; stt: number; prism: number; total: number };
  estimated_credits: number;
  credits_remaining_estimated: number;
}

export interface DocumentIngestResponse {
  document_id: string;
  mode: string;
  pages: number;
  text: string;
  truncated: boolean;
  detected_entities: { brands: string[]; skus: string[]; inr_prices: string[] };
  job_id: string | null;
  stage_latency_ms: { document_ai: number };
  source: string;
  estimated_credits: number;
}

export interface PrismGrounding {
  model: string;
  request_id: string | null;
  p_yes: number;
  grounded_p_yes: number;
  no_invented_dosage_p_yes: number;
  verdict: string;
  needs_human_review: boolean;
  critique: string;
  latency_ms: number;
  span_check_pass?: boolean;
}

export interface CareToneBriefResponse {
  run_id: string;
  source: "live" | "cached" | "recorded";
  language: string;
  voice: string;
  briefing: string;
  briefing_with_tags: string;
  red_flags: string[];
  source_spans: string[];
  span_check: CheckResult;
  grounding: PrismGrounding;
  disclaimer: string;
  llm_request_id: string | null;
  probe: ProbeTrace;
  stage_latency_ms: { llm_105b: number; mayura: number; tts: number; stt: number; prism: number; total: number };
  estimated_credits: number;
  credits_remaining_estimated: number;
}

export interface CareToneQaResponse {
  run_id: string;
  source: "live" | "cached" | "recorded";
  question_text: string;
  answer: string;
  answer_language: string;
  in_document: boolean;
  source_spans: string[];
  grounding: PrismGrounding;
  disclaimer: string;
  llm_request_id: string | null;
  probe: ProbeTrace | null;
  stage_latency_ms: { llm_105b: number; prism: number; tts: number; stt: number; total: number };
  estimated_credits: number;
  credits_remaining_estimated: number;
}

export interface TraceListItem {
  probe_id: string;
  run_id: string;
  mode: string;
  timestamp: string;
  language: string;
  voice: string;
  source: "live" | "cached" | "recorded";
  tts_request_id: string | null;
  stt_request_id: string | null;
  tts_latency_ms: number;
  stt_latency_ms: number;
  warnings_count: number;
  tts_warnings: string[];
  wer: number;
  cer: number;
  failed_checks: string[];
  severity: string;
  audio_ref: string | null;
  needs_human_review: boolean;
  human_label?: HumanLabel;
  human_notes?: string | null;
}

export type HumanLabel = "Unlabeled" | "Pass" | "Tag Ignored" | "Mispronounced" | "Artifact";

export interface BenchmarkHeroClip {
  id: string;
  label: string;
  emotion: string;
  language: string;
  speaker: string;
  text: string;
  audio_file: string;
  audio_url: string;
  status: string;
  tts_request_id?: string | null;
  tts_latency_ms?: number;
  duration_ms?: number;
}

export interface BenchmarkLanguageStat {
  language: string;
  name: string;
  speaker: string;
  total: number;
  pass: number;
  warn: number;
  fail: number;
  avg_tts_latency_ms: number;
  avg_wer: number | null;
}

export interface BenchmarkCategoryStat {
  category: string;
  label: string;
  total: number;
  pass: number;
  warn: number;
  fail: number;
}

export interface BenchmarkCase {
  case_id: string;
  language: string;
  language_name: string;
  category: string;
  category_label: string;
  speaker: string;
  input_text: string;
  reference_text: string;
  tts_status: string;
  tts_request_id: string | null;
  tts_latency_ms: number;
  tts_warnings: string[];
  stt_request_id: string | null;
  stt_latency_ms: number;
  transcript: string;
  wer: number | null;
  cer: number | null;
  verdict: "pass" | "warn" | "fail";
  issues: string[];
  audio_url: string | null;
  human_label: HumanLabel;
  human_notes?: string | null;
}

export interface BenchmarkResponse {
  benchmark_id: string;
  model_label: string;
  stt_model_label: string;
  started_at: string;
  completed_at: string;
  summary: {
    total_clips: number;
    hero_clips: number;
    languages_tested: number;
    categories_tested: number;
    pass: number;
    warn: number;
    fail: number;
    saved_audio_clips: number;
    estimated_credits_used: number;
    verified_edge_cases?: number;
    human_labeled_count?: number;
    by_human_label?: Record<string, number>;
  };
  speaker_compatibility_finding?: {
    language: string;
    rejected_speaker: string;
    http_status: number;
    request_id: string | null;
    summary: string;
  };
  hero_emotion_shift: BenchmarkHeroClip[];
  by_language: BenchmarkLanguageStat[];
  by_category: BenchmarkCategoryStat[];
  cases: BenchmarkCase[];
}


export interface TracesResponse {
  items: TraceListItem[];
  next_cursor: string | null;
  summary: {
    probes: number;
    failed: number;
    by_taxonomy: Record<string, number>;
  };
}

export interface ExportReportResponse {
  report_id: string;
  generated_at: string;
  format: string;
  finding_count: number;
  markdown?: string;
  json?: unknown;
}

export interface ApiErrorShape {
  error_code: string;
  message: string;
  request_id?: string | null;
  retryable: boolean;
}

export class ApiClientError extends Error {
  status: number;
  payload: ApiErrorShape;
  constructor(status: number, payload: ApiErrorShape) {
    super(payload.message || "Request failed");
    this.status = status;
    this.payload = payload;
  }
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    credentials: "same-origin",
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });
  const data = await res.json().catch(() => ({
    error_code: "INTERNAL",
    message: `HTTP ${res.status} error`,
    retryable: res.status >= 500,
  }));
  if (!res.ok) {
    throw new ApiClientError(res.status, data as ApiErrorShape);
  }
  return data as T;
}

export const api = {
  getHealth: () => requestJson<HealthResponse>("/health"),
  getPresets: () => requestJson<PresetsResponse>("/api/presets"),
  getRecordedPreset: <T,>(presetId: string) => requestJson<T>(`/api/presets/${presetId}/recorded`),
  runEmpathCallTurn: (body: {
    preset_id: string | null;
    scenario?: string | null;
    language: string;
    voice: string;
    history: { role: "customer" | "agent"; text: string }[];
    agent_reply?: { text: string } | null;
    emotion_state: string;
    bypass_cache?: boolean;
  }) =>
    requestJson<EmpathCallTurnResponse>("/api/empathcall/turn", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getTraces: (limit = 25) => requestJson<TracesResponse>(`/api/traces?limit=${limit}`),
  getBenchmark: () => requestJson<BenchmarkResponse>("/api/benchmark"),
  labelTrace: (probeId: string, label: HumanLabel, notes?: string) =>
    requestJson<{ probe_id: string; human_label: HumanLabel; updated_at: string }>(`/api/traces/${probeId}/label`, {
      method: "POST",
      body: JSON.stringify({ label, notes: notes || null }),
    }),
  labelBenchmarkCase: (caseId: string, label: HumanLabel, notes?: string) =>
    requestJson<{ case_id: string; human_label: HumanLabel; updated_at: string }>(`/api/benchmark/${caseId}/label`, {
      method: "POST",
      body: JSON.stringify({ label, notes: notes || null }),
    }),
  exportReport: (format: "markdown" | "json" | "both", includePassed = true) =>
    requestJson<ExportReportResponse>("/api/reports/export", {
      method: "POST",
      body: JSON.stringify({ format, include_passed: includePassed }),
    }),
  runDubForge: (body: {
    preset_id: string | null;
    document_id?: string | null;
    script?: string | null;
    source_language: string;
    target_languages: string[];
    direction_tags: string[];
    protected_terms: { brands: string[]; skus: string[]; inr_prices: string[] };
    stt_mode: "codemix" | "verbatim";
  }) =>
    requestJson<DubForgeResponse>("/api/dubforge/dub", {
      method: "POST",
      body: JSON.stringify({ ...body, estimate_only: false }),
    }),
  estimateDubForge: (targetLanguages: string[]) =>
    requestJson<{
      status: string;
      estimate: {
        llm_calls: number;
        translate_calls: number;
        tts_calls: number;
        stt_calls: number;
        estimated_credits: number;
        allowed: boolean;
      };
      note: string;
    }>("/api/dubforge/dub", {
      method: "POST",
      body: JSON.stringify({ target_languages: targetLanguages, estimate_only: true }),
    }),
  ingestDocument: async (opts: { mode: "empathcall" | "dubforge" | "caretone"; language: string; file?: File; text?: string }): Promise<DocumentIngestResponse> => {
    const fd = new FormData();
    fd.append("mode", opts.mode);
    fd.append("language", opts.language);
    if (opts.file) fd.append("file", opts.file);
    if (opts.text) fd.append("text", opts.text);
    const res = await fetch("/api/documents/ingest", {
      method: "POST",
      credentials: "same-origin",
      body: fd,
    });
    const data = await res.json();
    if (!res.ok) throw new ApiClientError(res.status, data as ApiErrorShape);
    return data as DocumentIngestResponse;
  },
  runCareToneBrief: (body: {
    preset_id: string | null;
    document_id?: string | null;
    document_text?: string | null;
    language: string;
  }) =>
    requestJson<CareToneBriefResponse>("/api/caretone/brief", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  runCareToneQa: (body: {
    preset_id: string | null;
    document_id?: string | null;
    document_text?: string | null;
    language: string;
    question_text: string;
    speak_answer?: boolean;
  }) =>
    requestJson<CareToneQaResponse>("/api/caretone/qa", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  transcribeAudio: async (file: File, language: string): Promise<{ transcript: string; stt_request_id: string; stt_latency_ms: number }> => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("language", language);
    fd.append("purpose", "empathcall_agent");
    const res = await fetch("/api/audio/transcribe", {
      method: "POST",
      credentials: "same-origin",
      body: fd,
    });
    const data = await res.json();
    if (!res.ok) {
      throw new ApiClientError(res.status, data as ApiErrorShape);
    }
    return data;
  },
};
