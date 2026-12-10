import "./style.css";
import { api, type Job, type RunData, type RunSummary } from "./api";
import { onWorkspace, renderModeResult, retrain, setupModes } from "./modes";
import { initSandbox } from "./sandbox";
import { HeadsetBench, savedSpots, type LinkStats } from "./xr";
import { attachEmulatorControls, installEmulator } from "./emulator";
import { initProtocol } from "./protocol";
import { showAbout } from "./about";
import { ICON, esc, initSeg, notice, setSeg } from "./ui";
import { STATUS, Viewer } from "./viewer";
import { startObserver } from "./observer";

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const params = new URLSearchParams(location.search);
const viewer = new Viewer($("viewport"));
let spec: any = null;
let currentJob: Job | null = null;
let currentRun: RunData | null = null;
let selectedSeed: number | null = null;
let robotInfo: any = null;
let currentRobot = "microduck";
const robotCache = new Map<string, { info: any; meta: any; blob: ArrayBuffer }>();
/** Make `rid` the robot drawn and offered (M-21). Loads its model once; later switches are instant. */
async function ensureRobot(rid: string) {
  if (!rid) rid = "microduck";
  let c = robotCache.get(rid);
  if (!c) {
    const [info, meta, blob] = await Promise.all([api.robot(rid), api.scene(rid), api.meshes(rid)]);
    c = { info, meta, blob };
    robotCache.set(rid, c);
  }
  robotInfo = c.info;
  if (viewer.robotId !== rid || currentRobot !== rid) {
    currentRobot = rid;
    viewer.loadRobot(c.meta, c.blob);
    $("attribution").textContent = c.meta.attribution; $("attribution").title = c.meta.attribution;
    sandbox?.setPolicies(c.info.policies);
  }
  ($("robot-pick") as HTMLSelectElement).value = rid;
}
function defaultSpecFor(info: any) {
  const rid = info.robot_model_id, slow = rid === "microduck";
  return { schema_version: "1.0.0", scenario_id: `${rid.replace(/_/g, "-")}-side-push`, title: `${info.display_name.split(",")[0]}: push from the right`,
    generated_by: { author_kind: "human", author_id: "web-lab", created_at: new Date().toISOString().slice(0, 19) + "Z" },
    robot: { robot_model_id: rid, policy_id: info.default_policy, task: "walk", command: { forward_mps: slow ? 0.2 : 0.5, lateral_mps: 0, yaw_rate_radps: 0 } },
    environment: { ground: { friction_mu: 1.0 } },
    perturbations: [{ id: "push", type: "force_pulse", label: "push from the right", body: info.trunk, direction: [0, 1, 0], direction_frame: "robot_heading",
                      magnitude_n: Math.round(info.bounds_profile.max_external_force_n * 0.3), start_s: 3.0, duration_s: 0.2 }],
    duration_s: 8, randomization: { initial_yaw_rad_range: [-3.1416, 3.1416], perturbation_start_jitter_s: 0.5 }, outcome: { stop_on_fall: false } };
}
let sandbox: ReturnType<typeof initSandbox> | null = null;
let workspace = "test";

// ---------------------------------------------------------------- helpers
const pct = (x: number) => `${Math.round(x * 100)}%`;
const fmt = (x: number, d = 2) => (x === undefined || x === null ? "—" : Math.abs(x) >= 100 ? x.toFixed(0) : x.toFixed(d));
const deg = (rad: number) => `${Math.round((rad * 180) / Math.PI)}°`;
const outcomeClass = (o: RunSummary["outcome"]) => (!o.fell ? 0 : o.upright_at_end ? 1 : 2);
const LABEL: Record<string, string> = {
  force_pulse: "Push", force_profile: "Captured push", friction_change: "Floor friction change", payload: "Payload", gravity_change: "Gravity change",
  command_change: "Command change", sensor_noise: "Sensor noise", actuator_scale: "Motor strength", action_delay: "Control latency",
  ice_patch: "Icy patch", joint_friction: "Joint friction", imu_bias: "Orientation (IMU) bias", encoder_offset: "Encoder offset",
};
const UNIT: Record<string, string> = {
  magnitude_n: "N", duration_s: "s", start_s: "s", mass_kg: "kg", friction_mu: "μ", std: "σ", strength_scale: "×",
  delay_control_steps: "×20 ms", end_s: "s", scale: "×", roll_rad: "rad", pitch_rad: "rad", offset_rad: "rad",
};
const CLAIM: Record<string, string> = {
  none: "No difference can be claimed from these seeds.",
  differs_descriptively: "The policies differ on these seeds, but not enough to claim one is better (exact test not significant).",
  candidate_better_on_this_suite: "B was knocked down significantly less often than A on this scenario (exact paired test).",
  candidate_worse_on_this_suite: "B was knocked down significantly more often than A on this scenario (exact paired test).",
};
function direction(p: any): string {
  const [x, y] = p.direction;
  if (p.direction_frame === "robot_heading") {
    if (Math.abs(y) >= Math.abs(x)) return y > 0 ? "from its right → pushes it left" : "from its left → pushes it right";
    return x > 0 ? "from behind → pushes it forward" : "from the front → pushes it back";
  }
  return `world [${p.direction.map((v: number) => fmt(v, 1)).join(", ")}]`;
}
function shortDesc(s: any): string {
  const parts = (s.perturbations ?? []).map((p: any) => p.type === "force_pulse" ? `${fmt(p.magnitude_n, 1)} N push` : p.type === "force_profile" ? "captured push" : (LABEL[p.type] ?? p.type).toLowerCase());
  const mu = s.environment?.ground?.friction_mu;
  if (mu !== undefined && mu < 0.9) parts.push(`floor μ ${mu}`);
  if (s.environment?.terrain) parts.push("terrain");
  return parts.length ? parts.join(" · ") : "no disturbance";
}
async function refreshLedger() {
  try {
    const l = await api.ledger();
    const u = l.usage, c = l.caps;
    $("ledger").textContent = `${(u.openai_tokens / 1000).toFixed(1)}k tok · ${Math.round(u.deepgram_audio_s)} s audio today`;
    $("ledger").title = `OpenAI ${u.openai_calls} calls, ${u.openai_tokens} tokens (cap ${c.openai_tokens}/day)\nDeepgram ${u.deepgram_calls} calls, ${u.deepgram_audio_s.toFixed(1)} s audio (cap ${c.deepgram_audio_s}), ${u.deepgram_tts_chars} chars spoken (cap ${c.deepgram_tts_chars})\nCaps are set in .env`;
    $("ledger").className = `usage ${Object.values(l.over).some(Boolean) ? "warn" : ""}`;
  } catch { /* ledger is informative only */ }
}
function setResultsOpen(open: boolean) { $("app").classList.toggle("has-results", open); }
$("res-close").onclick = () => setResultsOpen(false);

