// 원래 문·창이 있던 자리에 문·창·벽을 새로 놓으면 새로 놓은 것이 그 자리를 차지한다 (원래 것은 바뀐다). 실행: node --test tests/web/
// 예전에는 창 자리에 문을 달면 창 아래 벽이 문 자리를 메웠고(겹친 구멍을 벽 조각이 덮음),
// 문 자리에 문을 달면 원래 문과 새 문이 겹쳐 보였다 (지예, 2026-12-09).
import test from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";

const VENDOR = new URL("../../apps/web/vendor/three/", import.meta.url);
registerHooks({
  resolve(specifier, context, next) {
    if (specifier === "three") return { url: new URL("three.module.min.js", VENDOR).href, shortCircuit: true };
    if (specifier.startsWith("three/addons/")) return { url: new URL(specifier.slice(6), VENDOR).href, shortCircuit: true };
    return next(specifier, context);
  },
});
globalThis.document ??= { getElementById: () => null };
globalThis.window ??= globalThis;
const THREE = await import("three");
const { cutWalls, wallPieces } = await import("../../apps/web/js/room3d.js");
const { buildWorld, isBlocked, replacedOpenings } = await import("../../apps/web/js/walk.js");
const { planView } = await import("../../apps/web/js/plan.js");

// 조각 [u0, u1, v0, v1]이 사각형 r과 안쪽에서 겹치는지
const covers = (p, r) => Math.min(p[1], r[1]) - Math.max(p[0], r[0]) > 1e-6 && Math.min(p[3], r[3]) - Math.max(p[2], r[2]) > 1e-6;
const area = (ps) => ps.reduce((a, p) => a + (p[1] - p[0]) * (p[3] - p[2]), 0);

test("겹친 구멍: 창 아래 벽 조각이 그 자리에 단 문을 막지 않는다", () => {
  const win = [-0.6, 0.6, -0.3, 0.9], door = [-0.45, 0.45, -1.2, 0.9]; // 4 m × 2.4 m 벽 (가운데 기준)
  for (const holes of [[win, door], [door, win]]) {
    const ps = wallPieces(4, 2.4, holes);
    for (const p of ps) assert.ok(!covers(p, door) && !covers(p, win), `벽 조각 ${p}가 구멍을 덮는다`);
    // 남은 벽 = 벽 - (창 ∪ 문): 창 1.2×1.2 + 문 0.9×2.1 - 겹친 0.9×1.2
    assert.ok(Math.abs(area(ps) - (4 * 2.4 - (1.44 + 1.89 - 1.08))) < 1e-6, `남은 벽 넓이 ${area(ps)}`);
  }
});

test("높이가 다른 문 두 개가 겹쳐도 더 높은 쪽까지 뚫린다", () => {
  const low = [-0.45, 0.45, -1.2, 0.8], tall = [-0.44, 0.46, -1.2, 0.9];
  for (const p of wallPieces(4, 2.4, [low, tall])) assert.ok(!covers(p, tall) && !covers(p, low), `벽 조각 ${p}`);
});

test("겹치지 않는 구멍은 예전과 같다", () => {
  const ps = wallPieces(4, 2.4, [[-1.5, -0.5, -0.3, 0.9], [0.5, 1.4, -1.2, 0.9]]);
  assert.ok(Math.abs(area(ps) - (4 * 2.4 - 1.2 - 0.9 * 2.1)) < 1e-6);
});

// 4 m 벽 하나에 1.2 m 창(창턱 0.8 m)과 문 하나
function home() {
  const model = new THREE.Group();
  const box = () => new THREE.BoxGeometry(1, 1, 1);
  const wall = new THREE.Mesh(box(), new THREE.MeshStandardMaterial());
  wall.scale.set(4, 2.6, 0.1); wall.position.set(0, 1.3, 0); wall.userData.kind = "wall";
  const win = new THREE.Mesh(box(), new THREE.MeshStandardMaterial());
  win.scale.set(1.2, 1.2, 0.12); win.position.set(-0.8, 1.4, 0); win.userData.kind = "window"; win.name = "win1";
  const door = new THREE.Mesh(box(), new THREE.MeshStandardMaterial());
  door.scale.set(0.9, 2.1, 0.12); door.position.set(1.2, 1.05, 0); door.userData.kind = "door"; door.name = "d1";
  const drawn = (o) => { const m = new THREE.Mesh(box(), new THREE.MeshStandardMaterial()); m.position.copy(o.position); o.userData.drawn = [m]; model.add(m); return m; };
  model.add(wall, win, door);
  return { model, wall, win, door, winModel: drawn(win), doorModel: drawn(door) };
}
const wallRect = (wall, s) => [s.x - s.w / 2 - wall.position.x, s.x + s.w / 2 - wall.position.x, s.y - s.h / 2 - wall.position.y, s.y + s.h / 2 - wall.position.y];
const piecesOf = (wall) => wallPieces(wall.scale.x, wall.scale.y, wall.userData.holes);

