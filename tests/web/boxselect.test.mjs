// 드래그 사각형으로 여러 개 고르기 (apps/web/js/boxselect.js). 실행: node --test tests/web/
// 규칙: 바깥 윤곽이 사각형 안에 전부 들어온 것만. 가려 안 보이는 것·못 고르는 것은 빼고, 못 고르는 이유는 알려 준다.
import test from "node:test";
import assert from "node:assert/strict";
import { normRect, allInside, footprint, boxPick, refuseReason, unitIds, toggle, pivotOf, moveBlocked, turnFootprint, deleteTargets, aimSet } from "../../apps/web/js/boxselect.js";

const UP = Math.PI / 2;
const near = (a, b, eps = 1e-6) => assert.ok(Math.abs(a - b) <= eps, `${a} ≠ ${b}`);
const pl = (placement_id, x, y, w = 0.5, d = 0.5, more = {}) => ({ placement_id, sku: "decor:chair", center_xz: [x, y], yaw_rad: UP, size_m: [w, 0.85, d], ...more });

test("사각형은 끈 방향과 상관없이 같다", () => {
  assert.deepEqual(normRect([5, 9], [1, 2]), { x0: 1, y0: 2, x1: 5, y1: 9 });
});

test("윤곽이 전부 들어와야 들어온 것 (테두리에 걸치거나 가운데만 들어오면 아니다)", () => {
  const r = { x0: 0, y0: 0, x1: 10, y1: 10 };
  assert.ok(allInside(r, [[1, 1], [9, 1], [9, 9], [1, 9]]));
  assert.ok(!allInside(r, [[1, 1], [11, 1], [11, 9], [1, 9]])); // 걸침
  assert.ok(!allInside(r, []));
});

test("바닥 윤곽: 놓은 것은 돌린 사각형 네 꼭짓점, 스캔 가구는 +90° 규칙", () => {
  const f = footprint({ kind: "placement", x: pl("a", 0, 0, 1.2, 0.8) });
  const xs = f.map((p) => p[0]), ys = f.map((p) => p[1]);
  near(Math.min(...xs), -0.6); near(Math.max(...xs), 0.6); near(Math.min(...ys), -0.4); near(Math.max(...ys), 0.4);
  const o = footprint({ kind: "object", o: { object_id: "o1", position: [1, 0.4, 2], bbox_m: { w: 1.0, h: 0.8, d: 0.4 }, yaw_rad: 0 } });
  const ox = o.map((p) => p[0]), oy = o.map((p) => p[1]);
  near(Math.max(...ox) - Math.min(...ox), 1.0); near(Math.max(...oy) - Math.min(...oy), 0.4); // 폭이 3D x축
});

test("상자로 고르기: 다 들어오고 보이는 것만, 같은 id는 한 번", () => {
  const r = { x0: 0, y0: 0, x1: 100, y1: 100 };
  const cands = [
    { kind: "placement", id: "table", pts: [[10, 10], [90, 10], [90, 50], [10, 50]] },
    { kind: "placement", id: "table", pts: [[20, 20], [30, 20], [30, 30], [20, 30]] }, // 같은 제품의 다른 부품
    { kind: "placement", id: "island", pts: [[50, 60], [140, 60], [140, 90], [50, 90]] }, // 걸침
    { kind: "object", id: "o9", pts: [[5, 5], [8, 5], [8, 8], [5, 8]], visible: false }, // 벽 뒤
  ];
  assert.deepEqual(boxPick(cands, r), [{ kind: "placement", id: "table" }]);
});

test("못 고르는 것과 이유 (서버 _sel_refuse와 같은 규칙)", () => {
  const chosen = new Set();
  assert.equal(refuseReason(pl("a", 0, 0), chosen), null);
  assert.match(refuseReason(pl("w", 0, 0, 1, 0.1, { sku: "decor:wall" }), chosen), /벽/);
  assert.match(refuseReason(pl("r", 0, 0, 1, 0.6, { cab: { run: { id: "r1" } } }), chosen), /세트/);
  assert.match(refuseReason(pl("z", 0, 0, 1, 0.6, { zone_id: "z1" }), chosen), /영역/);
  assert.match(refuseReason(pl("h", 0, 0, 1, 0.1, { hung: true }), chosen), /벽에 걸/);
  assert.equal(refuseReason(pl("u", 0, 0, 1, 0.1, { hung: true, cab: { kind: "wall" } }), chosen), null, "상부장은 여러 개 골라 높이·깊이를 맞춘다 (지예 12-19)");
  assert.match(refuseReason(pl("s", 0, 0, 0.6, 0.6, { stack_on: "x" }), chosen), /적층/);
  assert.match(refuseReason(pl("v", 0, 0, 0.2, 0.2, { on: "table" }), chosen), /같이 골라/);
  assert.equal(refuseReason(pl("v", 0, 0, 0.2, 0.2, { on: "table" }), new Set(["table"])), null);
  assert.match(refuseReason(pl("a", 0, 0), chosen, { locked: new Set(["a"]) }), /고정/);
});

test("장 속 가전을 누르면 장, 정수기 하부장은 짝까지", () => {
  const pls = [pl("cab", 0, 0, 0.7, 0.6, { cab: {} }), pl("fr", 0, 0, 0.6, 0.6, { in_cab: "cab" }),
    pl("wp", 2, 0, 0.3, 0.3, { host_of: "base" }), pl("base", 2, 0, 0.6, 0.6)];
  assert.deepEqual(unitIds("fr", pls), ["cab"]);
  assert.deepEqual(unitIds("base", pls).sort(), ["base", "wp"]);
});

