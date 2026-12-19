// 벽걸이 제품을 벽에 거는 계산 (apps/web/js/wallmount.js). 실행: node --test tests/web/
// 좌표: 평면 (x, y) = 3D (x, z), 높이는 3D y. 4 x 3 m 방, 벽 두께 0.1 (안쪽 면 0.05), 천장 2.4
import test from "node:test";
import assert from "node:assert/strict";
import { hangAtRay, hangNear, defaultBase, hangGrab, hangRow } from "../../apps/web/js/wallmount.js";

const near = (a, b, eps = 1e-6) => Math.abs(a - b) <= eps;
const UP = Math.PI / 2;
const walls = [[[0, 0], [4, 0]], [[4, 0], [4, 3]], [[4, 3], [0, 3]], [[0, 3], [0, 0]]]
  .map(([start, end], i) => ({ id: `w${i + 1}`, start, end, t: 0.1, h: 2.4 }));
const C = [2, 1.5];
const tv = { w: 1.4, h: 0.8, d: 0.05 };
// 방 안 (2, 1.6, 2.5)에서 벽 w1(z=0)의 한 점을 바라보는 광선
const rayTo = (from, to) => { const d = to.map((v, i) => v - from[i]); const L = Math.hypot(...d); return [from, d.map((v) => v / L)]; };

test("벽을 가리키면 그 자리에 등을 붙이고 가리킨 높이에 가운데가 온다", () => {
  const [o, d] = rayTo([2, 1.6, 2.5], [2.5, 1.2, 0.05]);
  const r = hangAtRay(o, d, walls, tv, C);
  assert.equal(r.wall, "w1");
  assert.ok(near(r.xz[0], 2.5) && near(r.xz[1], 0.05 + 0.025, 1e-3));
  assert.ok(near(r.yaw, UP));
  assert.ok(near(r.base, 1.2 - 0.4));
});

test("천장과 바닥을 넘지 않는다", () => {
  let [o, d] = rayTo([2, 1.6, 2.5], [2, 2.35, 0.05]);
  assert.ok(near(hangAtRay(o, d, walls, tv, C).base, 2.4 - 0.8));
  [o, d] = rayTo([2, 1.6, 2.5], [2, 0.1, 0.05]);
  assert.ok(near(hangAtRay(o, d, walls, tv, C).base, 0));
});

test("벽 끝을 넘지 않게 당긴다", () => {
  const [o, d] = rayTo([2, 1.6, 2.5], [0.2, 1.2, 0.05]);
  const r = hangAtRay(o, d, walls, tv, C);
  assert.ok(near(r.xz[0], 0.05 + 0.7));
});

test("방 밖에서 보면 가까운 벽을 지나 건너편 벽에 건다", () => {
  const [o, d] = rayTo([2, 3, -4], [2, 1.2, 2.95]); // w1 바깥에서 w3 안쪽 면을 본다
  const r = hangAtRay(o, d, walls, tv, C);
  assert.equal(r.wall, "w3");
  assert.ok(near(r.xz[1], 2.95 - 0.025, 1e-3) && near(r.yaw, -UP));
});

test("바닥을 가리키면 벽을 못 찾는다", () => {
  const [o, d] = rayTo([2, 4, 1.5], [2, 0, 1.4]);
  assert.equal(hangAtRay(o, d, walls, tv, C), null);
});

test("가벽은 보이는 쪽 면에 건다", () => {
  const part = { id: "pl9", start: [1, 1.5], end: [3, 1.5], t: 0.1, h: 2.4, both: true };
  const [o, d] = rayTo([2, 1.6, 0.4], [2, 1.2, 1.45]); // 가벽의 -z 쪽 면
  const r = hangAtRay(o, d, [...walls, part], tv, C);
  assert.equal(r.wall, "pl9");
  assert.ok(near(r.xz[1], 1.45 - 0.025, 1e-3) && near(r.yaw, -UP));
});

test("바닥 점에서는 가장 가까운 벽에 건다", () => {
  const r = hangNear([2.2, 0.8], walls, tv, C);
  assert.equal(r.wall, "w1");
  assert.ok(near(r.xz[0], 2.2) && near(r.xz[1], 0.075, 1e-3) && near(r.yaw, UP));
});

