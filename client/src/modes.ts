// Workspaces beyond the basic test: photo input (inside Test), automated probing (with single-knob search as an advanced
// option), matched challenge, context audit, policies/suites/failure library, and retraining with its promotion gate.
// All heavy work runs on the host as jobs; this file only drives and renders.
import type { Job } from "./api";
import { dialog, esc, initSeg, notice } from "./ui";

type Ctx = {
  $: <T extends HTMLElement = HTMLElement>(id: string) => T;
  getSpec: () => any; loadSpec: (s: any, note?: string) => void; follow: (j: Job, onDone?: (j: Job) => void) => void;
  openRun: (runId: string) => Promise<void>; numericFields: () => { pointer: string; label: string; value: number }[]; robotInfo: () => any;
  refreshLedger: () => void;
};
const rid = () => ctxRef?.robotInfo()?.robot_model_id ?? "microduck";   // M-21: the robot chosen in the top bar
const post = (u: string, b: any) => fetch(u, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) }).then(async (r) => ({ ok: r.ok, body: await r.json() }));
const pct = (x: number) => `${Math.round(100 * x)}%`;
const runLinks = (ids: string[] | undefined, n = 6) => (ids ?? []).slice(0, n).map((id) => `<a class="runlink" data-run="${id}" title="Replay this run">${id.slice(9, 18)}</a>`).join("");
let ctxRef: Ctx;
let challengeId = "";

function bindRunLinks(root: HTMLElement) {
  root.querySelectorAll<HTMLElement>("a.runlink[data-run]").forEach((a) => (a.onclick = () => ctxRef.openRun(a.dataset.run!)));
}
function refusal(ctx: Ctx, body: any) {
  const msgs = body.messages ?? [{ path: "request", message: body.detail ?? "refused" }];
  document.getElementById("app")!.classList.add("has-results");
  ctx.$("headline").innerHTML = ""; ctx.$("seedgrid").innerHTML = ""; ctx.$("legend").innerHTML = "";
  ctx.$("progress").innerHTML = `<div class="jt">Refused — nothing was run</div><div class="err">${msgs.map((m: any) => `${esc(m.path)}: ${esc(m.message)}`).join("<br>")}</div>`;
}

/** Called by main when the workspace changes (and when the Test scenario changes). */
export function onWorkspace(name: string) {
  if (!ctxRef) return;
  if (name === "probing") fillProbe();
  if (name === "policies") refreshPolicies();
}