const inHole = (wall, u, v) => !piecesOf(wall).some((p) => u > p[0] && u < p[1] && v > p[2] && v < p[3]);

test("3D: 창 자리에 문을 달면 창이 문으로 바뀐다: 문 자리는 뚫리고 남는 창 자리는 벽", () => {
  const { model, wall, win, winModel, doorModel } = home();
  const spot = { x: -0.8, y: 1.05, z: 0, w: 0.9, h: 2.1, door: true };
  cutWalls(model, [spot]);
  for (const p of piecesOf(wall)) assert.ok(!covers(p, wallRect(wall, spot)), `벽 조각 ${p}가 문 자리를 막는다`);
  assert.equal(win.userData.replaced, true, "창은 새 문으로 바뀐 것으로 본다");
  assert.equal(winModel.visible, false, "원래 창 모델은 안 그린다");
  assert.equal(doorModel.visible, true, "다른 자리 문은 그대로");
  assert.equal(wall.userData.holes.length, 2, "새 문과 다른 자리 문만 뚫는다");
  assert.ok(!inHole(wall, -1.33, 0.1), "문 옆으로 남는 창 자리는 벽으로 둔다");
  cutWalls(model, []); // 문을 떼거나 되돌리면 창이 돌아온다
  assert.equal(win.userData.replaced, false);
  assert.equal(winModel.visible, true);
  assert.ok(inHole(wall, -1.33, 0.1));
});

test("3D: 원래 문 자리에 문을 달면 원래 문 대신 새 문만 보인다", () => {
  const { model, wall, door, doorModel, winModel } = home();
  const spot = { x: 1.22, y: 1.05, z: 0.02, w: 0.9, h: 2.1, door: true };
  cutWalls(model, [spot]);
  for (const p of piecesOf(wall)) assert.ok(!covers(p, wallRect(wall, spot)), `벽 조각 ${p}`);
  assert.equal(door.userData.replaced, true);
  assert.equal(doorModel.visible, false);
  assert.equal(winModel.visible, true);
});

test("3D: 문 자리에 창을 달면 창만 남고 창 아래는 벽이다", () => {
  const { model, wall, door, doorModel } = home();
  cutWalls(model, [{ x: 1.2, y: 1.4, z: 0, w: 1.0, h: 1.0 }]);
  assert.equal(door.userData.replaced, true);
  assert.equal(doorModel.visible, false);
  assert.ok(inHole(wall, 1.2, 0.1), "창 자리는 뚫린다");
  assert.ok(!inHole(wall, 1.2, -1.0), "원래 문 아래쪽은 벽으로 메운다");
});

test("3D: 창 자리에 단 베란다 유리문도 창을 바꾼다", () => {
  const { model, win, winModel } = home();
  cutWalls(model, [{ x: -0.8, y: 1.05, z: 0, w: 1.8, h: 2.1 }]);
  assert.equal(win.userData.replaced, true);
  assert.equal(winModel.visible, false);
});

test("3D: 문·창 자리에 벽을 세우면 그 자리는 벽이다", () => {
  const { model, wall, win, door, winModel } = home();
  cutWalls(model, [{ x: -0.8, y: 1.3, z: 0.1, w: 1.6, h: 2.6, block: true, along: [1, 0] }]);
  assert.equal(win.userData.replaced, true);
  assert.equal(winModel.visible, false);
  assert.equal(door.userData.replaced, false, "벽이 안 닿은 문은 그대로");
  assert.equal(wall.userData.holes.length, 1, "세운 벽 자리는 뚫지 않는다");
  // 벽에 수직으로 세운 칸막이는 창을 바꾸지 않는다
  cutWalls(model, [{ x: -0.8, y: 1.3, z: 0.2, w: 0.4, h: 2.6, block: true, along: [0, 1] }]);
  assert.equal(win.userData.replaced, false);
});

test("3D: 다른 자리에 단 창은 원래 창을 바꾸지 않는다", () => {
  const { model, win } = home();
  cutWalls(model, [{ x: 0.6, y: 1.2, z: 3, w: 1.0, h: 1.0 }]);
  assert.equal(win.userData.replaced, false);
});

