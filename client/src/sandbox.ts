// Live bench (M-23, M-04/M-05): the host simulates in real time and streams poses; this page only draws them and
// sends inputs. Pointer forces are exact applied forces set by the drag (capped by the host); they are not measurements.
// Headset pushes go through the host's contact model and come back as ESTIMATED forces (xr.ts).
import { decodeF32 } from "./api";
import type { Viewer } from "./viewer";
import type { LiveLink } from "./xr";
import { dialog, esc } from "./ui";

const STATUS_CODE: Record<string, number> = { stable: 0, disturbed: 1, fallen: 2, unstable_reset: 1 };
const GAIN_N_PER_M = 60;          // drag of 10 cm -> 6 N
const SEND_EVERY_MS = 33;
const STALE_MS = 1000;            // M-04 D-6: no host state for this long -> shown as disconnected, not live

export function initSandbox(viewer: Viewer, $: <T extends HTMLElement = HTMLElement>(id: string) => T, policies: string[], onCapture?: (spec: any, note: string) => void) {
  let ws: WebSocket | null = null;
  let sessionId: string | null = null;
  let mapping: any = null;
  let maxForce = 15;
  let dragging: number | null = null;
  let lastSend = 0;
  let lastState: any = null;
  let lastStateAt = 0;
  let wanted = false;           // the user is in the Live bench (reconnect on loss)
  let shownPushes = "";
  const a = $<HTMLSelectElement>("sb-a"), b = $<HTMLSelectElement>("sb-b");
  function setPolicies(list: string[]) {           // M-21: the chosen robot's policies; B stays optional
    a.innerHTML = list.map((p) => `<option>${esc(p)}</option>`).join("");
    b.innerHTML = `<option value="">— none —</option>` + list.map((p) => `<option>${esc(p)}</option>`).join("");
    b.value = "";
  }
  setPolicies(policies);
  const q = new URLSearchParams(location.search);
  if (q.get("b")) b.value = q.get("b")!;

  const send = (m: any) => { if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(m)); };
  const info = (t: string) => ($("sb-info").textContent = t);
  const link: LiveLink = { send, sessionId: () => sessionId, mapping: () => mapping, ensureStarted: () => { if (!ws) start(); }, onState: [], onTimeSync: [] };

  function setBadge(kind: "live" | "lost" | "ended", input?: string) {
    const m = $("mode");
    if (kind === "live") { m.textContent = `Live simulation · ${input ?? "desktop pointer input"}`; m.className = "datamode live"; }
    else if (kind === "lost") { m.textContent = "Disconnected · last pose shown is not live"; m.className = "datamode lost"; }
    else { m.textContent = "Live session ended"; m.className = "datamode"; }
  }

  function stop() {
    if (ws) { send({ type: "save" }); const w = ws; setTimeout(() => w.close(), 150); }
  }
  function start() {
    stop();
    wanted = true;
    const pols = [a.value, ...(b.value && b.value !== a.value ? [b.value] : [])];
    viewer.enterLive(pols.length);
    sessionId = null; lastState = null; shownPushes = "";
    const sock = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/sandbox`);
    ws = sock;
    sock.onopen = () => sock.send(JSON.stringify({ type: "start", policies: pols, snapshot_hz: 25 }));
    sock.onmessage = (ev) => {
      const m = JSON.parse(ev.data);
      if (m.type === "welcome") {
        sessionId = m.session_id; maxForce = m.max_force_n; mapping = m.contact_mapping_doc;
        setBadge("live");
        info(`session ${m.session_id.slice(0, 8)}`);
        $("xr-mapping").textContent = m.contact_mapping ? `Contact model ${m.contact_mapping} (forces estimated)` : "";
        sendCommand();
        const ap = q.get("autopush");
        if (ap) setTimeout(() => send({ type: "quick_push", side: ap, magnitude_n: parseFloat(q.get("n") ?? "7"), duration_s: 0.2 }), parseFloat(q.get("at") ?? "2") * 1000);
      } else if (m.type === "state") {
        if (!wanted || ws !== sock) return;            // a late frame after leaving the bench must not relabel the view
        lastState = m; lastStateAt = performance.now();
        const robots = m.robots.map((r: any) => ({ xpos: decodeF32(r.xpos), xquat: decodeF32(r.xquat), status: STATUS_CODE[r.status] ?? 0, force: r.force_world_n }));
        viewer.pushLive(m.sim_time_s, robots, m.snapshot_hz ?? 25);
        viewer.setObjects(m.objects?.objects ?? null);
        for (const cb of link.onState) cb(m);
        renderHud(m);
        renderObjects(m.objects ?? null);
        renderCapture(m.capture ?? null);
        lastPanels = m.panels ?? [];
        renderPanels(lastPanels);
        if (m.env) {
          $("env-now").textContent = `gravity ${m.env.gravity_mps2} m/s² · floor friction ${m.env.friction_mu} · slope ${m.env.slope_deg[0]}° / ${m.env.slope_deg[1]}°`;
          viewer.setSurface(m.env.friction_mu);          // the floor turns ice-blue when slippery (desktop and headset)
        }
        renderLoop(m);
      } else if (m.type === "time_sync") {
        for (const cb of link.onTimeSync) cb(m);
      } else if (m.type === "saved") {
        info(`saved ${m.session_id.slice(0, 8)} · re-executing to verify…`);
        fetch(`/api/sandbox/${m.session_id}/verify`, { method: "POST" }).then((r) => r.json()).then((v) =>
          info(`session ${m.session_id.slice(0, 8)}: ${v.steps} steps re-executed headless: ${v.identical ? "identical, bit for bit" : "NOT identical"}`));
      } else if (m.type === "capture_started" || m.type === "capture_saved") { refreshCaptures(); }
      else if (["object_proposal", "env_proposal", "motion_proposal", "test_proposal", "retrain_proposal", "combo_proposal"].includes(m.type)) renderProposal(m);
      else if (["object_queued", "env_queued", "motion_queued", "test_started", "retrain_queued", "combo_queued"].includes(m.type)) {
        $("ob-proposal").innerHTML = "";
        if (m.type === "retrain_queued" && m.capture_id) refreshCaptures();
      }
      else if (m.type === "retrain_started") info(`retraining started (job ${m.job_id.slice(0, 8)}): see the Retrain view`);
      else if (m.type === "refused") { info(`refused: ${m.message}`); $("ob-msg").textContent = m.message; }
      else if (m.type === "device_ack") info(`${m.action.replace(/_/g, " ")}: ${m.message}`);      // "sent" and "confirmed" stay distinct
      else if (m.type === "error") info(`host: ${m.message}`);
    };
    sock.onclose = () => {
      if (ws === sock) ws = null;
      if (lastState && viewer.live) setBadge(wanted ? "lost" : "ended");
    };
  }

  function renderHud(m: any) {
    const r0 = m.robots[0];
    setBadge("live", m.input.startsWith("desktop pointer") ? "desktop pointer input" : m.input.split(":")[0]);
    $("hud-t").textContent = `t ${m.sim_time_s.toFixed(2)} s`;
    const st = $("hud-status"); st.textContent = r0.status.replace("fallen", "knocked down").replace("_", " "); st.className = `status s${STATUS_CODE[r0.status] ?? 0}`;
    $("hud-tilt").textContent = `tilt ${Math.round(r0.tilt_deg)}°`;
    $("hud-seed").textContent = m.robots.map((r: any, k: number) => `${k ? "B" : "A"} ${r.policy_id}: ${r.knockdowns} knock-down${r.knockdowns === 1 ? "" : "s"}${r.unstable_events ? `, ${r.unstable_events} unstable reset` : ""}`).join(" · ");
    const f = Math.hypot(...r0.force_world_n);
    const est = (r0.proxies ?? []).map((p: any) => Math.hypot(...p.contact_force_est_n)).reduce((x: number, y: number) => Math.max(x, y), 0);
    const fl = $("forcelabel");
    if (f > 1e-6 && dragging !== null) { fl.style.display = "block"; fl.textContent = `${f.toFixed(1)} N · pointer (exact, capped ${maxForce} N)`; }
    else if (f > 1e-6) { fl.style.display = "block"; fl.textContent = `${f.toFixed(1)} N · quick push (exact)`; }
    else if (est > 0.05) { fl.style.display = "block"; fl.textContent = `≈ ${est.toFixed(1)} N · contact (estimated, ${m.embodied.contact_mapping})`; fl.style.left = "50%"; fl.style.top = "18%"; }
    else fl.style.display = "none";
    for (const [id, p] of [["lab-a", viewer.labels.a], ["lab-b", viewer.labels.b]] as const) {
      const el = $(id); if (p) { el.style.display = "block"; el.style.left = `${p.x}px`; el.style.top = `${p.y}px`; } else el.style.display = "none";
    }
    const budget = m.drag_impulse_n_s[dragging ?? 0] ?? 0;
    $("sb-budget").style.width = `${Math.min(100, (100 * budget) / m.max_impulse_n_s)}%`;
    const e = m.embodied;
    const xr = e && e.xr_received ? ` · ${e.xr_received} XR samples${e.xr_rejected ? `, ${e.xr_rejected} rejected` : ""}` : "";
    info(`session ${m.session_id.slice(0, 8)} · step ${m.step}${m.overruns ? ` · ${m.overruns} late steps` : ""}${m.paused ? " · STOPPED" : ""}${xr}`);
    renderPushes(e?.pushes ?? []);
    renderProtocol(e?.protocol ?? null);
  }

  // ---- motion, "test this", "retrain on this" (2026-12-05): status under the environment line
  let loopKey = "";
  function renderLoop(m: any) {
    let el = document.getElementById("loop-now");
    if (!el) {
      el = document.createElement("div"); el.id = "loop-now"; el.className = "small";
      $("env-now").after(el);
    }
    const mo = m.motion, te = m.loop?.test, rt = m.loop?.retrain;
    const parts: string[] = [];
    if (mo?.active) parts.push(`<b>Walking:</b> ${esc(mo.summary)}${mo.measured?.text ? ` · ${esc(mo.measured.text)}` : ""} <span class="muted">(commanded path; the policy decides the steps)</span>`);
    if (te) parts.push(te.status === "done"
      ? `<b>Test:</b> knocked down ${te.knocked_down}/${te.n} (95% CI ${Math.round(te.ci[0] * 100)}–${Math.round(te.ci[1] * 100)}%) · ${te.replay_identical}/${te.n} replays identical · live bench late steps during the test: ${te.live_overruns_during_test} · job ${esc(te.job_id.slice(0, 8))}`
      : te.status === "error" ? `<b>Test failed:</b> ${esc(te.error ?? "")}` : `<b>Test:</b> ${esc(te.status)} ${te.done}/${te.total || 16}…`);
    if (rt) parts.push(`<b>Retrain:</b> ${esc(rt.state)}${rt.phase ? ` · ${esc(rt.phase)}` : ""}${rt.state === "queued" ? ` <button class="btn small" id="loop-train-now">Start now</button> <span class="muted">(nobody in VR: training uses every core for about 50 min)</span>` : ""}`);
    const key = parts.join("|");
    if (key === loopKey) return;
    loopKey = key;
    el.innerHTML = parts.join("<br>");
    const b = document.getElementById("loop-train-now");
    if (b) b.onclick = () => send({ type: "retrain_start_now" });
  }

  // ---- objects (M-09): proposals are shown with every number and the limits before anything is placed
  let shownObjects = "";
  function fmtObj(o: any) {
    const s = o.size_m.map((v: number) => `${(v * 100).toFixed(1)}`).join(" × ");
    const sizeLabel = o.shape === "sphere" ? `radius ${s} cm` : o.shape === "box" ? `half-sizes ${s} cm` : `radius × half-length ${s} cm`;
    return `${esc(o.shape)}, ${sizeLabel}, ${(o.mass_kg * 1000).toFixed(0)} g${o.friction_mu !== undefined ? `, friction ${o.friction_mu}` : ""}`;
  }
  function renderProposal(p: any) {
    const box = $("ob-proposal");
    const isEnv = p.type !== "object_proposal";          // environment, motion, test and retrain proposals
    const where = p.object ? (p.object.placement.kind === "in_hand" ? `in your ${p.object.placement.side} hand (needs that hand tracked)`
      : `at (${p.object.placement.pose.position_m.map((v: number) => v.toFixed(2)).join(", ")}) m`) : "";
    box.innerHTML = `<div class="ob-prop ${p.status}"><div><b>${esc(p.summary ?? p.op)}</b> <span class="pill ${p.status === "valid" ? "ok" : "bad"}">${p.status}</span></div>
      ${p.object ? `<div class="small">${fmtObj(p.object)} · ${esc(where)}</div>` : ""}
      ${p.problems.length ? `<div class="err small">${p.problems.map(esc).join("<br>")}</div>` : ""}
      <div class="small muted">${isEnv ? "checked against this robot's limits · nothing changes until you accept" : `limits ${esc(p.limits)} · nothing is placed until you accept`}</div>
      <div class="btnrow">${p.status === "valid" ? `<button class="btn small primary" id="ob-accept">Accept</button>` : ""}<button class="btn small" id="ob-reject">Dismiss</button></div></div>`;
    $("ob-reject").onclick = () => { send({ type: isEnv ? "proposal_dismiss" : "object_reject", proposal_id: p.proposal_id }); box.innerHTML = ""; };
    const acceptType = p.type === "env_proposal" ? "env_accept" : p.type === "object_proposal" ? "object_accept" : "proposal_accept";
    if (p.status === "valid") $("ob-accept").onclick = () => send({ type: acceptType, proposal_id: p.proposal_id });
  }
  function renderObjects(o: any) {
    if (!o) return;
    $("ob-limits").textContent = o.limits;
    const key = JSON.stringify([o.objects.map((x: any) => [x.object_id, x.held_by]), o.impacts.map((i: any) => [i.impact_id, i.outcome]), o.message, o.pending_in_hand]);
    if (key === shownObjects) return;
    shownObjects = key;
    $("ob-list").innerHTML = o.objects.map((x: any) => `<div class="ob-item"><span><b>${esc(x.object_id)}</b> <span class="muted">${fmtObj(x)}</span>${x.held_by ? ` <span class="pill acc">held · ${esc(x.held_by.replace(/-/g, " "))}</span>` : ""}</span>
        <button class="btn small" data-remove="${esc(x.object_id)}">Remove</button></div>`).join("")
      + o.impacts.slice().reverse().map((i: any) => `<div class="ob-impact">${esc(i.object_id)} hit ${esc(Object.keys(i.bodies).join(", "))}: peak ≈ ${i.peak_force_est_n.toFixed(1)} N, ${i.impulse_est_n_s.toFixed(2)} N·s <span class="est">estimated · solver contact force</span> <span class="pill ${i.outcome === "knocked_down" ? "bad" : i.outcome === "stayed_up" ? "ok" : "na"}">${esc(i.outcome.replace("_", " "))}</span></div>`).join("");
    $("ob-list").querySelectorAll<HTMLButtonElement>("button[data-remove]").forEach((b) => (b.onclick = () => send({ type: "object_propose", text: `remove ${b.dataset.remove}` })));
    if (o.message) $("ob-msg").textContent = o.message + (o.pending_in_hand ? ` (waiting: ${o.pending_in_hand})` : "");
  }
  $("ob-propose").addEventListener("click", () => { const t = $<HTMLInputElement>("ob-text").value.trim(); if (t) send({ type: "say", text: t }); });
  $<HTMLInputElement>("ob-text").addEventListener("keydown", (e) => { if (e.key === "Enter") $("ob-propose").click(); });
  $("ob-presets").addEventListener("click", (e) => { const b = (e.target as HTMLElement).closest<HTMLButtonElement>("button[data-t]"); if (b) send({ type: "say", text: b.dataset.t }); });

  // ---- recording (M-13, DEC-024): only between Record and Stop; local only; delete any time
  const captureRequest = () => ({ scopes: [...document.querySelectorAll<HTMLInputElement>(".cap-scopes input[data-scope]")].filter((c) => c.checked).map((c) => c.dataset.scope!),
                                  subject_ref: $<HTMLInputElement>("cap-subject").value.trim() });
  (link as any).captureRequest = captureRequest;
  let recording = false;
  function renderCapture(c: any) {
    if (!c) return;
    recording = c.recording;
    const btn = $("cap-toggle");
    btn.textContent = c.recording ? "■ Stop recording" : "● Record";
    btn.classList.toggle("on", c.recording);
    document.querySelectorAll<HTMLInputElement>(".cap-scopes input, #cap-subject").forEach((i) => (i.disabled = c.recording));
    const mmss = (x: number) => `${Math.floor(x / 60)}:${String(Math.floor(x % 60)).padStart(2, "0")}`;
    $("cap-status").innerHTML = c.recording ? `<span class="rec-dot">● RECORDING</span> ${mmss(c.seconds)} · ${c.samples} samples · ${esc(c.scopes.join(", ").replace(/_/g, " "))}`
      : c.last_saved ? `Saved ${esc(c.last_saved.capture_id.slice(0, 8))} (${c.last_saved.duration_s} s, ended by ${esc(c.last_saved.ended_by)})` : "";
  }
  let capPoll: number | null = null;
  function retrainLine(rt: any): string {          // a retraining job started from a recording (headset or this list)
    if (!rt) return "";
    const st = rt.status ?? rt.state;
    const txt = st === "queued" ? "retraining queued: starts when the headset leaves VR"
      : st === "done" ? (rt.gate_passed ? `retrained → ${esc(rt.candidate ?? "candidate")}: gate passed, you may promote it (Policies)` : `retrained → ${esc(rt.candidate ?? "candidate")}: gate failed, not offered for promotion`)
      : st === "error" ? `retraining failed: ${esc(rt.phase ?? "")}`
      : `retraining: ${esc(rt.phase ?? st)}${rt.total ? ` (${rt.done}/${rt.total})` : ""}`;
    return `<div class="small"><span class="pill ${st === "done" ? (rt.gate_passed ? "ok" : "bad") : st === "error" ? "bad" : "acc"}">retrain</span> ${txt}${rt.job_id ? ` <span class="muted mono">job ${esc(rt.job_id.slice(0, 8))}</span>` : ""}</div>`;
  }
  async function refreshCaptures() {
    const r = await fetch("/api/captures").then((x) => x.json()).catch(() => ({ captures: [] }));
    const shown = r.captures.slice(0, 8);
    $("cap-list").innerHTML = shown.map((c: any) => {
      const ps = c.pushes;
      const pushTxt = ps ? ` · <b>${ps.n} push${ps.n === 1 ? "" : "es"}</b>${ps.n ? `, ${ps.knocked_down} knocked it down` : ""}${ps.pending ? ` (${ps.pending} being judged)` : ""}${ps.peak_est_n != null ? `, peak ${ps.peak_est_n.toFixed(1)} N <span class="est">estimated</span>` : ""}` : "";
      const canTrain = ps && ps.knocked_down > 0 && !(c.retrain && !["done", "error"].includes(c.retrain.status ?? c.retrain.state));
      return `<div class="ob-item"><span><b class="mono">${esc(c.capture_id.slice(0, 8))}</b> <span class="muted">${esc(c.created_at.replace("T", " ").replace("Z", ""))} · ${c.duration_s ?? "–"} s · ${c.bytes ? (c.bytes / 1e6).toFixed(1) + " MB" : ""} · ${esc(c.subject_ref)} · ${esc(c.device)}</span>${pushTxt}${retrainLine(c.retrain)}</span>
      <span class="btnrow">${canTrain ? `<button class="btn small primary" data-train="${esc(c.capture_id)}" title="Fine-tune the walking policy on the strongest push in this recording that knocked the robot down">Retrain on this recording</button>` : ""}<a class="btn small" href="/api/captures/${esc(c.capture_id)}/export.zip">Export</a><button class="btn small" data-del="${esc(c.capture_id)}">Delete</button></span></div>`;
    }).join("");
    $("cap-list").querySelectorAll<HTMLButtonElement>("button[data-train]").forEach((b) => (b.onclick = async () => {
      const pv = await fetch(`/api/captures/${b.dataset.train}/retrain`).then((x) => x.json()).catch(() => null);
      if (!pv) return info("could not read the recording");
      if (pv.problems?.length) return void dialog({ title: "Cannot retrain on this recording", body: `<p>${pv.problems.map(esc).join("<br>")}</p>`, ok: "Close" });
      const ok = await dialog({ title: "Retrain on this recording", ok: "Start training",
        body: `<p><b>${esc(pv.title)}</b></p><p>${esc(pv.summary)}.</p>
          <p class="muted">A genuine PPO fine-tune on this computer's CPU (about 0.1 % of the robot authors' GPU training): improvement is unlikely and the gate will say so. The live bench must not be in use while it runs.</p>` });
      if (!ok) return;
      const res = await fetch(`/api/captures/${b.dataset.train}/retrain`, { method: "POST" });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) return void dialog({ title: "Retraining refused", body: `<p>${esc(body.detail ?? res.statusText)}</p>`, ok: "Close" });
      info(`retraining started from recording ${b.dataset.train!.slice(0, 8)} (job ${body.job_id.slice(0, 8)})`);
      refreshCaptures();
    }));
    const running = shown.some((c: any) => c.retrain && !["done", "error"].includes(c.retrain.status ?? c.retrain.state));
    if (running && capPoll === null) capPoll = window.setInterval(refreshCaptures, 5000);
    if (!running && capPoll !== null) { clearInterval(capPoll); capPoll = null; }
    $("cap-list").querySelectorAll<HTMLButtonElement>("button[data-del]").forEach((b) => (b.onclick = async () => {
      if (!(await dialog({ title: "Delete this recording?", body: "Every file of this recording is removed from this computer. This cannot be undone.", ok: "Delete", danger: true }))) return;
      await fetch(`/api/captures/${b.dataset.del}`, { method: "DELETE" }); refreshCaptures();
    }));
  }
  $("cap-toggle").addEventListener("click", () => send(recording ? { type: "capture_stop" } : { type: "capture_start", ...captureRequest() }));
  refreshCaptures();

  // ---- control panels (M-19): proposed -> dry run -> armed by you -> disarmed (you, emergency stop, watchdog)
  let shownPanels = "";
  // M-20: the simulated instrument's notes are played here, by this browser (the device is a MOCK on the host)
  let audio: AudioContext | null = null;
  const heard = new Set<string>();
  function playDeviceEvents(panels: any[]) {
    for (const p of panels) for (const e of p.device?.events ?? []) {
      const k = `${p.connector_id}:${e.seq}`;
      if (heard.has(k)) continue;
      heard.add(k);
      if (e.note === undefined || p.state !== "armed") continue;
      try {
        audio ??= new AudioContext();
        const o = audio.createOscillator(), g = audio.createGain(), t = audio.currentTime;
        o.type = "triangle"; o.frequency.value = 440 * 2 ** ((e.note - 69) / 12);
        g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(Math.max(0.001, e.volume * 0.5), t + 0.02);
        g.gain.exponentialRampToValueAtTime(0.0001, t + e.duration_s);
        o.connect(g).connect(audio.destination); o.start(t); o.stop(t + e.duration_s + 0.05);
      } catch { /* no audio output: the panel still shows sent/confirmed */ }
    }
  }
  let lastPanels: any[] = [];
  function renderPanels(panels: any[]) {
    playDeviceEvents(panels);
    const key = JSON.stringify(panels.map((p) => [p.connector_id, p.state, p.problems, p.device?.notes_played, p.verification?.length, p.expires_in_s !== null ? Math.floor((p.expires_in_s ?? 0) / 60) : null]));
    if (key === shownPanels) return;
    shownPanels = key;
    $("pn-list").innerHTML = panels.slice().reverse().map((p) => `<div class="ob-prop ${p.problems.length ? "rejected" : ""}" data-cid="${esc(p.connector_id)}">
      <div><b>${esc(p.target.driver_id)}@${esc(p.target.driver_version)}</b>${p.target.device_ref ? ` · ${esc(p.target.device_ref)}` : ""} <span class="pill ${p.state === "armed" ? "live" : p.state === "dry_run_passed" ? "ok" : "na"}">${esc(p.state.replace(/_/g, " "))}</span></div>
      ${p.problems.length ? `<div class="err small">${p.problems.map(esc).join("<br>")}</div>` : ""}
      ${p.mock ? `<div class="small"><span class="pill na">MOCK device</span> simulated on the PC; this browser plays its notes · risk ${esc(p.risk?.class ?? "?")}</div>` : ""}
      ${p.device ? `<div class="small muted">device: ${p.device.notes_played} note${p.device.notes_played === 1 ? "" : "s"} played · volume ${p.device.volume}${p.verification?.length ? ` · last check: ${esc(p.verification.slice(-2).map((v: any) => `${v.kind.replace(/_/g, " ")} ${v.result}`).join(", "))}` : ""}</div>` : ""}
      ${p.state === "armed" && p.expires_in_s !== null ? `<div class="small muted">permission granted by you · expires in ${Math.ceil(p.expires_in_s / 60)} min</div>` : ""}
      ${p.controls.map((c: any) => c.input === "pinch"
        ? `<div class="pn-ctl">${esc(c.label)} <span class="muted">pinch with your ${esc(c.side ?? "left or right")} hand in the headset${c.output_range ? ` (${c.output_range[0]}–${c.output_range[1]} ${esc(c.unit)})` : ""}</span></div>`
        : c.kind === "continuous"
        ? `<label class="pn-ctl">${esc(c.label)} <span class="muted">${c.output_range ? `${c.output_range[0]}–${c.output_range[1]} ${esc(c.unit)}` : ""}</span><input type="range" min="0" max="1" step="0.01" value="0.5" data-b="${c.binding}" ${p.state === "armed" ? "" : "disabled"} /></label>`
        : `<button class="btn small" data-b="${c.binding}" ${p.state === "armed" ? "" : "disabled"}>${esc(c.label)}</button>`).join("")}
      <div class="btnrow">${p.state === "proposed" && !p.problems.length ? `<button class="btn small" data-act="panel_dry_run">Dry run</button>` : ""}${p.state === "dry_run_passed" || p.state === "disarmed" ? `<button class="btn small primary" data-act="${p.state === "disarmed" ? "panel_dry_run" : "panel_arm"}">${p.state === "disarmed" ? "Dry run again" : "Arm"}</button>` : ""}${p.state === "armed" ? `<button class="btn small" data-act="panel_disarm">Disarm</button>` : ""}</div></div>`).join("");
  }
  $("pn-list").addEventListener("click", (e) => {
    const el = (e.target as HTMLElement).closest<HTMLElement>("[data-act],button[data-b]");
    const cid = (e.target as HTMLElement).closest<HTMLElement>("[data-cid]")?.dataset.cid;
    if (!el || !cid) return;
    if (el.dataset.act === "panel_arm") {                 // REQ-CNX-005: the host-written prompt, confirmed by a person
      const p = lastPanels.find((x) => x.connector_id === cid);
      if (!p?.prompt) return;
      dialog({ title: "Allow this control panel?", body: `<pre class="prompt">${esc(p.prompt)}</pre>`, ok: "Allow" })
        .then((ok) => { if (ok !== null) send({ type: "panel_arm", connector_id: cid, confirm: "button", prompt_digest: p.prompt_digest }); });
    } else if (el.dataset.act) send({ type: el.dataset.act, connector_id: cid });
    else send({ type: "panel_input", connector_id: cid, binding: +el.dataset.b! });
  });
  $("pn-list").addEventListener("input", (e) => {
    const el = e.target as HTMLInputElement, cid = el.closest<HTMLElement>("[data-cid]")?.dataset.cid;
    if (el.dataset.b && cid) send({ type: "panel_input", connector_id: cid, binding: +el.dataset.b, value: +el.value });
  });
  $("pn-propose").addEventListener("click", () => { const t = $<HTMLInputElement>("pn-text").value.trim(); if (t) send({ type: "panel_propose", text: t }); });

  function renderProtocol(pr: any) {
    const running = !!pr && ["waiting", "judging", "settling"].includes(pr.phase);
    ($("pr-stop") as HTMLButtonElement).disabled = !running;
    ($("pr-D") as HTMLButtonElement).disabled = running;
    ($("pr-E") as HTMLButtonElement).disabled = running;
    if (pr) $("pr-status").textContent = `Block ${pr.block} (${pr.source}): ${pr.message}`;
  }
  for (const b of ["D", "E"]) $(`pr-${b}`).addEventListener("click", () => send({ type: "protocol_start", block: b }));
  $("pr-stop").addEventListener("click", () => send({ type: "protocol_stop" }));

  function renderPushes(pushes: any[]) {
    const key = pushes.map((p) => `${p.push_id}${p.outcome}`).join();
    if (key === shownPushes) return;
    shownPushes = key;
    const box = $("push-list");
    if (!pushes.length) { box.innerHTML = `<p class="hint">Pushes made with a hand or controller in the headset appear here, with their estimated force.</p>`; return; }
    box.innerHTML = pushes.slice().reverse().map((p) => `<div class="push-row">
      <div>${p.trial ? `<span class="pill na">trial ${esc(p.trial)}</span> ` : ""}<b>${esc(p.proxy_id.replace(/-/g, " "))}</b> <span class="pill ${p.outcome === "knocked_down" ? "bad" : p.outcome === "stayed_up" ? "ok" : "na"}">${esc(p.outcome.replace("_", " "))}</span></div>
      <div class="num">peak ≈ ${p.peak_force_est_n.toFixed(1)} N · ${p.duration_s.toFixed(2)} s · ${p.impulse_est_n_s.toFixed(2)} N·s <span class="est">estimated · ${esc(p.contact_mapping)}</span></div>
      <button class="btn small capture" data-push="${esc(p.push_id)}" title="Turn this push into a repeatable test: the recorded force history, replayed open-loop on any seed">Capture as test</button></div>`).join("");
  }
  $("push-list").addEventListener("click", async (e) => {
    const btn = (e.target as HTMLElement).closest<HTMLButtonElement>("button.capture");
    if (!btn || !sessionId) return;
    btn.disabled = true; btn.textContent = "Capturing…";
    try {
      const r = await fetch(`/api/sandbox/${sessionId}/pushes/${btn.dataset.push}/capture`, { method: "POST" }).then((x) => x.json());
      if (r.spec) onCapture?.(r.spec, "Captured from the live bench: the estimated contact forces of that push, replayed open-loop. Run it on many seeds to see how often it knocks the robot down.");
      else { btn.textContent = "Refused"; info(`capture refused: ${(r.messages ?? []).map((m: any) => m.message).join("; ") || r.detail || "unknown reason"}`); }
    } catch (err) { btn.textContent = "Failed"; info(`capture failed: ${err}`); }
  });

  // M-04 D-6: a stalled or closed link is shown as such within a second, never as a frozen "live" robot.
  setInterval(() => {
    if (!viewer.live || !lastState) return;
    if (performance.now() - lastStateAt > STALE_MS) setBadge(ws ? "lost" : wanted ? "lost" : "ended");
  }, 250);

  function sendCommand() {
    const vx = parseFloat($<HTMLInputElement>("sb-vx").value), wz = parseFloat($<HTMLInputElement>("sb-wz").value);
    $("sb-vx-v").textContent = `${vx.toFixed(2)} m/s`; $("sb-wz-v").textContent = `${wz.toFixed(1)} rad/s`;
    send({ type: "command", forward_mps: vx, yaw_rate_radps: wz });
  }

  $("sb-start").onclick = start;
  $("sb-stop").onclick = () => send({ type: "estop", reason: "user_button" });
  $("sb-resume").onclick = () => send({ type: "resume" });
  $("sb-reset").onclick = () => send({ type: "reset" });
  $("sb-save").onclick = () => send({ type: "save" });
  $("sb-vx").oninput = sendCommand; $("sb-wz").oninput = sendCommand;
  document.querySelectorAll<HTMLButtonElement>(".compass [data-side]").forEach((btn) => (btn.onclick = () =>
    send({ type: "quick_push", side: btn.dataset.side, magnitude_n: parseFloat($<HTMLInputElement>("sb-mag").value), duration_s: 0.2 })));
  window.addEventListener("keydown", (e) => { if (viewer.live && e.key === "Escape") send({ type: "estop", reason: "host_operator" }); });

  const canvas = $("viewport").querySelector("canvas")!;
  canvas.addEventListener("pointerdown", (e) => {
    if (!viewer.live) return;
    const k = viewer.pickRobot(e);
    if (k === null) return;
    dragging = k; viewer.setOrbit(false); canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener("pointermove", (e) => {
    if (dragging === null) return;
    const now = performance.now(); if (now - lastSend < SEND_EVERY_MS) return; lastSend = now;
    const p = viewer.pointerOnPlane(e, dragging); if (!p) return;
    let fx = (p.point.x - p.trunk.x) * GAIN_N_PER_M, fy = (p.point.y - p.trunk.y) * GAIN_N_PER_M;
    const n = Math.hypot(fx, fy); if (n > maxForce) { fx *= maxForce / n; fy *= maxForce / n; }
    send({ type: "drag", robot: dragging, force: [fx, fy] });
    const fl = $("forcelabel"); fl.style.left = `${e.offsetX}px`; fl.style.top = `${e.offsetY}px`;
  });
  const release = () => { if (dragging !== null) { send({ type: "drag", robot: dragging, force: null }); dragging = null; viewer.setOrbit(true); } };
  canvas.addEventListener("pointerup", release); canvas.addEventListener("pointercancel", release);

  function enter() { if (!ws) start(); }
  function exit() {
    wanted = false;
    stop(); ws = null; lastState = null; viewer.exitLive(); viewer.setObjects(null);
    $("mode").textContent = "No run loaded"; $("mode").className = "datamode"; $("hud-seed").textContent = ""; $("forcelabel").style.display = "none";
    for (const id of ["lab-a", "lab-b"]) $(id).style.display = "none";
  }
  return { start, stop, enter, exit, link, setPolicies, restart: () => { if (wanted) start(); } };
}
