// 1인칭 둘러보기 순수 로직 (apps/web/js/walk.js). 실행: node --test tests/web/
// 좌표: 평면 (x, y) = 3D (x, z). 카메라 yaw 0 = -z(평면 -y)를 본다 (three.js 기본).
import test from "node:test";
import assert from "node:assert/strict";
import { EYE_H, RADIUS, buildWorld, moveVector, step, isBlocked, spawnPoint } from "../../apps/web/js/walk.js";

const near = (a, b, eps = 1e-6) => Math.abs(a - b) <= eps;

// 4 m × 3 m 방: 벽 두께 0.1, 가운데 (2, 1.5)
const ROOM = {
  walls: [
    { wall_id: "w1", start: [0, 0], end: [4, 0], thickness_m: 0.1 },
    { wall_id: "w2", start: [4, 0], end: [4, 3], thickness_m: 0.1 },
    { wall_id: "w3", start: [4, 3], end: [0, 3], thickness_m: 0.1 },
    { wall_id: "w4", start: [0, 3], end: [0, 0], thickness_m: 0.1 },
  ],
  objects: [
    { object_id: "o1", category: "table", position: [3, 0.37, 2], bbox_m: { w: 1.0, h: 0.74, d: 0.5 }, yaw_rad: 0 },
    { object_id: "o2", category: "chair", position: [1, 0.4, 2.5], bbox_m: { w: 0.5, h: 0.8, d: 0.5 }, yaw_rad: 0 },
  ],
};

test("눈높이는 1.6 m, 몸 반지름은 사람 어깨 정도", () => {
  assert.equal(EYE_H, 1.6);
  assert.ok(RADIUS >= 0.2 && RADIUS <= 0.35);
});

test("W는 보는 쪽으로, D는 오른쪽으로, 대각선은 빨라지지 않는다", () => {
  const [fx, fz] = moveVector(0, { f: true }, 1.4, 1);
  assert.ok(near(fx, 0) && near(fz, -1.4));
  const [rx, rz] = moveVector(0, { r: true }, 1.4, 1);
  assert.ok(near(rx, 1.4) && near(rz, 0));
  const [tx, tz] = moveVector(Math.PI / 2, { f: true }, 1, 1); // 왼쪽으로 90° 돌면 -x를 본다
  assert.ok(near(tx, -1) && near(tz, 0));
  const [dx, dz] = moveVector(0, { f: true, r: true }, 1, 1);
  assert.ok(near(Math.hypot(dx, dz), 1));
  assert.deepEqual(moveVector(0, { f: true, b: true }, 1, 1).map((v) => Math.abs(v)), [0, 0]);
});

test("벽 가까이는 못 간다 (벽 두께 반 + 몸 반지름)", () => {
  const w = buildWorld(ROOM, [], []);
  assert.equal(isBlocked([2, 0.1], w), true);
  assert.equal(isBlocked([2, 0.05 + RADIUS + 0.02], w), false);
  assert.equal(isBlocked([2, 1.5], w), false);
});

test("벽으로 비스듬히 걸으면 벽을 따라 미끄러진다", () => {
  const w = buildWorld(ROOM, [], []);
  const p = step([2, 0.5], [0.3, -0.6], w); // 아래(벽 쪽)·오른쪽으로
  assert.ok(p[1] >= 0.05 + RADIUS - 1e-6, "벽을 넘지 않음");
  assert.ok(p[0] > 2.2, "벽을 따라 옆으로는 움직임");
});

test("한 번에 크게 움직여도 벽을 뚫고 방 밖으로 나가지 않는다", () => {
  const w = buildWorld(ROOM, [], []);
  const p = step([2, 1.5], [0, -10], w);
  assert.ok(p[1] > 0 && p[1] < 3);
  const q = step([2, 1.5], [10, 0], w);
  assert.ok(q[0] < 4);
});

test("스캔 가구와 부딪힌다 (돌아간 가구도)", () => {
  const w = buildWorld(ROOM, [], []);
  assert.equal(isBlocked([3, 2], w), true); // 테이블 가운데
  assert.equal(isBlocked([3.5 + RADIUS - 0.05, 2], w), true); // 테이블 끝 + 반지름 안
  assert.equal(isBlocked([3, 2 - 0.25 - RADIUS - 0.05], w), false); // 테이블 앞
  const turned = buildWorld({ ...ROOM, objects: [{ ...ROOM.objects[0], yaw_rad: Math.PI / 2 }] }, [], []);
  assert.equal(isBlocked([3, 2 - 0.4], turned), true); // 90° 돌아 깊이 방향으로 길어짐
  assert.equal(isBlocked([3 + 0.25 + RADIUS + 0.05, 2], turned), false); // 이제 x 쪽은 반깊이 0.25만
});

test("치운 가구는 안 막는다", () => {
  const w = buildWorld(ROOM, [], ["o1"]);
  assert.equal(isBlocked([3, 2], w), false);
});

