// Headset session (M-02 / M-04 / M-05): WebXR immersive-vr in Quest Browser, or the IWER emulator on the desktop.
// The page renders host state and sends tracked poses; it never simulates. Poses go out in the simulation frame W via
// the frame adapter (frames.ts); forces never come from here. Contact forces shown are the host's ESTIMATED values.
import * as THREE from "three";
import { XRHandModelFactory } from "three/examples/jsm/webxr/XRHandModelFactory.js";
import { placeAt, quatXToW, recenter, xToW, yawFromQuatX, type Calibration, type QuatXyzw, type Vec3 } from "./frames";
import type { Viewer } from "./viewer";

export interface LiveLink {
  send(m: unknown): void;
  sessionId(): string | null;
  mapping(): any | null;
  ensureStarted(): void;
  onState: ((m: any) => void)[];
  onTimeSync: ((m: any) => void)[];
}

export interface LinkStats {
  input_to_ack_ms_median: number | null; input_to_ack_ms_p95: number | null; input_to_ack_n: number;
  clock_offset_ms: number | null; clock_uncertainty_ms: number | null; sync_rtt_ms_min: number | null;
  input_rate_hz: number; snapshot_rate_hz: number; xr_frame_rate_hz: number;
  hand_update_rate_hz: { left: number | null; right: number | null };
  tracking_lost_frames: { left: number; right: number }; shown_behind_ms: number; source_device: string; window_s: number;
  user_agent: string; session_mode: string; frame_rate_reported: number | null;
  /** whole immersive session: XR frame intervals in 1 ms bins (index 100 = 100 ms or more), for the frame-rate distribution */
  frame_interval_hist_ms: number[]; frames_total: number; session_s: number;
  /** times the host state stopped arriving for over 1 s (the DISCONNECTED chip) */
  stall_episodes: number;
}

type PadId = "stop" | "resume" | "recenter" | "trialsD" | "trialsE" | "restart" | "pause" | "ball" | "clear" | "place" | "exitmr" | "rec" | "talk" | "accept" | "savespot" | "stick" | "info" | "reset";
const ANCHOR_KEY = "irsp.mr.anchors";      // REQ-MRO-003: handles live only in this browser, under a visible name
export interface SavedSpot { name: string; handle: string; saved_at: string; height_m: number }
export function savedSpots(): SavedSpot[] { try { return JSON.parse(localStorage.getItem(ANCHOR_KEY) ?? "[]"); } catch { return []; } }
function storeSpots(list: SavedSpot[]) { try { localStorage.setItem(ANCHOR_KEY, JSON.stringify(list)); } catch { /* private mode: nothing kept */ } }
const NO_LINK = "PC not reachable: touch, pads and speech are off. On the PC, keep `quest_usb.py watch` running (it re-adds the USB link after a reboot), then reload this page.";
/** What a recording holds, in plain words (DEC-024: never video or audio). */
const REC_WORDS: Record<string, string> = { head_pose: "headset", hand_joints: "hands (25 joints each)", controller_pose: "controllers", sim_events: "simulation (robot, pushes, objects)" };
const recScopes = (sc: string[] | null | undefined) => "recording " + (sc ?? []).map((x) => REC_WORDS[x] ?? x).join(", ") + " · no video, no audio";
const MR_SAFETY = "Check the space around you. Keep the headset boundary on. Do not lunge or step toward the bench.";
const MR_ROOM = "Your room is not part of the simulation: objects pass through real furniture and walls.";
const PINCH_CLOSE_M = 0.015, PINCH_OPEN_M = 0.03;          // thumb-tip to index-tip distance, with hysteresis (REQ-OBJ-008)
export interface ReplayInfo { run_id: string; title: string; seed: number; policy_id: string; verdict: string }
const BENCH_BELOW_EYES_M = 0.8;
const BENCH_DISTANCE_M = 0.55;
const PAD_RADIUS_M = 0.035;
const R5 = (v: number) => Math.round(v * 1e5) / 1e5;
const uuid = () => (crypto.randomUUID ? crypto.randomUUID() : "10000000-1000-4000-8000-100000000000".replace(/[018]/g, (c) => (+c ^ (Math.random() * 16) >> (+c / 4)).toString(16)));
const median = (a: number[]) => { const s = [...a].sort((x, y) => x - y); return s.length ? s[Math.floor(s.length / 2)] : null; };
const pct = (a: number[], p: number) => { const s = [...a].sort((x, y) => x - y); return s.length ? s[Math.min(s.length - 1, Math.floor(p * s.length))] : null; };

/** Text panel drawn on a canvas texture (the in-headset status display). */
class Panel {
  readonly mesh: THREE.Mesh;
  private ctx: CanvasRenderingContext2D;
  private tex: THREE.CanvasTexture;
  constructor(private w = 1024, private h = 560, width_m = 0.56) {
    const c = document.createElement("canvas"); c.width = w; c.height = h;
    this.ctx = c.getContext("2d")!;
    this.tex = new THREE.CanvasTexture(c); this.tex.colorSpace = THREE.SRGBColorSpace;
    this.mesh = new THREE.Mesh(new THREE.PlaneGeometry(width_m, (width_m * h) / w), new THREE.MeshBasicMaterial({ map: this.tex, transparent: true }));
  }
  draw(lines: { text: string; color?: string; size?: number; chip?: string }[]) {
    const g = this.ctx;
    g.clearRect(0, 0, this.w, this.h);
    const used = Math.min(this.h - 8, lines.reduce((y, l) => y + (l.size ?? 30) + (l.chip ? 34 : 16), 34) + 6);
    g.fillStyle = "rgba(250,251,252,0.94)"; g.strokeStyle = "rgba(30,40,60,0.18)"; g.lineWidth = 3;
    g.beginPath(); g.roundRect(4, 4, this.w - 8, used, 28); g.fill(); g.stroke();
    let y = 34;
    for (const l of lines) {
      const size = l.size ?? 30;
      g.font = `${size >= 34 ? 600 : 400} ${size}px system-ui, sans-serif`;
      let x = 36;
      if (l.chip) {
        g.font = `600 ${size}px system-ui, sans-serif`;
        const tw = g.measureText(l.chip).width;
        g.fillStyle = l.color ?? "#17875a"; g.beginPath(); g.roundRect(x, y, tw + 32, size + 18, 12); g.fill();
        g.fillStyle = "#fff"; g.textBaseline = "top"; g.fillText(l.chip, x + 16, y + 9);
        x += tw + 48;
        g.font = `400 ${size * 0.8}px system-ui, sans-serif`;
        g.fillStyle = "#3b4350"; g.fillText(l.text, x, y + 13);
        y += size + 34;
        continue;
      }
      g.fillStyle = l.color ?? "#1d2430"; g.textBaseline = "top";
      g.fillText(l.text, x, y);
      y += size + 16;
    }
    this.tex.needsUpdate = true;
  }
}

function label(text: string, color = "#1d2430"): THREE.Sprite {
  const c = document.createElement("canvas"); c.width = 256; c.height = 64;
  const g = c.getContext("2d")!;
  g.fillStyle = "rgba(255,255,255,0.92)"; g.beginPath(); g.roundRect(2, 2, 252, 60, 14); g.fill();
  g.fillStyle = color; g.font = "600 30px system-ui, sans-serif"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(text, 128, 33);
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false }));
  s.scale.set(0.08, 0.02, 1);
  return s;
}

/** Redraw a label sprite's text in place (no new texture). */
function relabel(s: THREE.Sprite, text: string, color = "#1d2430") {
  const tex = (s.material as THREE.SpriteMaterial).map as THREE.CanvasTexture;
  const c = tex.image as HTMLCanvasElement, g = c.getContext("2d")!;
  g.clearRect(0, 0, c.width, c.height);
  g.fillStyle = "rgba(255,255,255,0.92)"; g.beginPath(); g.roundRect(2, 2, c.width - 4, c.height - 4, 14); g.fill();
  g.fillStyle = color; g.font = "600 26px system-ui, sans-serif"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(text, c.width / 2, c.height / 2 + 1);
  tex.needsUpdate = true;
}

function wideLabel(text: string, color = "#1d2430"): THREE.Sprite {        // 512 px wide: control names with values
  const c = document.createElement("canvas"); c.width = 512; c.height = 64;
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false }));
  relabel(s, text, color);
  s.scale.set(0.2, 0.025, 1);
  return s;
}

type BoardCtl = { b: number; kind: string; action: string; label: string; unit: string; out: [number, number] | null; y: number;
                  knob?: THREE.Object3D; tag: THREE.Sprite; value: number; rest: number | null; sentAt: number; sentV: number; touchedAt: number; cool: number; shownAt: number };
const BOARD_TRACK_M = 0.2, BOARD_ROW_M = 0.065;
const REST_OUT: Record<string, number> = { set_walk_speed: 0, set_turn_rate: 0, set_gravity: 9.81, set_floor_friction: 1.0 };

export class HeadsetBench {
  session: XRSession | null = null;
  cal: Calibration | null = null;
  device: "quest3" | "desktop_emulator" = "quest3";
  /** live = the authoritative simulation streamed from the host; replay = a recorded run played back (nothing is sent) */
  mode: "live" | "replay" = "live";
  /** vr = fully virtual scene; ar = passthrough (M-14), entered only on an explicit request */
  kind: "vr" | "ar" = "vr";
  private mr = { state: "live" as "ack" | "placing" | "ack2" | "live", hit: null as XRHitTestSource | null, last: null as Vec3 | null,
                 anchor: "manual" as "manual" | "surface_hit_test" | "floor_point", height: 0, reticle: null as THREE.Mesh | null };
  replay: ReplayInfo | null = null;
  private calRobot: Vec3 = [0, 0, 0];
  private calT0: Vec3 = [0, 0, 0];
  private recenterPending = false;   // set by the reference space's "reset" event (system recenter); handled on the next frame
  /** Debug mode: the full status panel (latency, rates, help, events). Off by default: a short panel only. INFO pad,
   *  ?debug=1, remembered in this browser. */
  private debug = new URLSearchParams(location.search).has("debug") || localStorage.getItem("irsp.xrDebug") === "1";
  private mic: { icon: THREE.Sprite; ring: THREE.Sprite; ac: AudioContext; an: AnalyserNode; buf: Uint8Array; level: number } | null = null;
  private pathViz: { planId: string; path: THREE.Mesh | null; walked: THREE.Mesh | null; mat: THREE.Mesh | null; walkedN: number } | null = null;
  private endedAt = 0;
  private pinching: Record<string, boolean> = { left: false, right: false };
  private seq = 0;
  private sent = new Map<number, number>();               // seq -> performance.now() at send
  private lastAck = -1;
  private acks: { at: number; ms: number }[] = [];
  private sync: { rtt: number; offset: number; at: number }[] = [];
  private inCount: number[] = [];
  private snapCount: number[] = [];
  private frameCount: number[] = [];
  private handPrev: { left: Vec3 | null; right: Vec3 | null } = { left: null, right: null };
  private handUpd: { left: number[]; right: number[] } = { left: [], right: [] };
  private lostFrames = { left: 0, right: 0 };
  private frameHist: number[] = new Array(101).fill(0);
  private lastFrameAt = 0;
  private sessionStart = 0;
  private stalls = 0;
  private stalled = false;
  private btnPrev = new Map<string, boolean>();
  private lastCmd = { vx: 0, wz: 0, at: 0 };
  private padCooldown = 0;
  private panel = new Panel();
  private panelAt = 0;
  private proxyViz: { sphere: THREE.Mesh; tether: THREE.Line; tag: THREE.Sprite; tagText: string }[][] = [];
  private realTipW: Record<string, Vec3 | null> = {};
  private pads: { id: PadId; mesh: THREE.Object3D }[] = [];
  private visuals = new THREE.Group();
  private lastState: any = null;
  private flash: { text: string; until: number } | null = null;
  private timers: number[] = [];
  private statsAt = 0;
  onStats: ((s: LinkStats) => void) | null = null;
  onSessionChange: ((active: boolean) => void) | null = null;

