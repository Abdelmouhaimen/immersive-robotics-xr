// Demonstration protocol (M-07, docs/validation/TEST_STRATEGY.md section 5): pick headset sessions, run the protocol on
// the host, read reports. Scripted (exact forces) and embodied (ESTIMATED contact forces) results stay in separate
// sections, and every status comes from the report the host computed; this file only renders.
import { esc } from "./ui";

type $Fn = <T extends HTMLElement = HTMLElement>(id: string) => T;
const STATUS_PILL: Record<string, string> = { PASS: "ok", FAIL: "bad", NOT_RUN: "na", DESCRIPTIVE: "acc", NEEDS_REVIEWER: "warn" };
const pct = (x: number | null | undefined) => (x == null ? "–" : `${Math.round(100 * x)}%`);
const ci = (c: number[] | undefined) => (c ? `${pct(c[0])}–${pct(c[1])}` : "–");
const n2 = (x: number | null | undefined, u = "") => (x == null ? "–" : `${x.toFixed(2)}${u}`);

export function openWide(title: string, html: string) {
  const d = document.getElementById("wide-dlg") as HTMLDialogElement;
  (document.getElementById("wide-title") as HTMLElement).textContent = title;
  (document.getElementById("wide-body") as HTMLElement).innerHTML = html;
  d.showModal();
}