test("놓은 제품과 부딪힌다 (제품 yaw는 벽 안쪽 법선: 상자는 yaw-90°)", () => {
  // 폭 2 m·깊이 0.6 m 냉장고, yaw 90°(+y를 봄) → 상자 회전 0 → 폭이 x 방향
  const pl = [{ placement_id: "p1", center_xz: [2, 0.5], size_m: [2.0, 1.8, 0.6], yaw_rad: Math.PI / 2 }];
  const w = buildWorld({ ...ROOM, objects: [] }, pl, []);
  assert.equal(isBlocked([2.9, 0.5], w), true);
  assert.equal(isBlocked([2, 0.5 + 0.3 + RADIUS + 0.05], w), false);
});

test("시작 자리는 방 안의 빈 곳", () => {
  const w = buildWorld(ROOM, [], []);
  const s = spawnPoint(w);
  assert.equal(isBlocked(s, w), false);
  assert.ok(s[0] > 0 && s[0] < 4 && s[1] > 0 && s[1] < 3);
  const crowded = buildWorld({ ...ROOM, objects: [{ object_id: "big", category: "table", position: [2, 0.4, 1.5], bbox_m: { w: 1.5, h: 0.8, d: 1.2 }, yaw_rad: 0 }] }, [], []);
  assert.equal(isBlocked(spawnPoint(crowded), crowded), false); // 가운데가 막혀 있으면 옆 빈 곳
});

test("시작 자리는 가구·제품 코앞이 아니라 둘레가 트인 곳 (첫 화면이 냉장고 옆면으로 가득 차지 않게)", () => {
  // 가운데 바로 옆에 키 큰 제품이 있다: 가운데는 비어 있지만 25 cm 앞이 제품
  const fridge = { placement_id: "p1", center_xz: [2.75, 1.5], yaw_rad: 0, size_m: [0.9, 1.8, 0.7] };
  const w = buildWorld({ ...ROOM, objects: [] }, [fridge], []);
  const s = spawnPoint(w);
  assert.equal(isBlocked(s, w), false);
  assert.equal(isBlocked(s, w, 0.6), false, `제품·벽에서 0.6 m 안: ${s}`);
});

test("둘러보기: 화면을 끝에서 끝까지 끌어도 시야각의 절반도 안 돈다 (휙 돌지 않는다)", async () => {
  const { lookRadPerPx, LOOK_RATIO } = await import("../../apps/web/js/walk.js");
  assert.ok(Math.abs(lookRadPerPx(60, 600) * 600 - LOOK_RATIO * Math.PI / 3) < 1e-9);
  assert.ok(LOOK_RATIO < 0.5);
  assert.ok(lookRadPerPx(70, 420) < 0.0016, "마우스를 잠그던 예전(픽셀당 0.0016)보다 천천히");
  assert.ok(Number.isFinite(lookRadPerPx(60, 0)));
});

// ---- 방 사이로 넘어가기: 두 방 (왼쪽 0~3, 오른쪽 3~6) 가운데 칸막이 벽 w5에 문 d1 (y 1.0~1.9) ----
const TWO = {
  walls: [
    { wall_id: "w1", start: [0, 0], end: [6, 0], thickness_m: 0.2 },
    { wall_id: "w2", start: [6, 0], end: [6, 3], thickness_m: 0.2 },
    { wall_id: "w3", start: [6, 3], end: [0, 3], thickness_m: 0.2 },
    { wall_id: "w4", start: [0, 3], end: [0, 0], thickness_m: 0.2 },
    { wall_id: "w5", start: [3, 0], end: [3, 3], thickness_m: 0.1 },
  ],
  openings: [{ opening_id: "d1", type: "door", wall_id: "w5", offset_m: 1.0, width_m: 0.9, height_m: 2.1, sill_m: 0 }],
  objects: [],
};
const walkTo = (p, goal, w, secs = 8) => {
  for (let i = 0; i < secs * 60; i++) {
    const dx = goal[0] - p[0], dz = goal[1] - p[1], n = Math.hypot(dx, dz);
    if (n < 0.05) break;
    p = step(p, [(dx / n) * WALK_DT, (dz / n) * WALK_DT], w);
  }
  return p;
};
const WALK_DT = 1.4 / 60;
const inRight = (p) => p[0] > 3.3;

test("문이 있는 칸막이 벽은 문 자리로 지나간다", () => {
  const w = buildWorld(TWO, [], []);
  assert.equal(isBlocked([3, 1.45], w), false, "문 가운데에 설 수 있다");
  assert.equal(isBlocked([3, 0.5], w), true, "문 없는 곳은 벽");
  const p = walkTo([1.5, 1.45], [4.5, 1.45], w);
  assert.ok(inRight(p), `오른쪽 방으로 넘어감: ${p}`);
});

