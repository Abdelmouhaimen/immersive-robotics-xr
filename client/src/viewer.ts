// Viewer. Draws body poses produced by the host's authoritative simulation; it never simulates.
// World frame W: MuJoCo, +Z up, metres, quaternions [w,x,y,z] (CONVENTIONS §1). Three.js uses [x,y,z,w].
// Every W-frame object lives in `world`. On the desktop `world` is the scene frame. In a headset session the scene
// frame is the WebXR local-floor space X and `world` carries the W -> X transform from the frame adapter (frames.ts).
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import type { RunData, SceneMeta } from "./api";
import { decodeF32 } from "./api";
import { matrixWtoX, type Calibration } from "./frames";

THREE.Object3D.DEFAULT_UP.set(0, 0, 1);

export const STATUS = ["stable", "disturbed", "knocked down"] as const;
export const STATUS_COLOR = [0x17875a, 0xc27c0e, 0xcc3a34];

function partColor(name: string): number {
  if (/shell|face_part/.test(name)) return 0xf1ede4;
  if (/jaw|mouth/.test(name)) return 0xe3a33b;
  if (/xl330/.test(name)) return 0x2a2c30;
  if (/pcb|elec|speaker|lens|noenoeil/.test(name)) return 0x1d2622;
  if (/sole|foot/.test(name)) return 0x3b3f45;
  if (/np_f970/.test(name)) return 0x4a5562;
  if (/bearing/.test(name)) return 0x8d9198;
  return 0xc8ccd2;
}

export interface FrameInfo {
  t: number; duration: number; status: number; forceN: number; tiltDeg: number; screenTrunk: { x: number; y: number } | null;
}
export interface LiveRobot { xpos: Float32Array; xquat: Float32Array; status: number; force: number[] }

export class Viewer {
  readonly renderer: THREE.WebGLRenderer;
  readonly scene = new THREE.Scene();
  /** Holds every W-frame object. Identity on the desktop; W -> X in a headset session. */
  readonly world = new THREE.Group();
  /** X-frame room shown only in a headset session (floor, horizon). */
  private room = new THREE.Group();
  private bench = new THREE.Group();
  private floor: THREE.Mesh;
  private grid: THREE.GridHelper;
  private camera: THREE.PerspectiveCamera;
  private controls: OrbitControls;
  private bodies: THREE.Group[] = [];
  private template: THREE.Group[] = [];
  private trunk = 0;
  private run: { n: number; nb: number; dt: number; t: Float32Array; pos: Float32Array; quat: Float32Array; status: number[]; force: Float32Array; objects: any[] } | null = null;
  private second: { bodies: THREE.Group[]; ring: THREE.Mesh; arrow: THREE.ArrowHelper; trail: THREE.Line; offset: THREE.Vector3;
                    run: { n: number; nb: number; dt: number; t: Float32Array; pos: Float32Array; quat: Float32Array; status: number[]; force: Float32Array; objects: any[] } } | null = null;
  private offset = new THREE.Vector3();
  private arrow: THREE.ArrowHelper;
  private ring: THREE.Mesh;
  private trail: THREE.Line | null = null;
  labels: { a: { x: number; y: number } | null; b: { x: number; y: number } | null } = { a: null, b: null };
  private marks = new THREE.Group();
  private clock = new THREE.Clock();
  private lastTarget = new THREE.Vector3();
  private sun: THREE.DirectionalLight;
  private desktopCam: { pos: THREE.Vector3; target: THREE.Vector3 } | null = null;
  time = 0;
  playing = false;
  speed = 1;
  onFrame: ((f: FrameInfo) => void) | null = null;
  /** Called once per XR frame while a headset session is presenting. */
  xrFrame: ((time: number, frame: XRFrame) => void) | null = null;