// ---------------------------------------------------------------- workspaces
function setWorkspace(name: string) {
  if (name === workspace && document.querySelector(`.ws[data-ws="${name}"]`)?.classList.contains("on")) return;
  const prev = workspace; workspace = name;
  document.querySelectorAll<HTMLButtonElement>("#nav button").forEach((b) => b.classList.toggle("on", b.dataset.ws === name));
  document.querySelectorAll<HTMLElement>(".ws").forEach((w) => w.classList.toggle("on", w.dataset.ws === name));
  document.body.classList.toggle("ws-live", name === "live");
  if (name === "live") { if (bench?.mode === "replay" && bench.session) bench.exit(); setResultsOpen(false); sandbox?.enter(); }
  else if (prev === "live") { bench?.exit(); sandbox?.exit(); if (currentRun) { viewer.loadRun(currentRun); setReplayBadge(currentRun.replay_check?.verdict ?? "not_checked"); } }
  onWorkspace(name);
  if (name === "protocol") protocolUi?.refresh();
}
let protocolUi: ReturnType<typeof initProtocol> | null = null;
document.querySelectorAll<HTMLButtonElement>("#nav button").forEach((b) => (b.onclick = () => setWorkspace(b.dataset.ws!)));

// ---------------------------------------------------------------- review card (every number editable)
function numInput(get: () => number, set: (v: number) => void, step = 0.1): HTMLInputElement {
  const el = document.createElement("input");
  el.type = "number"; el.step = String(step); el.value = String(get());
  el.addEventListener("change", () => { const v = parseFloat(el.value); if (!Number.isNaN(v)) set(v); });
  return el;
}
function kv(parent: HTMLElement, label: string, input: HTMLElement | string, unit = "", assumed = false) {
  const k = document.createElement("div"); k.textContent = label;
  if (assumed) { k.className = "assumed"; k.title = "Assumed — not stated in your description"; }
  const v = document.createElement("div");
  if (typeof input === "string") v.innerHTML = `<span class="txt">${input}</span>`; else v.append(input);
  const u = document.createElement("span"); u.className = "u"; u.textContent = unit; v.append(u);
  parent.append(k, v);
}
function group(box: HTMLElement, kind: string, title: string, sub = ""): HTMLElement {
  const g = document.createElement("div"); g.className = "rv-group";
  g.innerHTML = `<div class="rv-gh"><i class="${kind}"></i>${esc(title)}${sub ? `<span class="sub">· ${esc(sub)}</span>` : ""}</div>`;
  const body = document.createElement("div"); body.className = "kv"; g.append(body); box.append(g);
  return body;
}
function numericFields(): { pointer: string; label: string; value: number }[] {
  const out: { pointer: string; label: string; value: number }[] = [];
  if (!spec) return out;
  out.push({ pointer: "/environment/ground/friction_mu", label: "Ground friction", value: spec.environment.ground.friction_mu });
  (spec.perturbations ?? []).forEach((p: any, i: number) => {
    for (const [k, v] of Object.entries(p)) if (typeof v === "number" && !["start_s", "sample_period_s"].includes(k))
      out.push({ pointer: `/perturbations/${i}/${k}`, label: `${LABEL[p.type] ?? p.type} · ${k.replace(/_(n|s|kg|mu|rad)$/, "").replace(/_/g, " ")}`, value: v as number });
  });
  return out;
}
function renderReview() {
  const box = $("review"); box.innerHTML = "";
  if (!spec) { box.innerHTML = `<div class="rv-head muted">No scenario yet.</div>`; return; }
  const assumed = new Set<string>((spec.assumed_defaults ?? []).map((a: any) => a.path));
  box.insertAdjacentHTML("beforeend", `<div class="rv-head"><div class="rv-title">${esc(spec.title)}</div>${spec.intent_text ? `<div class="rv-intent">“${esc(spec.intent_text)}”</div>` : ""}</div>`);
  const robot = group(box, "robot", "Robot", esc(robotInfo?.display_name ?? "Microduck (simulated)"));
  const sel = document.createElement("select");
  for (const p of robotInfo?.policies ?? ["velstand"]) { const o = document.createElement("option"); o.value = o.textContent = p; sel.append(o); }
  sel.value = spec.robot.policy_id ?? "velstand"; sel.title = robotInfo?.policy_notes?.[sel.value] ?? "";
  sel.onchange = () => { spec.robot.policy_id = sel.value; sel.title = robotInfo?.policy_notes?.[sel.value] ?? ""; fillCompare(); };
  kv(robot, "Policy (A)", sel);
  spec.robot.command ??= { forward_mps: 0, lateral_mps: 0, yaw_rate_radps: 0 };
  kv(robot, "Walk forward", numInput(() => spec.robot.command.forward_mps, (v) => (spec.robot.command.forward_mps = v), 0.05), "m/s", assumed.has("/robot/command/forward_mps"));
  kv(robot, "Run length", numInput(() => spec.duration_s, (v) => (spec.duration_s = v), 1), "s", assumed.has("/duration_s"));
  const env = group(box, "env", "Ground");
  kv(env, "Friction", numInput(() => spec.environment.ground.friction_mu, (v) => (spec.environment.ground.friction_mu = v), 0.05), "μ", assumed.has("/environment/ground/friction_mu"));
  if (spec.environment.ground.slope_pitch_rad) kv(env, "Slope (pitch)", numInput(() => spec.environment.ground.slope_pitch_rad, (v) => (spec.environment.ground.slope_pitch_rad = v), 0.02), "rad");
  if (spec.environment.gravity_mps2) kv(env, "Gravity", `<span class="mono">${spec.environment.gravity_mps2.map((g: number) => fmt(g)).join(", ")}</span>`, "m/s²");
  if (spec.environment.terrain) kv(env, "Route", spec.environment.terrain.segments.map((s: any) => esc(s.kind.replace(/_/g, " "))).join(" → "));
  if (spec.randomization?.ground_friction_mu_range) kv(env, "Friction per seed", `<span class="mono">${spec.randomization.ground_friction_mu_range.join("–")}</span>`, "μ", true);
  (spec.perturbations ?? []).forEach((p: any, i: number) => {
    const g = group(box, p.type === "force_pulse" || p.type === "force_profile" ? "push" : "other", LABEL[p.type] ?? p.type, p.label ?? "");
    if (p.type === "force_pulse") kv(g, "Direction", esc(direction(p)));
    if (p.type === "force_profile") {
      const mags = p.samples.map((x: any) => Math.hypot(...x.force_n));
      kv(g, "Samples", `<span class="mono">${p.samples.length} × ${fmt(p.sample_period_s, 3)} s = ${fmt(p.samples.length * p.sample_period_s, 2)} s</span>`);
      kv(g, "Peak", `<span class="mono">${fmt(Math.max(...mags), 2)}</span> <span class="muted">estimated</span>`, "N");
      kv(g, "Impulse", `<span class="mono">${fmt(mags.reduce((a: number, b: number) => a + b, 0) * p.sample_period_s, 2)}</span>`, "N·s");
      kv(g, "Contact model", `<span class="mono">${esc(p.origin.contact_mapping_id)}@${esc(p.origin.contact_mapping_version)}</span>`);
    }
    for (const [k, v] of Object.entries(p)) {
      if (typeof v !== "number" || k === "sample_period_s") continue;
      kv(g, k.replace(/_(n|s|kg|mu|rad)$/, "").replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase()), numInput(() => p[k], (nv) => (p[k] = nv), k === "delay_control_steps" ? 1 : 0.05), UNIT[k] ?? "", assumed.has(`/perturbations/${i}/${k}`));
    }
    if (p.type === "force_pulse") kv(g, "Impulse", `<span class="mono">${fmt(p.magnitude_n * p.duration_s)}</span>`, "N·s");
    if (p.center_m) kv(g, "Centre (fwd, left)", `<span class="mono">${p.center_m.map((x: number) => fmt(x)).join(", ")}</span>`, "m");
    if (p.size_m) kv(g, "Size", `<span class="mono">${p.size_m.map((x: number) => fmt(x)).join(" × ")}</span>`, "m");
    if (p.channel) kv(g, "Channel", esc(p.channel));
    if (p.actuators) kv(g, "Motors", esc(p.actuators.join(", ")));
    if (p.joints) kv(g, "Joints", esc(p.joints.join(", ")));
  });
  const tags: string[] = [];
  const r = spec.randomization ?? {};
  if (r.initial_yaw_rad_range) tags.push(`<span>random start heading per seed</span>`);
  if (r.perturbation_start_jitter_s) tags.push(`<span>push timing ±${r.perturbation_start_jitter_s} s per seed</span>`);
  if (spec.generated_by) tags.push(`<span>author: ${esc(spec.generated_by.author_kind)}${spec.generated_by.model ? " · " + esc(spec.generated_by.model) : ""}</span>`);
  if (assumed.size) tags.push(`<span class="assumed">highlighted = assumed, not stated</span>`);
  if (tags.length) box.insertAdjacentHTML("beforeend", `<div class="rv-tags">${tags.join("")}</div>`);
  const mp = $<HTMLSelectElement>("margin-param"); mp.innerHTML = "";
  for (const f of numericFields()) { const o = document.createElement("option"); o.value = f.pointer; o.textContent = `${f.label} (now ${f.value})`; mp.append(o); }
  const firstPush = numericFields().find((f) => f.pointer.endsWith("magnitude_n"));
  if (firstPush) mp.value = firstPush.pointer;
}
function fillCompare() {
  const c = $<HTMLSelectElement>("compare"); const keep = c.value; c.innerHTML = `<option value="">none</option>`;
  for (const p of robotInfo?.policies ?? []) if (p !== (spec?.robot.policy_id ?? "velstand")) { const o = document.createElement("option"); o.value = p; o.textContent = `B: ${p}`; c.append(o); }
  if ([...c.options].some((o) => o.value === keep)) c.value = keep;
}
function loadSpec(s: any, note = "") {
  const rid = s?.robot?.robot_model_id ?? "microduck";
  if (rid !== currentRobot) { ensureRobot(rid).then(() => loadSpec(s, note)); return; }
  spec = structuredClone(s);
  renderReview(); fillCompare();
  $("reject").innerHTML = ""; $("author-note").textContent = note; $("author-note").className = "note";
  document.querySelectorAll<HTMLElement>("#examples button").forEach((b) => b.classList.toggle("on", b.dataset.id === s.scenario_id));
  onWorkspace(workspace);
}
function showRejection(messages: any[], prefix = "Refused — nothing was simulated:") {
  $("reject").innerHTML = `<b>${prefix}</b>` + messages.map((m: any) =>
    `<div>${esc(m.path)}: ${esc(m.message)}${m.limit !== undefined && m.value !== undefined ? ` (limit ${m.limit}, asked ${m.value})` : ""}</div>`).join("");
}