test("다시 누르면 빼고, 안 고른 것은 더한다 (짝은 함께)", () => {
  let s = new Set(["a", "b"]);
  s = toggle(s, ["b"]); assert.deepEqual([...s], ["a"]);
  s = toggle(s, ["c", "d"]); assert.deepEqual([...s].sort(), ["a", "c", "d"]);
  s = toggle(s, ["c", "d"]); assert.deepEqual([...s], ["a"]);
});

test("기준점은 전체 바닥 윤곽의 가운데 (서버 _sel_pivot과 같다)", () => {
  const p = pivotOf([[[-4.1, 1.6], [-2.9, 1.6], [-2.9, 2.4], [-4.1, 2.4]], [[-3.4, 2.4], [-2.95, 2.4], [-2.95, 2.9], [-3.4, 2.9]]]);
  near(p[0], -3.5); near(p[1], 2.25);
});

test("함께 옮기기 미리 보기: 막히는 구성원과 막은 것", () => {
  const movers = [{ id: "a", xz: [0, 0], yaw: UP, w: 0.5, d: 0.5, y0: 0, y1: 0.8 }, { id: "b", xz: [2, 0], yaw: UP, w: 0.5, d: 0.5, y0: 0, y1: 0.8 }];
  const wall = { id: "w1", xz: [0, -1], yaw: UP, w: 4, d: 0.1, y0: 0, y1: 100 };
  assert.deepEqual(moveBlocked(movers, [0, 0.5], () => [wall]), []);
  assert.deepEqual(moveBlocked(movers, [0, -1], () => [wall]), [{ id: "a", hit: "w1" }, { id: "b", hit: "w1" }]);
});

test("돌린 모습 윤곽은 기준점 둘레로 돈다", () => {
  const f = turnFootprint([[1, 0], [2, 0]], [0, 0], UP);
  near(f[0][0], 0); near(f[0][1], 1); near(f[1][0], 0); near(f[1][1], 2);
});

// 휴대폰: 빈 곳을 길게 누른 뒤 끌면 사각형 고르기 (Shift 대신)
import { longPress, LONG_PRESS_MS } from "../../apps/web/js/boxselect.js";
const fakeTimer = () => { const q = []; return { q, timer: (f, ms) => (q.push({ f, ms }), q.length), clear: (id) => { q[id - 1] = null; }, fire: () => q.forEach((x) => x?.f()) }; };
const touch = (x, y, pointerId = 1) => ({ clientX: x, clientY: y, pointerId, pointerType: "touch" });

test("길게 누르면(손가락을 거의 안 움직이고) 누른 자리에서 사각형을 시작한다", () => {
  const t = fakeTimer(), got = [];
  const lp = longPress(touch(100, 200), (from) => got.push(from), t);
  lp.move(touch(104, 203)); // 손 떨림 정도는 괜찮다
  t.fire();
  assert.equal(t.q[0].ms, LONG_PRESS_MS);
  assert.equal(got.length, 1);
  assert.deepEqual([got[0].clientX, got[0].clientY, got[0].pointerId, got[0].longPress], [100, 200, 1, true]);
  assert.equal(lp.pending(), false);
});

test("길게 누르기 전에 끌면 화면 돌리기라 사각형을 시작하지 않는다", () => {
  const t = fakeTimer(), got = [];
  const lp = longPress(touch(100, 200), (from) => got.push(from), t);
  lp.move(touch(130, 200));
  t.fire();
  assert.equal(got.length, 0);
});

test("떼거나 다른 손가락이 오면 취소, 다른 손가락의 움직임은 상관없다", () => {
  const t = fakeTimer(), got = [];
  const a = longPress(touch(100, 200), (from) => got.push(from), t);
  a.move(touch(300, 300, 2));
  assert.equal(a.pending(), true);
  a.cancel();
  t.fire();
  assert.equal(got.length, 0);
});

// 지예 12-17: 맞춤장 세트처럼 저장한 그룹만 사각형으로 골라 지우면 하나만 지워지고 나머지가 남았다
test("여러 개 고른 것 지우기: 고른 게 저장한 그룹과 같아도 전부 지운다 (놓은 것·스캔 가구 나눠서)", () => {
  const isPl = (id) => id.startsWith("pl_");
  assert.deepEqual(deleteTargets(new Set(["pl_1", "pl_2"]), isPl), { ids: ["pl_1", "pl_2"], objects: [] });
  assert.deepEqual(deleteTargets(new Set(["pl_1", "obj_3"]), isPl), { ids: ["pl_1"], objects: ["obj_3"] });
  assert.equal(deleteTargets(new Set(["pl_1"]), isPl), null); // 하나면 원래 지우기
  assert.equal(deleteTargets(new Set(), isPl), null);
});

// 하우니 포인터 (지예 12-19): 붙이기로 만든 장을 누르면 세트 전체가 대상
const aimScene = {
  placements: [{ placement_id: "a", cab: {} }, { placement_id: "b", cab: {} }, { placement_id: "app", in_cab: "a" },
    { placement_id: "solo", cab: {} }, { placement_id: "c1" }, { placement_id: "c2" }],
  groups: [{ group_id: "g1", ids: ["a", "b"] }, { group_id: "g2", ids: ["c1", "c2"] }],
};
test("aimSet: 붙인 장을 누르면 그 세트", () => {
  assert.equal(aimSet("a", aimScene).group_id, "g1");
  assert.equal(aimSet("b", aimScene).group_id, "g1");
});
test("aimSet: 혼자인 장·장 안 가전·묶은 의자는 누른 것만", () => {
  for (const id of ["solo", "app", "c1", "없음"]) assert.equal(aimSet(id, aimScene), null);
  assert.equal(aimSet("a", { placements: aimScene.placements }), null);
});