test("제품보다 짧은 벽은 건너뛴다", () => {
  const stub = { id: "stub", start: [1.8, 0.9], end: [2.2, 0.9], t: 0.1, h: 2.4 };
  assert.equal(hangNear([2, 1.0], [...walls, stub], tv, C).wall, "w1");
  const [o, d] = rayTo([2, 1.6, 2.5], [2, 1.2, 0.95]); // 짧은 벽을 가리켜도 그 뒤 벽에 건다
  assert.equal(hangAtRay(o, d, [...walls, stub], tv, C).wall, "w1");
});

test("모서리 근처에서 방 안으로 튀어나온 벽을 피해 옆으로 민다", () => {
  const poke = { id: "poke", start: [3.4, 0], end: [3.4, 0.5], t: 0.1, h: 2.4 };
  const r = hangNear([3.0, 0.3], [...walls, poke], tv, C);
  assert.equal(r.wall, "w1");
  assert.ok(r.xz[0] + 0.7 <= 3.35 + 1e-6);
});

test("처음 거는 높이: TV는 눈높이, 에어컨은 천장 아래", () => {
  assert.ok(near(defaultBase("tv", 0.8, 2.4), 1.1 - 0.4));
  assert.ok(near(defaultBase("air_conditioner", 0.33, 2.4), 2.4 - 0.15 - 0.33));
});

// ---- 상부장 줄 맞추기 (지예 12-19: 여러 개의 높이 행을 딱 맞추기 어렵다, 상·하부장 깊이가 안 맞는다) ----
const HANG = 1.45;
const upper = (id, x, y0, o = {}) => { const s = { w: 0.8, h: 0.7, d: 0.35, ...o }; return { id, xz: [x, 0.05 + s.d / 2], yaw: UP, y0, hang: HANG, band: "wall", ...s }; };
const low = (id, x, o = {}) => ({ ...upper(id, x, 0, { w: 0.6, h: 0.85, d: 0.6, ...o }), hang: 0, band: "base" });
const at = (x, base, o = {}) => ({ xz: [x, 0.05 + 0.35 / 2], yaw: UP, wall: "w1", h: 2.4, base, ...o });
const cab = { w: 0.8, h: 0.7, d: 0.35 };
const row = (pose, cabs, o = {}, item = cab) => hangRow(pose, item, cabs, walls, { hang: HANG, band: "wall", ...o });

test("옆 상부장 위 끝 가까이 가면 위 끝이 딱 맞는다 (높이가 다른 장도 위 끝 기준)", () => {
  const r = row(at(2.5, 1.36), [upper("a", 1, 1.4)]);
  assert.ok(near(r.base, 1.4), String(r.base));
  assert.ok(near(r.line.y, 2.1));
  assert.ok(near(row(at(2.5, 1.22), [upper("a", 1, 1.4)], {}, { ...cab, h: 0.9 }).base, 1.2), "900 장은 위 끝 2100에 맞게 1200");
});

test("높이가 다른 장의 밑면에도 맞는다", () => {
  const r = row(at(2.5, 1.43), [upper("a", 1, 1.4, { h: 0.9 })]);
  assert.ok(near(r.base, 1.4) && near(r.line.y, 1.4));
});

test("가까운 줄이 없으면 기본 높이에 맞고, 그것도 멀면 1 cm 단위로 가리킨 높이", () => {
  assert.ok(near(row(at(2.5, 1.49), []).base, HANG));
  const r = row(at(2.5, 1.1234), [upper("a", 1, 1.4)]);
  assert.ok(near(r.base, 1.12) && r.line === null);
});

test("옆으로만 끌면 원래 높이 그대로, 옆 줄과 조금 어긋났던 장은 옆 줄에 맞는다", () => {
  assert.ok(near(row(at(2.5, 1.17), [], { own: 1.216 }).base, 1.216));
  assert.ok(near(row(at(2.5, 1.22), [upper("a", 1, 1.2)], { own: 1.216 }).base, 1.2), "16 mm 어긋난 것은 옆 줄이 이긴다");
});

test("Alt를 누르면 붙지 않고 가리킨 높이 그대로", () => {
  const r = row(at(2.5, 1.41), [upper("a", 1, 1.4)], { free: true });
  assert.ok(near(r.base, 1.41) && r.line === null);
});

test("다른 벽이나 앞쪽에 따로 선 장의 높이에는 맞추지 않는다", () => {
  const other = { ...upper("b", 1, 1.12), xz: [1, 2.95 - 0.175], yaw: -UP };
  const front = { ...upper("c", 1, 1.12), xz: [1, 1.2] };
  assert.ok(near(row(at(2.5, 1.1), [other, front]).base, 1.1));
});