test("문 쪽으로 비스듬히 걸어도 문틀에 걸려 멈추지 않는다", () => {
  const w = buildWorld(TWO, [], []);
  // 문보다 아래쪽에서 출발해 오른쪽 방 위쪽을 향해 간다: 문틀 모서리에 먼저 닿는다
  let p = walkTo([2.5, 0.75], [3.6, 1.45], w, 3);
  p = walkTo(p, [4.5, 1.45], w, 3);
  assert.ok(inRight(p), `문틀을 따라 미끄러져 들어감: ${p}`);
});

test("좁은 문(70 cm)도 지나간다", () => {
  const narrow = { ...TWO, openings: [{ ...TWO.openings[0], width_m: 0.7 }] };
  const w = buildWorld(narrow, [], []);
  const p = walkTo([1.5, 1.35], [4.5, 1.35], w);
  assert.ok(inRight(p), `${p}`);
});

test("벽 끝 문짝 없이 뚫린 곳(opening)과 바닥까지 내려온 유리문도 지나간다", () => {
  const open = { ...TWO, openings: [{ ...TWO.openings[0], type: "opening" }] };
  assert.ok(inRight(walkTo([1.5, 1.45], [4.5, 1.45], buildWorld(open, [], []))));
  const glass = { ...TWO, openings: [{ ...TWO.openings[0], type: "window", sill_m: 0, height_m: 2.1 }] };
  assert.ok(inRight(walkTo([1.5, 1.45], [4.5, 1.45], buildWorld(glass, [], []))));
  const win = { ...TWO, openings: [{ ...TWO.openings[0], type: "window", sill_m: 0.9, height_m: 1.2 }] };
  assert.equal(inRight(walkTo([1.5, 1.45], [4.5, 1.45], buildWorld(win, [], []))), false, "허리 높이 창은 못 넘는다");
});

test("없앤 문은 벽, 없앤 벽은 지나간다, 옮긴 스캔 가구는 옮긴 자리에서 부딪힌다", () => {
  const shut = buildWorld(TWO, [], [], { hidden_openings: ["d1"] });
  assert.equal(isBlocked([3, 1.45], shut), true);
  const gone = buildWorld(TWO, [], [], { hidden_walls: ["w5"], hidden_openings: ["d1"] });
  assert.equal(isBlocked([3, 0.5], gone), false);
  const room = { ...ROOM, objects: [ROOM.objects[0]] };
  const moved = buildWorld(room, [], [], { object_poses: { o1: { center_xz: [1, 1], yaw_rad: 0 } } });
  assert.equal(isBlocked([3, 2], moved), false, "원래 자리는 비었다");
  assert.equal(isBlocked([1, 1], moved), true, "옮긴 자리에서 막힌다");
});

test("꾸미기로 단 문(decor:door)은 그 벽에 길을 낸다, 문짝 상자로 막지 않는다", () => {
  const noDoor = { ...TWO, openings: [] };
  const pl = [{ placement_id: "p9", sku: "decor:door", center_xz: [3, 1.45], size_m: [0.9, 2.1, 0.05], yaw_rad: 0 }];
  const w = buildWorld(noDoor, pl, []);
  assert.equal(isBlocked([3, 1.45], w), false);
  assert.ok(inRight(walkTo([1.5, 1.45], [4.5, 1.45], w)));
  assert.equal(isBlocked([3, 0.5], w), true, "문 옆 벽은 그대로");
});

test("방이 여러 개라 벽이 한 줄로 안 이어져도 집 밖으로는 못 나간다", () => {
  const w = buildWorld(TWO, [], []);
  assert.equal(isBlocked([-0.5, 1.5], w), true);
  assert.equal(isBlocked([7, 1.5], w), true);
});

test("열린 문짝: 평면도처럼 문 시작 쪽 경첩에서 집 가운데 쪽으로 90° 열린 자리, 그 문짝에도 부딪힌다", async () => {
  const { doorLeaves } = await import("../../apps/web/js/walk.js");
  const [leaf] = doorLeaves(TWO);
  assert.equal(leaf.id, "d1");
  assert.deepEqual(leaf.hinge, [3, 1]);
  assert.ok(Math.abs(Math.abs(leaf.tip[0] - 3) - 0.9) < 1e-9 && Math.abs(leaf.tip[1] - 1) < 1e-9, `${leaf.tip}`);
  const w = buildWorld(TWO, [], []);
  const side = Math.sign(leaf.tip[0] - 3);
  assert.equal(isBlocked([3 + side * 0.5, 1.05], w), true, "문짝 바로 옆");
  assert.equal(isBlocked([3 + side * 0.5, 1.45], w), false, "문 가운데 줄은 비었다");
  assert.equal(doorLeaves(TWO, ["d1"]).length, 0, "없앤 문은 문짝도 없다");
  const open = { ...TWO, openings: [{ ...TWO.openings[0], type: "opening" }] };
  assert.equal(doorLeaves(open).length, 0, "문짝 없이 뚫린 곳");
});

