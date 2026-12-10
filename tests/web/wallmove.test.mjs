// 발코니 확장: 고른 벽을 수직으로 끄는 계산 (apps/web/js/wallmove.js). 실행: node --test tests/web/
import test from "node:test";
import assert from "node:assert/strict";
import { outward, pullDistance, moveStops, snapMove, sashDistance, movedSeg } from "../../apps/web/js/wallmove.js";

// 4 × 3 m 거실(y 0~3) 위로 1.5 m 발코니. w3이 사이 벽, w7이 새시 (서버 tests/unit/test_wall_move.py와 같은 집)
const W = (wall_id, start, end, thickness_m = 0.2) => ({ wall_id, start, end, thickness_m });
const walls = [W("w1", [0, 0], [4, 0]), W("w2", [4, 0], [4, 3]), W("w3", [4, 3], [0, 3]), W("w4", [0, 3], [0, 0]),
  W("w5", [0, 3], [0, 4.5]), W("w6", [4, 3], [4, 4.5]), W("w7", [0, 4.5], [4, 4.5])];
const w3 = walls[2];
const near = (a, b) => Math.abs(a - b) < 1e-9;

test("바깥쪽은 집 가운데에서 멀어지는 쪽 (서버와 같은 식)", () => {
  assert.deepEqual(outward(w3, walls).map((v) => Math.round(v * 1000) / 1000), [0, 1]);
  assert.deepEqual(outward(walls[0], walls).map((v) => Math.round(v * 1000) / 1000), [0, -1]);
});

test("끈 자리까지 바깥쪽 거리 (+ 바깥, - 안쪽)", () => {
  assert.ok(near(pullDistance(w3, [1, 3.7], walls), 0.7));
  assert.ok(near(pullDistance(w3, [1, 2.5], walls), -0.5));
});

test("나란한 벽(새시)의 가운데 줄과 맞닿는 면이 멈출 곳", () => {
  const s = moveStops(w3, walls);
  assert.deepEqual(s.map((x) => [Math.round(x.d * 1000), x.kind, x.wall_id]).sort((a, b) => a[0] - b[0]),
    [[-3000, "line", "w1"], [-2800, "face", "w1"], [1300, "face", "w7"], [1500, "line", "w7"]]);
});

test("멈출 곳 가까이(10 cm)면 붙고, 아니면 10 mm 단위", () => {
  assert.deepEqual(snapMove(w3, 1.46, walls), { d: 1.5, stop: { d: 1.5, kind: "line", wall_id: "w7" } });
  const free = snapMove(w3, 0.734, walls);
  assert.ok(near(free.d, 0.73) && free.stop === null);
  assert.ok(near(snapMove(w3, 0.734, walls, { free: true }).d, 0.734)); // Alt: 붙지 않고 1 mm
});

test("새시까지: 바깥쪽으로 가장 가까운 나란한 벽 가운데 줄. 없으면 null", () => {
  assert.equal(sashDistance(w3, walls), 1.5);
  assert.equal(sashDistance(walls[6], walls), null);
});

test("옮긴 벽 자리", () => {
  const s = movedSeg(w3, 1, walls);
  assert.deepEqual(s, { start: [4, 4], end: [0, 4] });
});

test("창 추천 묶음: 통창은 바닥부터 벽 위 50 mm 아래까지, 일반 창은 벽이 낮으면 줄인다 (편집기·벽 확인 화면 같이 씀)", async () => {
  const { WIN_PRESETS, presetMm, wallTopMm } = await import("../../apps/web/js/wallmove.js");
  const top = wallTopMm({ height_m: 2.4 });
  assert.equal(top, 2350);
  assert.equal(wallTopMm({ scanned: { height_m: 2.6 }, measured: { height_m: 2.5 } }), 2450);
  const big = WIN_PRESETS.find((x) => x.label === "거실 통창");
  assert.deepEqual(presetMm(big, top), { sill: 0, h: 2350 });
  const usual = WIN_PRESETS.find((x) => x.label === "일반 창");
  assert.deepEqual(presetMm(usual, 1500), { sill: 900, h: 600 });
});

test("옮기기 안내: 합치기·맞닿기·집 밖으로 내밀기", async () => {
  const { moveNote } = await import("../../apps/web/js/wallmove.js");
  assert.equal(moveNote(w3, 0, null, walls), "");
  assert.match(moveNote(w3, 1.5, { kind: "line" }, walls), /바깥쪽으로 1,500 mm · 나란한 벽과 겹쳐 하나로 합쳐요/);
  assert.match(moveNote(w3, -0.3, null, walls), /^안쪽으로 300 mm$/);
  assert.match(moveNote(walls[6], 0.5, null, walls), /집 밖으로 내미는 것은 실제로는 할 수 없어요/);
});
