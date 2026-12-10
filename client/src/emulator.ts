// Desktop headset emulator (?xr=emulate): Meta's IWER (MIT) stands in for a Quest 3 so the headset path can be built
// and exercised on this Linux PC without a headset. Everything it produces is labelled desktop_emulator / MOCK input;
// it is NOT evidence about the real headset (EVIDENCE_RULES). Loaded only on request, as a separate chunk.
//
// Keys while emulating (right controller, or right index fingertip with &input=hand):
//   J/L left/right · I/K forward/back · U/O down/up · Shift = 5x faster · B stop · N resume · R recenter
// &script=push runs a scripted press against the robot's side after the session starts (used for headless checks).
import type { HeadsetBench } from "./xr";
import { wToX, xToW } from "./frames";

export async function installEmulator(): Promise<any | null> {
  const q = new URLSearchParams(location.search);
  if (q.get("xr") !== "emulate") return null;
  const { XRDevice, metaQuest3 } = await import("iwer");
  const dev: any = new XRDevice(metaQuest3);
  dev.installRuntime({ forceInstall: true });
  dev.stereoEnabled = false;
  dev.position.set(0, 1.6, 0);
  const pitch = -0.75;                                  // look down at the bench, as a person would
  dev.quaternion.set(Math.sin(pitch / 2), 0, 0, Math.cos(pitch / 2));
  dev.primaryInputMode = q.get("input") === "hand" ? "hand" : "controller";
  dev.controllers.right.position.set(0.22, 1.25, -0.25);
  dev.controllers.left.position.set(-0.22, 1.25, -0.25);
  dev.hands.right.position.set(0.22, 1.25, -0.25);
  dev.hands.left.position.set(-0.22, 1.25, -0.25);
  return dev;
}

export function attachEmulatorControls(dev: any, bench: HeadsetBench) {
  const q = new URLSearchParams(location.search);
  (window as any).__irsp = { dev, bench };              // emulator only: inspection from devtools / test drivers
  const target = () => (dev.primaryInputMode === "hand" ? dev.hands.right : dev.controllers.right);
  window.addEventListener("keydown", (e) => {
    if (!bench.session) return;
    const s = e.shiftKey ? 0.05 : 0.01;
    const p = target().position;
    const k = e.key.toLowerCase();
    if (k === "j") p.x -= s; else if (k === "l") p.x += s;
    else if (k === "i") p.z -= s; else if (k === "k") p.z += s;
    else if (k === "u") p.y -= s; else if (k === "o") p.y += s;
    else if (k === "b") bench.estop("user_button");
    else if (k === "n") bench.resume();
    else if (k === "r") dev.controllers.right.updateButtonValue("a-button", 1), setTimeout(() => dev.controllers.right.updateButtonValue("a-button", 0), 120);
    else return;
    e.preventDefault();
  });
  if (q.get("script") === "push") scriptedPush(dev, bench, parseFloat(q.get("speed") ?? "0.3"), parseFloat(q.get("depth") ?? "0.06"));
  if (q.get("script") === "throw") scriptedThrow(dev, bench);
}

/** Drive the emulated tip from 10 cm off the robot's right side, through its trunk by `depth` m, at `speed` m/s. */
async function scriptedPush(dev: any, bench: HeadsetBench, speed: number, depth: number) {
  const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
  while (!bench.cal || !bench.trunkW()) await wait(100);
  await wait(1500);
  const tgt = dev.primaryInputMode === "hand" ? dev.hands.right : dev.controllers.right;
  const tw = bench.trunkW()!;
  const right = [Math.sin(tw.yaw), -Math.cos(tw.yaw)];        // robot's right in W
  const start = [tw.pos[0] + right[0] * 0.1, tw.pos[1] + right[1] * 0.1, tw.pos[2]];
  const total = 0.1 + depth, t0 = performance.now();
  const dur = (total / speed) * 1000;
  (window as any).__pushScript = { phase: "pushing", started: t0 };
  const tipId = dev.primaryInputMode === "hand" ? "right-hand-tip" : "right-controller-tip";
  while (performance.now() - t0 < dur + 600) {
    const s = Math.min(total, ((performance.now() - t0) / 1000) * speed);
    const want = [start[0] - right[0] * s, start[1] - right[1] * s, start[2]] as [number, number, number];
    // the tracked tip is offset from the emulated device origin: steer the origin so the TIP follows the path
    const tip = bench.tipW(tipId), cur = tgt.position;
    const curW = xToW(bench.cal!, [cur.x, cur.y, cur.z]);
    const off = tip ? [tip[0] - curW[0], tip[1] - curW[1], tip[2] - curW[2]] : [0, 0, 0];
    const x = wToX(bench.cal!, [want[0] - off[0], want[1] - off[1], want[2] - off[2]]);
    tgt.position.set(x[0], x[1], x[2]);
    await wait(16);
  }
  const back = wToX(bench.cal!, [start[0] + right[0] * 0.1, start[1] + right[1] * 0.1, start[2] + 0.05]);
  tgt.position.set(back[0], back[1], back[2]);
  (window as any).__pushScript = { phase: "done", started: t0 };
}