test("도면에서 읽은 문짝은 그린 경첩 끝과 열리는 쪽 그대로 (평면도·3D와 같은 자리)", async () => {
  const { doorLeaves } = await import("../../apps/web/js/walk.js");
  // w5는 (3,0)→(3,3): 왼쪽 = x−. 경첩 end = (3, 1.9), 오른쪽(x+)으로
  const drawn = { ...TWO, openings: [{ ...TWO.openings[0], hinge: "end", swing: "right" }] };
  const [leaf] = doorLeaves(drawn);
  assert.deepEqual(leaf.hinge.map((v) => +v.toFixed(3)), [3, 1.9]);
  assert.deepEqual(leaf.tip.map((v) => +v.toFixed(3)), [3.9, 1.9]);
});

test("양개문(경첩 양쪽)은 반 폭 문짝 두 장, 양 끝 경첩에서 같은 쪽으로", async () => {
  const { doorLeaves } = await import("../../apps/web/js/walk.js");
  const both = { ...TWO, openings: [{ ...TWO.openings[0], width_m: 1.6, hinge: "both", swing: "left" }] };
  const leaves = doorLeaves(both).map((l) => ({ hinge: l.hinge.map((v) => +v.toFixed(3)), tip: l.tip.map((v) => +v.toFixed(3)), width: l.width }));
  assert.deepEqual(leaves, [{ hinge: [3, 1], tip: [2.2, 1], width: 0.8 }, { hinge: [3, 2.6], tip: [2.2, 2.6], width: 0.8 }]);
});

// 2026-12-07 운영: 경첩이 양쪽(hinge both)인데 열리는 쪽(swing)을 모르는 문(스캔 양개문 d2·d3)이
// 평면도에는 두 짝, 3D에는 넓은 한 짝으로 보였다. 3D(room3d.js)가 swing이 있어야만 hinge를 읽었다.
// 문짝 다는 법은 doorHang 하나로 정하고 평면도 규칙·걸어 보기 충돌·3D가 같이 쓴다.
test("문짝 다는 법: 열리는 쪽을 모르는 양개문도 두 짝, 집 가운데 쪽으로", async () => {
  const { doorHang } = await import("../../apps/web/js/walk.js");
  // 문은 (3,1)→(3,2.6), 집 가운데는 왼쪽(x−)
  const scan = doorHang({ hinge: "both" }, [3, 1], [3, 2.6], [1, 1.5]);
  assert.deepEqual(scan.ends, ["start", "end"]);
  assert.deepEqual(scan.n.map((v) => +v.toFixed(6)), [-1, 0]);
  assert.deepEqual(doorHang({ hinge: "both" }, [3, 1], [3, 2.6], [5, 1.5]).n.map((v) => +v.toFixed(6)), [1, 0], "가운데가 반대쪽이면 반대로");
  // 도면에서 읽은 문은 그린 대로 (가운데가 어디든)
  const drawn = doorHang({ hinge: "both", swing: "right" }, [3, 1], [3, 2.6], [1, 1.5]);
  assert.deepEqual([drawn.ends, drawn.n.map((v) => +v.toFixed(6))], [["start", "end"], [1, 0]]);
  assert.deepEqual(doorHang({ hinge: "end", swing: "left" }, [3, 1], [3, 2.6], [5, 1.5]), { ends: ["end"], n: [-1, 0] });
  assert.deepEqual(doorHang({}, [3, 1], [3, 2.6], [1, 1.5]).ends, ["start"], "아무것도 모르는 스캔 문은 문 시작 쪽 경첩 한 짝");
});

test("운영 집의 swing 없는 양개문은 걸어 보기에서 반 폭 두 짝이고, 3D도 같은 doorHang으로 단다", async () => {
  const { doorLeaves } = await import("../../apps/web/js/walk.js");
  const fs = await import("node:fs");
  const load = (n) => JSON.parse(fs.readFileSync(new URL(`./fixtures/${n}.json`, import.meta.url)));
  for (const [name, ids] of [["house-scan", ["d2", "d3"]]]) {
    const room = load(name), leaves = doorLeaves(room);
    for (const id of ids) {
      const o = room.openings.find((x) => x.opening_id === id), mine = leaves.filter((l) => l.id === id);
      assert.equal(o.hinge, "both"); assert.ok(!o.swing);
      assert.equal(mine.length, 2, `${name} ${id}`);
      for (const l of mine) assert.ok(Math.abs(l.width - o.width_m / 2) < 1e-9);
    }
  }
  const src = fs.readFileSync(new URL("../../apps/web/js/room3d.js", import.meta.url), "utf8");
  assert.ok(/import \{[^}]*\bdoorHang\b[^}]*\} from "\.\/walk\.js"/.test(src), "room3d.js가 doorHang을 쓴다");
  assert.ok(!/userData\.swing \? o\.userData : null/.test(src), "swing이 있어야만 경첩을 읽던 줄");
});