  constructor(private viewer: Viewer, private link: LiveLink) {
    link.onState.push((m) => this.onState(m));
    link.onTimeSync.push((m) => this.onTimeSync(m));
    viewer.xrFrame = (now, frame) => this.onFrame(now, frame);
    this.buildVisuals();
  }

  static async support(): Promise<{ ok: boolean; why: string }> {
    if (!window.isSecureContext) return { ok: false, why: "VR needs a secure page (HTTPS). Start the host with: uv run irsp serve --lan" };
    if (!("xr" in navigator) || !navigator.xr) return { ok: false, why: "This browser has no WebXR. Open the page in Quest Browser, or add ?xr=emulate to use the headset emulator." };
    try {
      const ok = await navigator.xr.isSessionSupported("immersive-vr");
      return ok ? { ok: true, why: "" } : { ok: false, why: "This browser reports no immersive VR support." };
    } catch (e) { return { ok: false, why: `WebXR check failed: ${e}` }; }
  }

  // ---------------------------------------------------------------------------------------------- session
  /** Watch a recorded run on the bench: REPLAY badge, re-execution verdict, view follows the robot. */
  async enterReplay(info: ReplayInfo) {
    if (this.session) return;
    this.mode = "replay"; this.replay = info;
    const session = await navigator.xr!.requestSession("immersive-vr", { requiredFeatures: ["local-floor"], optionalFeatures: ["hand-tracking"] });
    this.session = session;
    this.cal = null;
    this.resetStats();
    await this.viewer.renderer.xr.setSession(session);
    this.watchReset();
    this.viewer.scene.add(this.visuals);
    this.viewer.seek(0); this.viewer.playing = true;
    session.addEventListener("end", () => this.onEnd());
    this.onSessionChange?.(true);
  }

  static async supportAR(): Promise<boolean> {
    try { return !!window.isSecureContext && !!navigator.xr && await navigator.xr.isSessionSupported("immersive-ar"); } catch { return false; }
  }

  async enter(kind: "vr" | "ar" = "vr") {
    if (this.session) return;
    this.mode = "live"; this.replay = null; this.kind = kind;
    this.link.ensureStarted();
    const session = await navigator.xr!.requestSession(kind === "ar" ? "immersive-ar" : "immersive-vr",
      { requiredFeatures: ["local-floor"], optionalFeatures: kind === "ar" ? ["hand-tracking", "hit-test", "anchors"] : ["hand-tracking"] });
    if (kind === "ar") await this.startMR(session);
    this.session = session;
    this.cal = null;
    this.resetStats();
    await this.viewer.renderer.xr.setSession(session);
    this.watchReset();
    try { if ((session as any).supportedFrameRates?.includes?.(72)) await (session as any).updateTargetFrameRate(72); } catch { /* optional */ }
    this.viewer.scene.add(this.visuals);
    this.link.send({ type: "set_rate", snapshot_hz: 50 });
    this.timers.push(window.setInterval(() => this.link.send({ type: "time_sync", t_client_ms: performance.now() }), 1000));
    session.addEventListener("end", () => this.onEnd());
    this.onSessionChange?.(true);
  }

  /** A system recenter (hold the Meta button on Quest) fires "reset" on the reference space and moves its origin. Treat
   * it like controller A: on the next frame, put the bench in front of the viewer. Hands-only users get a recenter
   * without a controller or a pad, and the bench no longer ends up beside or behind them after a system recenter. */
  private watchReset() {
    this.recenterPending = false;
    this.viewer.renderer.xr.getReferenceSpace()?.addEventListener("reset", () => { this.recenterPending = true; });
  }

  exit() { this.session?.end(); }

  private onEnd() {
    for (const t of this.timers) clearInterval(t);
    this.timers = [];
    if (this.mode === "live") {
      this.sendStats();
      this.link.send({ type: "set_rate", snapshot_hz: 25 });
      this.link.send({ type: "xr_ended" });
    }
    if (this.rec) this.rec.mr.stop();
    this.hideMic();
    if (this.kind === "ar") {
      this.mr.hit?.cancel(); this.mr.hit = null;
      if (this.mr.reticle) this.mr.reticle.visible = false;
      this.viewer.setPassthrough(false);
      this.kind = "vr";
    }
    this.viewer.scene.remove(this.visuals);
    for (const row of this.proxyViz) for (const v of row) v.sphere.visible = v.tether.visible = v.tag.visible = false;
    for (const p of this.pads) this.viewer.benchGroup.remove(p.mesh);
    this.pads = [];
    this.session = null; this.cal = null;
    this.viewer.setCalibration(null);
    this.onSessionChange?.(false);
  }

  private resetStats() {
    // seq is NOT reset: the host drops samples whose seq is not above the last one it saw in this live session
    this.sent.clear(); this.acks = []; this.sync = []; this.inCount = []; this.snapCount = [];
    this.frameCount = []; this.handUpd = { left: [], right: [] }; this.handPrev = { left: null, right: null }; this.lostFrames = { left: 0, right: 0 };
    this.frameHist = new Array(101).fill(0); this.lastFrameAt = 0; this.sessionStart = performance.now(); this.stalls = 0; this.stalled = false;
  }

  /** Put the robot on the bench in front of the viewer (controller A, or the bench pad). */
  recenterAt(headX: Vec3, headYaw: number) {
    const tp = this.viewer.trunkPose(0);
    const robot: Vec3 = tp ? [tp.pos.x, tp.pos.y, 0] : [0, 0, 0];
    const yaw = tp ? tp.yaw : 0;
    // bench top about 0.8 m below the eyes (standing ~0.8 m, seated ~0.55 m), robot 0.55 m in front
    const handH = Math.min(0.95, Math.max(0.55, headX[1] - BENCH_BELOW_EYES_M));
    const floor = this.viewer.stage.kind === "floor";            // M-21: big robots stand on the real floor
    const dist = floor ? this.viewer.stage.distance_m : BENCH_DISTANCE_M;
    const benchH = floor ? 0 : handH;
    this.cal = recenter(uuid(), headX, headYaw, robot, yaw, benchH, dist);
    this.calRobot = robot;
    this.calT0 = [...this.cal.t] as Vec3;
    const f = [-Math.sin(headYaw), -Math.cos(headYaw)];
    if (floor) {                     // a hand-height console 0.45 m in front of the user carries the pads
      const cX: Vec3 = [headX[0] + f[0] * 0.45, 0, headX[2] + f[1] * 0.45];
      const cW = xToW(this.cal, cX);
      this.viewer.setCalibration(this.cal, new THREE.Vector3(cW[0], cW[1], 0), yaw, handH);
    } else this.viewer.setCalibration(this.cal, new THREE.Vector3(robot[0], robot[1], 0), yaw);
    if (this.mode === "live") { if (this.kind === "ar") { this.mr.anchor = "manual"; this.mr.height = benchH; } this.sendCalibration(); }
    this.buildPads();
    if (this.board) { this.viewer.benchGroup.remove(this.board.group); this.board = null; }   // rebuilt at the new bench size
    // status panel: behind the bench (or beside a floor robot), raised, facing the viewer (X frame)
    const d = floor ? dist + 0.6 : BENCH_DISTANCE_M + this.viewer.benchSize.d / 2 + 0.05;
    this.panel.mesh.position.set(headX[0] + f[0] * d, floor ? Math.max(1.4, handH + 0.7) : benchH + 0.42, headX[2] + f[1] * d);
    this.panel.mesh.rotation.set(-0.12, headYaw, 0, "YXZ");
  }

