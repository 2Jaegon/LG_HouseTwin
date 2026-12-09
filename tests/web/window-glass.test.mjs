// 창·유리문 유리는 그림 없이 맑게 비친다 (apps/web/js/room3d.js). 실행: node --test tests/web/
// 예전에는 창마다 뒤에 하늘·구름·먼 동네 그림을 붙여서, 어느 유리를 봐도 같은 배경 그림이 보였다.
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
const THREE = await import("three");
const { cutWalls, glassLook, GLASS_OPACITY } = await import("../../apps/web/js/room3d.js");

// 4 m 벽 하나에 1.2 m 창 하나, 문 하나
function home() {
  const model = new THREE.Group();
  const box = () => new THREE.BoxGeometry(1, 1, 1);
  const wall = new THREE.Mesh(box(), new THREE.MeshStandardMaterial());
  wall.scale.set(4, 2.6, 0.1); wall.position.set(0, 1.3, 0); wall.userData.kind = "wall";
  const wall2 = new THREE.Mesh(box(), new THREE.MeshStandardMaterial());
  wall2.scale.set(4, 2.6, 0.1); wall2.position.set(0, 1.3, 3); wall2.userData.kind = "wall";
  const win = new THREE.Mesh(box(), new THREE.MeshStandardMaterial());
  win.scale.set(1.2, 1.2, 0.1); win.position.set(-0.8, 1.4, 0); win.userData.kind = "window";
  const door = new THREE.Mesh(box(), new THREE.MeshStandardMaterial());
  door.scale.set(0.9, 2.1, 0.1); door.position.set(1.2, 1.05, 0); door.userData.kind = "door";
  model.add(wall, wall2, win, door);
  return { model, wall };
}

test("창 뒤에 그림을 붙이지 않는다: 유리 너머가 그대로 보인다", () => {
  const { model, wall } = home();
  cutWalls(model, [{ x: 0.6, y: 1.2, z: 3, w: 1.0, h: 1.0 }]); // 새로 단 창도 같다
  const textured = [];
  model.traverse((o) => { if (o.isMesh && o.material?.map) textured.push(o.name || o.userData.kind || "?"); });
  assert.deepEqual(textured, [], "그림(텍스처)이 붙은 면이 없어야 한다");
  assert.equal(model.getObjectByName("outside"), undefined, "창밖 그림 묶음이 없다");
  assert.equal(wall.userData.holes.length, 2, "창과 문 자리는 그대로 뚫린다");
});

test("다시 불러도(창을 새로 달거나 뗄 때) 그림이 생기지 않는다", () => {
  const { model } = home();
  cutWalls(model);
  cutWalls(model, [{ x: 0.6, y: 1.2, z: 3, w: 1.0, h: 1.0 }]);
  let meshes = 0;
  model.traverse((o) => { if (o.isMesh) meshes += 1; });
  assert.equal(meshes, 4, "벽 둘·창·문 말고 더 생긴 면이 없다");
});

test("유리는 그림 없이 맑고, 겹쳐도 뿌옇지 않게 옅다", () => {
  const m = glassLook(new THREE.MeshStandardMaterial({ map: new THREE.Texture() }));
  assert.equal(m.map, null, "모델에 그림이 딸려 와도 지운다");
  assert.equal(m.transparent, true);
  assert.equal(m.depthWrite, false);
  assert.ok(GLASS_OPACITY <= 0.08, "여러 장 겹쳐도 흐려 보이지 않을 만큼 옅다");
  assert.equal(m.opacity, GLASS_OPACITY);
});
