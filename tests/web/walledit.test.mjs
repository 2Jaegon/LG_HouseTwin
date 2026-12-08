// 도면 벽 확인 화면의 계산: 스냅, 지우기·그리기·되돌리기, 화면 맞춤 (apps/web/js/walledit.js)
import test from "node:test";
import assert from "node:assert/strict";
import { snapPoint, createEdit, viewBox, hitWall } from "../../apps/web/js/walledit.js";

const wall = (id, start, end) => ({ id, start, end, thickness_m: 0.2, height_m: 2.4 });
// 4 × 3 m 방
const ROOM = [wall("w1", [0, 0], [4, 0]), wall("w2", [4, 0], [4, 3]), wall("w3", [4, 3], [0, 3]), wall("w4", [0, 3], [0, 0])];
const near = (got, want) => assert.ok(Math.hypot(got[0] - want[0], got[1] - want[1]) < 1e-6, `${got} != ${want}`);

test("첫 점은 가까운 벽 끝(모서리)에 붙는다", () => {
  const s = snapPoint([3.9, 0.12], ROOM);
  assert.equal(s.kind, "end");
  near(s.point, [4, 0]);
});

test("첫 점이 벽 가까이면 벽 위로 붙는다", () => {
  const s = snapPoint([1.5, 0.15], ROOM);
  assert.equal(s.kind, "line");
  near(s.point, [1.5, 0]);
});

test("벽에서 멀면 찍은 자리 그대로", () => {
  const s = snapPoint([1.5, 1.5], ROOM);
  assert.equal(s.kind, "free");
  near(s.point, [1.5, 1.5]);
});

test("둘째 점은 직각으로 반듯해지고, 맞은편 벽에 가까우면 그 벽에 닿는다", () => {
  const s = snapPoint([1.62, 2.9], ROOM, { from: [1.5, 0] });
  near(s.point, [1.5, 3]);
  assert.equal(s.kind, "line");
});

test("둘째 점은 다른 벽 끝과 줄을 맞춘다", () => {
  const walls = [...ROOM, wall("w5", [3, 2], [4, 2])];
  const s = snapPoint([1.03, 1.9], walls, { from: [1, 0] });
  near(s.point, [1, 2]);
});

test("둘째 점이 벽 끝에 가까우면 그 끝에 붙는다", () => {
  const s = snapPoint([3.9, 2.9], ROOM, { from: [4, 0] });
  assert.equal(s.kind, "end");
  near(s.point, [4, 3]);
});

test("시작점 자신에게는 붙지 않는다", () => {
  const s = snapPoint([0.1, 0.9], ROOM, { from: [0, 0], tol: 1 });
  assert.ok(Math.hypot(s.point[0], s.point[1]) > 0.5);
});

test("벽을 누르면 지우고, 다시 누르면 살린다", () => {
  const e = createEdit(ROOM);
  e.toggle("w2");
  assert.deepEqual(e.standing().map((w) => w.id), ["w1", "w3", "w4"]);
  assert.deepEqual(e.payload(), { remove: ["w2"], add: [] });
  e.toggle("w2");
  assert.deepEqual(e.payload(), { remove: [], add: [] });
  assert.equal(e.dirty(), false);
});

test("그린 벽은 저장할 목록에 들어가고, 그린 벽을 누르면 없어진다", () => {
  const e = createEdit(ROOM);
  const id = e.add([2, 0], [2, 3]);
  assert.deepEqual(e.payload(), { remove: [], add: [{ start: [2, 0], end: [2, 3] }] });
  assert.equal(e.standing().length, 5);
  e.toggle(id);
  assert.deepEqual(e.payload(), { remove: [], add: [] });
});

test("너무 짧은 벽은 그리지 않는다", () => {
  const e = createEdit(ROOM);
  assert.equal(e.add([1, 1], [1.1, 1]), null);
  assert.equal(e.canUndo(), false);
});

test("되돌리기는 마지막 일부터 하나씩", () => {
  const e = createEdit(ROOM);
  e.toggle("w1");
  const id = e.add([2, 0], [2, 3]);
  e.toggle(id); // 그린 벽 지우기
  e.undo();
  assert.equal(e.added().length, 1);
  e.undo();
  assert.equal(e.added().length, 0);
  e.undo();
  assert.deepEqual(e.payload(), { remove: [], add: [] });
  assert.equal(e.canUndo(), false);
});

test("저장 값은 mm까지만", () => {
  const e = createEdit(ROOM);
  e.add([2.00000001, 0], [2, 2.99999999]);
  assert.deepEqual(e.payload().add, [{ start: [2, 0], end: [2, 3] }]);
});

test("집 전체가 보이는 화면 크기는 돌린 각도를 따른다", () => {
  const [x, y, w, h] = viewBox(ROOM, 0, 0.5);
  assert.deepEqual([x, y, w, h], [-0.5, -0.5, 5, 4]);
  const [, , w90, h90] = viewBox(ROOM, 90, 0.5);
  assert.ok(Math.abs(w90 - 4) < 1e-6 && Math.abs(h90 - 5) < 1e-6);
});

test("누른 자리에서 가장 가까운 벽을 고른다. 멀면 없다", () => {
  assert.equal(hitWall([2, 0.15], ROOM, 0.2).id, "w1");
  assert.equal(hitWall([3.9, 1.5], ROOM, 0.2).id, "w2");
  assert.equal(hitWall([2, 1.5], ROOM, 0.2), null);
});

test("모서리가 조금 어긋나 있으면 비스듬히 잇지 않고 직각을 지키며 길이만 맞춘다", () => {
  const walls = [...ROOM, wall("w5", [3, 1.15], [3, 3])];
  const s = snapPoint([2.95, 1.1], walls, { from: [0, 1] });
  near(s.point, [3, 1]);
});

test("대각선으로 크게 벗어난 모서리를 누르면 그 모서리로 잇는다", () => {
  const s = snapPoint([3.9, 2.9], ROOM, { from: [0, 0] });
  assert.equal(s.kind, "end");
  near(s.point, [4, 3]);
});