/** Headless check of M-09: a ball on the bench, controller tip onto it, squeeze, lift, swing at the robot, let go. */
async function scriptedThrow(dev: any, bench: HeadsetBench) {
  const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
  while (!bench.cal || !bench.trunkW()) await wait(100);
  await wait(1200);
  bench.sendRaw({ type: "object_quick", what: "ball" });
  let ball: any = null;
  for (let i = 0; i < 60 && !ball; i++) { await wait(100); ball = bench.objectsW()?.[0]; }
  if (!ball) { (window as any).__throwScript = { phase: "no ball" }; return; }
  await wait(1200);
  ball = bench.objectsW()![0];
  const ctrl = dev.controllers.right;
  const tipId = "right-controller-tip";
  const steer = async (want: number[], ms: number) => {            // move the tracked TIP (not the device origin) to `want` (W)
    const t0 = performance.now(), from = bench.tipW(tipId) ?? want;
    while (performance.now() - t0 < ms) {
      const a = Math.min(1, (performance.now() - t0) / ms);
      const w = [from[0] + (want[0] - from[0]) * a, from[1] + (want[1] - from[1]) * a, from[2] + (want[2] - from[2]) * a];
      const tip = bench.tipW(tipId), cur = ctrl.position;
      const curW = xToW(bench.cal!, [cur.x, cur.y, cur.z]);
      const off = tip ? [tip[0] - curW[0], tip[1] - curW[1], tip[2] - curW[2]] : [0, 0, 0];
      const x = wToX(bench.cal!, [w[0] - off[0], w[1] - off[1], w[2] - off[2]]);
      ctrl.position.set(x[0], x[1], x[2]);
      await wait(16);
    }
  };
  const p = ball.position_m, r = ball.size_m[0];
  (window as any).__throwScript = { phase: "reaching" };
  await steer([p[0], p[1], p[2] + r + 0.06], 1200);
  await steer([p[0], p[1], p[2] + r + 0.012], 800);
  // proxies never collide with objects, so the tip can go to the ball's centre: within reach despite slow headless frames
  await steer([p[0], p[1], p[2] + 0.005], 1200);
  await steer([p[0], p[1], p[2] + 0.005], 1500);
  const now = bench.objectsW()?.[0], tip = bench.tipW(tipId);
  const st = (bench as any).lastState;
  const prox = st?.robots?.[0]?.proxies?.find((x: any) => x.proxy_id === tipId);
  (window as any).__throwDiag = { ball: now?.position_m, tip, proxy: prox?.position_m, target: prox?.target_m, engaged: prox?.engaged, blocked: prox?.blocked,
    state: st?.embodied?.proxy_state, gap: now && tip ? Math.hypot(tip[0] - now.position_m[0], tip[1] - now.position_m[1], tip[2] - now.position_m[2]) - r : null };
  ctrl.updateButtonValue("squeeze", 1);
  (window as any).__throwScript = { phase: "holding" };
  await wait(500);
  await steer([p[0], p[1], p[2] + 0.12], 900);
  const tw = bench.trunkW()!;
  const toward = [tw.pos[0] - p[0], tw.pos[1] - p[1]];
  const n = Math.hypot(toward[0], toward[1]) || 1;
  const aim = [tw.pos[0] - (toward[0] / n) * 0.06, tw.pos[1] - (toward[1] / n) * 0.06, tw.pos[2] + 0.02];
  (window as any).__throwScript = { phase: "swinging" };
  const swing = steer(aim, 260);
  await wait(170);
  ctrl.updateButtonValue("squeeze", 0);
  await swing;
  await steer([p[0], p[1], p[2] + 0.2], 600);
  (window as any).__throwScript = { phase: "done" };
}
