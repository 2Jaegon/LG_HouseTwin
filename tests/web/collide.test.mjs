// 끄는 가구의 벽 처리 (apps/web/js/collide.js). 실행: node --test tests/web/
// 지예 (2026-12-08): 벽에 붙는 것은 그대로 두고, 가전과 마우스가 가리키는 곳이 많이 벌어지면 벽을 통과한다.
import test from "node:test";
import assert from "node:assert/strict";
import { PASS_WALL_M, bodiesFrom, moveThrough, sweep, wallLines } from "../../apps/web/js/collide.js";

const near = (a, b, eps = 0.02) => assert.ok(Math.abs(a - b) <= eps, `${a} ≠ ${b}`);
const wall = (wall_id, start, end) => ({ wall_id, start, end, thickness_m: 0.1 });
// 6 × 4 m 집을 x = 0 칸막이가 둘로 나눈다. 왼쪽 방 x -3..0, 오른쪽 방 x 0..3
const HOUSE = [
  wall("s", [-3, -2], [3, -2]), wall("e", [3, -2], [3, 2]), wall("n", [3, 2], [-3, 2]), wall("w", [-3, 2], [-3, -2]),
  wall("mid", [0, -2], [0, 2]),
];
// 0.6 × 0.6 장. yaw π/2 = 폭 축이 x
const box = (id, x, y, w = 0.6, d = 0.6, y1 = 0.85) => ({ id, xz: [x, y], yaw: Math.PI / 2, w, d, y0: 0, y1 });
/** 왼쪽 방 from에서 포인터 want 쪽으로 끌었을 때 실제로 서는 자리 */
const drag = (from, want, { objects = [], walls = HOUSE, openings = [], h = 0.85, to = want } = {}) => {
  const movers = [box("a", from[0], from[1], 0.6, 0.6, h)];
  const obstacles = [...bodiesFrom([], walls, [], [], { openings }), ...objects];
  const r = moveThrough(movers, [to[0] - from[0], to[1] - from[1]], [want[0] - from[0], want[1] - from[1]], obstacles, wallLines(walls));
  return { xz: [from[0] + r.delta[0], from[1] + r.delta[1]], hit: r.hit };
};

test("벽을 조금 넘게 끌면 그대로 벽에 붙어 선다", () => {
  const r = drag([-1, 0], [0.1, 0]); // 붙은 자리(-0.35)에서 45 cm
  near(r.xz[0], -0.35);
  assert.equal(r.hit, "mid");
});

test("포인터가 벽 너머로 정한 거리 넘게 벌어지면 건너편 벽에 붙은 자리로 넘어간다", () => {
  assert.equal(PASS_WALL_M, 0.5);
  const r = drag([-1, 0], [0.25, 0]); // 붙은 자리에서 60 cm. 포인터 자리에서는 아직 벽에 걸친다
  near(r.xz[0], 0.35);
  assert.equal(r.hit, null);
});

test("건너편이 비어 있으면 포인터가 가리키는 자리까지 간다", () => {
  near(drag([-1, 0], [1.5, 0.4]).xz[0], 1.5);
});

test("넘어간 뒤에 같은 곳을 가리키면 다시 되넘어가지 않는다", () => {
  const first = drag([-1, 0], [0.25, 0]);
  near(drag(first.xz, [0.25, 0]).xz[0], first.xz[0]);
});

test("벽 너머가 집 밖이면 벽에 붙은 채로 있는다", () => {
  const r = drag([-2, 0], [-4.5, 0]);
  near(r.xz[0], -2.65);
  assert.equal(r.hit, "w");
});

test("건너편 자리에 가구가 있으면 겹치지 않는 자리에 선다", () => {
  const r = drag([-1, 0], [1.2, 0], { objects: [box("sofa", 0.7, 0)] }); // 소파 x 0.4..1.0
  near(r.xz[0], 1.3);
});