  // ---------------------------------------------------------------------------------------------- per frame
  private onFrame(now: number, frame: XRFrame) {
    const ref = this.viewer.renderer.xr.getReferenceSpace();
    if (!ref || !this.session) return;
    const vp = frame.getViewerPose(ref);
    this.frameCount.push(now);
    if (this.lastFrameAt) this.frameHist[Math.min(100, Math.floor(now - this.lastFrameAt))]++;
    this.lastFrameAt = now;
    const stale = !this.lastState || now - (this.lastState._recv ?? 0) > 1000;
    if (stale && !this.stalled && this.lastState) this.stalls++;
    this.stalled = stale;
    if (!vp) return;
    const hp = vp.transform.position, ho = vp.transform.orientation;
    const headX: Vec3 = [hp.x, hp.y, hp.z];
    const headQ: QuatXyzw = [ho.x, ho.y, ho.z, ho.w];
    if (!this.cal) { if (!this.viewer.trunkPose(0)) return; this.recenterAt(headX, yawFromQuatX(headQ)); }
    else if (this.recenterPending && !(this.mode === "live" && this.kind === "ar" && this.mr.state !== "live")) {
      // after a system recenter, as if A were pressed (while placing in MR, the placement flow owns the bench)
      this.recenterPending = false;
      this.recenterAt(headX, yawFromQuatX(headQ));
      if (this.mode === "live") this.say("Recentered (headset recenter)");
    }
    if (this.mode === "replay") { this.replayFrame(frame, ref, headX, headQ, now); return; }
    if (this.kind === "ar" && this.mr.state !== "live") { this.mrFrame(frame, ref, headX, headQ, now); return; }
    if (this.mrBtn?.g.visible) this.mrBtn.g.visible = false;
    this.headCache = { x: headX, q: headQ };
    this.updateMic(headX, headQ);
    const cal = this.cal!;
    const sid = this.link.sessionId();
    const pose = (p: DOMPointReadOnly, q: DOMPointReadOnly) => {
      const w = xToW(cal, [p.x, p.y, p.z]);
      const qq = quatXToW(cal, [q.x, q.y, q.z, q.w]);
      return { position_m: w.map(R5), orientation_wxyz: qq.map(R5) };
    };
    const sides: Record<string, any> = { left: { mode: "none" }, right: { mode: "none" } };
    const tipsX: Vec3[] = [];
    let leftTrigger = false;
    this.realTipW = {};
    for (const src of this.session.inputSources) {
      const side = src.handedness;
      if (side !== "left" && side !== "right") continue;
      if (src.hand) {
        const jp: (number[] | null)[] = [], jo: (number[] | null)[] = [], jr: (number | null)[] = [];
        let tracked = false;
        for (const js of src.hand.values()) {
          const p = frame.getJointPose?.(js, ref);
          if (p) {
            tracked = true;
            const pp = pose(p.transform.position, p.transform.orientation);
            jp.push(pp.position_m); jo.push(pp.orientation_wxyz); jr.push(p.radius !== undefined ? R5(p.radius) : null);
          } else { jp.push(null); jo.push(null); jr.push(null); }
        }
        if (jp.length !== 25) continue;
        this.openPalm[side] = this.palmForward(src.hand, frame, ref, headQ);
        const th = jp[4], ix = jp[9];
        if (th && ix) {
          const dd = Math.hypot(th[0] - ix[0], th[1] - ix[1], th[2] - ix[2]);
          this.pinching[side] = this.pinching[side] ? dd < PINCH_OPEN_M : dd < PINCH_CLOSE_M;
        } else this.pinching[side] = false;
        const tip = jp[9];
        this.realTipW[`${side}-hand-tip`] = tip as Vec3 | null;
        if (tip) {
          const tp = frame.getJointPose?.([...src.hand.values()][9], ref);
          if (tp) {
            const t: Vec3 = [tp.transform.position.x, tp.transform.position.y, tp.transform.position.z];
            tipsX.push(t);
            const prev = this.handPrev[side];
            if (prev && (prev[0] !== t[0] || prev[1] !== t[1] || prev[2] !== t[2])) this.handUpd[side].push(now);
            this.handPrev[side] = t;
          }
        } else this.lostFrames[side]++;
        sides[side] = { mode: "hand", hand: { tracking: tracked ? "tracked" : "lost", joint_positions_m: jp, joint_orientations_wxyz: jo, joint_radii_m: jr, pinch: this.pinching[side] } };
      } else if (src.gripSpace || src.targetRaySpace) {
        const g = src.gripSpace ? frame.getPose(src.gripSpace, ref) : null;
        const a = frame.getPose(src.targetRaySpace, ref);
        const gp = src.gamepad;
        const buttons = gp ? Array.from(gp.buttons).slice(0, 16).map((b) => Math.max(0, Math.min(1, b.value || (b.pressed ? 1 : 0)))) : [];
        const axes = gp ? Array.from(gp.axes).slice(0, 8).map((v) => Math.max(-1, Math.min(1, v))) : [];
        const emulated = !!(g?.emulatedPosition || a?.emulatedPosition);
        const tracking = !g && !a ? "lost" : emulated ? "emulated" : "tracked";
        if (tracking === "lost") this.lostFrames[side]++;
        sides[side] = { mode: "controller", controller: { tracking, grip: g ? pose(g.transform.position, g.transform.orientation) : null,
          aim: a ? pose(a.transform.position, a.transform.orientation) : null, buttons, axes } };
        if (a) { this.realTipW[`${side}-controller-tip`] = sides[side].controller.aim.position_m; tipsX.push([a.transform.position.x, a.transform.position.y, a.transform.position.z]); }
        if (side === "left" && (buttons[0] ?? 0) > 0.5) leftTrigger = true;
        this.handleButtons(side, buttons, axes, headX, headQ, now);
      }
    }
    if (sid) {
      this.seq += 1;
      const sample = { schema_version: "1.0.0", session_id: sid, seq: this.seq, t_xr_ms: R5(now), calibration_id: cal.id,
        source_device: this.device, head: { tracking: "tracked", pose: pose(hp, ho) }, left: sides.left, right: sides.right, consent: { capture: false } };
      this.link.send({ type: "xr_input", sample });
      this.sent.set(this.seq, now);
      if (this.sent.size > 600) this.sent.delete(this.sent.keys().next().value!);
      this.inCount.push(now);
    }
    this.pokePads(tipsX, headX, headQ, now);
    this.syncBoard();
    this.pokeBoard(tipsX, now);
    this.palmStop(now);
    this.twoHandConfirm(now);
    this.leftPinchAccept(now, leftTrigger);
    this.updateProxyViz();
    if (now - this.panelAt > 200) { this.panelAt = now; this.drawPanel(now); }
    if (now - this.statsAt > 5000) { this.statsAt = now; this.sendStats(); }
  }

  private handleButtons(side: string, b: number[], axes: number[], headX: Vec3, headQ: QuatXyzw, now: number) {
    const edge = (i: number) => {
      const key = `${side}${i}`, down = (b[i] ?? 0) > 0.5, was = this.btnPrev.get(key) ?? false;
      this.btnPrev.set(key, down);
      return down && !was;
    };
    // xr-standard mapping on Quest Touch: 4 = A/X, 5 = B/Y; axes 2/3 = thumbstick
    if (side === "right") {
      if (edge(5)) this.estop("user_button");
      if (edge(4)) this.recenterAt(headX, yawFromQuatX(headQ));
    } else {
      if (edge(4)) { this.link.send({ type: "resume" }); this.say("Resumed"); }
      if (edge(5)) { this.link.send({ type: "reset" }); this.say("Robot reset"); }
      const dz = (v: number) => (Math.abs(v) < 0.2 ? 0 : v);
      const walk = this.viewer.robotId === "microduck" ? 0.3 : 0.8;          // full stick: 0.3 m/s duck, 0.8 m/s G1/Go2
      const vx = Math.round(-dz(axes[3] ?? 0) * walk * 100) / 100, wz = Math.round(-dz(axes[2] ?? 0) * 0.8 * 100) / 100;
      const changed = vx !== this.lastCmd.vx || wz !== this.lastCmd.wz;
      if (changed && (now - this.lastCmd.at > 150 || (vx === 0 && wz === 0))) {     // centring the stick is never dropped
        this.lastCmd = { vx, wz, at: now };
        this.link.send({ type: "command", forward_mps: vx, yaw_rate_radps: wz });
      }
    }
  }

  /** Objects in the newest host state (W); used by the emulator script. */
  objectsW(): any[] | null { return this.lastState?.objects?.objects ?? null; }
  sendRaw(m: any) { this.link.send(m); }
  /** Robot A trunk as drawn (W) and the newest real tracked tip (W) of a proxy source; used by the emulator script. */
  trunkW(): { pos: Vec3; yaw: number } | null { const t = this.viewer.trunkPose(0); return t ? { pos: [t.pos.x, t.pos.y, t.pos.z], yaw: t.yaw } : null; }
  tipW(proxyId: string): Vec3 | null { return this.realTipW[proxyId] ?? null; }

  resume() { this.link.send({ type: "resume" }); this.say("Resumed"); }
  // two-open-palms stop (XRI-009): both hands open, palms facing forward, held 0.3 s; re-arms when the hands drop
  private openPalm: Record<string, boolean> = { left: false, right: false };
  private palmSince = 0;
  private palmFired = false;
  private palmForward(hand: XRHand, frame: XRFrame, ref: XRReferenceSpace, headQ: QuatXyzw): boolean {
    const j = [...hand.values()];
    const P = (i: number) => frame.getJointPose?.(j[i], ref);
    const w = P(0), mid = P(10), tipM = P(14), tipI = P(9), tipR = P(19);
    if (!w || !mid || !tipM || !tipI || !tipR) return false;
    const d = (a: XRJointPose, b: XRJointPose) => Math.hypot(a.transform.position.x - b.transform.position.x, a.transform.position.y - b.transform.position.y, a.transform.position.z - b.transform.position.z);
    if (d(w, tipM) < 0.15 || d(w, tipI) < 0.13 || d(w, tipR) < 0.12) return false;           // fingers extended
    const o = mid.transform.orientation;
    const palm = new THREE.Vector3(0, -1, 0).applyQuaternion(new THREE.Quaternion(o.x, o.y, o.z, o.w));   // WebXR: +Y = back of the hand
    const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(new THREE.Quaternion(headQ[0], headQ[1], headQ[2], headQ[3]));
    fwd.y = 0; fwd.normalize(); palm.y = 0;
    return palm.length() > 0.5 && palm.normalize().dot(fwd) > 0.6;
  }
  // two-hand confirm (REQ-OBJ-008 / REQ-MRO-008): both hands pinched for 0.6 s accepts the pending proposal
  private confirmSince = 0;
  private confirmFired = false;
  private twoHandConfirm(now: number) {
    const both = this.pinching.left && this.pinching.right;
    if (!both) { this.confirmSince = 0; this.confirmFired = false; return; }
    if (!this.confirmSince) this.confirmSince = now;
    if (!this.confirmFired && now - this.confirmSince > 600) {
      this.confirmFired = true;
      const pr = this.lastState?.proposal;
      const waiting = this.panelAwaiting();
      if (pr?.status === "valid") { this.link.send({ type: "proposal_accept", proposal_id: pr.proposal_id, via: "two_hand_confirm" }); this.say(`Confirmed with both hands: ${pr.summary}`); }
      else if (waiting) {                                          // REQ-CNX-005: the host-written prompt, allowed with both hands
        this.link.send({ type: "panel_arm", connector_id: waiting.connector_id, confirm: "two_hand", prompt_digest: waiting.prompt_digest });
        this.say("Control panel allowed with both hands");
      }
      else this.say("Two-hand confirm: nothing to confirm");
    }
  }
  /** Accept the shown proposal with a LEFT-hand pinch held 0.5 s (owner, 2026-12-05: the ACCEPT pad was unreliable and
   *  is gone). Not while the left hand holds an object or drives an armed pinch control, not while the right hand also
   *  pinches (the two-hand confirm owns that), and never for proposals that need both hands (REQ-MRO-008 twins).
   *  With controllers, the left trigger does the same. Without a proposal a pinch stays an ordinary pinch. */
  private leftSince = 0;
  private leftFired = false;
  private leftPinchAccept(now: number, leftTrigger: boolean) {
    const on = this.pinching.left || leftTrigger;
    if (!on) { this.leftSince = 0; this.leftFired = false; return; }
    if (this.pinching.right) { this.leftSince = 0; return; }
    if (!this.leftSince) this.leftSince = now;
    if (this.leftFired || now - this.leftSince < 500) return;
    this.leftFired = true;
    const st = this.lastState, pr = st?.proposal;
    if (!pr || pr.status !== "valid") return;
    if (pr.needs_two_hand_confirm) { this.say("This one needs BOTH hands: pinch both for 0.6 s"); return; }
    const holding = (st?.objects?.objects ?? []).some((o: any) => String(o.held_by ?? "").startsWith("left"));
    const bound = (st?.panels ?? []).some((pn: any) => pn.state === "armed" && pn.controls.some((c: any) => c.input === "pinch" && (c.side ?? "either") !== "right"));
    if (holding || bound) return;
    this.link.send({ type: "proposal_accept", proposal_id: pr.proposal_id, via: "left_pinch" });
    this.say(`Accepted (left pinch): ${pr.summary}`);
  }
  /** The newest panel that passed its dry run and waits for a person's permission. */
  private panelAwaiting(): any {
    return [...(this.lastState?.panels ?? [])].reverse().find((p: any) => p.state === "dry_run_passed" && p.prompt);
  }
  private palmStop(now: number) {
    const both = this.openPalm.left && this.openPalm.right;
    if (!both) { this.palmSince = 0; this.palmFired = false; return; }
    if (!this.palmSince) this.palmSince = now;
    if (!this.palmFired && now - this.palmSince > 300) { this.palmFired = true; this.estop("two_palm_gesture"); }
  }

  estop(reason: string) { this.link.send({ type: "estop", reason }); this.say("EMERGENCY STOP: everything paused"); }
  private say(text: string) { this.flash = { text, until: performance.now() + 2500 }; }