// ---------------------------------------------------------------- jobs
async function follow(job: Job, onDone?: (j: Job) => Promise<void> | void) {
  currentJob = job; selectedSeed = null; setResultsOpen(true); renderResults();
  const btns = ["run", "margin"].map((id) => $<HTMLButtonElement>(id)); btns.forEach((b) => (b.disabled = true));
  const poll = async () => {
    currentJob = await api.job(currentJob!.job_id);
    renderResults();
    if (currentJob.status === "done" || currentJob.status === "error") {
      btns.forEach((b) => (b.disabled = false));
      if (currentJob.status === "done" && onDone) await onDone(currentJob);
      return;
    }
    setTimeout(poll, 400);
  };
  poll();
}
async function run() {
  if (!spec) return;
  $("reject").innerHTML = "";
  const seeds = parseInt($("seeds").dataset.value!, 10), other = $<HTMLSelectElement>("compare").value;
  const res: any = other ? await api.compare(spec, spec.robot.policy_id ?? "velstand", other, seeds) : await api.submit(spec, seeds);
  if (res.status === "rejected") return showRejection(res.messages);
  if (res.detail) return showRejection([{ path: "request", message: res.detail }]);
  follow(res, async (j) => {
    const pick = params.get("select") === "worst" ? j.report!.groups[0].worst_run_id : null;
    const seed = pick ? j.runs.find((r) => r.run_id === pick)!.seed : (j.runs.find((r) => r.outcome.fell) ?? j.runs[0]).seed;
    await selectSeed(seed);
  });
}
async function margin() {
  if (!spec) return;
  const pointer = $<HTMLSelectElement>("margin-param").value;
  const f = numericFields().find((x) => x.pointer === pointer); if (!f) return;
  const lim = pointer.endsWith("magnitude_n") ? robotInfo.bounds_profile.max_external_force_n : f.value * 3 || 1;
  const n = 8, lo = Math.max(f.value * 0.25, 1e-3), hi = Math.min(Math.max(f.value * 3, lo * 2), lim);
  const values = Array.from({ length: n }, (_, i) => +(lo + ((hi - lo) * i) / (n - 1)).toFixed(3));
  const res: any = await api.margin(spec, pointer, values, 16);
  if (res.status === "rejected") return showRejection(res.messages);
  follow(res);
}