export function initProtocol($: $Fn, openRun: (id: string) => void) {
  const picked = new Set<string>();
  let polling = 0;

  async function refresh() {
    const [ss, pr] = await Promise.all([fetch("/api/sandbox/sessions").then((r) => r.json()), fetch("/api/protocol").then((r) => r.json())]);
    const P = pr.protocol;
    $("pt-conditions").innerHTML = `${esc(P.protocol_id)}@${esc(P.version)} (fixed ${esc(P.fixed_on)}) · policy ${esc(P.policy_id)} · walk ${P.command_forward_mps} m/s ·
      ${P.seeds.length} seeds (${P.seeds[0]}–${P.seeds[P.seeds.length - 1]}) · pulse ${P.pulse.duration_s} s at ${P.pulse.start_s} ± ${P.pulse.start_jitter_s} s ·
      right ${P.magnitudes_n.right.join(", ")} N · left ${P.magnitudes_n.left.join(", ")} N · low friction ${P.low_friction.friction_mu} at ${P.low_friction.magnitudes_n.join(", ")} N ·
      registration threshold ${pct(P.embodied.registration_threshold)} per block`;
    const rows = (ss.sessions as any[]).filter((s) => s.trials.D || s.trials.E || s.source_device);
    $("pt-sessions").innerHTML = rows.length ? rows.slice(0, 12).map((s) => {
      const dev = s.source_device === "quest3" ? '<span class="pill ok">Quest</span>' : s.source_device ? '<span class="pill warn">emulator · MOCK</span>' : '<span class="pill na">desktop</span>';
      const tr = (b: string) => (s.trials[b] ? `${b} ${s.registered[b]}/${s.trials[b]}` : `${b} –`);
      return `<label class="pt-session"><input type="checkbox" data-sid="${esc(s.session_id)}" ${picked.has(s.session_id) ? "checked" : ""} ${s.trials.D || s.trials.E ? "" : "disabled"} />
        <span class="mono">${esc(s.session_id.slice(0, 8))}</span> ${dev} <span class="muted">${tr("D")} · ${tr("E")} · ${s.pushes} pushes · ${Math.round(s.steps / 50)} s · ${esc(s.saved_at ?? "")}</span></label>`;
    }).join("") : `<p class="hint">No saved headset session yet.</p>`;
    $("pt-sessions").querySelectorAll<HTMLInputElement>("input[data-sid]").forEach((c) => (c.onchange = () => { c.checked ? picked.add(c.dataset.sid!) : picked.delete(c.dataset.sid!); }));
    $("pt-reports").innerHTML = (pr.reports as any[]).length ? (pr.reports as any[]).map((r) => `<div class="pt-report" data-id="${esc(r.protocol_report_id)}">
        <div><b>${esc(r.created_at.replace("T", " ").replace("Z", ""))}</b> <span class="pill ${r.proof_level.startsWith("P5") ? "ok" : "na"}">${esc(r.proof_level.split("_")[0])}</span> <span class="muted">${r.sessions} session${r.sessions === 1 ? "" : "s"}</span></div>
        <div class="pt-chips">${Object.entries(r.statuses).map(([k, v]) => `<span class="pill ${STATUS_PILL[v as string] ?? "na"}" title="${esc(k)}">${esc(k.replace("_", " "))}</span>`).join("")}</div></div>`).join("")
      : `<p class="hint">No protocol report yet.</p>`;
    $("pt-reports").querySelectorAll<HTMLElement>(".pt-report").forEach((el) => (el.onclick = () => openReport(el.dataset.id!)));
  }

  async function openReport(id: string) {
    const { report } = await fetch(`/api/protocol/${id}`).then((r) => r.json());
    openWide("Demonstration protocol report", renderReport(report));
    document.querySelectorAll<HTMLElement>("#wide-body a.runlink[data-run]").forEach((a) => (a.onclick = (e) => {
      e.preventDefault(); (document.getElementById("wide-dlg") as HTMLDialogElement).close(); openRun(a.dataset.run!);
    }));
  }

  $("pt-run").onclick = async () => {
    const btn = $<HTMLButtonElement>("pt-run");
    btn.disabled = true;
    const r = await fetch("/api/protocol/run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sessions: [...picked] }) });
    const j = await r.json();
    if (!r.ok) { $("pt-progress").innerHTML = `<div class="err">${esc(j.detail ?? "refused")}</div>`; btn.disabled = false; return; }
    clearInterval(polling);
    polling = window.setInterval(async () => {
      const s = await fetch(`/api/jobs/${j.job_id}`).then((x) => x.json());
      const w = s.total ? (100 * s.done) / s.total : 0;
      $("pt-progress").innerHTML = `<div class="jt">${s.status === "done" ? "Protocol finished" : s.status === "error" ? "Protocol failed" : "Running the protocol…"}</div>
        <div class="phase">${esc(s.phase || "starting")} ${s.total ? `· ${s.done}/${s.total}` : ""} · ${Math.round(s.elapsed_s)} s</div>
        <div class="track"><div class="fill" style="width:${w}%"></div></div>${s.error ? `<div class="err">${esc(s.error)}</div>` : ""}`;
      if (s.status === "done" || s.status === "error") {
        clearInterval(polling); btn.disabled = false; await refresh();
        if (s.result?.protocol_report_id) openReport(s.result.protocol_report_id);
      }
    }, 1000);
  };

  return { refresh };
}

function rateRow(label: string, r: any, extra = "") {
  return `<tr><td>${label}</td><td class="num">${r.falls}/${r.n}</td><td class="num">${pct(r.fall_rate)} <span class="muted">(${ci(r.ci95)})</span></td>
    <td class="num">${r.recovery_time_s?.n ? `${r.recovery_time_s.median} s` : "–"}</td>${extra}<td>${(r.run_ids ?? []).slice(0, 2).map((id: string) => `<a class="runlink" data-run="${id}" href="#">${id.slice(9, 17)}</a>`).join(" ")}</td></tr>`;
}

export function renderReport(r: any): string {
  const b = r.blocks, P = r.protocol;
  const measures = `<table class="pt-table"><thead><tr><th>Measure</th><th>Status</th><th>Value</th></tr></thead><tbody>${r.success_measures.map((m: any) =>
    `<tr><td title="${esc(m.pass_condition)}">${esc(m.measure)}</td><td><span class="pill ${STATUS_PILL[m.status] ?? "na"}">${esc(m.status.replace("_", " "))}</span></td><td>${esc(m.value)}</td></tr>`).join("")}</tbody></table>`;
  const head = `<p class="small muted">Report ${esc(r.protocol_report_id)} · ${esc(r.created_at)} · ${esc(P.protocol_id)}@${esc(P.version)} · policy ${esc(r.policy.policy_id)} (${esc(r.policy.origin_kind.replace("_", " "))})</p>
    <p><span class="pill ${r.proof_level.startsWith("P5") ? "ok" : "na"}">${esc(r.proof_level.replace(/_/g, " "))}</span></p>`;
  const sides = Object.entries(b.B).map(([side, s]: [string, any]) => `<h4>B. Force sweep from the ${esc(side)}</h4>
    <table class="pt-table"><thead><tr><th>Force</th><th>Falls</th><th>Fall rate (95 % CI)</th><th>Recovery</th><th>Impulse</th><th>Runs</th></tr></thead><tbody>
    ${s.rows.map((row: any) => rateRow(`${row.magnitude_n} N`, row, `<td class="num">${row.impulse_n_s} N·s</td>`)).join("")}</tbody></table>
    <p class="small">50 %-fall force: ${s.fit.x50_n != null ? `<b>${s.fit.x50_n} N</b> (95 % CI ${s.fit.ci95_n.join("–")} N${s.fit.complete_separation ? ", complete separation: approximate" : ""})` : esc(s.fit.note)}</p>`).join("");
  const C = b.C;
  const scripted = `<h3>Scripted blocks <span class="muted small">exact forces at the trunk centre of mass</span></h3>
    <h4>A. Nominal sanity (no disturbance, ${P.nominal_duration_s} s)</h4><table class="pt-table"><tbody>${rateRow("nominal", b.A)}</tbody></table>${sides}
    <h4>C. Low friction (μ ${C.friction_mu}, from the ${esc(C.side)})</h4><table class="pt-table"><thead><tr><th>Force</th><th>Falls</th><th>Fall rate (95 % CI)</th><th>Recovery</th><th>At μ 1.0</th><th>Runs</th></tr></thead><tbody>
    ${C.rows.map((row: any, i: number) => rateRow(`${row.magnitude_n} N`, row, `<td class="num">${pct(C.compare_to_block_B[i]?.fall_rate)}</td>`)).join("")}</tbody></table>`;
  const emb = (blk: any) => `<h4>${blk.block}. ${blk.source === "hand" ? "Fingertip" : "Controller-tip"} pushes: ${blk.registered}/${blk.n_trials} registered, ${blk.knocked_down} knocked down</h4>
    ${blk.trials.length ? `<table class="pt-table"><thead><tr><th>Trial</th><th>Peak</th><th>Sustained</th><th>Impulse</th><th>Outcome</th><th>Recovery</th><th>Input age</th><th>Gap / sat. / limited</th></tr></thead><tbody>
    ${blk.trials.map((t: any) => t.push_id ? `<tr><td>${t.trial}</td><td class="num">≈ ${n2(t.peak_force_est_n, " N")}</td><td class="num">≈ ${n2(t.sustained_peak_est_n, " N")}</td><td class="num">≈ ${n2(t.impulse_est_n_s, " N·s")}</td>
      <td><span class="pill ${t.outcome === "knocked_down" ? "bad" : "ok"}">${esc(String(t.outcome).replace("_", " "))}</span></td><td class="num">${t.recovery_time_s != null ? `${t.recovery_time_s} s` : "–"}</td>
      <td class="num">${t.input_age_ms_mean ?? "–"} ms</td><td class="num">${t.tracking_gap_steps} / ${t.saturated_steps} / ${t.rate_limited_steps}</td></tr>`
      : `<tr><td>${t.trial}</td><td colspan="7" class="muted">no push registered${t.timeout ? " (timed out)" : ""}${t.other_source_pushes ? `, ${t.other_source_pushes} with the other input` : ""}</td></tr>`).join("")}</tbody></table>` : `<p class="hint">Not run.</p>`}
    ${blk.unscored_trials?.length ? `<p class="small muted">Not scored: ${blk.unscored_trials.map((u: any) => `trial ${u.trial} of a ${esc(u.attempt_status)} attempt`).join(", ")}. ${esc(blk.scoring_rule ?? "")}</p>` : ""}`;
  const F = b.F;
  const embodied = `<h3>Embodied blocks <span class="muted small">contact forces ESTIMATED (${esc(b.D.trials[0]?.contact_mapping ?? b.E.trials[0]?.contact_mapping ?? "contact mapping")}), pose tracking only</span></h3>
    ${emb(b.D)}${emb(b.E)}
    <h4>F. Captured push replayed as a test case</h4>${F ? `<p class="small">${esc(F.selection)}; peak ≈ ${n2(F.peak_force_est_n, " N")} from session ${esc(F.from_session.slice(0, 8))}. Row labelled <i>${esc(F.label)}</i>.</p>
    <table class="pt-table"><tbody>${rateRow("captured push", F)}</tbody></table>` : `<p class="hint">Not run (no registered push).</p>`}`;
  const G = b.G;
  const integrity = `<h3>Replay integrity (G)</h3><p>Scripted ${G.scripted_bitwise}/${G.scripted_runs} bitwise · captured push ${G.captured_bitwise}/${G.captured_runs} · headset sessions ${G.sessions_identical}/${G.sessions.length} identical</p>`;
  const H = b.H.sessions.map((s: any) => `<li><span class="mono">${esc(s.session_id.slice(0, 8))}</span> ${s.source_device === "quest3" ? '<span class="pill ok">Quest</span>' : '<span class="pill warn">not a headset · MOCK</span>'}
    ${s.xr_samples} samples (${s.xr_rejected} rejected, schema ${s.schema_failed}/${s.schema_checked} failed) · frames median ${s.frame_rate.median_fps ?? "–"} fps, 1st pct ${s.frame_rate.p1_fps ?? "–"} fps ·
    latency ${s.latency.median_of_window_medians_ms ?? s.latency.last_window_median_ms ?? "–"} ms median, worst p95 ${s.latency.worst_window_p95_ms ?? s.latency.last_window_p95_ms ?? "–"} ms ·
    hands ${s.hand_update_rate_hz ? `L ${Math.round(s.hand_update_rate_hz.left ?? 0)} / R ${Math.round(s.hand_update_rate_hz.right ?? 0)} Hz` : "–"} · stalls ${s.stall_episodes ?? "–"} · disconnects ${s.disconnects} · late host steps ${s.host_overruns}</li>`).join("");
  const quality = `<h3>Headset session quality (H)</h3>${H ? `<ul class="small">${H}</ul>` : `<p class="hint">No headset session in this report.</p>`}`;
  const dev = r.device ? `<p class="small">Device record: ${esc(Object.entries(r.device).map(([k, v]) => `${k} ${v}`).join(" · "))}</p>` : "";
  const cav = `<h3>Caveats</h3><ul class="small">${r.caveats.map((c: string) => `<li>${esc(c)}</li>`).join("")}</ul>`;
  return `<div class="pt-report-body">${head}${measures}${scripted}${embodied}${integrity}${quality}${dev}${cav}</div>`;
}
