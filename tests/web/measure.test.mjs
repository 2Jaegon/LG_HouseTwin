import test from "node:test";
import assert from "node:assert/strict";
import { readLength, fmtMm, cardSpot, snapGeometry, snapPoint, distanceMm } from "../../apps/web/js/measure.js";

test("mm로 넣은 값을 m로 읽는다", () => {
  assert.equal(readLength("3400", 3.42), 3.4);
  assert.equal(readLength("3,400 mm", 3.42), 3.4);
});

test("줄자 눈금대로 cm나 m로 넣어도 스캔 길이에 가까운 쪽으로 읽는다", () => {
  assert.equal(readLength("340.5", 3.42), 3.405);
  assert.equal(readLength("3.4", 3.42), 3.4);
  assert.equal(readLength("10900", 10.87), 10.9);
});

test("글자나 0, 음수는 읽지 않는다", () => {
  for (const t of ["", "abc", "0", "-3400", "3.4.1"]) assert.equal(readLength(t, 3.42), null);
});

test("어느 단위로도 스캔과 맞지 않으면 mm로 읽어 서버가 다시 묻게 한다", () => {
  assert.equal(readLength("8000", 3.42), 8);
});

test("길이는 mm에 쉼표를 찍어 보여 준다", () => {
  assert.equal(fmtMm(3.4), "3,400");
  assert.equal(fmtMm(10.8704), "10,870");
});

test("입력 카드는 벽 발치 아래에 두고 화면 밖으로 나가지 않는다", () => {
  assert.deepEqual(cardSpot([400, 300], { width: 800, height: 600 }, { width: 260, height: 120 }), { left: 270, top: 318 });
  assert.equal(cardSpot([5, 300], { width: 800, height: 600 }, { width: 260, height: 120 }).left, 8);
  assert.equal(cardSpot([790, 300], { width: 800, height: 600 }, { width: 260, height: 120 }).left, 532);
  // 아래에 자리가 없으면 발치 위로
  assert.equal(cardSpot([400, 560], { width: 800, height: 600 }, { width: 260, height: 120 }).top, 422);
});

// ---- 두 점 재기 (평면도 위, 벽 면에 붙는다) ----
const wall = (id, s, e, t = 0.2) => ({ wall_id: id, start: s, end: e, thickness_m: t });
// 가운데선 4 × 3 m 방, 바깥벽 두께 0.2 → 안쪽 면은 0.1 ~ 3.9 × 0.1 ~ 2.9
const boxRoom = [wall("top", [0, 0], [4, 0]), wall("right", [4, 0], [4, 3]), wall("bot", [4, 3], [0, 3]), wall("left", [0, 3], [0, 0])];
const near = (a, b) => assert.ok(Math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-9, `${a} != ${b}`);

test("벽 근처를 누르면 누른 쪽 벽 면에 붙는다", () => {
  const geo = snapGeometry(boxRoom);
  const s = snapPoint([0.16, 1.4], geo, 0.15);
  near(s.point, [0.1, 1.4]);
  assert.equal(s.kind, "face");
  assert.equal(s.wall_id, "left");
});

test("방 안쪽 모서리 가까이는 두 벽 면이 만나는 점에 붙는다 (다른 벽 속에 숨은 면 끝은 아니다)", () => {
  const s = snapPoint([0.18, 0.05], snapGeometry(boxRoom), 0.15);
  near(s.point, [0.1, 0.1]);
  assert.equal(s.kind, "corner");
});

test("둘레에 벽이 없으면 누른 자리 그대로", () => {
  const s = snapPoint([2, 1.5], snapGeometry(boxRoom), 0.15);
  near(s.point, [2, 1.5]);
  assert.deepEqual([s.kind, s.wall_id], ["free", null]);
});

test("마주 보는 벽을 누르면 첫 점에서 곧게 잇는 자리에 붙어 방 안쪽 폭이 나온다", () => {
  const geo = snapGeometry(boxRoom), a = snapPoint([0.12, 1.4], geo, 0.15);
  const b = snapPoint([3.86, 1.48], geo, 0.15, a.point);
  near(b.point, [3.9, 1.4]);
  assert.equal(distanceMm(a.point, b.point), 3800);
});

test("거리는 mm 정수", () => {
  assert.equal(distanceMm([0, 0], [1.2345, 0]), 1235);
  assert.equal(distanceMm([0, 0], [0.3, 0.4]), 500);
});