function cibar(rate: number, ci: { low: number; high: number }) {
  return `<div class="cibar" title="95% interval ${pct(ci.low)}–${pct(ci.high)}"><span class="rng" style="left:${100 * ci.low}%;width:${Math.max(100 * (ci.high - ci.low), 1)}%"></span><span class="pt" style="left:${100 * rate}%"></span></div>`;
}
function headline(g: any, tag = "") {
  return `
    <div class="metric ${g.n_falls ? "bad" : "ok"}"><div class="k">${tag}Knocked down</div><div class="v">${g.n_falls}<small>/${g.n_trials}</small></div><div class="ci">${pct(g.fall_rate)} · 95% CI ${pct(g.fall_rate_ci.low)}–${pct(g.fall_rate_ci.high)}</div>${cibar(g.fall_rate, g.fall_rate_ci)}</div>
    <div class="metric ${g.n_upright_at_end === g.n_trials ? "ok" : "bad"}"><div class="k">${tag}Upright at the end</div><div class="v">${g.n_upright_at_end}<small>/${g.n_trials}</small></div><div class="ci">${pct(g.upright_at_end_rate)} · 95% CI ${pct(g.upright_at_end_ci.low)}–${pct(g.upright_at_end_ci.high)}</div>${cibar(g.upright_at_end_rate, g.upright_at_end_ci)}</div>`;
}
function renderProgress(j: Job) {
  const prog = $("progress");
  const head = `<div class="jt">${esc(j.title)}</div>`;
  if (j.status === "error") { prog.innerHTML = `${head}<div class="err">Error: ${esc(j.error)}</div>`; return; }
  if (j.status !== "done") {
    const verifying = j.status === "verifying", n = verifying ? j.verified : j.done, tot = verifying ? j.runs.length || j.total : j.total;
    prog.innerHTML = `${head}<div class="phase">${esc(j.phase || "Working")}${tot ? ` · ${n}/${tot}` : ""}</div><div class="track"><div class="fill" style="width:${tot ? (100 * n) / Math.max(tot, 1) : 8}%"></div></div>`;
  } else prog.innerHTML = `${head}<div class="js">done in ${j.elapsed_s.toFixed(1)} s · job <span class="mono">${j.job_id.slice(0, 8)}</span></div>`;
}
function renderResults() {
  const j = currentJob; if (!j) return;
  renderProgress(j);
  $("headline").innerHTML = ""; $("seedgrid").innerHTML = ""; $("legend").innerHTML = ""; $("res-actions").innerHTML = ""; $("chart-box").style.display = "none";
  if (j.kind !== "eval" && j.kind !== "compare") { $("detail").style.display = "none"; $("caveats").classList.remove("ready"); }
  if (j.kind === "margin") return renderMargin(j);
  if (renderModeResult(j)) return;
  const policies = [...new Set(j.runs.map((r) => r.policy_id))];
  const A = j.spec?.robot?.policy_id ?? policies[0];
  const order = j.kind === "compare" ? [A, ...policies.filter((p) => p !== A)] : policies;
  const grid = $("seedgrid");
  grid.className = `seedgrid${order.length > 1 ? " pairs" : ""}`;
  const nSeeds = j.kind === "compare" ? j.total / 2 : j.total;
  grid.insertAdjacentHTML("beforeend", `<div class="sec" style="grid-column:1/-1;margin:4px 0 2px">Seeds · click one to replay it</div>`);
  order.forEach((pid, k) => {
    if (order.length > 1) grid.insertAdjacentHTML("beforeend", `<div class="rowlabel"><i class="${k ? "b" : ""}">${k ? "B" : "A"}</i>${esc(pid)}</div>`);
    const bySeed = new Map(j.runs.filter((r) => r.policy_id === pid).map((r) => [r.seed, r]));
    for (let i = 0; i < nSeeds; i++) {
      const r = bySeed.get(i), b = document.createElement("button");
      b.textContent = String(i);
      if (r) {
        b.className = `o${outcomeClass(r.outcome)}${i === selectedSeed ? " sel" : ""}`;
        b.title = !r.outcome.fell ? "never knocked down" : r.outcome.upright_at_end ? `knocked down, got up after ${fmt(r.outcome.get_up_time_s ?? 0)} s` : "down at the end";
        b.onclick = () => selectSeed(i);
      } else b.className = "pending";
      grid.append(b);
    }
  });
  $("legend").innerHTML = `<span><i style="background:var(--ok)"></i>never knocked down</span><span><i style="background:var(--warn)"></i>knocked down, got up</span><span><i style="background:var(--bad)"></i>down at the end</span>`;
  const rep = j.report;
  if (!rep) return;
  const groups = order.map((pid) => rep.groups.find((g: any) => g.policy_id === pid)).filter(Boolean);
  let html = groups.map((g: any, k: number) => headline(g, groups.length > 1 ? (k === 0 ? "A · " : "B · ") : "")).join("");
  if (groups.length === 1) {
    const g: any = groups[0];
    html += `<div class="metric sm"><div class="k">Get-up time</div><div class="v">${g.get_up_time_s.n ? fmt(g.get_up_time_s.median) + " s" : "—"}</div><div class="ci">median of ${g.get_up_time_s.n} knock-downs</div></div>
      <div class="metric sm"><div class="k">Robustness score</div><div class="v">${g.robustness_score?.n ? (g.robustness_score.median >= 0 ? "+" : "") + g.robustness_score.median.toFixed(2) : "—"}</div><div class="ci">median · −1 falls at once … +1</div></div>`;
  }
  const c = (rep as any).comparisons?.[0];
  if (c) html += `<div class="verdict"><b>A vs B on ${c.n_pairs} paired seeds.</b> Only A knocked down: ${c.discordant_pairs.baseline_only_fell} · only B: ${c.discordant_pairs.candidate_only_fell} · exact McNemar p = ${c.p_value}.<br>${CLAIM[c.claim_allowed]}</div>`;
  $("headline").innerHTML = html;
  let act = `<div class="actions"><button id="hear" class="btn" title="Spoken summary built only from the numbers above">${ICON.speaker}Hear result</button>
    <a class="btn" href="/api/jobs/${j.job_id}/share.html" title="One self-contained HTML page">${ICON.page}Share page</a>
    <a class="btn" href="/api/jobs/${j.job_id}/bundle.zip" title="Runs + report + digests; re-executable">${ICON.download}Run bundle</a></div>`;
  if (groups.some((g: any) => g.n_falls > 0) && j.spec) act += `<div class="retrain-row">The robot was knocked down here. You can fine-tune its policy on this failure; a gate decides whether the result may go live.<button id="retrain" class="btn">${ICON.wrench}Retrain on this failure</button></div>`;
  $("res-actions").innerHTML = act;
  $("hear").onclick = speakSummary;
  const rt = document.getElementById("retrain"); if (rt) rt.onclick = () => retrain(j.spec);
  $("caveats").classList.add("ready");
  $("caveats").querySelector("div")!.innerHTML = `<p><b>${esc(rep.proof_level.replace(/_/g, " "))}</b> · ${esc(rep.evidence_labels.join(", "))}</p><ul>${rep.caveats.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`;
}
function renderMargin(j: Job) {
  const res: any = (j as any).result; const box = $("chart-box"); box.style.display = "block";
  const rows = (res?.rows ?? []).filter((r: any) => r.n);
  const c = $<HTMLCanvasElement>("chart"); const w = (c.width = c.clientWidth * devicePixelRatio), h = (c.height = 180 * devicePixelRatio);
  const ctx = c.getContext("2d")!; ctx.clearRect(0, 0, w, h); ctx.font = `${11 * devicePixelRatio}px ui-monospace, monospace`;
  if (!rows.length) return;
  const xs = rows.map((r: any) => r.value), x0 = Math.min(...xs), x1 = Math.max(...xs);
  const L = 36 * devicePixelRatio, R = w - 10 * devicePixelRatio, T = 10 * devicePixelRatio, B = h - 26 * devicePixelRatio;
  const X = (v: number) => L + ((v - x0) / Math.max(x1 - x0, 1e-9)) * (R - L), Y = (p: number) => B - p * (B - T);
  ctx.strokeStyle = "#e4e7ec"; ctx.fillStyle = "#69717d";
  for (const p of [0, 0.5, 1]) { ctx.beginPath(); ctx.moveTo(L, Y(p)); ctx.lineTo(R, Y(p)); ctx.stroke(); ctx.fillText(`${p * 100}%`, 2, Y(p) + 4); }
  ctx.strokeStyle = "#cc3a34"; ctx.lineWidth = 2 * devicePixelRatio; ctx.beginPath();
  rows.forEach((r: any, i: number) => (i ? ctx.lineTo(X(r.value), Y(r.rate)) : ctx.moveTo(X(r.value), Y(r.rate)))); ctx.stroke();
  for (const r of rows) {
    ctx.strokeStyle = "#cc3a3466"; ctx.lineWidth = 4 * devicePixelRatio; ctx.beginPath(); ctx.moveTo(X(r.value), Y(r.ci[0])); ctx.lineTo(X(r.value), Y(r.ci[1])); ctx.stroke();
    ctx.fillStyle = "#cc3a34"; ctx.beginPath(); ctx.arc(X(r.value), Y(r.rate), 3.5 * devicePixelRatio, 0, 7); ctx.fill();
    ctx.fillStyle = "#69717d"; ctx.fillText(String(r.value), X(r.value) - 8 * devicePixelRatio, h - 8 * devicePixelRatio);
  }
  const first = res.first_value_at_or_above_50pct;
  $("chart-note").innerHTML = `Knock-down rate vs <b>${esc(res.pointer)}</b> (16 seeds per point, bars = 95% CI). ${first !== null && first !== undefined ? `First value with ≥ 50% knock-downs: <b>${first}</b>.` : "50% not reached in this range."} ${(res.rows ?? []).filter((r: any) => r.refused).map((r: any) => `${r.value}: refused (${esc(r.refused)})`).join(" ")}<br><span class="muted">${esc(res.note ?? "")}</span>`;
}

