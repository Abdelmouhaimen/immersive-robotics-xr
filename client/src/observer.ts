// Read-only observer view (M-21, DATA-11). Open the web lab with ?observe=1 on a phone or a second screen (over the
// LAN, after the same pairing as the headset) to watch the newest open live-bench session, or ?observe=1&session=<id>
// for a given one. The page receives state at 10 Hz and sends nothing that can change the simulation: the host refuses
// every message from an observer except clock sync.
import { decodeF32 } from "./api";
import { esc } from "./ui";
import type { Viewer } from "./viewer";

const STATUS_CODE: Record<string, number> = { stable: 0, disturbed: 1, fallen: 2, unstable_reset: 1 };

export function startObserver(viewer: Viewer, ensureRobot: (rid: string) => Promise<void>, sessionId: string | null) {
  document.body.classList.add("observer");
  const hud = document.createElement("div");
  hud.className = "obs-hud";
  document.body.append(hud);
  const show = (chip: string, cls: string, lines: string[]) => {
    hud.innerHTML = `<div class="obs-chip ${cls}">${esc(chip)}</div>${lines.map((l) => `<div class="obs-line">${esc(l)}</div>`).join("")}`;
  };
  let ready = false, robotName = "";

  function connect() {
    ready = false;
    show("WAITING", "wait", ["No live session yet. Start the Live bench on the PC or in the headset; this page connects by itself."]);
    const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/sandbox`);
    ws.onopen = () => ws.send(JSON.stringify({ type: "observe", ...(sessionId ? { session_id: sessionId } : {}) }));
    ws.onmessage = async (ev) => {
      const m = JSON.parse(ev.data);
      if (m.type === "observing") {
        await ensureRobot(m.robot_model_id);
        robotName = m.robot_model_id;
        viewer.enterLive(m.policies.length);
        ready = true;
      } else if (m.type === "state" && ready) {
        const robots = m.robots.map((r: any) => ({ xpos: decodeF32(r.xpos), xquat: decodeF32(r.xquat), status: STATUS_CODE[r.status] ?? 0, force: r.force_world_n }));
        viewer.pushLive(m.sim_time_s, robots, 10);
        viewer.setObjects(m.objects?.objects ?? null);
        const lines = m.robots.map((r: any, i: number) => `${m.robots.length > 1 ? (i ? "B " : "A ") : ""}${r.policy_id}: ${r.status.replace("fallen", "knocked down").replace("_", " ")} · tilt ${Math.round(r.tilt_deg)}° · ${r.knockdowns} knock-down${r.knockdowns === 1 ? "" : "s"}`);
        const push = m.embodied?.pushes?.[m.embodied.pushes.length - 1];
        if (push) lines.push(`Last push: peak ${push.peak_force_est_n.toFixed(1)} N (estimated, ${push.contact_mapping}) · ${push.outcome.replace("_", " ")}`);
        if (m.env) lines.push(`Gravity ${m.env.gravity_mps2} m/s² · floor friction ${m.env.friction_mu}`);
        if (m.capture?.recording) lines.push("The headset user is recording (head, hands, controllers, simulation)");
        lines.push(`${robotName} · simulated in MuJoCo on the host · sim time ${m.sim_time_s.toFixed(1)} s · you are watching, not controlling`);
        show(m.paused ? "LIVE · STOPPED" : "LIVE SIMULATION · OBSERVER", m.paused ? "stopped" : "live", lines);
      } else if (m.type === "ended") {
        ready = false;
        show("SESSION ENDED", "wait", ["Waiting for the next live session…"]);
      } else if (m.type === "error") {
        show("WAITING", "wait", [m.message]);
      }
    };
    ws.onclose = () => { ready = false; setTimeout(connect, 3000); };
  }
  connect();
}