  // ---------------------------------------------------------------------------------------------- bench pads
  private buildPads() {
    for (const p of this.pads) this.viewer.benchGroup.remove(p.mesh);
    this.pads = [];
    const y = this.viewer.benchSize.d / 2 - 0.07;
    // bench-local x: left of the robot from the user's view is +x (local +Y faces the user)
    const defs: [PadId, number, number, string][] = this.mode === "replay"
      ? [["restart", 0.44, 0x6b4fbb, "RESTART"], ["pause", 0.3, 0x3b4350, "PAUSE"], ["recenter", -0.44, 0x2a55c9, "RECENTER"]]
      : this.kind === "ar"
      ? [["stop", 0.44, 0xcc3a34, "STOP"], ["resume", 0.3, 0x17875a, "RESUME"], ["ball", 0.16, 0xe38b1e, "BALL"], ["clear", -0.02, 0x8d96a3, "CLEAR"],
         ["place", -0.16, 0x2a55c9, "PLACE"], ["exitmr", -0.3, 0x3b4350, "EXIT MR"], ["rec", -0.44, 0xb3261e, "REC"], ["savespot", -0.44, 0x2a55c9, "SAVE SPOT"]]
      : [["stop", 0.44, 0xcc3a34, "STOP"], ["resume", 0.3, 0x17875a, "RESUME"], ["recenter", -0.44, 0x2a55c9, "RECENTER"],
         ["trialsD", -0.3, 0x6b4fbb, "10 HAND"], ["rec", -0.16, 0xb3261e, "REC"], ["ball", 0.16, 0xe38b1e, "BALL"], ["clear", -0.02, 0x8d96a3, "CLEAR"]];
    if (this.mode === "live") defs.push(["talk", 0.44, 0x2a55c9, "TALK"],       // second row, nearer the robot (accept = left pinch)
                                        ["stick", 0.16, 0xa0682a, "STICK"], ["reset", -0.16, 0x8a5a00, "RESET"], ["info", -0.3, 0x5a6472, this.debug ? "INFO ON" : "INFO"]);
    for (const [id, x, color, text] of defs) {
      const row2 = id === "talk" || id === "accept" || id === "savespot" || id === "stick" || id === "info" || id === "reset";
      const g = new THREE.Group();
      const disc = new THREE.Mesh(new THREE.CylinderGeometry(PAD_RADIUS_M, PAD_RADIUS_M, 0.012, 32), new THREE.MeshStandardMaterial({ color, roughness: 0.4 }));
      disc.rotation.x = Math.PI / 2; disc.position.z = 0.006;
      const tag = label(text, "#" + color.toString(16).padStart(6, "0"));
      tag.position.set(0, 0, 0.045); tag.scale.set(0.07, 0.0175, 1);
      g.add(disc, tag);
      g.position.set(x * this.viewer.benchSize.w / 1.2, row2 ? y - 0.11 : y, 0);   // pads scale with a narrower console
      this.viewer.benchGroup.add(g);
      this.pads.push({ id, mesh: g });
    }
  }

  /** A pad fires on a poke from above: the fingertip must have hovered 3-15 cm over it in the last 0.8 s (2026-12-05:
   *  a hand sweeping forward over the console toward a floor-standing robot fired PLACE and left the push input off).
   *  STOP keeps the old, easier rule: a missed stop is worse than an accidental one. */
  private padArmed = new Map<string, number>();
  lastPad: { id: string; at: number } | null = null;
  private pokePads(tipsX: Vec3[], headX: Vec3, headQ: QuatXyzw, now: number) {
    if (!this.pads.length) return;
    const w = new THREE.Vector3();
    for (const p of this.pads) {
      p.mesh.getWorldPosition(w);
      for (const t of tipsX) {
        const dx = t[0] - w.x, dz = t[2] - w.z, dy = t[1] - w.y, h2 = dx * dx + dz * dz;
        if (h2 < (PAD_RADIUS_M * 1.3) ** 2 && dy >= 0.03 && dy < 0.15) this.padArmed.set(p.id, now);
        if (now < this.padCooldown) continue;
        const fromAbove = p.id === "stop" || now - (this.padArmed.get(p.id) ?? -1e9) < 800;
        if (h2 < PAD_RADIUS_M ** 2 && dy > -0.01 && dy < 0.03 && fromAbove) {
          this.padCooldown = now + 1200;
          this.padArmed.delete(p.id);
          this.lastPad = { id: p.id, at: now };
          if (p.id === "stop") this.estop("user_gesture");
          else if (p.id === "resume") { this.link.send({ type: "resume" }); this.say("Resumed"); }
          else if (p.id === "trialsD" || p.id === "trialsE") this.toggleTrials(p.id === "trialsD" ? "D" : "E");
          else if (p.id === "ball") { this.link.send({ type: "object_quick", what: "ball" }); this.say("Ball on the bench: pinch or grip near it to hold"); }
          else if (p.id === "clear") { this.link.send({ type: "object_quick", what: "clear" }); this.say("Objects removed"); }
          else if (p.id === "reset") { this.link.send({ type: "reset" }); this.say("Robot reset: back to its start, standing"); }
          else if (p.id === "stick") { this.link.send({ type: "object_quick", what: "stick" }); this.say("Stick on the bench: grip or pinch it to poke the robot"); }
          else if (p.id === "info") {
            this.debug = !this.debug;
            localStorage.setItem("irsp.xrDebug", this.debug ? "1" : "0");
            this.buildPads();
            this.say(this.debug ? "Details on: latency, rates, help" : "Details off");
          }
          else if (p.id === "rec") {
            const rec = this.lastState?.capture?.recording;
            const req = (this.link as any).captureRequest?.() ?? { scopes: ["head_pose", "hand_joints", "controller_pose", "sim_events"], subject_ref: "p1" };
            this.link.send(rec ? { type: "capture_stop" } : { type: "capture_start", ...req });
            this.say(rec ? "Recording stopped and saved on the PC" : "Recording: head, hands, controllers, simulation. Poke REC again to stop.");
          }
          else if (p.id === "talk") this.toggleTalk();
          else if (p.id === "accept") {
            const pr = this.lastState?.proposal;
            if (pr?.status === "valid") { this.link.send({ type: "proposal_accept", proposal_id: pr.proposal_id }); this.say(`Accepted: ${pr.summary}`); }
            else this.say(pr ? "That proposal was rejected: nothing to accept" : "Nothing to accept: poke TALK and say what you want");
          }
          else if (p.id === "savespot") {
            const spot = this.mr.last ?? (this.cal ? [headX[0], this.cal.benchHeight, headX[2]] as Vec3 : null);
            if (this.mr.anchor === "manual" || !spot) this.say("Place the bench on a real surface first (PLACE)");
            else this.saveSpot(this.lastFrame, spot, headX);
          }
          else if (p.id === "place") { this.mr.state = "placing"; this.say("PLACE: touch is off until you place the robot again and poke OK · START"); }
          else if (p.id === "exitmr") { this.say("Leaving passthrough: the simulation keeps running"); this.exit(); }
          else if (p.id === "restart") { this.viewer.seek(0); this.viewer.playing = true; this.say("Replay restarted"); }
          else if (p.id === "pause") { this.viewer.playing = !this.viewer.playing; this.say(this.viewer.playing ? "Playing" : "Paused"); }
          else this.recenterAt(headX, yawFromQuatX(headQ));
          return;
        }
      }
    }
  }

  // ---------------------------------------------------------------------------------------------- control panels (M-19)
  // The newest ARMED panel appears as a board to the user's right of the bench. Sliders follow a fingertip or controller
  // tip along their track; buttons are poked. Every input goes to the host as panel_input, where the binding's declared
  // range, rate limit and watchdog apply (connectors.py); the board only draws and sends. STOP or DISARM removes it.
  private board: { cid: string; group: THREE.Group; ctls: BoardCtl[]; xa: number; bx: number; disarmY: number; disarmCool: number; timeout: number } | null = null;