function setReplayBadge(verdict: string) {
  $("mode").textContent = verdict === "bitwise_match" ? "Replay · re-executed, bit-identical" : "Replay · recorded, not re-checked";
  $("mode").className = "datamode replay";
  document.body.classList.add("has-run");
  $("xr-replay").hidden = !xrOk;
}
let xrOk = false;
function viewRunInHeadset() {
  if (!bench || !currentRun) return;
  if (bench.session) { bench.exit(); return; }
  const m = currentRun.manifest;
  bench.enterReplay({ run_id: m.run_id, title: currentRun.scenario.title, seed: m.seed, policy_id: m.policy.policy_id,
                      verdict: currentRun.replay_check?.verdict ?? "not_checked" }).catch((e) => notice("Could not start VR", esc(String(e))));
}
async function selectSeed(seed: number) {
  const j = currentJob; if (!j) return;
  selectedSeed = seed; renderResults();
  const A = j.spec?.robot?.policy_id ?? j.runs[0].policy_id;
  const ra = j.runs.find((r) => r.seed === seed && r.policy_id === A) ?? j.runs.find((r) => r.seed === seed)!;
  const rb = j.kind === "compare" ? j.runs.find((r) => r.seed === seed && r.policy_id !== ra.policy_id) : undefined;
  currentRun = await api.run(ra.run_id);
  const other = rb ? await api.run(rb.run_id) : undefined;
  await ensureRobot(currentRun.manifest.robot_model.robot_model_id);
  if (workspace !== "live") viewer.loadRun(currentRun, other);
  const m = currentRun.manifest;
  setReplayBadge(currentRun.replay_check?.verdict ?? "not_checked");
  $("hud-seed").textContent = `seed ${m.seed} · ${other ? `A ${m.policy.policy_id} / B ${other.manifest.policy.policy_id}` : m.policy.policy_id}`;
  const d = $("detail"); d.style.display = "block";
  const col = (mm: any, rc: any) => {
    const oo = mm.outcome, v = rc?.verdict ?? "not_checked";
    return [["Knocked down", oo.fell ? `${oo.knockdowns}× · at ${fmt(oo.fall_sim_time_s)} s` : "no"], ["Got up", oo.fell ? (oo.got_up ? `after ${fmt(oo.get_up_time_s)} s` : "no") : "—"],
            ["Time on the ground", `${fmt(oo.time_down_s)} s`], ["Upright at end", oo.upright_at_end ? "yes" : "no"], ["Max tilt", deg(oo.max_tilt_rad)],
            ["Score", oo.robustness_score !== undefined ? (oo.robustness_score >= 0 ? "+" : "") + oo.robustness_score.toFixed(2) : "—"],
            ["Replay check", v === "bitwise_match" ? "identical" : v.replace(/_/g, " ")]];
  };
  const a = col(m, currentRun.replay_check), b = other ? col(other.manifest, other.replay_check) : null;
  d.innerHTML = `<div class="row"><span>Seed ${m.seed}</span><b>${b ? "A · B" : ""}</b></div>` +
    a.map(([k, v], i) => `<div class="row"><span>${k}</span><b>${v}${b ? ` · ${b[i][1]}` : ""}</b></div>`).join("") +
    `<button id="clip" class="btn" title="Re-executes this run and renders it with MuJoCo (about 15 s)">${ICON.film}Export video${b ? " of A" : ""}</button>`;
  $("clip").onclick = async () => {
    const btn = $<HTMLButtonElement>("clip"); btn.disabled = true; btn.textContent = "Rendering (re-executing the run)…";
    const r = await fetch(`/api/runs/${ra.run_id}/clip.mp4`);
    if (r.ok) { const el = document.createElement("a"); el.href = URL.createObjectURL(await r.blob()); el.download = `microduck-${ra.run_id.slice(0, 8)}.mp4`; el.click(); btn.textContent = "Video downloaded"; }
    else btn.textContent = "Rendering failed";
    btn.disabled = false;
  };
  drawTimeline();
  const t0 = parseFloat(params.get("t") ?? "");
  if (!Number.isNaN(t0)) { viewer.seek(t0); viewer.playing = false; } else { viewer.seek(0); viewer.playing = params.get("play") !== "0"; }
  $("play").textContent = viewer.playing ? "❚❚" : "▶";
}

