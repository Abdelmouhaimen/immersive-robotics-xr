// Client frame adapter (CONVENTIONS §1.1): the ONLY place that converts between the WebXR reference space X
// (local-floor, +Y up, -Z forward) and the simulation world W (MuJoCo, +Z up). Everything sent to the host is in W.
//
//   p_W = Rz(yaw) · C · p_X + t,   C: (x_W, y_W, z_W) = (x_X, -z_X, y_X)   (C = rotation of +90° about x)
//
// Interaction scale is fixed at 1 in this build (the host refuses anything else). Pure math, no Three.js, so it is
// unit-tested with Node's built-in test runner (`npm test`).

export type Vec3 = [number, number, number];
export type QuatWxyz = [number, number, number, number];
export type QuatXyzw = [number, number, number, number];

export interface Calibration {
  id: string;            // UUID; changes on every recenter (journalled by the host as calibration_changed)
  yaw: number;           // rad, rotation about W +Z
  t: Vec3;               // m, W position of the X origin
  benchHeight: number;   // m, height of the W floor (the bench top) above the room floor; t[2] = -benchHeight
}

const S = Math.SQRT1_2;
const Q_C: QuatWxyz = [S, S, 0, 0];               // C as a quaternion [w,x,y,z]

/** C · p : X axes -> W axes (no yaw, no translation). */
export const axisXtoW = (p: Vec3): Vec3 => [p[0], -p[2], p[1]];
/** C⁻¹ · p : W axes -> X axes. */
export const axisWtoX = (p: Vec3): Vec3 => [p[0], p[2], -p[1]];

const rotZ = (a: number, p: Vec3): Vec3 => {
  const c = Math.cos(a), s = Math.sin(a);
  return [c * p[0] - s * p[1], s * p[0] + c * p[1], p[2]];
};

export function xToW(cal: Calibration, p: Vec3): Vec3 {
  const r = rotZ(cal.yaw, axisXtoW(p));
  return [r[0] + cal.t[0], r[1] + cal.t[1], r[2] + cal.t[2]];
}

export function wToX(cal: Calibration, p: Vec3): Vec3 {
  return axisWtoX(rotZ(-cal.yaw, [p[0] - cal.t[0], p[1] - cal.t[1], p[2] - cal.t[2]]));
}

export function quatMul(a: QuatWxyz, b: QuatWxyz): QuatWxyz {
  return [
    a[0] * b[0] - a[1] * b[1] - a[2] * b[2] - a[3] * b[3],
    a[0] * b[1] + a[1] * b[0] + a[2] * b[3] - a[3] * b[2],
    a[0] * b[2] - a[1] * b[3] + a[2] * b[0] + a[3] * b[1],
    a[0] * b[3] + a[1] * b[2] - a[2] * b[1] + a[3] * b[0],
  ];
}

export function quatNormalize(q: QuatWxyz): QuatWxyz {
  const n = Math.hypot(q[0], q[1], q[2], q[3]) || 1;
  const s = q[0] < 0 ? -1 / n : 1 / n;                // canonical sign: w >= 0
  return [q[0] * s, q[1] * s, q[2] * s, q[3] * s];
}

export function quatRotate(q: QuatWxyz, v: Vec3): Vec3 {
  const r = quatMul(quatMul(q, [0, v[0], v[1], v[2]]), [q[0], -q[1], -q[2], -q[3]]);
  return [r[1], r[2], r[3]];
}

/** Orientation of a tracked frame F: WebXR [x,y,z,w] (R_XF) in X  ->  [w,x,y,z] (R_WF = Rz(yaw)·C·R_XF) in W.
 *  The tracked frame's own axes are kept as WebXR defines them (e.g. a joint's -Z still points along the bone). */
export function quatXToW(cal: Calibration, qx: QuatXyzw): QuatWxyz {
  const qz: QuatWxyz = [Math.cos(cal.yaw / 2), 0, 0, Math.sin(cal.yaw / 2)];
  return quatNormalize(quatMul(quatMul(qz, Q_C), [qx[3], qx[0], qx[1], qx[2]]));
}

/** Column-major 4x4 matrix taking W points to X points (for a Three.js group holding W-frame content). */
export function matrixWtoX(cal: Calibration): number[] {
  const c = Math.cos(-cal.yaw), s = Math.sin(-cal.yaw);
  // p_X = C⁻¹ · Rz(-yaw) · (p_W - t).  Rows of C⁻¹·Rz: x_X = c·x - s·y ; y_X = z ; z_X = -(s·x + c·y)
  const R = [
    [c, -s, 0],
    [0, 0, 1],
    [-s, -c, 0],
  ];
  const tr = R.map((row) => -(row[0] * cal.t[0] + row[1] * cal.t[1] + row[2] * cal.t[2]));
  return [R[0][0], R[1][0], R[2][0], 0, R[0][1], R[1][1], R[2][1], 0, R[0][2], R[1][2], R[2][2], 0, tr[0], tr[1], tr[2], 1];
}

/**
 * Recenter: put the robot (W point robotW, heading robotYaw) on the bench `distance` m in front of the viewer, with the
 * robot facing the viewer and the W floor (bench top) at `benchHeight` m above the room floor.
 * head: viewer position in X; headYaw: viewer yaw about +Y (0 = looking along -Z).
 */
export function recenter(id: string, head: Vec3, headYaw: number, robotW: Vec3, robotYaw: number, benchHeight: number, distance: number): Calibration {
  const f: Vec3 = [-Math.sin(headYaw), 0, -Math.cos(headYaw)];          // viewer forward, horizontal, in X
  const centreX: Vec3 = [head[0] + distance * f[0], benchHeight, head[2] + distance * f[2]];
  const back = axisXtoW([-f[0], 0, -f[2]]);                               // bench -> viewer, W axes before yaw
  const yaw = robotYaw - Math.atan2(back[1], back[0]);
  const c = rotZ(yaw, axisXtoW(centreX));
  return { id, yaw, t: [robotW[0] - c[0], robotW[1] - c[1], 0 - c[2]], benchHeight };
}

/**
 * Place the robot (W point robotW, heading robotYaw) at an explicit X point (a real surface found by hit test, M-14):
 * the W floor goes to centreX[1], the robot stands on centreX facing the viewer at `head`.
 */
export function placeAt(id: string, head: Vec3, centreX: Vec3, robotW: Vec3, robotYaw: number): Calibration {
  const dx = head[0] - centreX[0], dz = head[2] - centreX[2];
  const n = Math.hypot(dx, dz) || 1;
  const back = axisXtoW([dx / n, 0, dz / n]);                            // bench -> viewer, W axes before yaw
  const yaw = robotYaw - Math.atan2(back[1], back[0]);
  const c = rotZ(yaw, axisXtoW(centreX));
  return { id, yaw, t: [robotW[0] - c[0], robotW[1] - c[1], 0 - c[2]], benchHeight: centreX[1] };
}

/** Viewer yaw about +Y from an X-frame orientation [x,y,z,w] (0 = looking along -Z). */
export function yawFromQuatX(q: QuatXyzw): number {
  const fwd = quatRotate([q[3], q[0], q[1], q[2]], [0, 0, -1]);
  return Math.atan2(-fwd[0], -fwd[2]);
}