// 2026-12-08 지예: 도면에 열리는 호 없이 문짝만 그린 문(전실 d5, 드레스룸 d14)은 미닫이다.
// 문짝이 벽 줄 안에서 옆으로 비켜나니 열린 문짝이 길을 막지 않고, 문 폭 전체로 지나간다.
test("미닫이문은 열리는 자리 없이 문 폭 그대로 지나간다", async () => {
  const { doorLeaves, slidePanels } = await import("../../apps/web/js/walk.js");
  const slide = { ...TWO, openings: [{ ...TWO.openings[0], operation: "sliding" }] };
  assert.equal(doorLeaves(slide).length, 0, "방으로 열리는 문짝이 없다");
  const w = buildWorld(slide, [], []);
  assert.ok(!w.walls.some((x) => x.leaf), "문짝 벽도 없다");
  for (const side of [-1, 1]) for (const y of [1.3, 1.45, 1.6]) assert.equal(isBlocked([3 + side * 0.5, y], w), false, `문 앞뒤 ${side} ${y}`);
  assert.equal(isBlocked([3, 1.45], w), false, "문 자리");
  assert.equal(isBlocked([3, 0.5], w), true, "문 옆 벽은 그대로");
  // 닫힌 문짝 두 장: 문 양 끝에서 가운데를 조금 넘어 겹치고, 벽 가운데 줄 양쪽으로 한 장씩
  const [a, b] = slidePanels([3, 1], [3, 1.9]);
  assert.ok(Math.abs(a[0][1] - 1) < 1e-9 && Math.abs(b[1][1] - 1.9) < 1e-9);
  assert.ok(a[1][1] > 1.45 && b[0][1] < 1.45);
  assert.ok((a[0][0] - 3) * (b[0][0] - 3) < 0 && Math.abs(a[0][0] - 3) < 0.05);
});

