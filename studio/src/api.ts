// Cliente tipado da Genesis Studio API (api/server.py).

export type NoteTuple = [pitch: number, start: number, duration: number, velocity: number];

export interface Track {
  name: string;
  role: string;
  program: number;
  is_drum: boolean;
  notes: NoteTuple[];
}

export interface Section {
  name: string;
  start_bar: number;
  bars: number;
  tension: number;
}

export interface KeyRegion {
  start_bar: number;
  bars: number;
  tonic: number;
  scale: string;
  key_name: string;
  modulation: string | null;
}

export interface Chord {
  start: number;
  duration: number;
  symbol: string;
  function: string | null;
}

export interface GmrView {
  id: string;
  title: string;
  key: string;
  scale: string;
  bpm: number;
  time_signature: [number, number];
  beats: number;
  sections: Section[];
  key_regions: KeyRegion[];
  chords: Chord[];
  progression: string[];
  tracks: Track[];
}

export interface Evaluation {
  id: number;
  overall: number;
  decision: string;
  comment: string | null;
  tags: string[];
  evaluator: string;
  created_at: string;
  [criterion: string]: unknown;
}

export interface CompositionSummary {
  id: string;
  title: string;
  key_name: string;
  scale: string;
  bpm: number;
  bars: number;
  seed: number;
  updated_at: string;
  constraint_satisfaction: number | null;
  n_evals: number;
  mean_overall: number | null;
}

export interface CriticScore {
  passes_constraints: boolean;
  constraint_satisfaction: number;
  objective: number;
  components: Record<string, number>;
  failed_constraints: string[];
}

export interface CompositionDetail {
  record: Record<string, unknown> & { id: string; title: string; duration_s: number; seed: number };
  origin: { source: string; verified: boolean };
  gmr: GmrView;
  critic: CriticScore;
  evaluations: Evaluation[];
}

export interface Resources {
  harmony_models: string[];
  rhythm_models: string[];
  notes: string[];
  memory: Record<string, number>;
  criteria: string[];
  decisions: string[];
  ensembles: { key: string; label: string; instruments: string[] }[];
}

export interface Experiment {
  id: number;
  name: string;
  created_at: string;
  hypothesis: string | null;
  conclusion: string | null;
}

export interface ComposeRequest {
  prompt?: string;
  key?: string;
  scale?: string;
  bpm?: number;
  seed?: number;
  harmony_model?: string;
  rhythm_model?: string;
  brain?: boolean;
  candidates?: number;
  rounds?: number;
  repair?: boolean;
  ensemble?: string | null;
}

export interface ComposeResponse {
  id: string;
  seconds: number;
  request: { text: string; recognized: Record<string, unknown>; unsupported: string[] } | null;
  brain: Record<string, unknown> | null;
}

export interface ABPair {
  index: number;
  key: string;
  scale: string;
  bpm: number;
  rated: boolean;
  // só após o encerramento da sessão:
  A?: string;
  B?: string;
  A_level?: string;
  B_level?: string;
  preference?: "A" | "B" | "none";
  overall?: { A: number; B: number };
}

export interface ABResults {
  n_pairs: number;
  levels: [string, string];
  mean_overall: Record<string, number | null>;
  preference: Record<string, number>;
  preference_sign_test_p: number | null;
  overall_diff: { mean: number | null; positive: number; negative: number; zero: number; sign_test_p: number | null };
  conclusion: string;
}

export interface ABSession {
  id: string;
  factor: string;
  status: "open" | "closed";
  created_at: string;
  n_pairs: number;
  n_rated: number;
  pairs: ABPair[];
  results: ABResults | null;
}

export type ABFactors = Record<string, { levels: [string, string]; available: boolean }>;

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!r.ok) {
    let detail = r.statusText;
    try {
      const body = await r.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* corpo não-JSON */
    }
    throw new Error(`${r.status}: ${detail}`);
  }
  return r.json() as Promise<T>;
}

export const api = {
  resources: () => call<Resources>("/api/resources"),
  compositions: () => call<CompositionSummary[]>("/api/compositions"),
  composition: (id: string) => call<CompositionDetail>(`/api/compositions/${id}`),
  audioUrl: (id: string) => `/api/compositions/${id}/audio`,
  compose: (req: ComposeRequest) =>
    call<ComposeResponse>("/api/compose", { method: "POST", body: JSON.stringify(req) }),
  rate: (id: string, body: Record<string, unknown>) =>
    call<{ id: number; evaluations: Evaluation[] }>(`/api/compositions/${id}/evaluations`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  experiments: () => call<Experiment[]>("/api/experiments"),
  abFactors: () => call<ABFactors>("/api/ab/factors"),
  abSessions: () => call<ABSession[]>("/api/ab/sessions"),
  abSession: (id: string) => call<ABSession>(`/api/ab/sessions/${id}`),
  abCreate: (body: { factor: string; n_pairs: number; seed: number; bpm?: number }) =>
    call<ABSession>("/api/ab/sessions", { method: "POST", body: JSON.stringify(body) }),
  abAudioUrl: (id: string, index: number, side: "A" | "B") =>
    `/api/ab/sessions/${id}/pairs/${index}/${side}/audio`,
  abRate: (id: string, index: number, body: Record<string, unknown>) =>
    call<ABSession>(`/api/ab/sessions/${id}/pairs/${index}`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  preferences: () => call<Record<string, unknown>>("/api/preferences"),
};
