// 발코니 확장: 고른 벽을 수직으로 끄는 계산 (apps/web/js/wallmove.js). 실행: node --test tests/web/
import test from "node:test";
import assert from "node:assert/strict";
import { outward, pullDistance, moveStops, snapMove, sashDistance, movedSeg, setOutline } from "../../apps/web/js/wallmove.js";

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

test("나란한 바깥벽(새시)은 가운데 줄에서만 멈춘다 (면에 붙으면 합치지 못하고 새시가 남았다)", () => {
  const s = moveStops(w3, walls);
  assert.deepEqual(s.map((x) => [Math.round(x.d * 1000), x.kind, x.wall_id]).sort((a, b) => a[0] - b[0]),
    [[-3000, "line", "w1"], [1500, "line", "w7"]]);
});

test("새시 줄에 이어진 덕트 벽(집 안 벽)도 면에서 멈추지 않는다 (서버가 새시 줄로 합쳐 미리보기와 달랐다)", () => {
  // 우리 집 주방: 새시 w7a(x 0~3.4)와 덕트 칸 벽 w7b(x 3.4~4, 너머에 덕트 바깥벽 w9)가 한 줄
  const duct = [...walls.filter((x) => x.wall_id !== "w7"), W("w7a", [0, 4.5], [3.4, 4.5]), W("w7b", [3.4, 4.5], [4, 4.5]),
    W("w9", [3.4, 5], [4, 5]), W("w10", [3.4, 4.5], [3.4, 5]), W("w11", [4, 4.5], [4, 5])];
  const s = moveStops(w3, duct).filter((x) => Math.abs(x.d) < 1.6); // 이 집은 가운데가 달라 바깥쪽 부호가 바뀔 수 있다
  assert.deepEqual(s.map((x) => [Math.round(Math.abs(x.d) * 1000), x.kind, x.wall_id]), [[1500, "line", "w7a"], [1500, "line", "w7b"]]);
});

test("집 안 나란한 벽은 맞닿는 면에서도 멈춘다", () => {
  const inner = [...walls, W("w8", [0, 1.5], [4, 1.5])];
  const s = moveStops(w3, inner).filter((x) => x.wall_id === "w8");
  assert.deepEqual(s.map((x) => [Math.round(x.d * 1000), x.kind]), [[-1500, "line"], [-1300, "face"]]);
});

test("멈출 곳 가까이(10 cm)면 붙고, 아니면 10 mm 단위", () => {
  assert.deepEqual(snapMove(w3, 1.46, walls), { d: 1.5, stop: { d: 1.5, kind: "line", wall_id: "w7" } });
  const free = snapMove(w3, 0.734, walls);
  assert.ok(near(free.d, 0.73) && free.stop === null);
  assert.ok(near(snapMove(w3, 0.734, walls, { free: true }).d, 0.734)); // Alt: 붙지 않고 1 mm
});