  constructor(private host: HTMLElement) {
    const low = new URLSearchParams(location.search).get("gfx") === "low";     // software renderers, slow machines
    this.renderer = new THREE.WebGLRenderer({ antialias: !low, preserveDrawingBuffer: true, alpha: true });   // alpha: passthrough (M-14)
    this.renderer.setPixelRatio(low ? 1 : Math.min(window.devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = !low;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.xr.enabled = true;
    this.renderer.xr.setReferenceSpaceType("local-floor");
    host.appendChild(this.renderer.domElement);
    this.scene.background = new THREE.Color(0xe7eaee);
    this.scene.fog = new THREE.Fog(0xe7eaee, 1.8, 6);
    this.scene.add(this.world, this.room);
    this.camera = new THREE.PerspectiveCamera(38, 1, 0.01, 50);
    this.camera.position.set(0.74, -0.92, 0.38);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.target.set(0, 0, 0.09);
    this.controls.enableDamping = true;
    this.controls.minDistance = 0.15;
    this.controls.maxDistance = 4;

    this.world.add(new THREE.HemisphereLight(0xffffff, 0xcdd3db, 1.6));
    const sun = new THREE.DirectionalLight(0xffffff, 2.2);
    sun.position.set(0.8, -0.6, 1.6);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    const sc = sun.shadow.camera as THREE.OrthographicCamera;
    sc.left = -0.6; sc.right = 0.6; sc.top = 0.6; sc.bottom = -0.6; sc.near = 0.1; sc.far = 5;
    sun.shadow.bias = -0.0004;
    this.world.add(sun, sun.target);
    this.sun = sun;

    this.floor = new THREE.Mesh(new THREE.PlaneGeometry(30, 30), new THREE.MeshStandardMaterial({ color: 0xdde1e7, roughness: 0.95 }));
    this.floor.receiveShadow = true;
    this.floor.userData.surface = { base: 0xdde1e7, rough: 0.95 };
    // passthrough + floor-staged robot (G1, Go2): the simulation floor is the real floor, so the friction look goes on a
    // translucent patch on the real floor around the robot's start (shown only when the friction is not normal)
    this.floorPatch = new THREE.Mesh(new THREE.CircleGeometry(1.6, 72), new THREE.MeshStandardMaterial({ color: 0xd3d8df, roughness: 1, transparent: true }));
    this.floorPatch.position.z = 0.0008;
    this.floorPatch.userData.surface = { base: 0xd3d8df, rough: 1, passthroughOpacity: 0.25 };
    this.floorPatch.visible = false;
    this.world.add(this.floorPatch);
    this.world.add(this.floor);
    this.grid = new THREE.GridHelper(30, 300, 0xbcc4ce, 0xccd2da);
    this.grid.rotation.x = Math.PI / 2;
    (this.grid.material as THREE.Material).transparent = true;
    (this.grid.material as THREE.Material).opacity = 0.9;
    this.grid.position.z = 0.0005;
    this.world.add(this.grid);

    this.arrow = new THREE.ArrowHelper(new THREE.Vector3(1, 0, 0), new THREE.Vector3(), 0.1, 0xe5484d, 0.03, 0.018);
    this.arrow.visible = false;
    this.world.add(this.arrow);
    this.ring = new THREE.Mesh(new THREE.RingGeometry(0.08, 0.088, 72), new THREE.MeshBasicMaterial({ color: STATUS_COLOR[0], transparent: true, opacity: 0.55 }));
    this.ring.position.z = 0.001;
    this.world.add(this.ring, this.marks);
    this.buildRoom();
    this.world.add(this.bench);
    this.room.visible = false;
    this.bench.visible = false;

    new ResizeObserver(() => this.resize()).observe(host);
    this.resize();
    this.renderer.setAnimationLoop((t, frame) => this.tick(t, frame));
  }

  private resize() {
    if (this.renderer.xr.isPresenting) return;
    const w = this.host.clientWidth, h = this.host.clientHeight;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / Math.max(h, 1);
    this.camera.updateProjectionMatrix();
  }

  // ------------------------------------------------------------------ headset room and bench
  private buildRoom() {
    // X frame (+Y up): a plain floor disc with a faint grid so the user has a stable ground in the headset.
    const disc = new THREE.Mesh(new THREE.CircleGeometry(4, 64), new THREE.MeshStandardMaterial({ color: 0xd3d8df, roughness: 1 }));
    disc.rotation.x = -Math.PI / 2;
    disc.userData.surface = { base: 0xd3d8df, rough: 1, onlyFloorStage: true };   // the sim floor only for floor-staged robots
    const g = new THREE.GridHelper(8, 16, 0xb4bcc7, 0xc4cad3);
    g.position.y = 0.001;
    (g.material as THREE.Material).transparent = true; (g.material as THREE.Material).opacity = 0.6;
    const light = new THREE.HemisphereLight(0xffffff, 0xb9c0c9, 0.6);
    this.room.add(disc, g, light);
  }

  /** Bench in W (+Z up): its top is the simulation floor (z = 0); local +Y points at the user. Cosmetic only: the
   *  physics floor is unbounded, so a robot that walks past the edge keeps walking (recenter brings it back). */
  benchSize = { w: 1.2, d: 0.8 };
  /** topZ: W height of the bench top (0 = the simulation floor, the robot stands on it; > 0 = a control console for
   *  floor-staged robots, the robot stands on the real floor beyond it). */
  private buildBench(centre: THREE.Vector3, height: number, towardUserYaw: number, topZ = 0) {
    this.bench.clear();
    this.bench.position.set(centre.x, centre.y, topZ);
    this.bench.rotation.set(0, 0, towardUserYaw - Math.PI / 2);
    const { w: W, d: D } = this.benchSize, T = 0.03;
    const top = new THREE.Mesh(new THREE.BoxGeometry(W, D, T), new THREE.MeshStandardMaterial({ color: 0xe9ecf0, roughness: 0.9 }));
    top.position.set(0, 0, -T / 2 - 0.0005);
    top.receiveShadow = true;
    const grid = new THREE.GridHelper(W, 24, 0xa9b3c0, 0xc3cad3);
    grid.rotation.x = Math.PI / 2;
    grid.scale.set(1, 1, D / W);
    grid.position.set(0, 0, 0.0003);
    const legMat = new THREE.MeshStandardMaterial({ color: 0x9aa3ae, roughness: 0.7 });
    top.name = "bench-top"; grid.name = "bench-grid";
    // the bench top is the simulation floor; a console (topZ > 0, floor-staged robots) is not, so it keeps its look
    top.userData.surface = { base: 0xe9ecf0, rough: 0.9, passthroughOpacity: 0.18, notFloor: topZ > 0 };
    this.bench.add(top, grid);
    for (const sx of [-1, 1]) for (const sy of [-1, 1]) {
      const leg = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.04, height - T), legMat);
      leg.position.set(sx * (W / 2 - 0.05), sy * (D / 2 - 0.05), -T - (height - T) / 2);
      leg.name = "bench-leg";
      this.bench.add(leg);
    }
    this.applyPassthroughLook();
  }