async function openRun(runId: string) {
  currentRun = await api.run(runId);
  if (workspace === "live") setWorkspace("test");
  await ensureRobot(currentRun.manifest.robot_model.robot_model_id);
  viewer.loadRun(currentRun);
  const m = currentRun.manifest, o = m.outcome, v = currentRun.replay_check?.verdict ?? "not_checked";
  setReplayBadge(v);
  $("hud-seed").textContent = `${currentRun.scenario.title.slice(0, 40)} · seed ${m.seed} · ${m.policy.policy_id}`;
  const d = $("detail"); d.style.display = "block";
  d.innerHTML = [["Opened run", ""], ["Scenario", esc(currentRun.scenario.title.slice(0, 40))], ["Policy", m.policy.policy_id], ["Seed", String(m.seed)],
    ["Knocked down", o.fell ? `${o.knockdowns}× · at ${fmt(o.fall_sim_time_s)} s` : "no"], ["Upright at end", o.upright_at_end ? "yes" : "no"],
    ["Replay check", v === "bitwise_match" ? "identical" : v.replace(/_/g, " ")]].map(([k, x]) => `<div class="row"><span>${k}</span><b>${x}</b></div>`).join("");
  drawTimeline(); viewer.seek(0); viewer.playing = true; $("play").textContent = "❚❚";
}

// ---------------------------------------------------------------- timeline + HUD
function drawTimeline() {
  const c = $<HTMLCanvasElement>("timeline");
  const w = (c.width = c.clientWidth * devicePixelRatio), h = (c.height = 34 * devicePixelRatio);
  const ctx = c.getContext("2d")!;
  ctx.clearRect(0, 0, w, h);
  if (!currentRun) return;
  const st = currentRun.trace.status, n = st.length, dur = viewer.duration || 1;
  const y = h * 0.42, th = h * 0.26, rr = th / 2;
  ctx.fillStyle = "#e4e7ec"; ctx.beginPath(); ctx.roundRect(0, y, w, th, rr); ctx.fill();
  for (let i = 0; i < n; i++) {
    if (st[i] === 0) continue;
    ctx.fillStyle = st[i] === 2 ? "#cc3a34" : "#e2a33a";
    ctx.fillRect((i / n) * w, y, w / n + 1, th);
  }
  for (const e of currentRun.journal) if (e.type === "perturbation_begin" && e.kind === "force_pulse") {
    const end = currentRun.journal.find((x) => x.type === "perturbation_end" && x.perturbation_id === e.perturbation_id);
    const x0 = (e.sim_time_s / dur) * w, x1 = ((end?.sim_time_s ?? e.sim_time_s + 0.2) / dur) * w;
    ctx.fillStyle = "#e5484d"; ctx.beginPath(); ctx.roundRect(x0, h * 0.06, Math.max(3 * devicePixelRatio, x1 - x0), h * 0.22, 2 * devicePixelRatio); ctx.fill();
  }
  const px = (viewer.time / dur) * w;
  ctx.fillStyle = "#12151a"; ctx.fillRect(px - devicePixelRatio, h * 0.02, 2 * devicePixelRatio, h * 0.96);
  ctx.beginPath(); ctx.arc(px, y + th / 2, 5 * devicePixelRatio, 0, 7); ctx.fill();
  $("dur").textContent = `${viewer.time.toFixed(2)} / ${dur.toFixed(2)} s`;
}
viewer.onFrame = (f) => {
  $("hud-t").textContent = `t ${f.t.toFixed(2)} s`;
  const s = $("hud-status"); s.textContent = STATUS[f.status]; s.className = `status s${f.status}`;
  $("hud-tilt").textContent = `tilt ${Math.round(f.tiltDeg)}°`;
  const fl = $("forcelabel");
  if (f.forceN > 1e-6 && f.screenTrunk) {
    fl.style.display = "block"; fl.style.left = `${f.screenTrunk.x}px`; fl.style.top = `${f.screenTrunk.y}px`;
    fl.textContent = `${f.forceN.toFixed(1)} N · scripted, exact`;
  } else fl.style.display = "none";
  for (const [id, p] of [["lab-a", viewer.labels.a], ["lab-b", viewer.labels.b]] as const) {
    const el = $(id); if (p) { el.style.display = "block"; el.style.left = `${p.x}px`; el.style.top = `${p.y}px`; } else el.style.display = "none";
  }
  drawTimeline();
  if (!viewer.playing) $("play").textContent = "▶";
};
$("timeline").addEventListener("pointerdown", (ev) => {
  const c = ev.currentTarget as HTMLCanvasElement;
  const seek = (x: number) => viewer.seek((x / c.clientWidth) * viewer.duration);
  seek(ev.offsetX);
  const move = (e: PointerEvent) => seek(e.offsetX);
  c.addEventListener("pointermove", move);
  window.addEventListener("pointerup", () => c.removeEventListener("pointermove", move), { once: true });
});
function togglePlay() {
  if (viewer.time >= viewer.duration - 1e-3) viewer.seek(0);
  viewer.playing = !viewer.playing; $("play").textContent = viewer.playing ? "❚❚" : "▶";
}
$("play").onclick = togglePlay;
window.addEventListener("keydown", (e) => {
  const t = e.target as HTMLElement;
  if (e.key === " " && currentRun && workspace !== "live" && !/INPUT|TEXTAREA|SELECT|BUTTON/.test(t.tagName)) { e.preventDefault(); togglePlay(); }
});
document.querySelectorAll<HTMLButtonElement>(".speeds button").forEach((b) => (b.onclick = () => {
  viewer.speed = parseFloat(b.dataset.s!);
  document.querySelectorAll(".speeds button").forEach((x) => x.classList.toggle("on", x === b));
}));
$("run").onclick = run;
$("margin").onclick = margin;
initSeg($("seeds"));