// 평면: 4 m × 3 m 방. w1(아래 벽)에 문 d1, w2(오른쪽 벽)에 창 win1 (창턱 0.9)
const ROOM = {
  walls: [
    { wall_id: "w1", start: [0, 0], end: [4, 0], thickness_m: 0.1, scanned: { length_m: 4 } },
    { wall_id: "w2", start: [4, 0], end: [4, 3], thickness_m: 0.1, scanned: { length_m: 4 } },
    { wall_id: "w3", start: [4, 3], end: [0, 3], thickness_m: 0.1, scanned: { length_m: 4 } },
    { wall_id: "w4", start: [0, 3], end: [0, 0], thickness_m: 0.1, scanned: { length_m: 4 } },
  ],
  objects: [],
  openings: [
    { opening_id: "d1", type: "door", wall_id: "w1", offset_m: 1.0, width_m: 0.9, height_m: 2.1, sill_m: 0 },
    { opening_id: "win1", type: "window", wall_id: "w2", offset_m: 1.0, width_m: 1.2, height_m: 1.2, sill_m: 0.9 },
  ],
};
const onDoor = { placement_id: "pl1", sku: "decor:door", center_xz: [1.45, 0], yaw_rad: Math.PI / 2, size_m: [0.9, 2.1, 0.14], base_m: 0 };
const onWindow = { placement_id: "pl2", sku: "decor:door", center_xz: [4, 1.6], yaw_rad: Math.PI, size_m: [0.9, 2.1, 0.14], base_m: 0 };
const winOnDoor = { placement_id: "pl3", sku: "decor:window", center_xz: [1.45, 0], yaw_rad: Math.PI / 2, size_m: [1.0, 1.0, 0.12], base_m: 0.9 };
const wallOnDoor = { placement_id: "pl4", sku: "decor:wall", center_xz: [1.45, 0.1], yaw_rad: Math.PI / 2, size_m: [1.5, 2.4, 0.1], base_m: 0 };

test("바뀐 문·창: 새로 단 문·창·세운 벽과 같은 벽에서 겹치는 원래 문·창", () => {
  assert.deepEqual([...replacedOpenings(ROOM, [onDoor, onWindow])].sort(), ["d1", "win1"]);
  assert.deepEqual([...replacedOpenings(ROOM, [winOnDoor])], ["d1"]);
  assert.deepEqual([...replacedOpenings(ROOM, [wallOnDoor])], ["d1"]);
  assert.deepEqual([...replacedOpenings(ROOM, [])], []);
  assert.deepEqual([...replacedOpenings(ROOM, [{ ...onDoor, center_xz: [3.4, 0] }])], [], "옆에 단 문은 원래 문을 바꾸지 않는다");
  assert.deepEqual([...replacedOpenings(ROOM, [{ ...winOnDoor, base_m: 2.2 }])], [], "문 위 높이에 단 창은 문과 안 겹친다");
});

test("걸어 보기: 원래 문 자리에 단 문으로 지나가고, 원래 문짝에 부딪히지 않는다", () => {
  const w = buildWorld(ROOM, [onDoor], []);
  assert.ok(!w.walls.some((s) => s.leaf === "d1"), "바뀐 원래 문의 문짝은 없다");
  assert.ok(!isBlocked([1.45, 0.15], w), "문 앞에 바짝 서도 벽에 안 걸린다");
  assert.ok(buildWorld(ROOM, [], []).walls.some((s) => s.leaf === "d1"), "문을 안 달면 원래 문짝 그대로");
});

test("걸어 보기: 창 자리에 단 문으로 지나간다", () => {
  const w = buildWorld(ROOM, [onWindow], []);
  assert.ok(!isBlocked([3.85, 1.6], w), "문 앞에 바짝 서도 벽에 안 걸린다");
  assert.ok(isBlocked([3.85, 1.6], buildWorld(ROOM, [], [])), "문이 없으면 창 자리는 벽이다");
});

test("걸어 보기: 문 자리에 창을 달면 그 자리는 벽이다", () => {
  const w = buildWorld(ROOM, [winOnDoor], []);
  assert.ok(isBlocked([1.45, 0.15], w));
  assert.ok(!w.walls.some((s) => s.leaf === "d1"));
});

test("평면도: 바뀐 문·창은 안 그리고 새로 단 것만 그린다", () => {
  const draw = (placements) => { const svg = { setAttribute() {}, innerHTML: "" }; planView(svg, ROOM, { placements }); return svg.innerHTML; };
  const before = draw([]);
  assert.match(before, /class="glass"/);
  assert.match(before, /class="swing"/);
  const after = draw([onDoor, onWindow]);
  assert.doesNotMatch(after, /class="glass"/, "바뀐 창의 유리 선은 없다");
  assert.doesNotMatch(after, /class="swing"/, "바뀐 문의 여는 호는 없다");
  assert.equal((after.match(/data-pl="pl[12]"/g) || []).length, 2, "새로 단 문 둘은 그린다");
});
