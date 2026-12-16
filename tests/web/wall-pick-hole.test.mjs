// 벽 제거·벽 고치기에서 문·창·트인 곳 구멍을 눌러도 그 벽이 골라진다. 실행: node --test tests/web/
// 예전에는 구멍으로 광선이 빠져나가 뒤쪽 먼 벽이 골라지거나(엉뚱한 벽 철거) 아무것도 안 잡혔다.
// 트인 곳(opening)과 꾸미기에서 단 문(decor:door)은 고르는 상자가 없어서 특히 그랬다 (지예, 2026-12-14)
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
const { cutWalls, wallUnderRay } = await import("../../apps/web/js/room3d.js");

// 앞 벽 w1(z=0, 문 자리 가운데)과 3 m 뒤 벽 w2. 카메라는 z=+2.5에서 -z쪽을 본다
const house = () => {
  const model = new THREE.Group();
  const wall = (name, z) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial());
    m.name = name; m.scale.set(4, 2.4, 0.15); m.position.set(0, 1.2, z); m.userData.kind = "wall";
    model.add(m);
    return m;
  };
  wall("w1", 0); wall("w2", -3);
  model.updateMatrixWorld(true);
  return model;
};
const rayAt = (x, y) => new THREE.Ray(new THREE.Vector3(x, y, 2.5), new THREE.Vector3(0, 0, -1));

test("트인 곳 구멍을 누르면 뒤쪽 벽이 아니라 그 벽", () => {
  const model = house();
  const op = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial());
  op.name = "op1"; op.userData.kind = "opening"; op.scale.set(1.2, 2.1, 0.15); op.position.set(0, 1.05, 0);
  model.add(op); model.updateMatrixWorld(true);
  cutWalls(model, []);
  assert.ok(model.getObjectByName("w1").userData.holes.length, "앞 벽에 구멍이 뚫려 있다");
  assert.equal(wallUnderRay(model, rayAt(0, 1))?.name, "w1");
  assert.equal(wallUnderRay(model, rayAt(0.55, 2.05))?.name, "w1", "구멍 가장자리 (문틀 자리)");
});

test("꾸미기에서 단 문 자리(고르는 상자 없음)를 눌러도 그 벽", () => {
  const model = house();
  cutWalls(model, [{ x: 0.5, y: 1.05, z: 0, w: 0.9, h: 2.1, door: true, along: [1, 0] }]);
  assert.equal(wallUnderRay(model, rayAt(0.5, 1))?.name, "w1");
});

test("문 옆·위 벽 조각을 눌러도 그 벽, 벽 밖은 없음, 숨긴(철거한) 벽은 건너뛴다", () => {
  const model = house();
  cutWalls(model, [{ x: 0, y: 1.05, z: 0, w: 0.9, h: 2.1, door: true }]);
  assert.equal(wallUnderRay(model, rayAt(-0.7, 1))?.name, "w1");
  assert.equal(wallUnderRay(model, rayAt(0, 2.25))?.name, "w1");
  assert.equal(wallUnderRay(model, rayAt(0, 3)), null, "벽보다 높은 곳");
  model.getObjectByName("w1").visible = false;
  assert.equal(wallUnderRay(model, rayAt(0, 1))?.name, "w2");
});

test("나란히 겹친 벽: 창을 누르면 그 창이 달린 벽 (안쪽 벽 상자가 가로채지 않게)", () => {
  const model = house();
  const sash = model.getObjectByName("w2");
  sash.position.z = -0.1; sash.scale.z = 0.1; // 안쪽 벽 w1 바로 뒤에 겹친 새시
  model.getObjectByName("w1").scale.z = 0.1;
  const win = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial());
  win.name = "win1"; win.userData.kind = "window"; win.scale.set(1.5, 1.2, 0.1); win.position.set(0, 1.5, -0.1);
  model.add(win); model.updateMatrixWorld(true);
  cutWalls(model, []);
  const openingWall = (id) => (id === "win1" ? "w2" : null);
  assert.equal(wallUnderRay(model, rayAt(0, 1.5), openingWall)?.name, "w2");
  assert.equal(wallUnderRay(model, rayAt(1.5, 1.5), openingWall)?.name, "w1", "창 밖 벽 면은 안쪽 벽");
});

// 지예 12-15: 벽 고치기에서 창·문을 누르면 그 벽과 함께 그 창·문도 고른다 (창·문 크기는 벽 고치기에서만 고친다)
test("창 상자를 눌렀으면 어느 창인지도 알려 준다 (벽 조각을 눌렀으면 없음)", () => {
  const model = house();
  const op = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial());
  op.name = "win1"; op.userData.kind = "window"; op.scale.set(1.2, 1.0, 0.15); op.position.set(0, 1.5, 0);
  model.add(op); model.updateMatrixWorld(true);
  cutWalls(model, []);
  const on = {}, off = {};
  assert.equal(wallUnderRay(model, rayAt(0, 1.5), () => "w1", on)?.name, "w1");
  assert.equal(on.opening, "win1");
  assert.equal(wallUnderRay(model, rayAt(-1.5, 1), () => "w1", off)?.name, "w1");
  assert.equal(off.opening, null);
});