export function setupModes(ctx: Ctx) {
  ctxRef = ctx;
  const { $ } = ctx;

  // ---- photo of a place: an input option of Test, next to text and voice
  $<HTMLInputElement>("place-file").onchange = async (e) => {
    const input = e.target as HTMLInputElement, f = input.files?.[0]; if (!f) return;
    const out = $("place-out"), note = $("author-note");
    const url = URL.createObjectURL(f);
    out.innerHTML = `<div class="photo-card"><img src="${url}" alt="" /><div><div class="pc-t">Reading the photo…</div><div class="muted">A vision model estimates friction, slope and steps as ranges.</div></div></div>`;
    note.textContent = "";
    const r = await fetch(`/api/places?robot=${encodeURIComponent(rid())}`, { method: "POST", headers: { "Content-Type": f.type }, body: f });
    const b = await r.json();
    input.value = "";
    ctx.refreshLedger();
    if (!r.ok) { out.innerHTML = ""; note.className = "note err"; note.textContent = b.detail ?? "The photo could not be read."; return; }
    const rd = b.reading ?? {};
    const est = [`friction ${rd.friction_range?.join("–")}`, `slope ${rd.slope_deg_range?.join("–")}°`, `${rd.steps?.count ?? 0} steps`];
    out.innerHTML = `<div class="photo-card"><img src="${url}" alt="" /><div>
      <div class="pc-t">${esc(rd.place)}</div><div class="muted">${esc(rd.surface)} · confidence ${esc(rd.confidence)}</div>
      <div class="est">${est.map((x) => `<span>${esc(x)}</span>`).join("")}</div>
      ${rd.slippery_patches?.length ? `<div>Slippery: ${rd.slippery_patches.map((p: any) => esc(p.where)).join("; ")}</div>` : ""}
      ${b.not_testable?.length ? `<div style="margin-top:4px"><span class="pill na">not testable at this scale</span> ${b.not_testable.map(esc).join("; ")}</div>` : ""}
      <div class="muted" style="margin-top:4px">${esc(rd.scale_note)}</div></div></div>`;
    if (b.spec) ctx.loadSpec(b.spec, b.status === "valid"
      ? "Scenario built from the photo. Values read from the image are estimates (highlighted) — check them, then run."
      : "Built from the photo, then refused by the robot's limits.");
  };

  // ---- probing: single-knob search lives in the "Advanced" fold-out
  (document.getElementById("probe-adv") as HTMLDetailsElement).addEventListener("toggle", fillProbe);
  $("probe-run").onclick = async () => {
    const p = $<HTMLSelectElement>("probe-param").value;
    if (!p) return;
    const r = await post("/api/probe", { spec: ctx.getSpec(), params: [{ pointer: p, lo: parseFloat($<HTMLInputElement>("probe-lo").value), hi: parseFloat($<HTMLInputElement>("probe-hi").value), label: p.split("/").pop() }],
      generations: parseInt($<HTMLInputElement>("probe-gen").value, 10), popsize: parseInt($<HTMLInputElement>("probe-pop").value, 10) });
    r.ok ? ctx.follow(r.body) : refusal(ctx, r.body);
  };
  $("ap-run").onclick = async () => { const r = await post("/api/autopilot", { goal: $<HTMLTextAreaElement>("ap-goal").value, robot: rid() }); r.ok ? ctx.follow(r.body, () => ctx.refreshLedger()) : refusal(ctx, r.body); };

  // ---- audit
  $("au-run").onclick = async () => { const r = await post("/api/audit", { description: $<HTMLTextAreaElement>("au-desc").value, robot: rid() }); r.ok ? ctx.follow(r.body, () => ctx.refreshLedger()) : refusal(ctx, r.body); };
  $("au-presets").querySelectorAll<HTMLButtonElement>("button").forEach((b) => (b.onclick = () => ($<HTMLTextAreaElement>("au-desc").value = b.dataset.t!)));

  // ---- challenge
  initSeg($("ch-rounds"));
  $("ch-start").onclick = async () => {
    const btn = $<HTMLButtonElement>("ch-start"); btn.disabled = true; btn.textContent = "The model is preparing its attack…";
    const r = await post("/api/challenge", { rounds: parseInt($("ch-rounds").dataset.value!, 10), hard: $<HTMLInputElement>("ch-hard").checked, robot: rid() });
    if (!r.ok) { btn.disabled = false; btn.textContent = "Start a challenge"; return refusal(ctx, r.body); }
    ctx.follow(r.body, (j) => { challengeId = j.result.challenge_id; showCommit(j.result); ctx.refreshLedger(); });
  };
  $("ch-submit").onclick = async () => {
    const t = $<HTMLTextAreaElement>("ch-text").value.trim(); if (!t || !challengeId) return;
    const r = await post(`/api/challenge/${challengeId}/round`, { text: t });
    if (!r.ok) return refusal(ctx, r.body);
    $("ch-play").style.display = "none";
    ctx.follow(r.body, (j) => { showCommit(j.result); ctx.refreshLedger(); });
  };
}