test("바깥벽(새시) 면 앞까지 끌면 새시 줄로 붙는다 (서버가 그 줄로 합치는 것과 같다)", () => {
  assert.deepEqual(snapMove(w3, 1.3, walls), { d: 1.5, stop: { d: 1.5, kind: "line", wall_id: "w7" } });
  assert.ok(near(snapMove(w3, 1.2, walls).d, 1.2)); // 면보다 10 cm 더 앞은 그대로 (좁은 발코니가 남는다)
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

test("옮기기 안내: 합치기·맞닿기", async () => {
  const { moveNote } = await import("../../apps/web/js/wallmove.js");
  assert.equal(moveNote(w3, 0, null, walls), "");
  assert.match(moveNote(w3, 1.5, { kind: "line" }, walls), /바깥쪽으로 1,500 mm · 나란한 벽과 겹쳐 하나로 합쳐요/);
  assert.match(moveNote(w3, -0.3, null, walls), /^안쪽으로 300 mm$/);
  assert.match(moveNote(w3, 1.5, { kind: "line", wall_id: "w7" }, walls), /이 벽의 문·창은 그 벽으로 옮겨 가요/); // 지예 12-16: 문도 사라지지 않는다
});

test("옮길 수 있는 범위: 닿은 옆 벽의 다른 끝까지 (안쪽 거실 깊이, 바깥쪽 발코니 깊이)", async () => {
  const { moveRange } = await import("../../apps/web/js/wallmove.js");
  // 옆 벽이 0이 되는 곳과 나란한 벽 줄이 같으면 그 벽(합치기)으로 본다
  // 새시(w7) 줄에서 합치고 멈춘다 (지예 12-16: 원래 바깥 벽 너머로 가지 않게. 새시째 밖으로 미는 것은 뺐다)
  assert.deepEqual(moveRange(w3, walls), { min: -3, max: 1.5, minBy: "w1", maxBy: "w7" });
  // 새시는 집 테두리 위라 바깥으로 0, 안쪽은 발코니 깊이(옆 벽 w5가 0이 되는 곳)까지. w3은 집 안 벽이라 막지 않는다
  setOutline([[0, 0], [4, 0], [4, 4.5], [0, 4.5]]);
  assert.deepEqual(moveRange(walls[6], walls), { min: -1.5, max: 0, minBy: "w5", maxBy: null });
  setOutline(null);
});

test("처음 테두리: 안으로 들인 바깥벽은 처음 자리까지만 다시 나간다", async () => {
  const { moveRange, setOutline, outlineReach } = await import("../../apps/web/js/wallmove.js");
  const ring = [[0, 0], [4, 0], [4, 4.5], [0, 4.5]];
  const sash = W("w7", [0, 4], [4, 4]); // 0.5 m 안으로 들인 새시
  assert.equal(Math.round(outlineReach(ring, sash, [0, 1]) * 1000), 500);
  assert.equal(outlineReach(ring, W("w7", [0, 4.5], [4, 4.5]), [0, 1]), 0);
  setOutline(ring);
  const moved = [...walls.slice(0, 4), W("w5", [0, 3], [0, 4]), W("w6", [4, 3], [4, 4]), sash];
  assert.equal(moveRange(sash, moved).max, 0.5);
  setOutline(null);
});

test("비스듬한 옆 벽: 끝을 넘기 1 mm 전에서 멈춘다 (mm 단위, 덜 옮기는 쪽으로)", async () => {
  const { moveRange } = await import("../../apps/web/js/wallmove.js");
  const tilt = [W("a", [0, 0], [4, 0]), W("b", [4, 0], [5, 3]), W("c", [5, 3], [0, 5]), W("d", [0, 5], [0, 0])];
  const r = moveRange(tilt[0], tilt);
  // b: 움직이는 끝 (4,0), 다른 끝 (5,3). v=(1,3), n=(0,-1) → c=-3, |v|²/c = -10/3
  assert.equal(r.min, -3.332); // -3.333에서 1 mm 덜
  assert.equal(r.minBy, "b");
});

test("옮긴 벽과 따라 늘고 주는 옆 벽 자리 (3D 미리 보기)", async () => {
  const { movedWalls } = await import("../../apps/web/js/wallmove.js");
  const got = movedWalls(w3, 1, walls).map((x) => [x.wall_id, x.start, x.end, !!x.gone]);
  assert.deepEqual(got.sort(), [["w2", [4, 0], [4, 4], false], ["w3", [4, 4], [0, 4], false], ["w4", [0, 4], [0, 0], false],
    ["w5", [0, 4], [0, 4.5], false], ["w6", [4, 4], [4, 4.5], false]].sort());
  assert.ok(movedWalls(w3, 1.5, walls).find((x) => x.wall_id === "w5").gone); // 0이 된 옆 벽은 없어진다
});

test("범위 끝에서 멈추면 안내에 그만큼이 끝이라고 쓴다", async () => {
  const { moveNote } = await import("../../apps/web/js/wallmove.js");
  assert.match(moveNote(w3, -3, { kind: "limit" }, walls), /안쪽으로 3,000 mm · 여기가 끝이에요 \(더 옮기면 옆 벽 끝을 넘어가요\)/);
});

// 창·문을 벽 따라 옮기기 (서버 worker/tidy.resize_opening offset_m과 같은 규칙)
const box6 = [W("w1", [0, 0], [6, 0]), W("w2", [6, 0], [6, 4]), W("w3", [6, 4], [0, 4]), W("w4", [0, 4], [0, 0])];
const O = (opening_id, offset_m, width_m) => ({ opening_id, wall_id: "w1", offset_m, width_m });

test("창·문 옮길 자리: 벽 끝(닿은 벽 면 + 5 cm)과 옆 창에서 멈추고, 빈 칸이면 건너간다", async () => {
  const { slideOpening } = await import("../../apps/web/js/wallmove.js");
  const ops = [O("win1", 0.3, 1.2), O("win2", 2.2, 1.2)];
  assert.equal(slideOpening(ops[0], 0.8, box6, ops), 0.8);
  assert.equal(slideOpening(ops[0], -1, box6, ops), 0.15);           // 모서리 벽 두께 반 0.1 + 틈 0.05
  assert.equal(slideOpening(ops[0], 1.0, box6, ops), 0.95);          // win2 앞 5 cm에서 멈춤 (2.2 - 0.05 - 1.2)
  assert.equal(slideOpening(ops[0], 3.6, box6, ops), 3.6);           // win2 너머 빈 칸으로
  assert.equal(slideOpening(ops[0], 9, box6, ops), 4.65);  // 반대쪽 끝 (6 - 0.15 - 1.2)
});

// 창·문 모드: 고른 창·문이 마우스가 가리키는 벽 자리를 따라온다 (가전·가구 배치처럼)
test("새 창·문 자리: 시선이 벽과 만나는 곳을 가운데로, 벽 끝·옆 창은 비켜서", async () => {
  const { newOpeningAt } = await import("../../apps/web/js/wallmove.js");
  const ops = [O("win1", 0.3, 1.2)];
  const look = (x) => [[x, 1.2, 2], [0, 0, -1]]; // 방 안(z 2)에서 w1(z 0)을 똑바로 본다
  assert.equal(newOpeningAt(box6[0], ...look(3), 0.9, box6, ops), 2.55);   // 3 - 0.9/2
  assert.equal(newOpeningAt(box6[0], ...look(5.9), 0.9, box6, ops), 4.95); // 끝 벽 앞 (6 - 0.15 - 0.9)
  assert.equal(newOpeningAt(box6[0], ...look(1), 0.9, box6, ops), 1.55);   // win1 뒤 5 cm (0.3 + 1.2 + 0.05)
  assert.equal(newOpeningAt(box6[0], [3, 1.2, 2], [1, 0, 0], 0.9, box6, ops), null); // 벽과 나란히 보면 없음
  assert.equal(newOpeningAt(box6[0], ...look(3), 6.5, box6, ops), null);    // 벽보다 넓으면 없음
});

// 지예 12-22: 지운 창 자리에 다른 창이 안 놓였다. 지운 창(hidden_openings)은 벽으로 메운 자리라 빈 칸으로 본다
test("지운 창·문 자리는 비어 있다: 새 창이 그 자리 그대로 들어가고 옆 창도 그리로 옮겨진다", async () => {
  const { newOpeningAt, slideOpening, shownOpenings } = await import("../../apps/web/js/wallmove.js");
  const all = [O("win1", 0.3, 4), O("win2", 4.5, 1.2)], ops = shownOpenings(all, ["win1"]);
  assert.deepEqual(ops.map((o) => o.opening_id), ["win2"]);
  assert.deepEqual(shownOpenings(all, undefined), all);
  const look = (x) => [[x, 1.2, 2], [0, 0, -1]];
  assert.equal(newOpeningAt(box6[0], ...look(2), 1.2, box6, all), null); // 지운 창을 그대로 두면 들어갈 칸이 없다 (버그)
  assert.equal(newOpeningAt(box6[0], ...look(2), 1.2, box6, ops), 1.4);
  assert.equal(slideOpening(all[1], 1, box6, ops), 1);
});

// 지예: 발코니 안쪽 벽을 바깥으로 끌면 사라졌다. 양 끝이 같은 줄의 벽에 이어진 벽은 따라 늘 옆 벽이 없어
// 범위가 6 m였고, 새시를 지나 집 밖으로 나가 보이지 않았다. 나란히 겹친 벽(새시)의 줄까지만 옮긴다.
const jog = [W("w1", [0, 0], [6, 0]), W("w2", [6, 0], [6, 3]), W("w3a", [6, 3], [4, 3]), W("w3b", [4, 3], [2, 3]), W("w3c", [2, 3], [0, 3]),
  W("w4", [0, 3], [0, 0]), W("w5", [0, 3], [0, 4.5]), W("w6", [6, 3], [6, 4.5]), W("w7", [0, 4.5], [6, 4.5])];

test("옮길 수 있는 범위: 새시 줄에서 멈춘다 (새시가 벽을 다 덮으면 합친다)", async () => {
  const { moveRange } = await import("../../apps/web/js/wallmove.js");
  assert.deepEqual(moveRange(jog[3], jog), { min: -3, max: 1.5, minBy: "w1", maxBy: "w7" });
  const half = [W("w1", [0, 0], [4, 0]), W("w2", [4, 0], [4, 3]), W("w3", [4, 3], [0, 3]), W("w4", [0, 3], [0, 0]), W("w7", [2, 4.5], [4, 4.5])];
  assert.deepEqual(moveRange(half[2], half), { min: -3, max: 1.5, minBy: "w1", maxBy: "w7" }); // 반만 덮으면 합칠 수 없어 그 줄에서 멈춘다
});

test("나란한 벽 줄에 붙으면 안내는 '하나로 합쳐요'", async () => {
  const { snapMove, moveNote } = await import("../../apps/web/js/wallmove.js");
  const r = snapMove(jog[3], 1.46, jog);
  assert.equal(r.d, 1.5);
  assert.equal(r.stop.kind, "line");
  assert.match(moveNote(jog[3], r.d, r.stop, jog), /하나로 합쳐요/);
  assert.doesNotMatch(moveNote(jog[3], 1.2, null, jog), /새시째/);
});

test("몇 cm 어긋나 겹친 스캔 벽은 '지나갈 수 없는 벽'이 아니다", async () => {
  const { moveRange } = await import("../../apps/web/js/wallmove.js");
  const dup = [...jog, W("s", [-0.03, -0.5], [-0.03, 3.5])];
  const r = moveRange(dup[dup.length - 1], dup);
  assert.notEqual(r.minBy, "w4"); assert.notEqual(r.maxBy, "w4");
  assert.ok(r.min < -1);
});

// 지예: 벽 확장할 때 고른 벽을 두고 원하는 벽을 누르면 그 벽에 맞춰 옮긴다
test("다른 벽에 맞추기: 나란히 겹친 벽(새시)을 누르면 그 줄까지 옮겨 합친다", async () => {
  const { alignMove } = await import("../../apps/web/js/wallmove.js");
  assert.deepEqual(alignMove(w3, walls[6], walls), { d: 1.5, stop: { d: 1.5, kind: "line", wall_id: "w7" } });
});

test("다른 벽에 맞추기: 길이가 안 겹치는 나란한 벽은 줄만 맞춘다", async () => {
  const { alignMove, moveNote } = await import("../../apps/web/js/wallmove.js");
  const far = W("w9", [6, 3.6], [8, 3.6]); // 옆집 쪽에 떨어진 나란한 벽
  const r = alignMove(w3, far, [...walls, far]);
  assert.deepEqual(r, { d: 0.6, stop: { d: 0.6, kind: "align", wall_id: "w9" } });
  assert.match(moveNote(w3, r.d, r.stop, [...walls, far]), /줄을 맞춰요/);
});

test("다른 벽에 맞추기: 나란하지 않은 벽이나 자기 자신은 null (그 벽을 고른다)", async () => {
  const { alignMove } = await import("../../apps/web/js/wallmove.js");
  assert.equal(alignMove(w3, walls[1], walls), null);
  assert.equal(alignMove(w3, w3, walls), null);
});

test("다른 벽에 맞추기: 옮길 수 있는 범위를 넘으면 끝에서 멈춘다", async () => {
  const { alignMove } = await import("../../apps/web/js/wallmove.js");
  const far = W("w9", [4.5, 5], [5, 5]); // 반쯤 걸친 새시(w0, 합칠 수 없음) 너머: 그 줄에서 멈춘다
  const half = [...walls.slice(0, 4), W("w0", [2, 4.5], [4, 4.5])];
  assert.deepEqual(alignMove(w3, far, [...half, far]), { d: 1.5, stop: { d: 1.5, kind: "line", wall_id: "w0" } });
});

// 지예: 벽 확장 때 일정 거리 이상 안 끌렸다. 바로 옆 나란한 벽(집 안 벽)에서 멈췄기 때문.
// 집 안 벽은 지나가고(가까우면 붙기만), 그 너머가 집 밖인 벽(새시·바깥벽)에서만 멈춘다.
// 8 × 6 m 집, 가운데 칸막이 p(y 4), 그 안쪽에 짧은 벽 q(y 2)
const inner = [W("w1", [0, 0], [8, 0]), W("w2", [8, 0], [8, 6]), W("w3", [8, 6], [0, 6]), W("w4", [0, 6], [0, 0]),
  W("p", [0, 4], [8, 4]), W("q", [2, 2], [6, 2])];

test("옮길 수 있는 범위: 집 안의 나란한 벽은 지나가고 안쪽은 바깥벽 줄에서 멈춘다", async () => {
  const { moveRange } = await import("../../apps/web/js/wallmove.js");
  // 안쪽은 q를 지나 바깥벽 w1 줄까지, 바깥쪽은 바깥벽 w3 줄에서 합치고 멈춘다
  assert.deepEqual(moveRange(inner[4], inner), { min: -4, max: 2, minBy: "w1", maxBy: "w3" });
});

test("다른 벽에 맞추기: 사이에 다른 나란한 벽이 있어도 누른 벽 줄까지 간다", async () => {
  const { alignMove } = await import("../../apps/web/js/wallmove.js");
  assert.deepEqual(alignMove(inner[4], inner[0], inner), { d: -4, stop: { d: -4, kind: "line", wall_id: "w1" } });
});

test("집 안 벽 줄 가까이 끌면 여전히 붙는다", () => {
  assert.deepEqual(snapMove(inner[4], -1.95, inner).stop?.wall_id, "q");
});

// 지예: 옮길 벽을 고른 뒤 어디로 옮길지 누르면 그리로. 바닥을 누르면 벽 고치기가 닫혀 아무 일도 없는 것처럼 보였다
test("옮길 자리: 나란한 벽을 가리키면 그 줄, 바닥을 가리키면 그 자리 (가까운 줄엔 붙는다)", async () => {
  const { moveTarget } = await import("../../apps/web/js/wallmove.js");
  assert.deepEqual(moveTarget(inner[4], { wall: inner[0] }, inner), { act: "move", d: -4, stop: { d: -4, kind: "line", wall_id: "w1" } });
  assert.deepEqual(moveTarget(inner[4], { point: [3, 1] }, inner), { act: "move", d: -3, stop: null });
  assert.equal(moveTarget(inner[4], { point: [3, 2.04] }, inner).stop.wall_id, "q"); // q 줄 가까이면 붙는다
});

test("옮길 자리: 나란하지 않은 벽은 그 벽을 고르고, 고른 벽 자신은 아무것도 아니다 (끌기 손잡이)", async () => {
  const { moveTarget } = await import("../../apps/web/js/wallmove.js");
  assert.deepEqual(moveTarget(inner[4], { wall: inner[1] }, inner), { act: "pick", wall_id: "w2" });
  assert.equal(moveTarget(inner[4], { wall: inner[4] }, inner), null);
  assert.equal(moveTarget(inner[4], { point: [3, 4.002] }, inner), null); // 제자리
});

// 벽 길이: 양 끝에 붙은 벽을 옮겨 늘이고 줄인다 (지예: 벽 길이도 양 옆으로)
test("벽 길이 양 끝: 끝마다 붙은 수직 벽, 그 벽을 옮길 수 있는 만큼이 끝이 갈 수 있는 범위 (mm, 벽 시작에서)", async () => {
  const { lengthEnds, lengthMove, moveRange } = await import("../../apps/web/js/wallmove.js");
  const w1 = walls[0], e = lengthEnds(w1, walls, []);
  assert.equal(e.a.wall_id, "w4"); assert.equal(e.a.s, -1);
  assert.equal(e.b.wall_id, "w2"); assert.equal(e.b.s, 1);
  const r4 = moveRange(walls[3], walls);
  assert.equal(e.a.lo, Math.round(-r4.max * 1000));
  assert.equal(e.a.hi, 4000 - 300); // 300 mm는 남긴다
  assert.deepEqual(lengthMove(w1, e.a, -500), { wall_id: "w4", d: 0.5 }); // 시작 끝을 0.5 m 늘리면 w4가 바깥으로 0.5 m
  assert.deepEqual(lengthMove(w1, e.b, 3600), { wall_id: "w2", d: -0.4 });
});

test("벽 길이: 끝이 문·창을 지나 줄지 않는다, 한 끝에 수직 벽이 둘이면 그 끝은 못 움직인다", async () => {
  const { lengthEnds } = await import("../../apps/web/js/wallmove.js");
  const e = lengthEnds(walls[0], walls, [{ opening_id: "o", wall_id: "w1", offset_m: 1, width_m: 1 }]);
  assert.equal(e.a.hi, 950); assert.equal(e.b.lo, 2050);
  assert.equal(lengthEnds(w3, walls, []).a, null); // w3 끝 (4,3)에는 w2와 w6이 같이 붙어 있다
});

test("다 덮지 않는 새시 줄에서 멈추면 겹친 자리만 이 벽 하나로 합친다고 한다 (서버 move_wall absorbed. 지예 12-14: 이전 벽이 남았다)", async () => {
  const { moveNote } = await import("../../apps/web/js/wallmove.js");
  const half = [W("w1", [0, 0], [4, 0]), W("w2", [4, 0], [4, 3]), W("w3", [4, 3], [0, 3]), W("w4", [0, 3], [0, 0]), W("w7", [2, 4.5], [4, 4.5])];
  const note = moveNote(half[2], 1.5, { d: 1.5, kind: "line", wall_id: "w7" }, half);
  assert.match(note, /겹치는 자리는 이 벽 하나로 합쳐요/);
  assert.match(note, /그 벽의 문·창은 이 벽으로/);
  assert.match(moveNote(w3, 1.5, { d: 1.5, kind: "line", wall_id: "w7" }, walls), /하나로 합쳐요/); // 다 덮으면 그대로
});

test("도면 테두리 밖으로 한 점도: 점 사이로 들어온 홈·끝에서 꺾인 테두리·통째로 밖인 벽", async () => {
  const { outlineReach } = await import("../../apps/web/js/wallmove.js");
  const notch = [[0, 0], [4, 0], [4, 4.5], [2.05, 4.5], [2.05, 3.6], [1.95, 3.6], [1.95, 4.5], [0, 4.5]];
  const corner = [[0, 0], [4, 0], [4, 3.6], [3.9, 3.6], [3.9, 4.5], [0, 4.5]];
  const w3 = W("w3", [4, 3], [0, 3]);
  assert.equal(Math.round(outlineReach(notch, w3, [0, 1]) * 1000), 600);
  assert.equal(Math.round(outlineReach(corner, w3, [0, 1]) * 1000), 600);
  const small = [[0, 0], [4, 0], [4, 3.5], [0, 3.5]], sash = W("w7", [0, 4.5], [4, 4.5]);
  assert.equal(outlineReach(small, sash, [0, 1]), 0);                       // 예전에 밖으로 민 새시는 더 못 나가고
  assert.equal(Math.round(outlineReach(small, sash, [0, -1]) * 1000), 4500); // 안으로는 돌아온다
});

test("확장하다 바깥 벽에 온 문을 없앴으면 안내에 적는다 (지예 12-17)", async () => {
  const { mergedText } = await import("../../apps/web/js/wallmove.js");
  assert.equal(mergedText({ merged: true, dropped_doors: [] }), "벽을 나란한 벽까지 밀어 하나로 합쳤어요 (발코니 확장). 그 벽의 문·창은 새시로 옮겼어요.");
  assert.match(mergedText({ merged: true, dropped_doors: ["d1", "d2"] }), /그 벽의 창은 새시로 옮겼어요\. 바깥 벽이 된 자리의 문 2개는 없앴어요/);
  assert.match(mergedText({ dropped_doors: ["d1"] }), /문 1개는 없앴어요/);
  assert.equal(mergedText({}), null);
});