test("벽이 없는 가구는 아무리 멀리 가리켜도 건너뛰지 않는다", () => {
  const r = drag([-2.5, 0], [-0.4, 0], { objects: [box("cab", -1.5, 0)] });
  near(r.xz[0], -2.1);
  assert.equal(r.hit, "cab");
});

test("벽 앞 가구에 먼저 막혀도 포인터가 벽 너머면 넘어간다", () => {
  near(drag([-2, 0], [1.5, 0], { objects: [box("cab", -0.9, 0)] }).xz[0], 1.5);
});

test("문 자리는 벽이 아니라서 문으로 끌고 지나간다", () => {
  const door = { opening_id: "d1", type: "door", wall_id: "mid", offset_m: 1.5, width_m: 1.0, height_m: 2.1, sill_m: 0 };
  const obstacles = bodiesFrom([], HOUSE, [], [], { openings: [door] });
  assert.equal(sweep([box("a", -1, 0)], [2, 0], obstacles).hit, null);
});

test("문보다 키가 큰 가구는 문 위 벽에 걸린다", () => {
  const door = { opening_id: "d1", type: "door", wall_id: "mid", offset_m: 1.5, width_m: 1.0, height_m: 2.1, sill_m: 0 };
  const obstacles = bodiesFrom([], HOUSE, [], [], { openings: [door] });
  assert.equal(sweep([box("a", -1, 0, 0.6, 0.6, 2.2)], [2, 0], obstacles).hit, "mid");
});

test("창턱이 있는 창 자리는 계속 벽이다", () => {
  const win = { opening_id: "win1", type: "window", wall_id: "mid", offset_m: 1.5, width_m: 1.0, height_m: 1.2, sill_m: 0.9 };
  const obstacles = bodiesFrom([], HOUSE, [], [], { openings: [win] });
  assert.equal(sweep([box("a", -1, 0, 0.6, 0.6, 1.8)], [2, 0], obstacles).hit, "mid");
});

test("바깥벽에 문이 있어도 그 너머는 집 밖이라 벽을 넘어가지 않는다", () => {
  const front = { opening_id: "d9", type: "door", wall_id: "w", offset_m: 0.1, width_m: 1.0, height_m: 2.1, sill_m: 0 };
  near(drag([-2, 0], [-4.5, 0], { openings: [front] }).xz[0], -2.65);
});

test("벽에 걸쳐 생긴 가전도 어느 쪽으로든 빼낼 수 있다", () => {
  near(drag([-0.1, 0], [1.5, 0]).xz[0], 1.5);   // 건너편으로
  near(drag([-0.1, 0], [-1.5, 0]).xz[0], -1.5); // 있던 방으로
  near(drag([0.1, 0], [-1.5, 0]).xz[0], -1.5);
});

// 벽에 건 것(TV·에어컨): 가리키는 벽 면이 곧 목표라, 그 자리가 비었을 때만 넘어간다 (벽에서 뜬 자리를 찾지 않는다)
const tv = (x) => ({ id: "tv", xz: [x, 0], yaw: 0, w: 1.2, d: 0.1, y0: 1.0, y1: 1.7 }); // yaw 0 = 깊이 축 x
const hang = (to, objects = []) => {
  const r = moveThrough([tv(-0.1)], [to + 0.1, 0], [to + 0.1, 0], [...bodiesFrom([], HOUSE, [], []), ...objects], wallLines(HOUSE), { search: false });
  return -0.1 + r.delta[0];
};

test("벽에 건 것은 가리키는 건너편 벽 자리로만 넘어간다", () => {
  near(hang(2.9), 2.9);
  near(hang(2.9, [{ ...tv(2.9), id: "ac" }]), -0.1);
});

test("식탁과 의자는 서로 막지 않는다 (서버 recommender/collide.tucks와 같다)", async () => {
  const { tucks } = await import("../../apps/web/js/collide.js");
  assert.equal(tucks("table", "chair"), true);
  assert.equal(tucks("chair", "table"), true);
  assert.equal(tucks("chair", "chair"), false);
  assert.equal(tucks("table", "storage"), false);
});