function fillProbe() {
  const { $ } = ctxRef;
  const spec = ctxRef.getSpec();
  $("probe-scn").textContent = spec ? `“${spec.title}”` : "(none)";
  const sel = $<HTMLSelectElement>("probe-param"); const keep = sel.value; sel.innerHTML = "";
  for (const f of ctxRef.numericFields()) { const o = document.createElement("option"); o.value = f.pointer; o.textContent = `${f.label} (now ${f.value})`; sel.append(o); }
  if ([...sel.options].some((o) => o.value === keep)) sel.value = keep;
  else { const push = ctxRef.numericFields().find((f) => f.pointer.endsWith("magnitude_n")); if (push) sel.value = push.pointer; }
  sel.onchange = setRange; setRange();
}
function setRange() {
  const { $ } = ctxRef;
  const p = $<HTMLSelectElement>("probe-param").value, b = ctxRef.robotInfo()?.bounds_profile ?? {};
  const R: [RegExp, number, number][] = [[/magnitude_n$/, 0.5, b.max_external_force_n ?? 15], [/friction_mu$/, 1.0, 0.05], [/mass_kg$/, 0.01, b.max_payload_kg ?? 0.3],
    [/strength_scale$/, 1.0, 0.3], [/scale$/, 1.0, 4.0], [/duration_s$/, 0.05, 0.5]];
  const m = R.find(([re]) => re.test(p)) ?? [null, 0, 1];
  $<HTMLInputElement>("probe-lo").value = String(m[1]); $<HTMLInputElement>("probe-hi").value = String(m[2]);
}