// 지예 12-16: 문·창이 있는 벽이 잘 안 골라졌다. 가까이 비스듬히 보면 카메라 쪽 벽이 흐려지는데(cutaway),
// 그 흐린 벽 너머 문·창을 눌러도 흐린 벽이 먼저 맞아 엉뚱한 벽이 골라졌다. 흐린 벽은 비쳐 보이는 대로 건너뛴다
test("흐린 앞 벽 너머 문을 누르면 문이 달린 뒤 벽", () => {
  const model = house();
  cutWalls(model, [{ x: 0, y: 1.05, z: -3, w: 0.9, h: 2.1, door: true }]);
  const seen = (o) => o.name !== "w1"; // w1은 흐린 벽
  assert.equal(wallUnderRay(model, rayAt(0, 1), null, null, seen)?.name, "w2", "문 구멍");
  assert.equal(wallUnderRay(model, rayAt(-1.5, 1), null, null, seen)?.name, "w2", "벽 면");
  assert.equal(wallUnderRay(model, rayAt(0, 1))?.name, "w1", "흐린 벽을 따로 안 알려 주면 예전처럼 앞 벽");
});

test("흐린 앞 벽 너머 창 상자를 눌러도 뒤 벽", () => {
  const model = house();
  const m = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial()); m.name = "win2"; m.userData.kind = "window"; m.scale.set(1.2, 1, 0.15); m.position.set(0, 1.5, -3); model.add(m);
  model.updateMatrixWorld(true);
  cutWalls(model, []);
  const at = {};
  assert.equal(wallUnderRay(model, rayAt(0, 1.5), () => "w2", at, (o) => o.name !== "w1")?.name, "w2");
  assert.equal(at.opening, "win2");
});

test("흐린 벽에 달린 문·창은 보이니 누르면 그 벽 (그 너머 벽이 아니라)", () => {
  const model = house();
  const op = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial());
  op.name = "d1"; op.userData.kind = "door"; op.scale.set(0.9, 2.1, 0.15); op.position.set(0, 1.05, 0);
  model.add(op); model.updateMatrixWorld(true);
  cutWalls(model, []);
  const at = {};
  assert.equal(wallUnderRay(model, rayAt(0, 1), () => "w1", at, (o) => o.name !== "w1")?.name, "w1");
  assert.equal(at.opening, "d1");
  assert.equal(wallUnderRay(model, rayAt(-1.5, 1), () => "w1", null, (o) => o.name !== "w1")?.name, "w2", "흐린 벽 면은 비쳐 보이니 그 너머");
});

test("흐린 벽만 맞으면 예전처럼: 나란히 겹친 새시 창을 누르면 새시", () => {
  const model = house();
  const sash = model.getObjectByName("w2");
  sash.position.z = -0.1; sash.scale.z = 0.1;
  model.getObjectByName("w1").scale.z = 0.1;
  const win = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial());
  win.name = "win1"; win.userData.kind = "window"; win.scale.set(1.5, 1.2, 0.1); win.position.set(0, 1.5, -0.1);
  model.add(win); model.updateMatrixWorld(true);
  cutWalls(model, []);
  assert.equal(wallUnderRay(model, rayAt(0, 1.5), (id) => (id === "win1" ? "w2" : null), null, () => false)?.name, "w2");
});

test("흐린 벽밖에 안 맞으면 그 흐린 벽 (위에서 볼 때 카메라 쪽 벽도 고를 수 있게)", () => {
  const model = house();
  model.getObjectByName("w2").visible = false;
  assert.equal(wallUnderRay(model, rayAt(0, 1), null, null, (o) => o.name !== "w1")?.name, "w1");
});

test("둘 다 흐려도 흐린 앞 벽 면 너머 문을 누르면 문이 달린 벽", () => {
  const model = house();
  const op = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial());
  op.name = "d2"; op.userData.kind = "door"; op.scale.set(0.9, 2.1, 0.15); op.position.set(0, 1.05, -3);
  model.add(op); model.updateMatrixWorld(true);
  cutWalls(model, []);
  const at = {};
  assert.equal(wallUnderRay(model, rayAt(0, 1), () => "w2", at, () => false)?.name, "w2");
  assert.equal(at.opening, "d2");
  assert.equal(wallUnderRay(model, rayAt(-1.5, 1), () => "w2", null, () => false)?.name, "w1", "문이 없는 곳은 앞 흐린 벽");
});