  private syncBoard() {
    const panels: any[] = this.lastState?.panels ?? [];
    const armed = this.mode === "live" ? [...panels].reverse().find((p) => p.state === "armed") : undefined;
    if (this.board && (!armed || armed.connector_id !== this.board.cid)) {
      this.viewer.benchGroup.remove(this.board.group);
      this.board = null;
      if (!armed) this.say("Control panel disarmed");
    }
    if (!armed || this.board || !this.cal) return;
    const W = this.viewer.benchSize.w, D = this.viewer.benchSize.d;
    const cx = -(W / 2 + 0.17), top = D / 2 - 0.06;              // user's right of the bench (bench-local -x), rows away from the user
    const ctlsIn = (armed.controls ?? []).filter((c: any) => c.input !== "pinch").slice(0, 6);   // pinch bindings need no board
    const g = new THREE.Group();
    const depth = (ctlsIn.length + 1) * BOARD_ROW_M + 0.04;
    const plate = new THREE.Mesh(new THREE.BoxGeometry(0.3, depth, 0.008), new THREE.MeshStandardMaterial({ color: 0xe9ecf1, roughness: 0.8 }));
    plate.position.set(cx, top - depth / 2 + 0.03, -0.004);
    const head = label("PANEL · ARMED", "#17875a"); head.position.set(cx, top + 0.045, 0.03); head.scale.set(0.12, 0.03, 1);
    g.add(plate, head);
    const xa = cx + BOARD_TRACK_M / 2;                          // the user's left end of each track = input 0
    const ctls: BoardCtl[] = [];
    ctlsIn.forEach((c: any, k: number) => {
      const y = top - k * BOARD_ROW_M;
      const tag = wideLabel(c.label); tag.position.set(cx, y + 0.024, 0.035);
      g.add(tag);
      const ctl: BoardCtl = { b: c.binding, kind: c.kind, action: c.action, label: c.label, unit: c.unit ?? "", out: c.output_range ?? null, y, tag,
                              value: 0.5, rest: null, sentAt: 0, sentV: -1, touchedAt: 0, cool: 0, shownAt: 0 };
      if (c.kind === "continuous" && ctl.out) {
        const [o0, o1] = ctl.out;
        const r = REST_OUT[c.action];
        ctl.value = r !== undefined && o1 !== o0 ? Math.min(1, Math.max(0, (r - o0) / (o1 - o0))) : 0.5;
        if (c.action === "set_walk_speed" || c.action === "set_turn_rate") ctl.rest = ctl.value;
        const track = new THREE.Mesh(new THREE.BoxGeometry(BOARD_TRACK_M, 0.012, 0.004), new THREE.MeshStandardMaterial({ color: 0x8d96a3 }));
        track.position.set(cx, y, 0.002);
        const knob = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.014, 0.014, 24), new THREE.MeshStandardMaterial({ color: 0x2a55c9, roughness: 0.4 }));
        knob.rotation.x = Math.PI / 2; knob.position.set(xa - ctl.value * BOARD_TRACK_M, y, 0.007);
        g.add(track, knob);
        ctl.knob = knob;
        relabel(tag, this.boardText(ctl));
      } else {
        const disc = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.01, 28), new THREE.MeshStandardMaterial({ color: 0x6b4fbb, roughness: 0.4 }));
        disc.rotation.x = Math.PI / 2; disc.position.set(cx, y, 0.005);
        g.add(disc);
      }
      ctls.push(ctl);
    });
    const disarmY = top - ctlsIn.length * BOARD_ROW_M;
    const dd = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.01, 28), new THREE.MeshStandardMaterial({ color: 0x3b4350, roughness: 0.4 }));
    dd.rotation.x = Math.PI / 2; dd.position.set(cx, disarmY, 0.005);
    const dt = label("DISARM", "#3b4350"); dt.position.set(cx, disarmY + 0.022, 0.035); dt.scale.set(0.07, 0.0175, 1);
    g.add(dd, dt);
    this.viewer.benchGroup.add(g);
    this.board = { cid: armed.connector_id, group: g, ctls, xa, bx: cx, disarmY, disarmCool: 0, timeout: (armed.limits?.watchdog_timeout_s ?? 2) * 1000 };
    this.say("Control panel armed: it is on the board to your right");
  }

  private boardText(c: BoardCtl): string {
    if (!c.out) return c.label;
    const v = c.out[0] + (c.out[1] - c.out[0]) * c.value;
    return `${c.label}: ${v.toFixed(Math.abs(c.out[1] - c.out[0]) < 2 ? 2 : 1)} ${c.unit}`.trim();
  }

  private pokeBoard(tipsX: Vec3[], now: number) {
    const bd = this.board;
    if (!bd) return;
    const send = (m: any) => this.link.send({ ...m, connector_id: bd.cid });
    for (const t of tipsX) {
      const l = this.viewer.benchGroup.worldToLocal(new THREE.Vector3(t[0], t[1], t[2]));
      if (l.z < -0.012 || l.z > 0.035) continue;                   // only a tip at the board's surface acts
      for (const c of bd.ctls) {
        if (Math.abs(l.y - c.y) > 0.022) continue;
        if (c.kind === "continuous" && c.knob) {
          if (l.x > bd.xa + 0.015 || l.x < bd.xa - BOARD_TRACK_M - 0.015) continue;
          c.value = Math.min(1, Math.max(0, (bd.xa - l.x) / BOARD_TRACK_M));
          c.knob.position.x = bd.xa - c.value * BOARD_TRACK_M;
          c.touchedAt = now;
          // the host rate-limits; resend while held so the watchdog sees a live hand
          if ((now - c.sentAt > 60 && Math.abs(c.value - c.sentV) > 0.005) || now - c.sentAt > 500) {
            send({ type: "panel_input", binding: c.b, value: Math.round(c.value * 1000) / 1000 });
            c.sentAt = now; c.sentV = c.value;
          }
          if (now - c.shownAt > 120) { c.shownAt = now; relabel(c.tag, this.boardText(c)); }
        } else if (Math.hypot(l.x - bd.bx, l.y - c.y) < 0.026 && now > c.cool) {
          c.cool = now + 900;
          send({ type: "panel_input", binding: c.b });
          this.say(c.label);
        }
      }
      if (Math.hypot(l.x - bd.bx, l.y - bd.disarmY) < 0.026 && now > bd.disarmCool) {
        bd.disarmCool = now + 1500;
        send({ type: "panel_disarm" });
      }
    }
    for (const c of bd.ctls) {                                     // mirror the host watchdog: an untouched walk/turn control rests
      if (c.rest !== null && c.knob && c.value !== c.rest && now - c.touchedAt > bd.timeout) {
        c.value = c.rest; c.knob.position.x = bd.xa - c.value * BOARD_TRACK_M; relabel(c.tag, this.boardText(c));
      }
    }
  }

  // ---------------------------------------------------------------------------------------------- mixed reality (M-14)
  private async startMR(session: XRSession) {
    this.mr.state = "ack"; this.mr.last = null; this.mr.anchor = "manual"; this.mr.height = 0;
    this.viewer.setPassthrough(true);
    try {
      const viewerSpace = await session.requestReferenceSpace("viewer");
      this.mr.hit = (await session.requestHitTestSource?.({ space: viewerSpace })) ?? null;      // gaze ray: works for hands and controllers
    } catch { this.mr.hit = null; }
    if (!this.mr.reticle) {
      this.mr.reticle = new THREE.Mesh(new THREE.RingGeometry(0.035, 0.05, 40).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0x2a55c9, transparent: true, opacity: 0.9, depthTest: false }));
      this.mr.reticle.renderOrder = 10;
      this.viewer.scene.add(this.mr.reticle);
    }
    session.addEventListener("select", () => this.mrSelect());
    this.restoreSpot(session);
  }

  // persistent anchors (REQ-MRO-003): saved only on the user's action, restored at the next passthrough session
  anchor: { a: any; handle: string; name: string } | null = null;          // the spot saved in this session (kept alive while tracked)
  private restoring: { a: any; name: string; since: number } | null = null;
  anchorNote = "";
  private async restoreSpot(session: XRSession) {
    const spots = savedSpots();
    if (!spots.length) return;
    const spot = spots[spots.length - 1];
    const s: any = session;
    if (!s.restorePersistentAnchor) { this.anchorNote = "This browser cannot restore saved spots"; return; }
    try {
      const a = await s.restorePersistentAnchor(spot.handle);
      this.restoring = { a, name: spot.name, since: performance.now() };
      this.anchorNote = `Restoring "${spot.name}"…`;
    } catch { this.anchorNote = `Saved spot "${spot.name}" not found: place the bench again`; }
  }
  private async saveSpot(frame: XRFrame | null, spot: Vec3, head: Vec3) {
    const f: any = frame;
    if (!f?.createAnchor) { this.say("Saving spots is not supported by this browser"); return; }
    try {
      const back = Math.atan2(head[0] - spot[0], head[2] - spot[2]);
      const q = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), back);
      const ref = this.viewer.renderer.xr.getReferenceSpace()!;
      const a = await f.createAnchor(new XRRigidTransform({ x: spot[0], y: spot[1], z: spot[2] }, { x: q.x, y: q.y, z: q.z, w: q.w }), ref);
      const handle = await a.requestPersistentHandle();
      const name = `Spot ${savedSpots().length + 1} (${Math.round(spot[1] * 100)} cm)`;
      storeSpots([...savedSpots(), { name, handle, saved_at: new Date().toISOString(), height_m: Math.round(spot[1] * 1000) / 1000 }]);
      this.anchor = { a, handle, name };
      this.say(`Saved "${name}": it will be restored next time you enter MR`);
    } catch (e) { this.say(`Could not save this spot: ${e} (the headset may have reached its limit of saved spots)`); }
  }
  /** Delete a saved spot from the browser list and, when the session allows, from the headset. */
  static async forgetSpot(handle: string, session?: XRSession | null) {
    storeSpots(savedSpots().filter((x) => x.handle !== handle));
    try { await (session as any)?.deletePersistentAnchor?.(handle); } catch { /* not in a session: the headset keeps it until reused */ }
  }

  private headCache: { x: Vec3; q: QuatXyzw } | null = null;
  private mrSelect() {
    if (this.kind !== "ar" || !this.headCache) return;
    const st = this.mr.state;
    if (st === "ack") this.mr.state = "placing";
    else if (st === "placing") {
      const spot = this.mr.last;
      if (spot) this.placeOn(spot, this.headCache.x);
      else { this.mr.anchor = "manual"; this.recenterAt(this.headCache.x, yawFromQuatX(this.headCache.q)); this.sendCalibration(); }
      this.mr.state = "ack2";
    } else if (st === "ack2") this.mr.state = "live";
  }

  private placeOn(spotIn: Vec3, head: Vec3) {
    // On the floor (hit below 15 cm): snap to the floor (a hit a few cm low put the robot "underground") and put the
    // pads on a console at hand height between you and the robot; on a table the pads stay on the table edge.
    const floor = spotIn[1] < 0.15;
    const spot: Vec3 = floor ? [spotIn[0], Math.max(0, spotIn[1]), spotIn[2]] : spotIn;
    const tp = this.viewer.trunkPose(0);
    const robot: Vec3 = tp ? [tp.pos.x, tp.pos.y, 0] : [0, 0, 0];
    this.cal = placeAt(uuid(), head, spot, robot, tp ? tp.yaw : 0);
    this.calRobot = robot; this.calT0 = [...this.cal.t] as Vec3;
    const back = Math.atan2(head[0] - spot[0], head[2] - spot[2]);
    if (floor) {
      const handH = Math.min(0.95, Math.max(0.55, head[1] - BENCH_BELOW_EYES_M));
      const dx = spot[0] - head[0], dz = spot[2] - head[2], n = Math.hypot(dx, dz) || 1;
      const d = Math.max(0.2, Math.min(0.45, n - 0.35));
      const cW = xToW(this.cal, [head[0] + (dx / n) * d, 0, head[2] + (dz / n) * d]);
      this.viewer.setCalibration(this.cal, new THREE.Vector3(cW[0], cW[1], 0), tp ? tp.yaw : 0, handH - spot[1]);
      this.panel.mesh.position.set(spot[0] - Math.sin(back) * 0.5, Math.max(1.2, handH + 0.6), spot[2] - Math.cos(back) * 0.5);
    } else {
      this.viewer.setCalibration(this.cal, new THREE.Vector3(robot[0], robot[1], 0), tp ? tp.yaw : 0);
      this.panel.mesh.position.set(spot[0] - Math.sin(back) * 0.45, spot[1] + 0.42, spot[2] - Math.cos(back) * 0.45);
    }
    this.mr.anchor = floor ? "floor_point" : "surface_hit_test";
    this.mr.height = spot[1];
    this.buildPads();
    this.panel.mesh.rotation.set(-0.12, back, 0, "YXZ");
    this.sendCalibration();
  }

  private sendCalibration() {
    if (!this.cal) return;
    this.link.send({ type: "calibration", calibration_id: this.cal.id, T_W_X: { yaw_rad: this.cal.yaw, translation_m: this.cal.t, scale: 1.0 },
                     anchor: { kind: this.kind === "ar" ? this.mr.anchor : "manual", height_m: R5(this.cal.benchHeight) } });
  }

  /** Before the user has acknowledged the safety reminder and placed the bench: no input reaches the robot. */
  private lastFrame: XRFrame | null = null;
  private mrFrame(frame: XRFrame, ref: XRReferenceSpace, headX: Vec3, headQ: QuatXyzw, now: number) {
    this.headCache = { x: headX, q: headQ };
    this.lastFrame = frame;
    if (this.restoring) {
      const pose = frame.getPose(this.restoring.a.anchorSpace, ref);
      if (pose && this.mr.state === "ack") {               // restored: placement done, the reminder still has to be acknowledged
        const p = pose.transform.position;
        this.placeOn([p.x, p.y, p.z], headX);
        this.anchorNote = `Restored "${this.restoring.name}"`;
        this.restoring = null;
        this.mr.state = "ack2";
      } else if (now - this.restoring.since > 8000) {
        this.anchorNote = `Saved spot "${this.restoring.name}" not found here: place the bench again`;
        this.restoring = null;
      }
    }
    const r = this.mr.reticle!;
    if (this.mr.state === "placing" && this.mr.hit) {
      const h = frame.getHitTestResults(this.mr.hit)[0]?.getPose(ref);
      if (h) {
        const p = h.transform.position;
        this.mr.last = [p.x, p.y, p.z];
        r.position.set(p.x, p.y + 0.002, p.z); r.visible = true;
      } else { r.visible = false; this.mr.last = null; }
    } else r.visible = false;
    this.mrButton(this.mr.state === "ack" || this.mr.state === "ack2", frame, ref, headX, headQ, now);
    for (const src of this.session!.inputSources) {             // A also confirms (controllers); B still stops everything
      const b = src.gamepad ? Array.from(src.gamepad.buttons).map((x) => x.value || (x.pressed ? 1 : 0)) : [];
      const side = src.handedness;
      const edge = (i: number) => { const key = `mr${side}${i}`, down = (b[i] ?? 0) > 0.5, was = this.btnPrev.get(key) ?? false; this.btnPrev.set(key, down); return down && !was; };
      if (side === "right" && edge(4)) this.mrSelect();
      if (side === "right" && edge(5)) this.estop("user_button");
    }
    if (now - this.panelAt > 200) {
      this.panelAt = now;
      const st = this.lastState, stale = !st || now - (st._recv ?? 0) > 1000;
      const lines: { text: string; color?: string; size?: number; chip?: string }[] = [stale
        ? { chip: "DISCONNECTED", color: "#cc3a34", text: NO_LINK, size: 28 }
        : { chip: "PASSTHROUGH · LIVE SIMULATION", color: "#c27c0e", text: "the robot is simulated on the host; your room is shown, not simulated", size: 26 }];
      if (this.mr.state === "ack" || this.mr.state === "ack2") {
        lines.push({ text: MR_SAFETY, size: 34, color: "#cc3a34" }, { text: MR_ROOM, size: 28 },
                   { chip: "TOUCH OFF", color: "#cc3a34", text: "Poke the green OK · START button (or pinch, trigger, A) to acknowledge" + (this.mr.state === "ack" ? ", then place the bench." : ": touch and the pads start working."), size: 28 });
      } else {
        lines.push({ text: this.mr.hit ? (this.mr.last ? `Surface found ${(this.mr.last[1] * 100).toFixed(0)} cm above the floor: trigger or pinch to place the bench there` : "Look at a table or the floor within arm's reach") : "Hit test not available: trigger or pinch to place the bench in front of you", size: 30 },
                   { text: "Place it within arm's reach; you should not need to step toward it.", size: 26, color: "#5a6472" });
      }
      if (this.anchorNote) {
        lines.push({ text: this.anchorNote, size: 26, color: "#2a55c9" });
      }
      this.panel.draw(lines);
    }
    if (now - this.statsAt > 5000) { this.statsAt = now; this.sendStats(); }     // the PC sees which AR step the headset is on
  }

  /** The safety acknowledgement as a button you poke (REQ-MRO-005: the reminder must be acknowledged; a poke is as
   *  deliberate as a pinch, and it is the gesture people try first with their hands near the bench). Placed once per
   *  reminder, 0.38 m ahead and 0.3 m below the eyes; it needs the fingertip to arrive from outside, 0.6 s after it appears. */
  private mrBtn: { g: THREE.Group; state: string; since: number; armed: boolean } | null = null;
  private mrButton(show: boolean, frame: XRFrame, ref: XRReferenceSpace, headX: Vec3, headQ: QuatXyzw, now: number) {
    if (!show) { if (this.mrBtn) { this.mrBtn.g.visible = false; this.mrBtn.state = ""; } return; }
    if (!this.mrBtn) {
      const g = new THREE.Group();
      const disc = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.014, 40), new THREE.MeshBasicMaterial({ color: 0x17875a }));
      disc.rotation.x = Math.PI / 2;
      const tag = label("OK · START", "#17875a"); tag.position.set(0, 0, 0.012); tag.scale.set(0.09, 0.0225, 1);
      g.add(disc, tag); g.renderOrder = 20;
      this.viewer.scene.add(g);
      this.mrBtn = { g, state: "", since: now, armed: false };
    }
    const b = this.mrBtn;
    if (b.state !== this.mr.state) {
      const yaw = yawFromQuatX(headQ), f = [-Math.sin(yaw), -Math.cos(yaw)];
      b.g.position.set(headX[0] + f[0] * 0.38, headX[1] - 0.3, headX[2] + f[1] * 0.38);
      b.g.rotation.set(0, yaw, 0);
      b.state = this.mr.state; b.since = now; b.armed = false;
    }
    b.g.visible = true;
    let nearest = Infinity;
    for (const src of this.session!.inputSources) {
      let p: DOMPointReadOnly | null = null;
      if (src.hand) { const j = src.hand.get("index-finger-tip"); p = j ? frame.getJointPose?.(j, ref)?.transform.position ?? null : null; }
      else if (src.targetRaySpace) p = frame.getPose(src.targetRaySpace, ref)?.transform.position ?? null;
      if (p) nearest = Math.min(nearest, Math.hypot(p.x - b.g.position.x, p.y - b.g.position.y, p.z - b.g.position.z));
    }
    if (nearest > 0.1) b.armed = now - b.since > 600;
    else if (nearest < 0.05 && b.armed) { b.armed = false; this.mrSelect(); }
  }

  /** Replay mode, per frame: keep the robot on the bench (follow its trunk in the ground plane), buttons, pads, panel. */
  private replayFrame(frame: XRFrame, ref: XRReferenceSpace, headX: Vec3, headQ: QuatXyzw, now: number) {
    const cal = this.cal!, tp = this.viewer.trunkPose(0);
    if (tp) {
      const a = 1 - Math.exp(-4 * Math.min(0.1, 1 / Math.max(30, this.stats(now).xr_frame_rate_hz || 72)));
      // p_X = C^-1 Rz(-yaw) (p_W - t): shifting t by the robot's ground-plane displacement keeps it at the bench centre
      const goal = [this.calT0[0] + (tp.pos.x - this.calRobot[0]), this.calT0[1] + (tp.pos.y - this.calRobot[1])];
      cal.t = [cal.t[0] + (goal[0] - cal.t[0]) * a, cal.t[1] + (goal[1] - cal.t[1]) * a, cal.t[2]];
      this.viewer.updateCalibration(cal);
    }
    const tipsX: Vec3[] = [];
    for (const src of this.session!.inputSources) {
      const side = src.handedness;
      if (src.hand) {
        const tip = [...src.hand.values()][9];
        const p = tip ? frame.getJointPose?.(tip, ref) : null;
        if (p) tipsX.push([p.transform.position.x, p.transform.position.y, p.transform.position.z]);
      } else if (src.targetRaySpace) {
        const a = frame.getPose(src.targetRaySpace, ref);
        if (a) tipsX.push([a.transform.position.x, a.transform.position.y, a.transform.position.z]);
        const b = src.gamepad ? Array.from(src.gamepad.buttons).map((x) => x.value || (x.pressed ? 1 : 0)) : [];
        const edge = (i: number) => { const key = `${side}${i}`, down = (b[i] ?? 0) > 0.5, was = this.btnPrev.get(key) ?? false; this.btnPrev.set(key, down); return down && !was; };
        if (side === "right" && edge(4)) { this.recenterAt(headX, yawFromQuatX(headQ)); this.viewer.seek(0); this.viewer.playing = true; }
        if (side === "right" && edge(5)) { this.viewer.playing = !this.viewer.playing; this.say(this.viewer.playing ? "Playing" : "Paused"); }
      }
    }
    this.pokePads(tipsX, headX, headQ, now);
    // loop at the end (after a 2 s hold) so the run can be watched again without taking the headset off
    if (!this.viewer.playing && this.viewer.time >= this.viewer.duration - 1e-6) {
      if (!this.endedAt) this.endedAt = now;
      else if (now - this.endedAt > 2000) { this.endedAt = 0; this.viewer.seek(0); this.viewer.playing = true; }
    } else this.endedAt = 0;
    if (now - this.panelAt > 200) { this.panelAt = now; this.drawReplayPanel(now); }
  }

  private drawReplayPanel(now: number) {
    const r = this.replay!;
    const ok = r.verdict === "bitwise_match";
    const lines: { text: string; color?: string; size?: number; chip?: string }[] = [
      { chip: "REPLAY", color: "#6b4fbb", text: ok ? "re-executed on the host: bit-identical to the recorded run" : `replay check: ${r.verdict.replace(/_/g, " ")}`, size: 30 },
      { text: `${r.title}`, size: 32 },
      { text: `seed ${r.seed} · ${r.policy_id} · t ${this.viewer.time.toFixed(1)} / ${this.viewer.duration.toFixed(1)} s${this.viewer.playing ? "" : " · paused"}`, size: 28, color: "#3b4350" },
      { text: "Recorded physics played back, not live: nothing you do changes this run. The view follows the robot.", size: 24, color: "#5a6472" },
      { text: "A restart · B pause/play · pads RESTART, PAUSE, RECENTER", size: 24, color: "#5a6472" },
    ];
    if (this.flash && now < this.flash.until) lines.push({ text: this.flash.text, size: 34, color: "#6b4fbb" });
    this.panel.draw(lines);
  }

  // ---------------------------------------------------------------------------------------------- voice (M-08)
  private rec: { mr: MediaRecorder; chunks: Blob[] } | null = null;
  /** Push-to-talk: first poke records, second poke sends the audio to the host's speech-to-text, then the text to the
   *  bench ("moon gravity", "a ball in my right hand"). The proposal appears on the panel; a left pinch accepts it. */
  async toggleTalk() {
    if (this.rec) { this.rec.mr.stop(); return; }
    if (!this.lastState || performance.now() - (this.lastState._recv ?? 0) > 1000) { this.say(`TALK needs the PC. ${NO_LINK}`); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      this.rec = { mr, chunks: [] };
      mr.ondataavailable = (e) => this.rec?.chunks.push(e.data);
      mr.onstop = async () => {
        const blob = new Blob(this.rec?.chunks ?? [], { type: mr.mimeType || "audio/webm" });
        this.rec = null;
        this.hideMic();
        stream.getTracks().forEach((t) => t.stop());
        this.say("Listening done: transcribing…");
        try {
          if (blob.size < 1000) { this.say("Nothing recorded (the microphone gave no audio): poke TALK, speak, then poke TALK again"); return; }
          const res = await fetch("/api/voice/transcribe", { method: "POST", headers: { "Content-Type": blob.type }, body: blob });
          const r = await res.json().catch(() => ({}));
          if (!res.ok) { this.say(`Speech failed on the PC: ${r.detail ?? res.status}`); return; }
          const text = (r.transcript ?? r.text ?? "").trim();
          if (!text) { this.say("Nothing heard: speak closer, then poke TALK again"); return; }
          this.say(`Heard: "${text}"`);
          this.link.send({ type: "say", text });
        } catch (e) { this.say(`Speech failed: the PC did not answer (${e}). ${NO_LINK}`); }
      };
      mr.start();
      this.showMic(stream);
      this.say("Listening… poke TALK again when done");
    } catch (e) { this.say(`Microphone not available: ${e}`); }
  }

  /** A big microphone in front of the user while TALK records; the ring follows the voice level. */
  private showMic(stream: MediaStream) {
    this.hideMic();
    const draw = (ring: boolean) => {
      const c = document.createElement("canvas"); c.width = 256; c.height = 256;
      const g = c.getContext("2d")!;
      if (ring) { g.strokeStyle = "rgba(42,85,201,0.85)"; g.lineWidth = 10; g.beginPath(); g.arc(128, 128, 118, 0, Math.PI * 2); g.stroke(); }
      else {
        g.fillStyle = "rgba(42,85,201,0.95)"; g.beginPath(); g.arc(128, 128, 100, 0, Math.PI * 2); g.fill();
        g.fillStyle = "#fff"; g.beginPath(); g.roundRect(104, 52, 48, 92, 24); g.fill();
        g.strokeStyle = "#fff"; g.lineWidth = 10; g.lineCap = "round";
        g.beginPath(); g.arc(128, 118, 42, 0.1 * Math.PI, 0.9 * Math.PI); g.stroke();
        g.beginPath(); g.moveTo(128, 162); g.lineTo(128, 188); g.moveTo(102, 190); g.lineTo(154, 190); g.stroke();
      }
      const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
      const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false, transparent: true }));
      sp.renderOrder = 999; sp.scale.set(0.14, 0.14, 1);
      return sp;
    };
    const icon = draw(false), ring = draw(true);
    this.visuals.add(icon, ring);
    let ac: AudioContext, an: AnalyserNode;
    try {
      ac = new AudioContext(); an = ac.createAnalyser(); an.fftSize = 512;
      ac.createMediaStreamSource(stream).connect(an);
    } catch { ac = null as any; an = null as any; }
    this.mic = { icon, ring, ac, an, buf: new Uint8Array(512), level: 0 };
  }

  private hideMic() {
    if (!this.mic) return;
    this.visuals.remove(this.mic.icon, this.mic.ring);
    for (const s of [this.mic.icon, this.mic.ring]) { (s.material as THREE.SpriteMaterial).map?.dispose(); s.material.dispose(); }
    try { this.mic.ac?.close(); } catch { /* already closed */ }
    this.mic = null;
  }

  /** Keep the microphone 0.5 m in front of the eyes, slightly low, and pulse the ring with the voice. */
  private updateMic(headX: Vec3, headQ: QuatXyzw) {
    const m = this.mic;
    if (!m) return;
    const yaw = yawFromQuatX(headQ), f = [-Math.sin(yaw), -Math.cos(yaw)];
    for (const s of [m.icon, m.ring]) s.position.set(headX[0] + f[0] * 0.5, headX[1] - 0.08, headX[2] + f[1] * 0.5);
    if (m.an) {
      m.an.getByteTimeDomainData(m.buf);
      let sum = 0;
      for (const v of m.buf) sum += ((v - 128) / 128) ** 2;
      m.level = 0.7 * m.level + 0.3 * Math.min(1, Math.sqrt(sum / m.buf.length) * 6);
    }
    const k = 0.14 * (1 + 0.45 * m.level);
    m.ring.scale.set(k, k, 1);
  }

  /** The commanded motion path (ideal, blue), the path actually walked (green) and a mat under them, in the
   *  simulation frame. The bench top is 1.2 x 0.8 m; the mat shows where the robot walks beyond it. */
  private updatePath(mo: any) {
    const tube = (pts: number[][], r: number, color: number) => {
      const v = pts.map((q) => new THREE.Vector3(q[0], q[1], 0.004));
      if (v.length < 2) return null;
      const curve = new THREE.CatmullRomCurve3(v, false, "centripetal");
      const m = new THREE.Mesh(new THREE.TubeGeometry(curve, Math.min(400, v.length * 2), r, 6, false),
                               new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.9 }));
      this.viewer.world.add(m);
      return m;
    };
    const drop = (m: THREE.Mesh | null) => { if (m) { this.viewer.world.remove(m); m.geometry.dispose(); (m.material as THREE.Material).dispose(); } };
    if (!mo?.active) {
      if (this.pathViz) { drop(this.pathViz.path); drop(this.pathViz.walked); drop(this.pathViz.mat); this.pathViz = null; }
      return;
    }
    if (!mo.path_m) return;                                      // the host sends the paths about once a second
    if (!this.pathViz || this.pathViz.planId !== mo.plan_id) {
      if (this.pathViz) { drop(this.pathViz.path); drop(this.pathViz.walked); drop(this.pathViz.mat); }
      const pts: number[][] = mo.path_m;
      const xs = pts.map((q) => q[0]), ys = pts.map((q) => q[1]);
      const x0 = Math.min(...xs) - 0.2, x1 = Math.max(...xs) + 0.2, y0 = Math.min(...ys) - 0.2, y1 = Math.max(...ys) + 0.2;
      const mat = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0, y1 - y0),
                                 new THREE.MeshStandardMaterial({ color: 0xdfe5ec, roughness: 0.95, transparent: true, opacity: this.viewer.passthrough ? 0.2 : 0.92 }));
      mat.position.set((x0 + x1) / 2, (y0 + y1) / 2, -0.002);     // just under the bench top: shows only where the path leaves the bench
      mat.receiveShadow = true;
      mat.userData.surface = { base: 0xdfe5ec, rough: 0.95, opacity: 0.92, passthroughOpacity: 0.2 };
      this.viewer.styleSurface(mat);                                 // the mat is floor too: it shows the friction
      this.viewer.world.add(mat);
      this.pathViz = { planId: mo.plan_id, path: tube(pts, 0.004, 0x2a55c9), walked: null, mat, walkedN: 0 };
    }
    const w: number[][] = mo.walked_m ?? [];
    if (w.length >= 2 && w.length !== this.pathViz.walkedN) {
      drop(this.pathViz.walked);
      const step = Math.max(1, Math.floor(w.length / 120));
      this.pathViz.walked = tube(w.filter((_, i) => i % step === 0 || i === w.length - 1), 0.003, 0x17875a);
      this.pathViz.walkedN = w.length;
    }
  }

  /** Guided 10-push block (TEST_STRATEGY 5.2 D = hand, E = controller); poking a trial pad while a block runs stops it. */
  toggleTrials(block: "D" | "E") {
    const pr = this.lastState?.embodied?.protocol;
    if (pr && (pr.phase === "waiting" || pr.phase === "judging" || pr.phase === "settling")) {
      this.link.send({ type: "protocol_stop" });
      this.say(`Block ${pr.block} stopped`);
    } else {
      this.link.send({ type: "protocol_start", block });
      this.say(block === "D" ? "10 fingertip pushes: one push per trial" : "10 controller pushes: one push per trial");
    }
  }

  // ---------------------------------------------------------------------------------------------- visuals
  private buildVisuals() {
    const r = this.viewer.renderer;
    const hands = new XRHandModelFactory();
    for (let i = 0; i < 2; i++) {
      const hand = r.xr.getHand(i);
      hand.add(hands.createHandModel(hand, "spheres"));
      const grip = r.xr.getControllerGrip(i);
      const body = new THREE.Mesh(new THREE.BoxGeometry(0.035, 0.03, 0.11), new THREE.MeshStandardMaterial({ color: 0x2b3038, roughness: 0.5 }));
      body.position.set(0, -0.01, 0.03);
      grip.add(body);
      const aim = r.xr.getController(i);
      const tip = new THREE.Mesh(new THREE.SphereGeometry(0.006, 16, 12), new THREE.MeshBasicMaterial({ color: 0x2a55c9 }));
      const ray = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0, 0), new THREE.Vector3(0, 0, -0.08)]), new THREE.LineBasicMaterial({ color: 0x2a55c9, transparent: true, opacity: 0.5 }));
      aim.add(tip, ray);
      this.visuals.add(hand, grip, aim);
    }
    this.visuals.add(this.panel.mesh);
  }

  private ensureProxyViz(nRobots: number, n: number) {
    while (this.proxyViz.length < nRobots) {
      const m = this.link.mapping();
      const row = [];
      for (let k = 0; k < n; k++) {
        const r = m?.proxies?.[k]?.size_m?.[0] ?? 0.015;
        const sphere = new THREE.Mesh(new THREE.SphereGeometry(r, 20, 14), new THREE.MeshStandardMaterial({ color: 0x8d96a3, transparent: true, opacity: 0.55 }));
        const tether = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]), new THREE.LineBasicMaterial({ color: 0xe5484d }));
        const tag = label("");
        sphere.visible = tether.visible = tag.visible = false;
        this.viewer.world.add(sphere, tether, tag);
        row.push({ sphere, tether, tag, tagText: "" });
      }
      this.proxyViz.push(row);
    }
  }

  private updateProxyViz() {
    const st = this.lastState;
    if (!st?.robots) return;
    this.ensureProxyViz(st.robots.length, st.robots[0]?.proxies?.length ?? 0);
    st.robots.forEach((rob: any, i: number) => (rob.proxies ?? []).forEach((p: any, k: number) => {
      const v = this.proxyViz[i]?.[k];
      if (!v) return;
      const on = !!p.engaged && !!p.position_m;
      v.sphere.visible = on;
      const f = Math.hypot(...p.contact_force_est_n);
      const mat = v.sphere.material as THREE.MeshStandardMaterial;
      if (on) {
        v.sphere.position.set(p.position_m[0], p.position_m[1], p.position_m[2]);
        mat.color.setHex(p.saturated ? 0xcc3a34 : f > 0.05 ? 0xe5484d : 0x8d96a3);
        mat.opacity = f > 0.05 ? 0.85 : 0.5;
        const real = this.realTipW[p.proxy_id];
        if (real && i === 0) {
          const pts = (v.tether.geometry as THREE.BufferGeometry).attributes.position as THREE.BufferAttribute;
          pts.setXYZ(0, real[0], real[1], real[2]); pts.setXYZ(1, p.position_m[0], p.position_m[1], p.position_m[2]); pts.needsUpdate = true;
          v.tether.visible = Math.hypot(real[0] - p.position_m[0], real[1] - p.position_m[1], real[2] - p.position_m[2]) > 0.004;
        } else v.tether.visible = false;
        const text = f > 0.05 ? `≈ ${f.toFixed(1)} N est.` : "";
        if (text !== v.tagText) {
          v.tagText = text;
          const nt = label(text, p.saturated ? "#cc3a34" : "#1d2430");
          (v.tag.material as THREE.SpriteMaterial).map?.dispose();
          (v.tag.material as THREE.SpriteMaterial).map = (nt.material as THREE.SpriteMaterial).map;
          (v.tag.material as THREE.SpriteMaterial).needsUpdate = true;
        }
        v.tag.visible = !!text;
        v.tag.position.set(p.position_m[0], p.position_m[1], p.position_m[2] + 0.05);
      } else { v.tether.visible = false; v.tag.visible = false; }
    }));
  }

  private drawPanel(now: number) {
    const st = this.lastState;
    const s = this.stats(now);
    const full = this.debug;                 // short panel by default; the INFO pad shows everything
    const mode = this.device === "quest3" ? "Quest input · pose tracking · forces ESTIMATED" : "Headset EMULATOR · MOCK input · forces ESTIMATED";
    const lines: { text: string; color?: string; size?: number; chip?: string }[] = [];
    const stale = !st || now - (st._recv ?? 0) > 1000;
    const pt = this.kind === "ar" ? "PASSTHROUGH · " : "";
    lines.push(stale ? { chip: "DISCONNECTED", color: "#cc3a34", text: NO_LINK, size: 30 }
                     : { chip: pt + (st?.paused ? "LIVE SIMULATION · STOPPED" : "LIVE SIMULATION"), color: st?.paused ? "#c27c0e" : "#17875a",
                         text: full ? mode : this.device === "quest3" ? "forces estimated" : "MOCK input · forces estimated", size: 30 });
    const env = st?.env;
    if (env && (Math.abs(env.friction_mu - 1) > 1e-6 || Math.abs(env.gravity_mps2 - 9.81) > 0.01 || env.slope_deg?.[0] || env.slope_deg?.[1])) {
      const mu = env.friction_mu, word = mu < 0.1 ? "icy" : mu < 0.25 ? "very slippery" : mu < 0.8 ? "slippery" : mu > 1.2 ? "grippy" : "normal floor";
      const bits = [`${word} · friction ${mu} (normal 1)`];
      if (Math.abs(env.gravity_mps2 - 9.81) > 0.01) bits.push(`gravity ${env.gravity_mps2} m/s²`);
      if (env.slope_deg?.[0] || env.slope_deg?.[1]) bits.push(`slope ${env.slope_deg[0]}° / ${env.slope_deg[1]}°`);
      lines.push({ chip: "FLOOR", color: mu < 0.8 ? "#2a7fb8" : "#5a6472", text: bits.join(" · "), size: 26 });
    }
    if (this.kind === "ar" && full) lines.push({ text: `${MR_ROOM} Bench on: ${this.mr.anchor.replace(/_/g, " ")}, ${(this.mr.height * 100).toFixed(0)} cm.${this.anchorNote ? ` ${this.anchorNote}.` : ""}`, size: 22, color: "#94600a" });
    if (st?.robots) {
      st.robots.forEach((r: any, i: number) => {
        const tag = st.robots.length > 1 ? (i ? "B " : "A ") : "";
        const status = r.status.replace("fallen", "knocked down").replace("_", " ");
        if (full) lines.push({ text: `${tag}${r.policy_id}: ${status} · tilt ${Math.round(r.tilt_deg)}° · ${r.knockdowns} knock-down${r.knockdowns === 1 ? "" : "s"}`, size: 32 });
        else if (r.status !== "stable" || r.knockdowns) lines.push({ text: `${tag}${status}${r.knockdowns ? ` · ${r.knockdowns} knock-down${r.knockdowns === 1 ? "" : "s"}` : ""}`, size: 28 });
      });
    }
    const prop = st?.proposal;
    if (prop) lines.push({ text: `${prop.status === "valid" ? (prop.needs_two_hand_confirm ? "Proposal (pinch BOTH hands 0.6 s to confirm)" : "Proposal (pinch your LEFT hand to accept)") : "Rejected"}: ${prop.summary}${prop.problems?.length ? ` · ${prop.problems[0]}` : ""}`, size: 26, color: prop.status === "valid" ? "#17875a" : "#cc3a34" });
    const mo = st?.motion;
    if (mo?.active) lines.push({ chip: "WALKING", color: "#2a55c9", text: `${mo.summary}${mo.measured?.text ? ` · ${mo.measured.text}` : ""} · blue = commanded, green = walked`, size: 24 });
    const te = st?.loop?.test;
    if (te) {
      if (te.status === "done") lines.push({ chip: "TEST", color: te.knocked_down ? "#cc3a34" : "#17875a",
        text: `knocked down ${te.knocked_down}/${te.n} (95% CI ${Math.round(te.ci[0] * 100)}–${Math.round(te.ci[1] * 100)}%) · ${te.replay_identical}/${te.n} replays identical${te.knocked_down ? " · say \"retrain on this\"" : ""}`, size: 24 });
      else if (te.status === "error") lines.push({ chip: "TEST", color: "#cc3a34", text: `failed: ${te.error ?? "error"}`, size: 24 });
      else lines.push({ chip: "TEST", color: "#6b4fbb", text: `${te.status === "verifying" ? "checking replays" : "running"} ${te.done}/${te.total || 16} seeds…`, size: 24 });
    }
    const rt = st?.loop?.retrain;
    if (rt) lines.push({ chip: "RETRAIN", color: rt.state === "error" ? "#cc3a34" : "#6b4fbb",
      text: rt.state === "queued" ? `queued${rt.from_recording ? " from your recording" : ""}: starts when you leave VR (about 50 min on this PC)`
          : rt.state === "running" ? `running: ${rt.phase ?? ""} · the live bench may lag` : rt.gate_passed === undefined ? `${rt.state}: ${rt.phase ?? ""}`
          : rt.gate_passed ? "gate passed: you may promote it on the desktop" : "gate failed: the candidate will not be offered", size: 24 });
    for (const tw of st?.objects?.twins ?? []) lines.push({ text: `${tw.object_id}: ${tw.notice}`, size: 24, color: "#94600a" });
    const waiting = this.panelAwaiting();
    if (waiting && !prop) for (const [k, ln] of (waiting.prompt as string).split("\n").entries())
      lines.push(k === 0 ? { chip: "ALLOW?", color: "#6b4fbb", text: `${ln} Pinch BOTH hands 0.6 s to allow.`, size: 24 } : { text: ln, size: 22, color: "#3b4350" });
    if (this.board) lines.push({ chip: "PANEL ARMED", color: "#17875a", text: `${this.board.ctls.length} control${this.board.ctls.length === 1 ? "" : "s"} on the board to your right · DISARM or STOP ends it`, size: 26 });
    const pinches = [...(st?.panels ?? [])].filter((p: any) => p.state === "armed").flatMap((p: any) => p.controls.filter((c: any) => c.input === "pinch"));
    if (pinches.length) lines.push({ chip: "PINCH", color: "#17875a", text: pinches.map((c: any) => `${c.side ?? "either"} hand: ${c.label.replace(/^pinch: /, "")}`).join(" · "), size: 24 });
    if (this.rec && full) lines.push({ chip: "● LISTENING", color: "#2a55c9", text: "poke TALK again to send", size: 26 });
    const cap = st?.capture;
    if (cap?.recording) lines.push({ chip: `● RECORDING ${Math.floor(cap.seconds / 60)}:${String(Math.floor(cap.seconds % 60)).padStart(2, "0")}`, color: "#b3261e",
                                     text: `${recScopes(cap.scopes)} · ${cap.pushes ?? 0} push${cap.pushes === 1 ? "" : "es"}${cap.pushes ? ` (${cap.knocked_down ?? 0} knocked it down)` : ""} · on this PC only · REC pad stops`, size: 26 });
    const pr = st?.embodied?.protocol;
    if (pr && pr.phase !== "aborted") lines.push({ text: pr.message, size: 34, color: pr.phase === "done" ? "#17875a" : "#6b4fbb" });
    const ob = st?.objects;
    if (ob?.objects?.length || ob?.message) {
      const held = ob.objects.filter((o: any) => o.held_by).map((o: any) => o.object_id);
      const imp = ob.impacts?.[ob.impacts.length - 1];
      if (full) {
        lines.push({ text: `${ob.objects.length} object${ob.objects.length === 1 ? "" : "s"}${held.length ? ` · holding ${held.join(", ")}` : ""}${ob.message ? ` · ${ob.message}` : ""}`, size: 26, color: "#94600a" });
        if (imp) lines.push({ text: `Last hit: ${imp.object_id} on ${Object.keys(imp.bodies).join(", ")} · peak ≈ ${imp.peak_force_est_n.toFixed(1)} N (estimated)`, size: 24, color: "#3b4350" });
      } else if (held.length) lines.push({ text: `holding ${held.join(", ")}`, size: 24, color: "#94600a" });
    }
    const push = st?.embodied?.pushes?.[st.embodied.pushes.length - 1];
    if (push && full) lines.push({ text: `Last push: ${push.proxy_id.replace(/-/g, " ")} · peak ${push.peak_force_est_n.toFixed(1)} N (estimated, ${push.contact_mapping}) · ${push.outcome.replace("_", " ")}`, size: 26, color: "#3b4350" });
    else if (push) lines.push({ text: `Last push ≈ ${push.peak_force_est_n.toFixed(1)} N est. · ${push.outcome.replace("_", " ")}`, size: 24, color: "#3b4350" });
    if (full) {
      lines.push({ text: `Input→ack ${s.input_to_ack_ms_median?.toFixed(0) ?? "–"} ms (p95 ${s.input_to_ack_ms_p95?.toFixed(0) ?? "–"}) · clock ±${s.clock_uncertainty_ms?.toFixed(1) ?? "–"} ms · in ${s.input_rate_hz.toFixed(0)} Hz · state ${s.snapshot_rate_hz.toFixed(0)} Hz · shown ${s.shown_behind_ms.toFixed(0)} ms behind`, size: 24, color: "#3b4350" });
      lines.push({ text: "Push with a fingertip or the controller tip.  Both open palms forward = STOP · A or hold Meta = recenter · B stop · X resume · Y reset", size: 24, color: "#5a6472" });
    }
    if (this.flash && now < this.flash.until) lines.push({ text: this.flash.text, size: 30, color: "#cc3a34" });
    else if (full) {
      const ev = st?.embodied?.events?.[st.embodied.events.length - 1];
      if (ev) lines.push({ text: `${ev.event.replace(/_/g, " ")}${ev.proxy_id ? ` (${ev.proxy_id})` : ""}`, size: 28, color: "#c27c0e" });
    }
    this.panel.draw(lines);
  }

  // ---------------------------------------------------------------------------------------------- host messages
  private onState(m: any) {
    const now = performance.now();
    m._recv = now;
    this.lastState = m;
    if (m.motion) this.updatePath(m.motion);
    this.snapCount.push(now);
    const ack = m.embodied?.ack_seq;
    if (typeof ack === "number" && ack > this.lastAck) {
      const t0 = this.sent.get(ack);
      if (t0 !== undefined) this.acks.push({ at: now, ms: now - t0 });
      this.lastAck = ack;
    }
  }

  private onTimeSync(m: any) {
    const now = performance.now();
    const rtt = now - m.t_client_ms;
    this.sync.push({ rtt, offset: m.t_host_ms - (m.t_client_ms + rtt / 2), at: now });
    if (this.sync.length > 120) this.sync.shift();
  }

  stats(now = performance.now()): LinkStats {
    const win = 60_000;
    const keep = (a: number[]) => { while (a.length && now - a[0] > win) a.shift(); return a; };
    while (this.acks.length && now - this.acks[0].at > win) this.acks.shift();
    const rate = (a: number[]) => { keep(a); const span = a.length > 1 ? (a[a.length - 1] - a[0]) / 1000 : 0; return span > 0 ? (a.length - 1) / span : 0; };
    const best = this.sync.length ? this.sync.reduce((x, y) => (y.rtt < x.rtt ? y : x)) : null;
    const ms = this.acks.map((a) => a.ms);
    return {
      input_to_ack_ms_median: median(ms), input_to_ack_ms_p95: pct(ms, 0.95), input_to_ack_n: ms.length,
      clock_offset_ms: best ? best.offset : null, clock_uncertainty_ms: best ? best.rtt / 2 : null, sync_rtt_ms_min: best ? best.rtt : null,
      input_rate_hz: rate(this.inCount), snapshot_rate_hz: rate(this.snapCount), xr_frame_rate_hz: rate(this.frameCount),
      hand_update_rate_hz: { left: this.handUpd.left.length > 1 ? rate(this.handUpd.left) : null, right: this.handUpd.right.length > 1 ? rate(this.handUpd.right) : null },
      tracking_lost_frames: { ...this.lostFrames }, shown_behind_ms: this.viewer.shownBehindMs + this.viewer.renderDelayMs * 0,
      source_device: this.device, window_s: win / 1000, user_agent: navigator.userAgent, session_mode: "immersive-vr",
      frame_rate_reported: (this.session as any)?.frameRate ?? null,
      frame_interval_hist_ms: [...this.frameHist], frames_total: this.frameHist.reduce((a, b) => a + b, 0),
      session_s: this.sessionStart ? (now - this.sessionStart) / 1000 : 0, stall_episodes: this.stalls,
    };
  }

  private sendStats() {
    const s = this.stats();
    this.onStats?.(s);
    const now = performance.now();
    this.link.send({ type: "link_stats", stats: { ...s, xr_kind: this.kind, mr_state: this.kind === "ar" ? this.mr.state : null,
      last_pad: this.lastPad ? `${this.lastPad.id} ${Math.round((now - this.lastPad.at) / 1000)} s ago` : null } });
  }
}