function showCommit(ch: any) {
  const { $ } = ctxRef;
  const btn = $<HTMLButtonElement>("ch-start");
  if (ch.finished) {
    $("ch-play").style.display = "none"; $("ch-setup").style.display = "";
    btn.disabled = false; btn.textContent = "Start a new challenge"; challengeId = ""; return;
  }
  $("ch-setup").style.display = "none";
  $("ch-play").style.display = "block"; $("ch-commit").textContent = ch.next_ai_commit; $("ch-commit").title = ch.next_ai_commit;
  $<HTMLTextAreaElement>("ch-text").value = "";
  btn.disabled = true; btn.textContent = `Round ${ch.rounds.length + 1} of ${ch.rounds_total} — write your attack above`;
}
async function sha256(text: string) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return "sha256:" + [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function refreshPolicies() {
  const { $ } = ctxRef;
  const reg = await fetch("/api/policies").then((r) => r.json());
  $("pol-list").innerHTML = reg.policies.map((p: any) => {
    const trained = p.origin === "trained_here";
    const canPromote = !p.live && (!trained || p.gate?.passed);
    return `<div class="pcard ${p.live ? "live" : ""}"><div class="pcard-h"><b>${esc(p.policy_id)}</b>${p.live ? '<span class="pill live">live</span>' : ""}
        ${trained ? '<span class="pill warn">trained here</span>' : '<span class="pill na">from the robot authors</span>'}
        ${p.gate ? (p.gate.passed ? '<span class="pill ok">gate passed</span>' : '<span class="pill bad">gate failed</span>') : ""}</div>
      <p>${esc(String(p.display_name ?? "").slice(0, 110))}${p.parent_policy_id ? ` · parent ${esc(p.parent_policy_id)}` : ""}</p>
      ${canPromote ? `<button class="btn" data-promote="${esc(p.policy_id)}">Make live…</button>` : trained && !p.gate?.passed && !p.live ? `<p>Cannot be made live: it did not pass the promotion gate.</p>` : ""}</div>`;
  }).join("") + `<div class="changelog">Recent changes: ${reg.changelog.slice(-3).reverse().map((c: any) => `${esc(c.at.slice(0, 16).replace("T", " "))} ${esc(c.event)} ${esc(c.policy_id ?? c.live ?? "")}`).join(" · ")}</div>`;
  $("pol-list").querySelectorAll<HTMLButtonElement>("[data-promote]").forEach((b) => (b.onclick = () => promote(b.dataset.promote!)));
  const suites = await fetch("/api/suites").then((r) => r.json());
  const pols = reg.policies.map((p: any) => p.policy_id);
  $("suite-list").innerHTML = suites.map((s: any) => `<div class="pcard"><div class="pcard-h"><b style="font-family:var(--sans)">${esc(s.title)}</b></div>
      <p>${esc(s.role.replace(/_/g, " "))} · ${s.n_scenarios} scenario${s.n_scenarios === 1 ? "" : "s"} × ${s.n_seeds} seeds · sealed <span class="mono">${esc(s.digest.slice(7, 19))}</span></p>
      <div class="row"><button class="btn" data-suite="${s.suite_id}">Run on ${esc(reg.live)}</button>
      <select data-suite-b="${s.suite_id}"><option value="">Compare with…</option>${pols.filter((p: string) => p !== reg.live).map((p: string) => `<option>${esc(p)}</option>`).join("")}</select></div></div>`).join("");
  $("suite-list").querySelectorAll<HTMLButtonElement>("[data-suite]").forEach((b) => (b.onclick = async () => { const r = await post(`/api/suites/${b.dataset.suite}/run`, { policies: [reg.live] }); r.ok ? ctxRef.follow(r.body) : refusal(ctxRef, r.body); }));
  $("suite-list").querySelectorAll<HTMLSelectElement>("[data-suite-b]").forEach((s) => (s.onchange = async () => { if (!s.value) return; const r = await post(`/api/suites/${s.dataset.suiteB}/run`, { policies: [reg.live, s.value] }); s.value = ""; r.ok ? ctxRef.follow(r.body) : refusal(ctxRef, r.body); }));
  const lib = await fetch("/api/library").then((r) => r.json());
  $("lib-list").innerHTML = `${lib.slice(0, 80).map((f: any) => `<div class="lib-row"><div class="t"><a class="runlink-row" data-run="${f.run_id}" title="Replay this run">${esc(f.title)}</a><span class="muted">${esc(f.policy_id)} · seed ${f.seed}${f.author_kind ? ` · ${esc(f.author_kind)}` : ""}</span></div>${f.upright_at_end ? '<span class="pill warn">got up</span>' : '<span class="pill bad">down</span>'}</div>`).join("")}`;
  const head = $("lib-list").previousElementSibling as HTMLElement;
  if (head && head.classList.contains("step-h")) head.innerHTML = `Failure library <span class="step-hint">${lib.length} verified knock-downs</span>`;
  $("lib-list").querySelectorAll<HTMLElement>("a[data-run]").forEach((a) => (a.onclick = () => ctxRef.openRun(a.dataset.run!)));
}
async function promote(pid: string) {
  const reason = await dialog({ title: `Make ${pid} the live policy?`, ok: "Make live",
    body: `<p>This is your decision. Every later test that uses the live policy will use <b>${esc(pid)}</b>.</p><p class="muted">Your reason is recorded in the changelog.</p>`,
    input: { placeholder: "Reason (recorded)" } });
  if (reason === null) return;
  const r = await post(`/api/policies/${pid}/promote`, { confirm: true, reason });
  if (!r.ok) await notice("Not promoted", esc(r.body.detail));
  refreshPolicies();
}

export async function retrain(spec: any) {
  const st = await fetch("/api/train/status").then((r) => r.json());
  if (!st.available) return notice("Retraining is not available", `<p>${esc(st.detail)}</p>`);
  const it = await dialog({ title: "Retrain on this failure", ok: "Start training",
    body: `<p>A genuine PPO fine-tune of <b>${esc(st.parent)}</b> on this failure, with the robot authors' own training stack, on this computer's CPU (about ${st.seconds_per_iteration_estimate_per_64_envs} s per iteration at 64 environments).</p>
      <p>Afterwards a gate compares it with its parent on the failure, normal walking, the regression suite and a held-out suite. Only a candidate that passes can be made live — by you.</p>
      <p class="muted">At CPU scale (about 0.1 % of the robot authors' GPU training) improvement is unlikely; the gate will say so.</p><b>Iterations</b>`,
    input: { value: "20" } });
  if (!it) return;
  const r = await post("/api/train", { spec, iterations: parseInt(it, 10), num_envs: 64 });
  r.ok ? ctxRef.follow(r.body) : refusal(ctxRef, r.body);
}

// ---------------------------------------------------------------- result renderers for the workspace job kinds
const modelText = (summary: string | null, withheld: string | null, author = "model-written; every number checked against the data") =>
  summary ? `<div class="modeltext">${esc(summary)}</div><div class="muted">${esc(author)}</div>` : `<p class="muted">${esc(withheld ?? "")}</p>`;

export function renderModeResult(j: Job): boolean {
  const { $ } = ctxRef;
  const res: any = (j as any).result ?? {};
  const box = $("headline");
  const replay = res.replay_checked ? `<p class="muted">${res.replay_identical}/${res.replay_checked} runs re-executed and bit-identical.</p>` : "";
  if (j.kind === "suite") {
    if (!res.rows) return true;
    const pols = Object.keys(res.overall);
    box.innerHTML = `<div class="res-card"><h4>${esc(res.title)}</h4><div class="lede">${esc(res.role.replace(/_/g, " "))} · sealed ${esc(res.digest.slice(7, 19))}</div>
      <table><tr><th>scenario</th>${pols.map((p) => `<th class="num">${esc(p)}</th>`).join("")}</tr>${res.rows.map((r: any) => `<tr><td>${esc(r.title)}</td>${pols.map((p) => `<td class="num">${r.policies[p].knocked_down}/${r.policies[p].n}</td>`).join("")}</tr>`).join("")}
      <tr><th>knocked down overall</th>${pols.map((p) => `<th class="num">${pct(res.overall[p].rate)}<br><span class="muted">${pct(res.overall[p].ci[0])}–${pct(res.overall[p].ci[1])}</span></th>`).join("")}</tr></table>
      ${res.overall_comparison ? `<p class="muted">Paired over all scenarios: only ${esc(res.overall_comparison.baseline)} fell ${res.overall_comparison.baseline_only_fell}× · only ${esc(res.overall_comparison.candidate)} fell ${res.overall_comparison.candidate_only_fell}× · exact McNemar p = ${res.overall_comparison.p_value}</p>` : ""}${replay}</div>`;
    return true;
  }
  if (j.kind === "probe") {
    const f = res.finding;
    box.innerHTML = `<div class="res-card"><h4>Single-knob search</h4>${res.budget ? `<div class="lede">${res.tested} candidates · population ${res.budget.popsize} × ${res.budget.generations} generations × ${res.budget.seeds_per_candidate} seeds · a candidate fails at ≥ ${pct(res.fail_rate_threshold ?? 0.75)}</div>` : ""}
      ${f ? `<p><span class="pill ${f.confirmed ? "bad" : "na"}">${f.confirmed ? "confirmed failure" : "not confirmed"}</span></p>
        <p><b>${f.confirmed ? "Smallest failure found" : "Best search candidate"}:</b> ${res.params.map((p: any, i: number) => `${esc(p.label)} = <b class="mono">${f.values[i]}</b>`).join(", ")} <span class="muted">(size ${f.size})</span>
        ${res.params.some((p: any) => p.oriented) ? '<br><span class="muted">One search range was reversed: its "least disturbing" end was the larger disturbance.</span>' : ""}</p>
        <p>Checked on 16 new seeds: knocked down <b>${f.confirm.knocked_down}/${f.confirm.n}</b>, upright at the end ${f.confirm.upright_at_end}/${f.confirm.n}.<br><span class="muted">${esc(f.confirm_rule ?? "")}${f.confirmed ? "" : " — the search over-fitted its few seeds"}</span></p><p>${runLinks(f.confirm_runs)}</p>`
        : res.budget ? "<p>No candidate reached the knock-down threshold within the budget.</p>" : ""}
      ${res.budget ? `<table><tr><th>search</th><th class="num">best failure size</th></tr><tr><td>CMA-ES</td><td class="num">${res.cmaes_best?.size ?? "none"}</td></tr><tr><td>random, same budget</td><td class="num">${res.random_best?.size ?? "none"}</td></tr></table><p class="muted">Smaller is better. Compare with random search before trusting the search.</p>` : ""}${replay}</div>`;
    bindRunLinks(box); return true;
  }
  if (j.kind === "autopilot") {
    if (!res.findings) return true;
    const confirmed = res.findings.filter((f: any) => f.found).length;
    box.innerHTML = `<div class="res-card"><h4>Automated probing</h4><div class="lede">${esc(res.goal)}</div>
      <p><b>${confirmed}</b> confirmed failure${confirmed === 1 ? "" : "s"} from ${res.findings.length} ideas.</p>
      ${modelText(res.summary, res.summary_withheld_reason)}
      <table><tr><th>idea</th><th>result</th></tr>${res.findings.map((f: any) => `<tr><td><span class="pill acc">round ${f.round}</span> ${esc(f.request)}<br><span class="muted">${esc(f.why)}</span></td>
        <td>${f.refused ? `<span class="pill na">refused</span><br><span class="muted">${esc(f.refused)}</span>`
          : f.search_candidate_not_confirmed ? `<span class="pill na">not confirmed</span><br><span class="muted">${pct(f.confirmed_rate)} of ${f.confirmed_n} new seeds; needs ≥ 50 %</span><br>${runLinks(f.confirm_runs, 2)}`
          : f.found ? `<span class="pill bad">knocked down</span><br>${Object.entries(f.minimal_values).map(([k, v]) => `${esc(k)} <b class="mono">${v}</b>`).join("<br>")}<br><span class="muted">${pct(f.confirmed_rate)} of ${f.confirmed_n} new seeds · size ${f.size}</span><br>${runLinks(f.confirm_runs, 2)}`
          : '<span class="pill ok">no failure</span>'}</td></tr>`).join("")}</table>${replay}</div>`;
    bindRunLinks(box); return true;
  }
  if (j.kind === "audit") {
    if (!res.hazards) return true;
    const c = res.counts;
    box.innerHTML = `<div class="res-card"><h4>Context audit</h4><div class="lede">${esc(res.description)}</div>
      <p>${c.tested} tested on <b>${esc(res.policy ?? "")}</b> · <b style="color:var(--bad)">${c.knocked_down} knocked down</b> · <b style="color:var(--ok)">${c.passed} passed</b> · ${c.not_testable} not testable <span class="muted">(pass = ${esc(res.pass_rule)})</span></p>
      <table><tr><th>hazard</th><th>result</th></tr>${res.hazards.map((h: any) => `<tr><td>${esc(h.hazard)}<br><span class="muted">“${esc(h.motivated_by)}”</span></td><td>${!h.tested ? `<span class="pill na">not testable</span><br><span class="muted">${esc(h.why)}</span>` : `<span class="pill ${h.verdict === "passed" ? "ok" : "bad"}">${h.verdict}</span><br><span class="mono">${h.knocked_down}/${h.n}</span> <span class="muted">knocked down</span><br>${runLinks(h.runs, 2)}`}</td></tr>`).join("")}
      ${res.not_testable.map((n: any) => `<tr><td>${esc(n.hazard)}</td><td><span class="pill na">not testable</span><br><span class="muted">${esc(n.why)}</span></td></tr>`).join("")}</table>
      ${modelText(res.summary, res.summary_withheld_reason)}
      <p class="caveat">${esc(res.caveat)}</p>${replay}</div>`;
    bindRunLinks(box); return true;
  }
  if (j.kind === "challenge") {
    if (!res.rounds) return true;
    const lead = res.totals.human > res.totals.ai ? "you lead" : res.totals.ai > res.totals.human ? "the model leads" : "level";
    box.innerHTML = `<div class="res-card"><h4>Matched challenge${res.hard ? " · hard" : ""}</h4><div class="lede">policy ${esc(res.policy)} · ${res.rounds.length}/${res.rounds_total} rounds</div>
      <div class="score"><b>${res.totals.human} – ${res.totals.ai}</b><span>you – model · ${res.finished ? (lead === "level" ? "a draw" : lead.replace("lead", "won").replace("leads", "won")) : lead}</span></div>
      <table><tr><th>round</th><th>you</th><th>model</th></tr>${res.rounds.map((r: any) => `<tr><td>${r.round}<br><span class="pill ${r.winner === "human" ? "ok" : r.winner === "ai" ? "bad" : "na"}">${r.winner === "human" ? "you" : r.winner === "ai" ? "model" : "draw"}</span></td>
      <td>${esc(r.human_text)}<br>${r.human.valid ? `<b class="mono">${r.human.score}</b> <span class="muted">= ${pct(r.human.rate)} × (1 − ${r.human.size})</span><br>${runLinks(r.human.runs, 2)}` : `<span class="muted">refused: ${esc(r.human.note)} → 0</span>`}</td>
      <td>${esc(r.ai_say)}<br>${r.ai.valid ? `<b class="mono">${r.ai.score}</b> <span class="muted">= ${pct(r.ai.rate)} × (1 − ${r.ai.size})</span><br>${runLinks(r.ai.runs, 2)}` : '<span class="muted">refused → 0</span>'}<br><a class="runlink verify" data-r="${r.round}">verify seal</a> <span id="seal-${r.round}" class="muted"></span></td></tr>`).join("")}</table>
      <p class="muted">${esc(res.scoring_rule)}</p>${res.finished ? "" : `<p class="muted">Next attack sealed: <span class="mono">${esc((res.next_ai_commit ?? "").slice(0, 23))}…</span></p>`}</div>`;
    bindRunLinks(box);
    box.querySelectorAll<HTMLElement>("a.verify").forEach((a) => (a.onclick = async () => {
      const r = res.rounds[parseInt(a.dataset.r!, 10) - 1];
      const out = ctxRef.$(`seal-${r.round}`);
      if (!globalThis.crypto?.subtle) {   // only available on localhost or https (not on a plain-http LAN address)
        out.textContent = "this page cannot hash here (needs localhost or https); check the SHA-256 of the revealed text with any tool: ";
        const pre = document.createElement("code"); pre.textContent = r.ai_sealed; out.append(pre); return;
      }
      const h = await sha256(r.ai_sealed);
      out.textContent = h === r.ai_commit ? "✓ matches the seal shown before your move" : "✗ MISMATCH";
    }));
    return true;
  }
  if (j.kind === "train") {
    const t = res.training, g = res.gate;
    box.innerHTML = `<div class="res-card"><h4>Retraining · genuine PPO fine-tune</h4>
      ${t ? `<p>New policy <b class="mono">${esc(t.policy_id)}</b> from ${esc(t.parent_policy_id)}: ${t.iterations} iterations × ${t.num_envs} environments = ${t.env_steps.toLocaleString()} steps in ${Math.round(t.wall_time_s / 60)} min on CPU. Mean reward ${t.mean_reward_first_last?.map((x: number) => x.toFixed(2)).join(" → ") ?? "—"}.</p>
        <p class="muted">${Object.values(t.mapping).map((x: any) => esc(x)).join(" · ")}</p><p class="muted">${esc(t.scale_note)}</p><p class="muted mono small">checkpoint ${esc(t.checkpoint_digest.slice(7, 19))} · policy ${esc(t.onnx_digest.slice(7, 19))}</p>` : "<p>Training…</p>"}
      ${g ? `<div class="gate"><div class="gate-h">Promotion gate ${g.passed ? '<span class="pill ok">passed</span>' : '<span class="pill bad">failed</span>'}</div>
        ${g.replay ? `<p class="muted">${g.replay.identical}/${g.replay.checked} gate runs re-executed bit for bit${g.replay.identical === g.replay.checked ? "" : " — NOT all reproducible, so the gate cannot pass"}</p>` : ""}
        ${g.checks.map((c: any) => `<div class="check"><span class="pill ${c.passed ? "ok" : "bad"}">${c.passed ? "pass" : "fail"}</span><div><b>${esc(c.name)}</b><br><span class="muted">${esc(c.detail)}</span></div></div>`).join("")}
        ${g.passed ? `<button id="promote-btn" class="btn primary block-sm">Make ${esc(t.policy_id)} live… (your decision)</button>` : `<p class="muted">The candidate stays registered for inspection but cannot be made live.</p>`}</div>` : ""}</div>`;
    const pb = document.getElementById("promote-btn"); if (pb) pb.onclick = () => promote(t.policy_id);
    return true;
  }
  return false;
}