test("높이를 안 주면 옆 상부장 위 끝에, 없으면 그 장의 기본 높이에 건다", () => {
  assert.ok(near(row(at(2.5, null), [upper("a", 1, 1.4), upper("b", 3.4, 1.5)]).base, 1.5), "가장 높은 장 위 끝");
  assert.ok(near(row(at(2.5, null), [low("l", 1)]).base, HANG), "하부장 높이에는 안 맞춘다");
  assert.ok(near(row(at(2.5, null), []).base, HANG));
});

test("옆 장 끝에 4 cm 안이면 빈틈 없이 붙고, 높이가 안 겹치면 그대로", () => {
  const a = upper("a", 1, 1.45); // 오른쪽 끝 1.4
  assert.ok(near(row(at(1.83, 1.45), [a]).xz[0], 1.8));
  assert.ok(near(row(at(1.78, 1.45), [a]).xz[0], 1.8), "조금 겹쳐도 바깥으로");
  assert.ok(near(row(at(1.83, 0.3), [a]).xz[0], 1.83));
});

test("새 상부장 깊이는 옆 상부장을, 없으면 바로 아래 하부장을 따르고 뒷면은 벽에 그대로", () => {
  const back = (r) => r.xz[1] - r.d / 2;
  const under = row(at(2.5, 1.45), [low("l", 2.5)], { follow: true });
  assert.ok(near(under.d, 0.6) && near(back(under), 0.05));
  const side = row(at(2.5, 1.45), [low("l", 2.5), upper("a", 1.6, 1.45)], { follow: true });
  assert.ok(near(side.d, 0.35), "옆 상부장이 먼저");
  assert.ok(near(row(at(2.5, 1.45), [low("l", 0.6)], { follow: true }).d, 0.35), "바로 아래가 아니면 제 깊이");
  assert.ok(near(row(at(2.5, 1.45), [low("l", 2.5)]).d, 0.35), "놓여 있던 장을 옮길 때는 깊이를 안 바꾼다");
});

test("잡은 자리 그대로 따라온다: 장 모서리를 잡고 안 움직이면 제자리", () => {
  const item = cab, me = { xz: [2, 0.05 + 0.175], yaw: UP, base: 1.45 };
  const [o, d] = rayTo([2, 1.6, 2.5], [2.3, 1.55, 0.4]); // 앞면(z=0.4) 오른쪽 아래
  const g = hangGrab(o, d, me, item), r = hangAtRay(o, d, walls, item, C, g);
  assert.ok(near(r.xz[0], 2, 1e-6) && near(r.base, 1.45, 1e-6), JSON.stringify(r));
  const [o2, d2] = rayTo([2, 1.6, 2.5], [2.5, 1.55, 0.4]);
  const m = hangAtRay(o2, d2, walls, item, C, g);
  assert.ok(near(m.xz[0], 2.2, 1e-6) && near(m.base, 1.45, 1e-6), "20 cm 끌면 20 cm");
});

test("옆 장이 벽에서 조금 떨어져 있으면 뒷면을 그 장 뒷면 줄에 맞춘다 (앞면이 한 줄)", () => {
  const off = (c, g) => ({ ...c, xz: [c.xz[0], c.xz[1] + g] });
  assert.ok(near(row(at(2.5, 1.4), [off(upper("a", 1.5, 1.4), 0.03)]).xz[1], 0.05 + 0.03 + 0.175), "상부장 옆");
  assert.ok(near(row(at(2.5, 1.4), [off(low("b", 2.5), 0.03)]).xz[1], 0.05 + 0.03 + 0.175), "하부장 위");
  assert.ok(near(row(at(2.5, 1.4), [off(upper("a", 1.5, 1.4), 0.08)]).xz[1], 0.05 + 0.175), "많이 떨어진 장은 따르지 않는다");
  assert.ok(near(row(at(2.5, 1.4), [off(upper("a", 1.5, 1.4), -0.02)]).xz[1], 0.05 + 0.175), "벽 속으로는 안 들어간다");
  assert.ok(near(row(at(2.5, 1.4), [off(upper("a", 1.5, 1.4), 0.03)], { free: true }).xz[1], 0.05 + 0.175), "Alt는 그대로");
});
