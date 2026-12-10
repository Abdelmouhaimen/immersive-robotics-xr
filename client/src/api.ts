// Typed access to the host API (host/irsp/server/app.py).
export interface SceneMeta {
  bodies: string[]; trunk_body: number; attribution: string; blob_bytes: number; rest_xpos: number[][]; rest_xquat_wxyz: number[][];
  geoms: { body: number; type: number; pos: number[]; quat_wxyz: number[]; size: number[]; rgba: number[]; floor: boolean; mesh?: number }[];
  meshes: { id: number; name: string; vert_offset: number; vert_count: number; face_offset: number; face_count: number }[];
}
export interface Outcome {
  status: string; fell: boolean; knockdowns: number; got_up: boolean; time_down_s: number; upright_at_end: boolean;
  max_tilt_rad: number; robustness_score?: number; fall_sim_time_s?: number; get_up_time_s?: number; recovery_time_s?: number; velocity_tracking_rmse_mps?: number;
}
export interface RunSummary { run_id: string; seed: number; policy_id: string; outcome: Outcome; replay_verified: string }
export interface Group {
  scenario_id: string; policy_id: string; disturbance_kind: string; n_trials: number; n_falls: number; fall_rate: number;
  fall_rate_ci: { low: number; high: number }; n_upright_at_end: number; upright_at_end_rate: number; upright_at_end_ci: { low: number; high: number };
  get_up_time_s: { n: number; median: number }; max_tilt_rad: { median: number }; worst_run_id: string;
}
export interface Report { title: string; groups: Group[]; caveats: string[]; proof_level: string; evidence_labels: string[]; excluded_runs?: { run_id: string; reason: string }[] }
export interface Job { job_id: string; kind: string; phase: string; result?: any; status: string; total: number; done: number; verified: number; elapsed_s: number; runs: RunSummary[]; report?: Report; error?: string; title: string; spec: any }
export interface RunData {
  manifest: any; journal: any[]; scenario: any; replay_check: { verdict: string; checked_at?: string };
  trace: { frames: number; n_bodies: number; dt_s: number; t: string; body_xpos: string; body_xquat_wxyz: string; status: number[]; force_world_n: string;
           objects?: { object_id: string; body_index: number; shape: string; size_m: number[]; rgba?: number[] | null }[] };
}
export interface Rejection { status: "rejected"; messages: { path: string; message: string; limit?: number; value?: number; code: string }[] }

export function decodeF32(b64: string): Float32Array {
  const bin = atob(b64);
  const buf = new ArrayBuffer(bin.length);
  const u8 = new Uint8Array(buf);
  for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
  return new Float32Array(buf);
}

async function j<T>(r: Response): Promise<T> {
  const body = await r.json();
  if (!r.ok && r.status !== 422) throw new Error(body?.detail ?? r.statusText);
  return body as T;
}
export const api = {
  health: () => fetch("/api/health").then((r) => j<any>(r)),
  robot: (id = "microduck") => fetch(`/api/robot?robot=${id}`).then((r) => j<any>(r)),
  robots: () => fetch("/api/robots").then((r) => j<any>(r)),
  scene: (id = "microduck") => fetch(`/api/robot/scene.json?robot=${id}`).then((r) => j<SceneMeta>(r)),
  meshes: (id = "microduck") => fetch(`/api/robot/meshes.bin?robot=${id}`).then((r) => r.arrayBuffer()),
  scenarios: () => fetch("/api/scenarios").then((r) => j<any[]>(r)),
  validate: (spec: any) => fetch("/api/scenario/validate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ spec }) }).then((r) => j<any>(r)),
  submit: (spec: any, seeds: number) => fetch("/api/jobs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ spec, seeds }) }).then((r) => j<Job | Rejection>(r)),
  job: (id: string) => fetch(`/api/jobs/${id}`).then((r) => j<Job>(r)),
  run: (id: string) => fetch(`/api/runs/${id}`).then((r) => j<RunData>(r)),
  ledger: () => fetch("/api/ledger").then((r) => j<any>(r)),
  compare: (spec: any, baseline: string, candidate: string, seeds: number) => fetch("/api/compare", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ spec, baseline, candidate, seeds }) }).then((r) => j<any>(r)),
  margin: (spec: any, pointer: string, values: number[], seeds: number) => fetch("/api/margin", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ spec, pointer, values, seeds }) }).then((r) => j<any>(r)),
  author: (text: string, current: any, robot = "microduck") => fetch("/api/author", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text, current, robot }) }).then((r) => j<any>(r)),
};