// 2026-12-08: 전실 미닫이(d5)는 옆 벽이 0.36 m뿐인데 문짝이 0.48 m 비켜나 벽 끝을 지나 옆 벽 밖으로 나왔다.
test("미닫이 문짝은 옆에 벽이 있는 만큼만 비켜난다", async () => {
  const { slideReach } = await import("../../apps/web/js/walk.js");
  assert.equal(slideReach({ operation: "sliding", slide_room: [0.36, 0.32] }, "start", 0.48), 0.36);
  assert.equal(slideReach({ operation: "sliding", slide_room: [0.36, 0.32] }, "end", 0.48), 0.32);
  assert.equal(slideReach({ operation: "sliding", slide_room: [2, 2] }, "start", 0.48), 0.48, "벽이 넉넉하면 다 열린다");
  assert.equal(slideReach({ operation: "sliding" }, "end", 0.48), 0.48, "옆 벽 길이를 모르는 예전 집은 그대로");
  const src = (await import("node:fs")).readFileSync(new URL("../../apps/web/js/room3d.js", import.meta.url), "utf8");
  assert.ok(/slideReach\(/.test(src), "3D(room3d.js)가 그 길이로 문짝을 민다");
});

test("우리 집 전실(d5)·드레스룸(d14) 입구는 미닫이라 걸어 보기에 열린 문짝이 없다", async () => {
  const { doorLeaves } = await import("../../apps/web/js/walk.js");
  const fs = await import("node:fs");
  const load = (n) => JSON.parse(fs.readFileSync(new URL(`./fixtures/${n}.json`, import.meta.url)));
  for (const [name, ids] of [["house-plan", ["d5", "d14"]], ["house-merged", ["fd5", "fd14"]]]) {
    const room = load(name), leaves = doorLeaves(room);
    for (const id of ids) {
      const o = room.openings.find((x) => x.opening_id === id);
      assert.equal(o.operation, "sliding", `${name} ${id}`);
      assert.equal(leaves.filter((l) => l.id === id).length, 0, `${name} ${id}`);
    }
  }
  const src = fs.readFileSync(new URL("../../apps/web/js/room3d.js", import.meta.url), "utf8");
  assert.ok(/operation === "sliding"|isSliding\(/.test(src), "3D(room3d.js)도 미닫이를 따로 단다");
});

// 조작감: 비스듬한 벽 미끄러짐, 러그, 부드러운 가속
const wallOf = (id, a, b, t = 0.1) => ({ wall_id: id, start: a, end: b, thickness_m: t });

test("비스듬한 벽도 따라 미끄러진다 (멈춰 서지 않는다)", () => {
  // 방을 45°로 가로지르는 벽
  const room = { ...ROOM, objects: [], walls: [...ROOM.walls, wallOf("d", [1, 3], [4, 0])] };
  const w = buildWorld(room, [], []);
  const p = step([1, 1], [1.5, 0], w); // 오른쪽으로 → 벽을 만나면 벽을 따라 아래(-y)로
  assert.ok(Math.hypot(p[0] - 1, p[1] - 1) > 1.0, `벽을 타고 계속 움직인다: ${p}`);
  assert.equal(isBlocked(p, w), false);
});

test("러그처럼 납작한 것은 밟고 지나간다", () => {
  const rug = { placement_id: "r", sku: "decor:rug", center_xz: [2, 1.5], size_m: [2, 0.012, 1.4], yaw_rad: 0 };
  assert.equal(isBlocked([2, 1.5], buildWorld({ ...ROOM, objects: [] }, [rug], [])), false);
});

test("걷기 시작·멈춤은 부드럽게, 화면이 느려도 같은 빠르기로", async () => {
  const { easeVel } = await import("../../apps/web/js/walk.js");
  let a = [0, 0], b = [0, 0];
  a = easeVel(a, [1.4, 0], 0.1);
  for (let i = 0; i < 10; i++) b = easeVel(b, [1.4, 0], 0.01);
  assert.ok(Math.abs(a[0] - b[0]) < 1e-9, "한 번에 0.1초나 0.01초 열 번이나 같다");
  assert.ok(a[0] > 0.5 && a[0] < 1.3, `0.1초 뒤에는 아직 다 빨라지지 않았다: ${a[0]}`);
  for (let i = 0; i < 60; i++) a = easeVel(a, [1.4, 0], 1 / 60);
  assert.ok(Math.abs(a[0] - 1.4) < 0.01);
  for (let i = 0; i < 30; i++) a = easeVel(a, [0, 0], 1 / 60);
  assert.deepEqual(a, [0, 0], "멈추면 곧 완전히 선다 (계속 밀리지 않는다)");
});

test("세운 벽은 벽처럼 막고, 거기에 단 문으로는 지나간다", () => {
  // x = 2에 세운 벽 (길이 3 m): 폭 축이 y 방향이 되게 yaw = 180° (상자 회전 90°)
  const room = { ...ROOM, objects: [] };
  const built = { placement_id: "pw", sku: "decor:wall", center_xz: [2, 1.5], size_m: [3, 2.4, 0.1], yaw_rad: Math.PI };
  assert.ok(step([1, 1.5], [2, 0], buildWorld(room, [built], []))[0] < 2);
  const door = { placement_id: "pd", sku: "decor:door", center_xz: [2, 1.5], size_m: [0.9, 2.1, 0.12], yaw_rad: Math.PI };
  const w = buildWorld(room, [built, door], []);
  assert.ok(step([1, 1.5], [2, 0], w)[0] > 3, "문을 지나 건너편으로");
  for (const y of [1.25, 1.75]) assert.ok(step([1, y], [2, 0], w)[0] > 2.5, `문에 조금 비껴도 문틀을 타고 지나간다 (y=${y})`);
});

test("스캔 바닥이 깔린 곳은 벽이 한 바퀴 닫지 못해도 걸어 들어간다 (우리 집: 주방에서 트인 통로를 지나 벽을 다 못 찍은 거실로)", () => {
  // 주방(x 4 ~ 8)은 벽이 한 바퀴 닫혔고, 거실(x 0 ~ 4)은 벽 둘만 찍혔다. 사이 벽 w4는 y 0 ~ 2가 통로. 스캔 바닥은 둘 다 덮는다
  const wall = (id, s, e) => ({ wall_id: id, start: s, end: e, thickness_m: 0.1 });
  const home = {
    walls: [wall("w1", [4, 0], [8, 0]), wall("w2", [8, 0], [8, 4]), wall("w3", [8, 4], [4, 4]), wall("w4", [4, 4], [4, 0]),
      wall("w5", [0, 4], [4, 4]), wall("w6", [0, 4], [0, 1])],
    openings: [{ opening_id: "op1", type: "opening", wall_id: "w4", offset_m: 2, width_m: 2, height_m: 2.12, sill_m: 0 }],
    objects: [],
    floors: [[[0, 0], [8, 0], [8, 4], [0, 4]]],
  };
  const world = buildWorld(home);
  assert.equal(isBlocked([6, 1], world), false); // 주방
  assert.equal(isBlocked([4, 1], world), false); // 통로 한가운데
  assert.equal(isBlocked([2, 1], world), false); // 거실: 벽 테두리 밖이지만 스캔 바닥 안
  assert.equal(isBlocked([4, 3], world), true);  // 통로 옆 막힌 벽
  assert.equal(isBlocked([2, -1], world), true); // 스캔 바닥 밖
  assert.equal(isBlocked([2, 1], buildWorld({ ...home, floors: null })), true); // 스캔 바닥이 없으면 전처럼 벽 테두리 안만
});

// 2026-12-08: 도면 벽을 그린 두께(안벽 0.2, 바깥벽 0.3 m)로 세우니 문마다 길이 좁아졌다. 벽 끝을 둥글게(벽 두께 반만큼
// 문 자리로 튀어나오게) 쳐서, 0.85 m 문에 몸 중심이 설 자리가 0.16 m뿐이었다. 벽은 상자다: 문틀 면에서 끝난다
test("두꺼운 벽의 문도 문 폭 그대로 지나간다 (벽 끝이 문 자리로 튀어나오지 않는다)", () => {
  const thick = { ...TWO, walls: TWO.walls.map((w) => (w.wall_id === "w5" ? { ...w, thickness_m: 0.3 } : w)),
    openings: [{ ...TWO.openings[0], type: "opening", width_m: 0.8 }] }; // 문 y 1.0 ~ 1.8, 벽 x 2.85 ~ 3.15
  const w = buildWorld(thick, [], []);
  assert.equal(isBlocked([3, 1.4], w), false, "문 한가운데");
  assert.equal(isBlocked([3, 1.0 + RADIUS + 0.02], w), false, "문틀에서 몸 반지름만큼");
  assert.equal(isBlocked([3, 1.0 + RADIUS - 0.03], w), true, "문틀에 몸이 걸린다");
  assert.equal(isBlocked([3.15 + RADIUS - 0.03, 0.5], w), true, "벽 면에 몸이 걸린다");
  assert.equal(isBlocked([3.15 + RADIUS + 0.02, 0.5], w), false, "벽 면에서 몸 반지름만큼");
  assert.equal(isBlocked([3.15 + 0.15, 1.0 + 0.15], w), true, "문틀 모서리 (모서리에서 0.21 m)");
  let p = [1.5, 1.4];
  p = walkTo(p, [4.5, 1.4], w);
  assert.ok(p[0] > 4, `문을 지나 옆 방으로 ${p}`);
});

// 걸어 보기 마우스 고정 (지예 2026-12-09): 들어가면 마우스를 고정해 움직이는 대로 둘러보고, Esc면 풀려 끌기로 돌아간다.
// 풀린 뒤에는 화면을 한 번 누르면 다시 고정, 누른 채 끌면 그동안은 예전처럼 끌어서 둘러본다.
test("화면을 눌렀다 뗀 것(조금 흔들려도)은 누르기, 끌었으면 끌기", async () => {
  const { isClick, CLICK_PX } = await import("../../apps/web/js/walk.js");
  assert.ok(CLICK_PX >= 3 && CLICK_PX <= 8);
  assert.equal(isClick({ x: 100, y: 100 }, { x: 100, y: 100 }), true);
  assert.equal(isClick({ x: 100, y: 100 }, { x: 103, y: 102 }), true);
  assert.equal(isClick({ x: 100, y: 100 }, { x: 140, y: 100 }), false);
  assert.equal(isClick(null, { x: 1, y: 1 }), false);
});

test("마우스로 누른 것만 다시 고정한다: 손가락·펜으로 톡 누르면 고정하지 않는다 (터치 노트북)", async () => {
  const { clickLocks } = await import("../../apps/web/js/walk.js");
  const a = { x: 100, y: 100 }, b = { x: 101, y: 100 };
  assert.equal(clickLocks(a, b, "mouse"), true);
  assert.equal(clickLocks(a, b, "touch"), false);
  assert.equal(clickLocks(a, b, "pen"), false);
  assert.equal(clickLocks(a, { x: 160, y: 100 }, "mouse"), false);
});

test("안내 글: 고정 전에는 누르면 고정, 고정 중에는 Esc로 풀기, 손 화면은 끌기만", async () => {
  const { walkHint } = await import("../../apps/web/js/walk.js");
  const free = walkHint({ touch: false, locked: false });
  assert.match(free, /누르/);
  assert.match(free, /W A S D/);
  assert.doesNotMatch(free, /Esc/);
  const locked = walkHint({ touch: false, locked: true });
  assert.match(locked, /Esc/);
  assert.match(locked, /W A S D/);
  const touch = walkHint({ touch: true, locked: false });
  assert.match(touch, /끌어서/);
  assert.doesNotMatch(touch, /Esc|W A S D/);
});

// 2026-12-15 지예: 걸어 보기에서 문은 가까이 간다고 열리지 않고, 눌러야 열린다 (다시 누르면 닫힘).
// 그래서 닫힌 문은 지나갈 수 없고, 연 문은 문짝이 열린 자리에서 부딪힌다. 길 찾기용 세계(setDoors 전)는 예전처럼 다 열린 셈이다.
test("닫힌 문은 막히고, 누른 문만 지나간다", async () => {
  const { setDoors } = await import("../../apps/web/js/walk.js");
  const w = buildWorld(TWO, [], []);
  assert.ok(inRight(walkTo([1.5, 1.45], [4.5, 1.45], w)), "setDoors 전(길 찾기)은 열린 셈");
  setDoors(w, new Set());
  assert.equal(isBlocked([3, 1.45], w), true, "닫힌 문 자리에 설 수 없다");
  assert.ok(!inRight(walkTo([1.5, 1.45], [4.5, 1.45], w)), "닫힌 문은 못 지나간다");
  assert.ok(!w.walls.some((x) => x.leaf && !x.off), "닫힌 문은 열린 문짝 자리에 부딪히지 않는다");
  setDoors(w, new Set(["d1"]));
  assert.equal(isBlocked([3, 1.45], w), false, "연 문 자리");
  assert.ok(inRight(walkTo([1.5, 1.45], [4.5, 1.45], w)), "연 문은 지나간다");
  assert.ok(w.walls.some((x) => x.leaf === "d1" && !x.off), "연 문짝은 부딪힌다");
});

test("닫힌 미닫이문도 막히고, 열면 문 폭 그대로 지나간다", async () => {
  const { setDoors } = await import("../../apps/web/js/walk.js");
  const w = buildWorld({ ...TWO, openings: [{ ...TWO.openings[0], operation: "sliding" }] }, [], []);
  setDoors(w, new Set());
  assert.equal(isBlocked([3, 1.45], w), true);
  setDoors(w, new Set(["d1"]));
  assert.equal(isBlocked([3, 1.45], w), false);
});

test("문짝 없이 뚫린 곳은 누르지 않아도 지나간다", async () => {
  const { setDoors } = await import("../../apps/web/js/walk.js");
  const w = buildWorld({ ...TWO, openings: [{ ...TWO.openings[0], type: "opening" }] }, [], []);
  setDoors(w, new Set());
  assert.equal(isBlocked([3, 1.45], w), false);
});

test("걸어 보기 안내에 문을 눌러 연다는 말이 있다", async () => {
  const { walkHint } = await import("../../apps/web/js/walk.js");
  for (const o of [{ touch: true }, { locked: true }, {}]) assert.match(walkHint(o), /문/, JSON.stringify(o));
});

test("3D 문은 가까이 간다고 저절로 열리지 않는다 (데려다주기만 지나는 문을 연다)", async () => {
  const { readFileSync } = await import("node:fs");
  const src = readFileSync(new URL("../../apps/web/js/viewer.js", import.meta.url), "utf8");
  const swing = src.slice(src.indexOf("const swingDoors"), src.indexOf("const walkTick"));
  assert.match(swing, /walk\.open/, "문 열림은 누른 문 목록을 따른다");
  assert.match(swing, /glide/, "데려다주기 중에만 가까운 문을 연다");
});

test("문 자리에 선 채 문을 닫으면 문 밖으로 비켜 선다", async () => {
  const { setDoors, freeSpot } = await import("../../apps/web/js/walk.js");
  const w = setDoors(buildWorld(TWO, [], []), new Set());
  const p = freeSpot([3.05, 1.45], w);
  assert.ok(p && !isBlocked(p, w), `비켜 섬: ${p}`);
  assert.ok(Math.abs(p[1] - 1.45) < 0.05 && p[0] > 3, "선 쪽(오른쪽)으로 비킨다");
  assert.deepEqual(freeSpot([1.5, 1.45], w), [1.5, 1.45], "막히지 않으면 그대로");
});

// 2026-12-19 지예: 걸어 보기에서 가전을 누르면 문이 열리게
test("걸어 보기 안내에 가전도 눌러 연다는 말이 있다", async () => {
  const { walkHint } = await import("../../apps/web/js/walk.js");
  for (const o of [{ touch: true }, { locked: true }, {}]) assert.match(walkHint(o), /문·가전/, JSON.stringify(o));
});

test("누르기는 가장 앞에 보이는 것 하나: 방문이면 방문, 가전이면 편집기에 넘기고, 나오면 문을 들어올 때대로", async () => {
  const { readFileSync } = await import("node:fs");
  const read = (f) => readFileSync(new URL(`../../apps/web/js/${f}.js`, import.meta.url), "utf8");
  const src = read("viewer"), tap = src.slice(src.indexOf("const tapWalk"), src.indexOf("const walkTick"));
  assert.match(tap, /setDoorOpen\(/);
  assert.match(tap, /handlers\.onWalkTap\?\.\(/);
  assert.equal((src.match(/tapWalk\(/g) || []).length, 2, "마우스 고정 중 누르기와 톡 누르기가 같은 함수를 쓴다");
  const leave = src.slice(src.indexOf("} else if (!world && walk) {"), src.indexOf("walking() { return !!walk; }"));
  assert.match(leave, /walk\.rigs[\s\S]*restore\(/, "걸어 보기에서 연 가전 문은 나올 때 되돌린다");
  assert.match(read("remodel"), /onWalkTap:[^\n]*tapDoors\(/);
});