// ---------------------------------------------------------------- author (OpenAI) + voice (Deepgram)
async function propose(text: string) {
  const note = $("author-note"); note.className = "note"; note.textContent = "Translating your words into a bounded scenario…";
  $<HTMLButtonElement>("propose").disabled = true;
  try {
    const r = await api.author(text, spec, currentRobot);
    const who = r.spec?.generated_by?.model ?? (r.author === "template" ? "the offline author" : "the author");
    if (r.status === "valid") loadSpec(r.spec, `Proposed by ${who}${r.note ? " · " + r.note : ""}. ${r.explanation ?? ""} Check the numbers, then run.`);
    else if (r.status === "rejected") {
      loadSpec(r.spec, "");
      note.className = "note err"; note.textContent = `Proposed by ${who}, then refused by the robot's limits — nothing will run until you change the values below.`;
      showRejection(r.messages);
    } else { note.className = "note err"; note.textContent = r.message ?? "Not understood."; }
  } catch (e: any) { note.className = "note err"; note.textContent = `Author unavailable: ${e.message}`; }
  $<HTMLButtonElement>("propose").disabled = false;
  refreshLedger();
}
$("propose").onclick = () => { const t = $<HTMLTextAreaElement>("ask").value.trim(); if (t) propose(t); };
$<HTMLTextAreaElement>("ask").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) $("propose").click(); });

let recorder: MediaRecorder | null = null;
let chunks: Blob[] = [];
$("mic").onclick = async () => {
  const mic = $("mic"), label = mic.querySelector("span")!, note = $("author-note");
  if (recorder && recorder.state === "recording") { recorder.stop(); return; }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    recorder = new MediaRecorder(stream); chunks = [];
    recorder.ondataavailable = (e) => chunks.push(e.data);
    recorder.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      label.textContent = "Speak"; mic.classList.remove("rec");
      note.className = "note"; note.textContent = "Transcribing…";
      const blob = new Blob(chunks, { type: recorder!.mimeType || "audio/webm" });
      const r = await fetch("/api/voice/transcribe", { method: "POST", headers: { "Content-Type": blob.type }, body: blob });
      if (!r.ok) { note.className = "note err"; note.textContent = (await r.json()).detail ?? "Speech-to-text failed."; return; }
      const t = await r.json();
      $<HTMLTextAreaElement>("ask").value = t.transcript;
      note.textContent = `Heard (${t.model}): “${t.transcript}”`;
      refreshLedger();
      if (t.transcript) propose(t.transcript);
    };
    recorder.start(); label.textContent = "Stop"; mic.classList.add("rec"); note.className = "note"; note.textContent = "Listening… press Stop when you are done.";
  } catch { note.className = "note err"; note.textContent = "Microphone not available in this browser."; }
};

function summarySentence(): string {
  const rep = currentJob?.report; if (!rep) return "";
  const parts = [`${currentJob!.title}.`];
  rep.groups.forEach((g: any, k: number) => {
    const who = rep.groups.length > 1 ? `Policy ${k === 0 ? "A" : "B"}, ${g.policy_id}: ` : "";
    const n = g.n_trials;
    parts.push(`${who}${n} simulated runs.`);
    parts.push(g.n_falls === 0 ? "Never knocked down." : `Knocked down in ${g.n_falls} of ${n}, about ${Math.round(g.fall_rate * 100)} percent.`);
    parts.push(g.n_upright_at_end === n ? "Upright at the end of every run." : `Upright at the end in ${g.n_upright_at_end} of ${n}.`);
  });
  const c = (rep as any).comparisons?.[0];
  if (c) parts.push(CLAIM[c.claim_allowed]);
  if (rep.proof_level.startsWith("P4")) parts.push("Every run was re-executed and matched exactly.");
  return parts.join(" ");
}
async function speakSummary() {
  const text = summarySentence(); if (!text) return;
  const b = $<HTMLButtonElement>("hear"); b.disabled = true;
  try {
    const r = await fetch("/api/voice/speak", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) });
    if (r.ok) { const audio = new Audio(URL.createObjectURL(await r.blob())); await audio.play(); }
  } finally { b.disabled = false; refreshLedger(); }
}

