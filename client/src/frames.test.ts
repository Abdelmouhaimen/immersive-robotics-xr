// Unit tests for the frame adapter (M-02 "single frame-conversion function with unit tests"). Run: npm test
import { test } from "node:test";
import assert from "node:assert/strict";
import { axisXtoW, matrixWtoX, placeAt, quatRotate, quatXToW, recenter, wToX, xToW, yawFromQuatX, type Calibration, type Vec3 } from "./frames.ts";

const near = (a: number[], b: number[], tol = 1e-9) => a.forEach((x, i) => assert.ok(Math.abs(x - b[i]) <= tol, `${a} vs ${b}`));
const cal: Calibration = { id: "c", yaw: 0.7, t: [0.3, -1.2, -0.75], benchHeight: 0.75 };

test("C is the documented axis change: X up is W up, X forward (-Z) is W +Y", () => {
  near(axisXtoW([0, 1, 0]), [0, 0, 1]);
  near(axisXtoW([0, 0, -1]), [0, 1, 0]);
  near(axisXtoW([1, 0, 0]), [1, 0, 0]);
});

test("X -> W -> X round trip, and the matrix agrees with wToX", () => {
  const pts: Vec3[] = [[0, 0, 0], [1, 2, 3], [-0.4, 1.6, -0.9]];
  const M = matrixWtoX(cal);
  for (const p of pts) {
    const w = xToW(cal, p);
    near(wToX(cal, w), p);
    const m = [M[0] * w[0] + M[4] * w[1] + M[8] * w[2] + M[12], M[1] * w[0] + M[5] * w[1] + M[9] * w[2] + M[13], M[2] * w[0] + M[6] * w[1] + M[10] * w[2] + M[14]];
    near(m, p);
  }
});

test("orientation conversion rotates vectors like the point conversion does", () => {
  const qx: [number, number, number, number] = [0.1, 0.7, -0.2, 0.67];
  const n = Math.hypot(...qx); const q = qx.map((v) => v / n) as [number, number, number, number];
  const qw = quatXToW(cal, q);
  const v: Vec3 = [0.2, -0.5, 0.9];
  const vx = quatRotate([q[3], q[0], q[1], q[2]], v);                       // vector in X
  const origin = xToW(cal, [0, 0, 0]);
  const expect = xToW(cal, vx).map((c, i) => c - origin[i]);                 // same vector in W
  near(quatRotate(qw, v), expect, 1e-9);
  assert.ok(Math.abs(Math.hypot(...qw) - 1) < 1e-12);
});

test("recenter puts the robot in front of the viewer, at bench height, facing the viewer", () => {
  const head: Vec3 = [0.4, 1.6, 0.2], headYaw = 0.9, robot: Vec3 = [2.0, -3.0, 0.12], robotYaw = -1.3;
  const c = recenter("r", head, headYaw, robot, robotYaw, 0.8, 0.6);
  const rx = wToX(c, [robot[0], robot[1], 0]);
  const fwd = [-Math.sin(headYaw), 0, -Math.cos(headYaw)];
  near(rx, [head[0] + 0.6 * fwd[0], 0.8, head[2] + 0.6 * fwd[2]], 1e-9);
  // robot heading (W) seen in X points back toward the viewer (horizontal)
  const h = wToX(c, [robot[0] + Math.cos(robotYaw), robot[1] + Math.sin(robotYaw), 0]).map((x, i) => x - rx[i]);
  near([h[0], h[2]], [-fwd[0], -fwd[2]], 1e-9);
  assert.equal(c.t[2], -0.8);
});

test("viewer yaw is read back from an X orientation", () => {
  for (const a of [0, 0.5, -2.0, 3.0]) {
    const q: [number, number, number, number] = [0, Math.sin(a / 2), 0, Math.cos(a / 2)];
    assert.ok(Math.abs(Math.atan2(Math.sin(yawFromQuatX(q) - a), Math.cos(yawFromQuatX(q) - a))) < 1e-9);
  }
});

test("placeAt puts the robot on a chosen real point, at its height, facing the viewer (M-14)", () => {
  const head: Vec3 = [0.3, 1.5, 0.2], spot: Vec3 = [-0.2, 0.74, -0.45], robot: Vec3 = [0.4, -0.1, 0.0], robotYaw = 1.1;
  const c = placeAt("p", head, spot, robot, robotYaw);
  const r = wToX(c, robot);
  for (let i = 0; i < 3; i++) assert.ok(Math.abs(r[i] - spot[i]) < 1e-9, `robot lands on the spot (axis ${i})`);
  const fwdW: Vec3 = [Math.cos(robotYaw), Math.sin(robotYaw), 0];
  const fwdX = wToX(c, [robot[0] + fwdW[0], robot[1] + fwdW[1], 0]).map((v, i) => v - r[i]);
  const toHead = [head[0] - spot[0], head[2] - spot[2]];
  const cos = (fwdX[0] * toHead[0] + fwdX[2] * toHead[1]) / (Math.hypot(fwdX[0], fwdX[2]) * Math.hypot(toHead[0], toHead[1]));
  assert.ok(cos > 0.999999, "robot faces the viewer");
  assert.equal(c.benchHeight, 0.74);
});