  /** Mixed reality (M-14): the real room shows through; the virtual support becomes a faint outlined plate on the real
   *  surface (no legs), and the virtual room is hidden. The physics floor is still the host's flat virtual support. */
  passthrough = false;
  setPassthrough(on: boolean) {
    this.passthrough = on;
    this.scene.background = on ? null : new THREE.Color(0xe7eaee);
    this.renderer.setClearColor(0xe7eaee, on ? 0 : 1);
    if (on) this.room.visible = false;
    this.applyPassthroughLook();
  }
  private applyPassthroughLook() {
    for (const c of this.bench.children) if (c.name === "bench-leg") c.visible = !this.passthrough;
    this.applySurface();
  }

  /** The floor shows its simulated friction (2026-12-05): normal (0.8-1.2) as before; lower friction turns the support
   *  pale ice-blue and glossy, more so the lower it is; higher friction darker and matte. In passthrough the plate on the
   *  real surface becomes more opaque when slippery, so the tint reads against the real table. Cosmetic only: the
   *  number is on the panel; the physics floor is the host's. */
  surfaceMu = 1.0;
  setSurface(mu: number) {
    if (!Number.isFinite(mu) || Math.abs(mu - this.surfaceMu) < 1e-6) return;
    this.surfaceMu = mu;
    this.applySurface();
  }
  /** t = 0 (normal) .. 1 (ice), for callers that draw their own floor pieces. */
  surfaceIce(): number { return this.surfaceMu < 0.8 ? Math.min(1, (0.8 - this.surfaceMu) / 0.7) : 0; }
  styleSurface(mesh: THREE.Mesh) {
    const u = mesh.userData.surface as { base: number; rough: number; passthroughOpacity?: number; opacity?: number; onlyFloorStage?: boolean; notFloor?: boolean };
    const m = mesh.material as THREE.MeshStandardMaterial;
    const c = new THREE.Color(u.base);
    let rough = u.rough, metal = 0;
    const floorLike = !u.notFloor && !(u.onlyFloorStage && this.stage.kind !== "floor");
    const ice = floorLike ? this.surfaceIce() : 0;
    if (ice > 0) {
      c.lerp(new THREE.Color(0xb3e0fa), 0.45 + 0.5 * ice);
      rough = u.rough * (1 - 0.8 * (0.5 + 0.5 * ice));
      metal = 0.12 * ice;
    } else if (this.surfaceMu > 1.2 && floorLike) {
      c.lerp(new THREE.Color(0x50555d), Math.min(1, (this.surfaceMu - 1.2) / 0.8) * 0.55);
      rough = 1;
    }
    m.color.copy(c); m.roughness = rough; m.metalness = metal;
    const pt = u.passthroughOpacity !== undefined && this.passthrough;
    const op = pt ? u.passthroughOpacity! + 0.4 * ice : u.opacity ?? 1;
    m.transparent = op < 1; m.opacity = op; m.depthWrite = op >= 1;
    m.needsUpdate = true;
  }
  private floorPatch: THREE.Mesh;
  private inXR = false;
  private applySurface() {
    this.scene.traverse((o) => { if ((o as THREE.Mesh).isMesh && o.userData.surface) this.styleSurface(o as THREE.Mesh); });
    if (this.floorPatch) this.floorPatch.visible = this.inXR && this.passthrough && this.stage.kind === "floor" && (this.surfaceIce() > 0 || this.surfaceMu > 1.2);
  }
  /** Bench group (W frame). Children are placed in bench-local coordinates (+Y toward the user, +Z up). */
  get benchGroup() { return this.bench; }

  /** Enter or leave headset placement. cal = null restores the desktop view. benchCentre is a W point; towardUserYaw is
   *  the W heading that points from the bench to the user. */
  setCalibration(cal: Calibration | null, benchCentre?: THREE.Vector3, towardUserYaw = 0, consoleTopZ = 0) {
    if (cal) {
      if (!this.desktopCam) this.desktopCam = { pos: this.camera.position.clone(), target: this.controls.target.clone() };
      this.world.matrixAutoUpdate = false;
      this.world.matrix.fromArray(matrixWtoX(cal));
      this.world.matrixWorldNeedsUpdate = true;
      if (consoleTopZ > 0) { this.benchSize = { w: 0.9, d: 0.32 }; this.buildBench(benchCentre ?? new THREE.Vector3(), consoleTopZ, towardUserYaw, consoleTopZ); }
      else { this.benchSize = { w: 1.2, d: 0.8 }; this.buildBench(benchCentre ?? new THREE.Vector3(), cal.benchHeight, towardUserYaw); }
      this.benchCal = { x: this.bench.position.x, y: this.bench.position.y, tx: cal.t[0], ty: cal.t[1] };
      this.floor.visible = false; this.grid.visible = false;
      this.bench.visible = true; this.room.visible = !this.passthrough;
      this.inXR = true; this.applySurface();
      this.scene.fog = null;
      this.controls.enabled = false;
      if (this.sun.shadow.mapSize.x !== 1024) { this.sun.shadow.mapSize.set(1024, 1024); this.sun.shadow.map?.dispose(); this.sun.shadow.map = null; }   // mobile GPU budget
    } else {
      this.world.matrixAutoUpdate = true;
      this.world.position.set(0, 0, 0); this.world.quaternion.identity(); this.world.scale.set(1, 1, 1);
      this.world.updateMatrix();
      this.floor.visible = true; this.grid.visible = true;
      this.bench.visible = false; this.room.visible = false;
      this.inXR = false; this.applySurface();
      this.scene.fog = new THREE.Fog(0xe7eaee, 1.8, 6);
      this.controls.enabled = true;
      if (this.desktopCam) {
        this.camera.position.copy(this.desktopCam.pos); this.controls.target.copy(this.desktopCam.target);
        this.camera.up.set(0, 0, 1); this.camera.lookAt(this.controls.target);
        this.desktopCam = null;
      }
      this.resize();
    }
  }