// ---------------------------------------------------------------- headset (WebXR in Quest Browser, or the desktop emulator)
let bench: HeadsetBench | null = null;
function linkText(s: LinkStats) {
  const f = (v: number | null, d = 0) => (v === null ? "–" : v.toFixed(d));
  return `<b>input→ack</b> ${f(s.input_to_ack_ms_median)} ms median · ${f(s.input_to_ack_ms_p95)} ms p95 (n ${s.input_to_ack_n}) · clock ±${f(s.clock_uncertainty_ms, 1)} ms<br>`
    + `<b>rates</b> XR frames ${f(s.xr_frame_rate_hz)} Hz · input ${f(s.input_rate_hz)} Hz · state ${f(s.snapshot_rate_hz)} Hz`
    + (s.hand_update_rate_hz.right !== null || s.hand_update_rate_hz.left !== null ? ` · hand data L ${f(s.hand_update_rate_hz.left)} / R ${f(s.hand_update_rate_hz.right)} Hz` : "")
    + `<br><b>source</b> ${s.source_device === "quest3" ? "headset" : "desktop emulator (MOCK input)"}`;
}
async function initHeadset() {
  const emu = await installEmulator();
  bench = new HeadsetBench(viewer, sandbox!.link);
  if (emu) { bench.device = "desktop_emulator"; attachEmulatorControls(emu, bench); }
  const btn = $<HTMLButtonElement>("xr-enter"), st = $("xr-status");
  const sup = await HeadsetBench.support();
  btn.disabled = !sup.ok;
  xrOk = sup.ok;
  $("xr-replay").onclick = viewRunInHeadset;
  if (currentRun) $("xr-replay").hidden = !xrOk;
  st.textContent = !sup.ok ? sup.why : emu
    ? "Headset emulator (desktop, MOCK input). Keys: J/L I/K U/O move the right controller, B stops, R recenters."
    : "WebXR is available. Press Enter VR; the robot appears on a bench in front of you.";
  btn.onclick = async () => {
    if (bench!.session) { bench!.exit(); return; }
    setWorkspace("live");
    try { await bench!.enter("vr"); } catch (e) { st.textContent = `Could not start VR: ${e}`; }
  };
  const renderSpots = () => {          // REQ-MRO-003: spots saved in THIS browser (the headset's), listed and deletable here
    const spots = savedSpots();
    $("xr-spots").innerHTML = spots.length ? `<p class="hint">Saved MR spots in this browser (${spots.length}):</p>` + spots.map((x) => `<div class="ob-item"><span>${esc(x.name)} <span class="muted">${esc(x.saved_at.slice(0, 16).replace("T", " "))}</span></span><button class="btn small" data-forget="${esc(x.handle)}">Forget</button></div>`).join("") : "";
    $("xr-spots").querySelectorAll<HTMLButtonElement>("button[data-forget]").forEach((b) => (b.onclick = async () => { await HeadsetBench.forgetSpot(b.dataset.forget!, bench?.session); renderSpots(); }));
  };
  renderSpots();
  const mrBtn = $<HTMLButtonElement>("xr-enter-mr");
  HeadsetBench.supportAR().then((ok) => { mrBtn.disabled = !ok; if (!ok) mrBtn.title = "This browser reports no passthrough (immersive-ar) support."; });
  mrBtn.onclick = async () => {          // REQ-MRO-001: passthrough only on this explicit request
    if (bench!.session) { bench!.exit(); return; }
    setWorkspace("live");
    try { await bench!.enter("ar"); } catch (e) { st.textContent = `Could not start passthrough: ${e}`; }
  };
  bench.onSessionChange = (on) => {
    btn.querySelector("span")!.textContent = on ? (bench!.kind === "ar" ? "Exit MR" : "Exit VR") : "Enter VR";
    mrBtn.textContent = on && bench!.kind === "ar" ? "Exit MR (passthrough)" : "Enter MR (passthrough)";
    if (!on) renderSpots();
    $("xr-replay").textContent = on && bench!.mode === "replay" ? "Exit" : "VR";
    if (on && bench!.mode === "live") {      // in the headset the robot starts standing so it stays on the bench; the left thumbstick walks it
      for (const id of ["sb-vx", "sb-wz"]) { const el = $<HTMLInputElement>(id); el.value = "0"; el.dispatchEvent(new Event("input")); }
    }
    document.body.classList.toggle("in-xr", on);
  };
  bench.onStats = (s) => ($("xr-link").innerHTML = linkText(s));
  setInterval(() => { if (bench?.session) $("xr-link").innerHTML = linkText(bench.stats()); }, 1000);
  fetch("/api/lan").then((r) => r.json()).then((l) => {
    const body = $("xr-quest-body");
    if (l.lan && l.urls?.length) {
      body.innerHTML = `<p>Same Wi-Fi as this computer. No developer mode needed.</p><ol><li>On the Quest, open <b>Browser</b>.</li>`
        + `<li>Type this address, including <code>https://</code>:</li></ol>${l.urls.map((u: string) => `<span class="url">${esc(u)}</span>`).join("")}`
        + `<ol start="3"><li>Accept the certificate warning once (Advanced → Proceed).</li><li>Open <b>Live bench</b> and press <b>Enter VR</b>.</li></ol>`
        + `<p class="hint">Pairing code ${esc(l.code)} · it changes every time the host restarts.</p>`;
    } else if (l.lan) {
      body.innerHTML = `<p>This page is open over the network: you are paired.</p>`;
    } else {
      body.innerHTML = `<p>The Quest needs a secure (HTTPS) address on your network. Stop the host and start it with:</p>`
        + `<span class="url">uv run irsp serve --lan</span><p>It prints the address and pairing code to type in Quest Browser. No developer mode or cable is needed.</p>`;
    }
  }).catch(() => undefined);
  if (emu && params.get("autoenter") === "1") setTimeout(() => btn.click(), 1200);
}

// ---------------------------------------------------------------- boot
(async () => {
  const [health, info, meta, blob, ex, robots] = await Promise.all([api.health(), api.robot(), api.scene(), api.meshes(), api.scenarios(), api.robots()]);
  robotInfo = info;
  robotCache.set("microduck", { info, meta, blob });
  const pick = $<HTMLSelectElement>("robot-pick");
  pick.innerHTML = robots.robots.map((r: any) => `<option value="${esc(r.robot_model_id)}">${esc(r.display_name.split(",")[0].replace(" (Pollen Robotics)", ""))}</option>`).join("");
  pick.onchange = async () => {
    await ensureRobot(pick.value);
    if (workspace === "live") sandbox?.restart();
    else if (spec?.robot?.robot_model_id !== pick.value) loadSpec(defaultSpecFor(robotInfo), `${robotInfo.display_name}: a default push test. Describe your own above.`);
  };
  $("prov-openai").className = `prov ${health.providers.openai ? "on" : "off"}`;
  $("prov-dg").className = `prov ${health.providers.deepgram ? "on" : "off"}`;
  $("attribution").textContent = meta.attribution;
  $("attribution").title = meta.attribution;
  viewer.loadRobot(meta, blob);
  const exBox = $("examples");
  for (const e of ex) {
    const b = document.createElement("button"); b.dataset.id = e.scenario_id;
    b.innerHTML = `<b>${esc(e.title)}</b><span>${esc(shortDesc(e.spec))}</span>`;
    b.onclick = () => loadSpec(e.spec, "Example loaded. Check the numbers, then run."); exBox.append(b);
  }
  const first = ex.find((e) => e.scenario_id === (params.get("scenario") ?? "side-push")) ?? ex[0];
  loadSpec(first.spec);
  if (params.get("seeds")) setSeg($("seeds"), params.get("seeds")!);
  refreshLedger();
  sandbox = initSandbox(viewer, $, info.policies, (capSpec, note) => { bench?.exit(); setWorkspace("test"); loadSpec(capSpec, note); });
  await initHeadset();
  setupModes({ $, getSpec: () => spec, loadSpec, follow, openRun, numericFields, robotInfo: () => robotInfo, refreshLedger });
  protocolUi = initProtocol($, (id) => { setWorkspace("test"); openRun(id); });
  $("about-btn").onclick = () => showAbout();
  // old ?mode= names are still accepted (place -> test, probe/autopilot -> probing)
  if (params.get("observe") === "1") { startObserver(viewer, ensureRobot, params.get("session")); return; }   // M-21 read-only view
  const alias: Record<string, string> = { place: "test", probe: "probing", autopilot: "probing", sandbox: "live" };
  const want = params.get("live") === "1" ? "live" : params.get("ws") ?? params.get("mode");
  if (want) setWorkspace(alias[want] ?? want);
  if (want === "probe") (document.getElementById("probe-adv") as HTMLDetailsElement).open = true;
  if (params.get("autorun") === "1") run();
  if (params.get("job")) {
    const j = await api.job(params.get("job")!);
    if (j.spec) loadSpec(j.spec);
    currentJob = j; setResultsOpen(true); renderResults();
    if (!["margin", "suite", "probe", "autopilot", "audit", "challenge", "train"].includes(j.kind)) {
      const w = params.get("run") ? j.runs.find((r) => r.run_id === params.get("run"))?.seed
        : params.get("seed") ? parseInt(params.get("seed")!, 10)
        : params.get("select") === "worst" ? j.runs.find((r) => r.run_id === j.report!.groups[0].worst_run_id)?.seed
        : (j.runs.find((r) => r.outcome.fell) ?? j.runs[0]).seed;
      await selectSeed(w ?? 0);
    }
  }
})();
