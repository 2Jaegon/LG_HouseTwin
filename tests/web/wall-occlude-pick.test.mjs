// 눌렀을 때 벽에 가려진 자리면 벽 건너편 물건은 골라지지 않는다 (지예, 2026-12-22). 실행: node --test tests/web/
// 고르기(누르기·끌기 시작·하우니 포인터·치우기 ✕)가 물건만 맞혀 봐서, 벽 너머 옆방 물건까지 잡혔다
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
const { cutWalls, wallBlocks } = await import("../../apps/web/js/room3d.js");

// 벽 w1(z=0, 두께 0.15)을 사이에 둔 두 방. 카메라는 z=+2.5에서 -z쪽을 본다. 벽 앞면까지 2.425 m
const house = () => {
  const model = new THREE.Group();
  const m = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial());
  m.name = "w1"; m.scale.set(4, 2.4, 0.15); m.position.set(0, 1.2, 0); m.userData.kind = "wall";
  model.add(m);
  model.updateMatrixWorld(true);
  return model;
};
const rayAt = (x, y) => new THREE.Ray(new THREE.Vector3(x, y, 2.5), new THREE.Vector3(0, 0, -1));

test("벽 건너편 물건(벽보다 먼 자리)은 가려진다", () => {
  assert.equal(wallBlocks(house(), rayAt(-1, 1), 3.2), true);
});

test("벽 이쪽 물건(벽보다 가까운 자리)은 안 가려진다", () => {
  assert.equal(wallBlocks(house(), rayAt(-1, 1), 1.5), false);
});

test("벽에 바짝 붙거나 조금 박힌 물건은 안 가려진다", () => {
  assert.equal(wallBlocks(house(), rayAt(-1, 1), 2.45), false);
});

test("문 구멍 너머 물건은 보이니 안 가려진다", () => {
  const model = house();
  cutWalls(model, [{ x: 0, y: 1.05, z: 0, w: 0.9, h: 2.1, door: true }]);
  assert.equal(wallBlocks(model, rayAt(0, 1), 3.2), false, "문 구멍");
  assert.equal(wallBlocks(model, rayAt(-1, 1), 3.2), true, "문 옆 벽 조각");
  assert.equal(wallBlocks(model, rayAt(0, 2.25), 3.2), true, "문 위 벽 조각");
});

test("벽보다 높은 곳, 숨긴(철거한) 벽, 흐려서 비쳐 보이는 벽은 안 가린다", () => {
  const model = house();
  assert.equal(wallBlocks(model, rayAt(0, 3), 3.2), false, "벽 위");
  assert.equal(wallBlocks(model, rayAt(-1, 1), 3.2, (o) => o.name !== "w1"), false, "흐린 벽");
  model.getObjectByName("w1").visible = false;
  assert.equal(wallBlocks(model, rayAt(-1, 1), 3.2), false, "숨긴 벽");
});

test("숨긴 묶음 안의 벽도 안 가린다", () => {
  const model = house(), g = new THREE.Group();
  g.add(model.getObjectByName("w1")); model.add(g); g.visible = false;
  model.updateMatrixWorld(true);
  assert.equal(wallBlocks(model, rayAt(-1, 1), 3.2), false);
});

test("놓은 물건 면은 그 물건 id로: 리그 달린 가전은 그룹에만 id가 있다, 숨긴 것은 빼고 (하우니 커서·치우기 ✕가 냉장고를 못 맞혔다)", async () => {
  const { placementMeshes } = await import("../../apps/web/js/room3d.js");
  const products = new THREE.Group();
  const rigged = new THREE.Group(); rigged.userData.placementId = "pl_1";
  const door = new THREE.Group(), body = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1)), leaf = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1));
  door.add(leaf); rigged.add(body, door);
  const plain = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1)); plain.userData.placementId = "pl_2";
  const gone = new THREE.Group(); gone.userData.placementId = "pl_3"; gone.visible = false; gone.add(new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1)));
  const helper = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1));
  products.add(rigged, plain, gone, helper);
  const m = placementMeshes(products);
  assert.equal(m.get(body), "pl_1");
  assert.equal(m.get(leaf), "pl_1");
  assert.equal(m.get(plain), "pl_2");
  assert.equal(m.size, 3, "숨긴 물건·id 없는 도우미 면은 빼고");
});