  robotId = "microduck";
  /** Desktop framing per robot (M-21): camera distance scale and the height the camera looks at. */
  private viewScale = 1;
  private focusZ = 0.09;
  private frameRobot() {
    const s = this.viewScale;
    this.controls.target.set(0, 0, this.focusZ); this.lastTarget.set(0, 0, this.focusZ);
    this.camera.position.set(0.62 * s, -0.78 * s, this.focusZ + 0.27 * s);
    this.controls.minDistance = 0.15 * s; this.controls.maxDistance = 4 * s;
    const sc = this.sun.shadow.camera as THREE.OrthographicCamera;
    sc.left = -0.6 * s; sc.right = 0.6 * s; sc.top = 0.6 * s; sc.bottom = -0.6 * s; sc.far = 5 * s; sc.updateProjectionMatrix();
  }
  stage: { kind: string; distance_m: number; label?: string } = { kind: "bench", distance_m: 0.55 };
  loadRobot(meta: SceneMeta, blob: ArrayBuffer) {
    if (this.bodies?.length) { for (const b of this.bodies) this.world.remove(b); }      // switching robots (M-21)
    if (this.second) { this.second.bodies.forEach((g) => this.world.remove(g)); this.world.remove(this.second.ring, this.second.arrow, this.second.trail); this.second = null; }
    if (this.liveB) { this.liveB.bodies.forEach((g) => this.world.remove(g)); this.liveB = null as any; }
    this.run = null;
    this.robotId = (meta as any).robot_model_id ?? "microduck";
    this.stage = (meta as any).stage ?? { kind: "bench", distance_m: 0.55 };
    this.applySurface();                                  // the room floor is the sim floor only for floor-staged robots
    [this.viewScale, this.focusZ] = ({ unitree_g1: [3.4, 0.62], unitree_go2: [1.8, 0.24] } as Record<string, [number, number]>)[this.robotId] ?? [1, 0.09];
    if (!this.renderer.xr.isPresenting) this.frameRobot();
    const geoms = new Map<number, THREE.BufferGeometry>();
    const names = new Map<number, string>();
    for (const m of meta.meshes) {
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(blob, m.vert_offset, m.vert_count * 3), 3));
      g.setIndex(new THREE.BufferAttribute(new Uint32Array(blob, m.face_offset, m.face_count * 3), 1));
      g.computeVertexNormals();
      geoms.set(m.id, g);
      names.set(m.id, m.name);
    }
    this.bodies = meta.bodies.map(() => new THREE.Group());
    this.bodies.forEach((b) => this.world.add(b));
    this.template = this.bodies;
    this.trunk = meta.trunk_body;
    for (const gm of meta.geoms) {
      if (gm.floor || gm.mesh === undefined) continue;
      const mat = new THREE.MeshStandardMaterial({ color: partColor(names.get(gm.mesh) ?? ""), roughness: 0.55, metalness: 0.05 });
      const mesh = new THREE.Mesh(geoms.get(gm.mesh), mat);
      mesh.position.set(gm.pos[0], gm.pos[1], gm.pos[2]);
      mesh.quaternion.set(gm.quat_wxyz[1], gm.quat_wxyz[2], gm.quat_wxyz[3], gm.quat_wxyz[0]);
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      this.bodies[gm.body].add(mesh);
    }
    meta.rest_xpos.forEach((p, b) => {
      const q = meta.rest_xquat_wxyz[b];
      this.bodies[b].position.set(p[0], p[1], p[2]);
      this.bodies[b].quaternion.set(q[1], q[2], q[3], q[0]);
    });
    const t = this.bodies[this.trunk].position;
    this.ring.position.set(t.x, t.y, 0.001);
  }

  private decode(r: RunData) {
    const tr = r.trace;
    return { n: tr.frames, nb: tr.n_bodies, dt: tr.dt_s, t: decodeF32(tr.t), pos: decodeF32(tr.body_xpos),
             quat: decodeF32(tr.body_xquat_wxyz), status: tr.status, force: decodeF32(tr.force_world_n), objects: tr.objects ?? [] };
  }

  /** Load one run, or two runs of the same seed side by side (B drawn offset sideways, labelled in the UI). */
  // ------------------------------------------------------------------ physics objects (M-09), drawn from host snapshots
  private objMeshes = new Map<string, { mesh: THREE.Mesh; key: string }>();
  setObjects(objs: { object_id: string; shape: string; size_m: number[]; position_m: number[]; orientation_wxyz: number[]; held_by: string | null; rgba?: number[] | null; contact_force_est_n?: number[] }[] | null) {
    const seen = new Set<string>();
    for (const o of objs ?? []) {
      seen.add(o.object_id);
      const key = `${o.shape}:${o.size_m.join(",")}:${(o.rgba ?? []).join(",")}`;
      let e = this.objMeshes.get(o.object_id);
      if (!e || e.key !== key) {
        if (e) { this.world.remove(e.mesh); e.mesh.geometry.dispose(); }
        const s = o.size_m;
        const geo = o.shape === "sphere" ? new THREE.SphereGeometry(s[0], 28, 18)
          : o.shape === "box" ? new THREE.BoxGeometry(2 * s[0], 2 * s[1], 2 * s[2])
          : o.shape === "cylinder" ? new THREE.CylinderGeometry(s[0], s[0], 2 * s[1], 28).rotateX(Math.PI / 2)
          : new THREE.CapsuleGeometry(s[0], 2 * s[1], 8, 20).rotateX(Math.PI / 2);         // MuJoCo axis = +Z
        const c = o.rgba ?? [0.95, 0.55, 0.15, 1];
        const mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: new THREE.Color(c[0], c[1], c[2]), roughness: 0.55, emissive: 0x000000 }));
        mesh.castShadow = true;
        this.world.add(mesh);
        e = { mesh, key };
        this.objMeshes.set(o.object_id, e);
      }
      e.mesh.position.set(o.position_m[0], o.position_m[1], o.position_m[2]);
      const q = o.orientation_wxyz;
      e.mesh.quaternion.set(q[1], q[2], q[3], q[0]);
      const hit = Math.hypot(...(o.contact_force_est_n ?? [0, 0, 0])) > 0.05;
      (e.mesh.material as THREE.MeshStandardMaterial).emissive.setHex(hit ? 0x5a1410 : o.held_by ? 0x1c2a55 : 0x000000);
    }
    for (const [id, e] of this.objMeshes) if (!seen.has(id)) { this.world.remove(e.mesh); e.mesh.geometry.dispose(); this.objMeshes.delete(id); }
  }

  /** Move the W frame under an existing headset placement (replay follow) without rebuilding the bench. The bench is a
   *  W child, so it is shifted back by the same amount: it stays where it is in the room while the robot is re-centred. */
  updateCalibration(cal: Calibration) {
    this.world.matrix.fromArray(matrixWtoX(cal));
    this.world.matrixWorldNeedsUpdate = true;
    if (this.benchCal) this.bench.position.set(this.benchCal.x + cal.t[0] - this.benchCal.tx, this.benchCal.y + cal.t[1] - this.benchCal.ty, 0);
  }
  private benchCal: { x: number; y: number; tx: number; ty: number } | null = null;
  loadRun(r: RunData, b?: RunData) {
    this.run = this.decode(r);
    this.setSurface(Number(r.scenario?.environment?.ground?.friction_mu ?? 1.0));     // the run's floor (start value)
    if (this.second) {
      this.second.bodies.forEach((g) => this.world.remove(g));
      this.world.remove(this.second.ring, this.second.arrow, this.second.trail);
      this.second = null;
    }
    this.offset.set(0, 0, 0);
    if (b) {
      const run = this.decode(b);
      const q0 = this.run.quat.subarray(this.trunk * 4, this.trunk * 4 + 4);
      const yaw = Math.atan2(2 * (q0[0] * q0[3] + q0[1] * q0[2]), 1 - 2 * (q0[2] ** 2 + q0[3] ** 2));
      const side = new THREE.Vector3(-Math.sin(yaw), Math.cos(yaw), 0).multiplyScalar(0.45);
      this.offset.copy(side).multiplyScalar(-0.5);
      const bodies = this.template.map((g) => { const c = g.clone(true); this.world.add(c); return c; });
      const ring = this.ring.clone(); ring.material = (this.ring.material as THREE.Material).clone(); this.world.add(ring);
      const arrow = new THREE.ArrowHelper(new THREE.Vector3(1, 0, 0), new THREE.Vector3(), 0.1, 0xe5484d, 0.03, 0.018); arrow.visible = false; this.world.add(arrow);
      const pts: THREE.Vector3[] = [];
      for (let i = 0; i < run.n; i++) { const o = (i * run.nb + this.trunk) * 3; pts.push(new THREE.Vector3(run.pos[o], run.pos[o + 1], 0.0015).add(side).add(this.offset)); }
      const trail = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0x7b5bd6, transparent: true, opacity: 0.6 }));
      this.world.add(trail);
      this.second = { bodies, ring, arrow, trail, offset: side.clone().add(this.offset), run };
    }
    if (this.trail) this.world.remove(this.trail);
    this.marks.clear();
    const pts: THREE.Vector3[] = [];
    for (let i = 0; i < this.run.n; i++) {
      const o = (i * this.run.nb + this.trunk) * 3;
      pts.push(new THREE.Vector3(this.run.pos[o], this.run.pos[o + 1], 0.0015).add(this.offset));
      if (i > 0 && this.run.status[i] === 2 && this.run.status[i - 1] !== 2) this.addMark(pts[i], 0xcc3a34);
      if (i > 0 && this.run.status[i] === 0 && this.run.status[i - 1] === 2) this.addMark(pts[i], 0x17875a);
    }
    this.trail = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0x2a55c9, transparent: true, opacity: 0.6 }));
    this.world.add(this.trail);
    this.time = 0;
    const o = this.trunk * 3;
    this.lastTarget.set(this.run.pos[o], this.run.pos[o + 1], this.focusZ);
    const off = this.camera.position.clone().sub(this.controls.target);
    this.controls.target.copy(this.lastTarget);
    this.camera.position.copy(this.lastTarget).add(off);
    this.applyTime(0);
  }

  private addMark(p: THREE.Vector3, color: number) {
    const m = new THREE.Mesh(new THREE.CircleGeometry(0.012, 24), new THREE.MeshBasicMaterial({ color }));
    m.position.copy(p).setZ(0.002);
    this.marks.add(m);
  }

  get duration() { return this.run ? Math.max(this.run.t[this.run.n - 1], this.second ? this.second.run.t[this.second.run.n - 1] : 0) : 0; }

  seek(t: number) { this.time = Math.max(0, Math.min(t, this.duration)); this.applyTime(this.time, true); }

  private setArrow(arrow: THREE.ArrowHelper, at: THREE.Vector3, fv: THREE.Vector3) {
    const fn = fv.length();
    if (fn > 1e-6) {
      const dir = fv.clone().normalize(), len = 0.04 + 0.022 * fn;
      arrow.position.copy(at).addScaledVector(dir, -len - 0.035);
      arrow.setDirection(dir);
      arrow.setLength(len, Math.min(0.035, len * 0.4), 0.02);
      arrow.visible = true;
    } else arrow.visible = false;
    return fn;
  }

  private pose(r: NonNullable<Viewer["run"]>, bodies: THREE.Group[], ring: THREE.Mesh, arrow: THREE.ArrowHelper, off: THREE.Vector3, t: number) {
    const f = Math.max(0, Math.min((t - r.t[0]) / r.dt, r.n - 1));
    const i = Math.floor(f), j = Math.min(i + 1, r.n - 1), a = f - i;
    this.lerpBodies(bodies, r.pos, r.quat, i * r.nb, r.pos, r.quat, j * r.nb, a, r.nb, off);
    const trunk = bodies[this.trunk];
    const st = r.status[Math.round(f)];
    (ring.material as THREE.MeshBasicMaterial).color.setHex(STATUS_COLOR[st]);
    ring.position.set(trunk.position.x, trunk.position.y, 0.001);
    const k = Math.round(f) * 3;
    const fn = this.setArrow(arrow, trunk.position, new THREE.Vector3(r.force[k], r.force[k + 1], r.force[k + 2]));
    return { st, fn, trunk };
  }

  private qa = new THREE.Quaternion();
  private qb = new THREE.Quaternion();
  /** Pose bodies between two frames (body offsets ia/ib in units of bodies). Never extrapolates: a in [0, 1]. */
  private lerpBodies(bodies: THREE.Group[], pa: Float32Array, qa: Float32Array, ia: number, pb: Float32Array, qb: Float32Array, ib: number, a: number, nb: number, off?: THREE.Vector3) {
    const n = Math.min(nb, bodies.length);
    for (let b = 0; b < n; b++) {
      const i = (ia + b) * 3, j = (ib + b) * 3, qi = (ia + b) * 4, qj = (ib + b) * 4;
      bodies[b].position.set(pa[i] + a * (pb[j] - pa[i]), pa[i + 1] + a * (pb[j + 1] - pa[i + 1]), pa[i + 2] + a * (pb[j + 2] - pa[i + 2]));
      if (off) bodies[b].position.add(off);
      this.qa.set(qa[qi + 1], qa[qi + 2], qa[qi + 3], qa[qi]);
      this.qb.set(qb[qj + 1], qb[qj + 2], qb[qj + 3], qb[qj]);
      bodies[b].quaternion.slerpQuaternions(this.qa, this.qb, a);
    }
  }

  private project(p: THREE.Vector3) {
    const v = p.clone().setZ(p.z + 0.2).project(this.camera);
    return { x: (v.x * 0.5 + 0.5) * this.host.clientWidth, y: (-v.y * 0.5 + 0.5) * this.host.clientHeight };
  }

  private applyTime(t: number, snap = false) {
    const r = this.run;
    if (!r) return;
    const { st, fn, trunk } = this.pose(r, this.bodies, this.ring, this.arrow, this.offset, t);
    let mid = trunk.position.clone();
    let trunkB: THREE.Object3D | null = null;
    if (this.second) {
      const s2 = this.pose(this.second.run, this.second.bodies, this.second.ring, this.second.arrow, this.second.offset, t);
      mid = mid.add(s2.trunk.position).multiplyScalar(0.5);
      trunkB = s2.trunk;
    }
    if (r.objects.length) {                 // scripted-run objects (M-09): recorded poses, drawn like live objects
      const i = Math.max(0, Math.min(r.n - 1, Math.round(t / (r.dt || 0.02))));
      this.setObjects(r.objects.map((o: any) => {
        const pb = (i * r.nb + o.body_index) * 3, qb = (i * r.nb + o.body_index) * 4;
        return { object_id: o.object_id, shape: o.shape, size_m: o.size_m, rgba: o.rgba, held_by: null,
                 position_m: [r.pos[pb] + this.offset.x, r.pos[pb + 1] + this.offset.y, r.pos[pb + 2]],
                 orientation_wxyz: [r.quat[qb], r.quat[qb + 1], r.quat[qb + 2], r.quat[qb + 3]] };
      }));
    } else if (!this.live) this.setObjects(null);
    const up = new THREE.Vector3(0, 0, 1).applyQuaternion(trunk.quaternion);
    this.follow(new THREE.Vector3(mid.x, mid.y, this.focusZ), snap ? 1 : 1 - Math.exp(-5 * this.frameDt));
    this.labels = trunkB ? { a: this.project(trunk.position), b: this.project(trunkB.position) } : { a: null, b: null };
    const vs = this.viewScale;
    this.sun.position.set(trunk.position.x + 0.8 * vs, trunk.position.y - 0.6 * vs, 1.6 * vs);
    this.sun.target.position.copy(trunk.position);
    let screen: { x: number; y: number } | null = null;
    if (fn > 1e-6) {
      const p = this.arrow.position.clone().project(this.camera);
      screen = { x: (p.x * 0.5 + 0.5) * this.host.clientWidth, y: (-p.y * 0.5 + 0.5) * this.host.clientHeight };
    }
    this.onFrame?.({ t, duration: this.duration, status: st, forceN: fn, tiltDeg: (Math.acos(Math.max(-1, Math.min(1, up.z))) * 180) / Math.PI, screenTrunk: screen });
  }

  private follow(target: THREE.Vector3, gain: number) {
    if (this.renderer.xr.isPresenting) return;
    const delta = target.clone().sub(this.lastTarget).multiplyScalar(gain);
    this.controls.target.add(delta); this.camera.position.add(delta); this.lastTarget.add(delta);
    this.controls.update();
    this.camera.updateMatrixWorld();
  }

  // ------------------------------------------------------------------ live bench (poses streamed by the host)
  live = false;
  private liveB: { bodies: THREE.Group[]; ring: THREE.Mesh; arrow: THREE.ArrowHelper } | null = null;
  private raycaster = new THREE.Raycaster();
  private liveBuf: { simT: number; robots: LiveRobot[] }[] = [];
  private offsets: { at: number; v: number }[] = [];
  /** Snapshots are shown this long after their estimated arrival so two always bracket the shown time. */
  renderDelayMs = 60;
  /** How far behind the newest received snapshot the shown pose is (ms); 0 when holding the newest. */
  shownBehindMs = 0;
  newestRobots: LiveRobot[] | null = null;

  enterLive(nRobots: number) {
    this.live = true; this.run = null; this.playing = false;
    this.liveBuf = []; this.offsets = []; this.newestRobots = null;
    if (!this.renderer.xr.isPresenting) this.frameRobot();
    if (this.trail) { this.world.remove(this.trail); this.trail = null; }
    this.marks.clear();
    if (this.second) { this.second.bodies.forEach((g) => this.world.remove(g)); this.world.remove(this.second.ring, this.second.arrow, this.second.trail); this.second = null; }
    if (nRobots > 1 && !this.liveB) {
      const bodies = this.template.map((g) => { const c = g.clone(true); this.world.add(c); return c; });
      const ring = this.ring.clone(); ring.material = (this.ring.material as THREE.Material).clone(); this.world.add(ring);
      const arrow = new THREE.ArrowHelper(new THREE.Vector3(1, 0, 0), new THREE.Vector3(), 0.1, 0xe5484d, 0.03, 0.018); arrow.visible = false; this.world.add(arrow);
      this.liveB = { bodies, ring, arrow };
    }
    if (nRobots < 2 && this.liveB) { this.liveB.bodies.forEach((g) => this.world.remove(g)); this.world.remove(this.liveB.ring, this.liveB.arrow); this.liveB = null; }
  }
  exitLive() {
    this.live = false;
    this.liveBuf = []; this.newestRobots = null;
    if (this.liveB) { this.liveB.bodies.forEach((g) => this.world.remove(g)); this.world.remove(this.liveB.ring, this.liveB.arrow); this.liveB = null; }
  }

  /** Queue one host snapshot. Rendering interpolates between queued snapshots and never extrapolates (M-04 D-7). */
  pushLive(simT: number, robots: LiveRobot[], snapshotHz: number) {
    const now = performance.now();
    const last = this.liveBuf[this.liveBuf.length - 1];
    if (last && simT < last.simT) { this.liveBuf = []; this.offsets = []; }
    if (last && simT === last.simT) last.robots = robots;           // paused: same instant, latest state
    else this.liveBuf.push({ simT, robots });
    if (this.liveBuf.length > 40) this.liveBuf.shift();
    this.offsets.push({ at: now, v: now - simT * 1000 });
    while (this.offsets.length && now - this.offsets[0].at > 2000) this.offsets.shift();
    this.renderDelayMs = Math.max(30, 2.2 * (1000 / snapshotHz));
    this.newestRobots = robots;
  }

  private renderLive(now: number) {
    const buf = this.liveBuf;
    if (!buf.length) return;
    let off = Infinity;
    for (const o of this.offsets) off = Math.min(off, o.v);
    const t = (now - off - this.renderDelayMs) / 1000;
    const newest = buf[buf.length - 1];
    let ia = buf.length - 1, ib = ia, a = 0;
    if (t < newest.simT) {
      ia = 0; ib = 0;
      for (let i = 0; i < buf.length - 1; i++) if (buf[i].simT <= t && t < buf[i + 1].simT) { ia = i; ib = i + 1; a = (t - buf[i].simT) / (buf[i + 1].simT - buf[i].simT); break; }
      if (t < buf[0].simT) { ia = ib = 0; a = 0; }
    }
    this.shownBehindMs = Math.max(0, (newest.simT - (buf[ia].simT + a * (buf[ib].simT - buf[ia].simT))) * 1000);
    const A = buf[ia].robots, B = buf[ib].robots;
    const pa = this.applyLiveRobot(A[0], B[0], a, this.bodies, this.ring, this.arrow).clone();
    let mid = pa.clone();
    if (A[1] && B[1] && this.liveB) { const pb = this.applyLiveRobot(A[1], B[1], a, this.liveB.bodies, this.liveB.ring, this.liveB.arrow); mid.add(pb).multiplyScalar(0.5); }
    this.follow(new THREE.Vector3(mid.x, mid.y, this.focusZ), 1 - Math.exp(-3.7 * this.frameDt));
    this.labels = A[1] && this.liveB && !this.renderer.xr.isPresenting ? { a: this.project(this.bodies[this.trunk].position), b: this.project(this.liveB.bodies[this.trunk].position) } : { a: null, b: null };
    const tp = this.bodies[this.trunk].position;
    this.sun.position.set(tp.x + 0.8 * this.viewScale, tp.y - 0.6 * this.viewScale, 1.6 * this.viewScale); this.sun.target.position.copy(tp);
  }

  private applyLiveRobot(ra: LiveRobot, rb: LiveRobot, a: number, bodies: THREE.Group[], ring: THREE.Mesh, arrow: THREE.ArrowHelper) {
    const nb = Math.min(ra.xpos.length, rb.xpos.length) / 3;
    this.lerpBodies(bodies, ra.xpos, ra.xquat, 0, rb.xpos, rb.xquat, 0, a, nb);
    const trunk = bodies[this.trunk];
    const r = a < 0.5 ? ra : rb;
    (ring.material as THREE.MeshBasicMaterial).color.setHex(STATUS_COLOR[r.status]);
    ring.position.set(trunk.position.x, trunk.position.y, 0.001);
    this.setArrow(arrow, trunk.position, new THREE.Vector3(r.force[0], r.force[1], r.force[2]));
    return trunk.position;
  }

  /** W position and heading (rad) of robot k's trunk as currently drawn. */
  trunkPose(k = 0): { pos: THREE.Vector3; yaw: number } | null {
    const b = (k === 0 ? this.bodies : this.liveB?.bodies)?.[this.trunk];
    if (!b) return null;
    const fwd = new THREE.Vector3(1, 0, 0).applyQuaternion(b.quaternion);
    return { pos: b.position.clone(), yaw: Math.atan2(fwd.y, fwd.x) };
  }

  private ndc(ev: { clientX: number; clientY: number }) {
    const r = this.renderer.domElement.getBoundingClientRect();
    return new THREE.Vector2(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
  }
  /** Which live robot (0/1) is under the pointer, or null. */
  pickRobot(ev: { clientX: number; clientY: number }): number | null {
    if (this.renderer.xr.isPresenting) return null;
    this.raycaster.setFromCamera(this.ndc(ev), this.camera);
    if (this.raycaster.intersectObjects(this.bodies, true).length) return 0;
    if (this.liveB && this.raycaster.intersectObjects(this.liveB.bodies, true).length) return 1;
    return null;
  }
  /** Pointer projected onto the horizontal plane at the robot's trunk height. */
  pointerOnPlane(ev: { clientX: number; clientY: number }, robot: number): { point: THREE.Vector3; trunk: THREE.Vector3 } | null {
    const trunk = (robot === 0 ? this.bodies : this.liveB!.bodies)[this.trunk].position.clone();
    this.raycaster.setFromCamera(this.ndc(ev), this.camera);
    const hit = new THREE.Vector3();
    return this.raycaster.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 0, 1), -trunk.z), hit) ? { point: hit, trunk } : null;
  }
  setOrbit(enabled: boolean) { this.controls.enabled = enabled && !this.renderer.xr.isPresenting; }

  private frameDt = 1 / 60;               // camera follow is time-based, so it behaves the same at any frame rate
  private tick(_t?: number, frame?: XRFrame) {
    const dt = this.clock.getDelta();
    this.frameDt = Math.min(dt, 0.5);
    const now = performance.now();
    if (this.playing && this.run) {
      this.time += dt * this.speed;
      if (this.time >= this.duration) { this.time = this.duration; this.playing = false; }
      this.applyTime(this.time);
    }
    if (this.live) this.renderLive(now);
    if (this.renderer.xr.isPresenting) {
      if (frame) this.xrFrame?.(now, frame);
    } else this.controls.update();
    this.renderer.render(this.scene, this.camera);
  }
}
