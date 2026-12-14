// 방문 손잡이·경첩은 문짝 판에 붙은 한 덩어리여야 한다. 실행: node --test tests/web/door-leaf-parts.test.mjs
// 예전에는 부품마다 모델 바깥 모서리를 따라 늘려서, 벽이 두꺼워 문 깊이가 기준(14 cm)보다 커지면
// 가운데보다 뒤에 있는 뒤쪽 레버가 문틀 뒷면을 따라가 문짝에서 떨어졌다. 닫혀 있을 땐 문틀에 가려 안 보이고
// 걸어 보기에서 문이 열리면 손잡이가 허공에 떠 있었다 (지예, 2026-12-14). 문 폭이 기준과 다르면 문짝이 문틀 턱에 파고들기도 했다.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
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
const { GLTFLoader } = await import("three/addons/loaders/GLTFLoader.js");
const { fittedOpening, fitDoor } = await import("../../apps/web/js/room3d.js");

// 실제 문 모델 (build_furniture.py door → models/furniture/door.glb)
const buf = fs.readFileSync(new URL("../../apps/web/models/furniture/door.glb", import.meta.url));
const scene = (await new GLTFLoader().parseAsync(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength), "")).scene;
const index = JSON.parse(fs.readFileSync(new URL("../../apps/web/models/furniture/index.json", import.meta.url), "utf8"));
const T = { scene, ref: index.models.door.ref_m };

function hang(width, wall, userData = {}) {
  const o = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1));
  o.scale.set(width, 2.1, wall);
  o.position.set(0, 1.05, 0);
  o.userData = { kind: "door", ...userData };
  o.updateMatrixWorld(true);
  const doors = [];
  const made = fittedOpening(o, T, new THREE.Vector3(0, 0, 3), new THREE.Vector3(0, 0, 3), doors);
  made[0].userData.root.updateMatrixWorld(true);
  return { doors, made };
}

const localBox = (m) => { m.geometry.computeBoundingBox(); return m.geometry.boundingBox.clone().applyMatrix4(m.matrix); };
// 문짝 판 기준으로 본 부품 자리: 축마다 가까운 판 모서리까지의 거리와 부품 크기 (경첩 축 = pivot 안에서 잰다)
function relations(meshes) {
  const slab = meshes.find((m) => m.material.name === "door_leaf"), s = localBox(slab), sc = s.getCenter(new THREE.Vector3());
  const out = {};
  for (const m of meshes) {
    if (m === slab) continue;
    const b = localBox(m), c = b.getCenter(new THREE.Vector3()), size = b.getSize(new THREE.Vector3());
    out[m.material.name] = ["x", "y", "z"].map((ax) => [c[ax] > sc[ax] ? b.max[ax] - s.max[ax] : b.min[ax] - s.min[ax], size[ax]]);
  }
  return out;
}
const pivotMeshes = (d) => d.pivot.children.filter((m) => m.isMesh);
const ref = relations(pivotMeshes(hang(0.9, 0.10).doors[0]));

function sameRelations(got, label) {
  assert.deepEqual(Object.keys(got).sort(), Object.keys(ref).sort(), label);
  for (const [name, axes] of Object.entries(ref)) axes.forEach(([edge, size], i) => {
    const [e, s] = got[name][i], ax = "xyz"[i];
    assert.ok(Math.abs(e - edge) < 0.001, `${label} ${name} ${ax}: 문짝 판 모서리에서 ${(edge * 1000).toFixed(1)} mm여야 하는데 ${(e * 1000).toFixed(1)} mm`);
    assert.ok(Math.abs(s - size) < 0.001, `${label} ${name} ${ax}: 크기 ${(size * 1000).toFixed(1)} mm여야 하는데 ${(s * 1000).toFixed(1)} mm`);
  });
}

for (const [name, userData] of [["경첩 시작 쪽", {}], ["경첩 끝 쪽 (거울)", { hinge: "end" }], ["양개문", { hinge: "both" }]]) {
  for (const width of [0.7, 0.9, 1.2]) for (const wall of [0.10, 0.20, 0.28]) {
    test(`${name} 폭 ${width} m 벽 ${wall} m: 손잡이·경첩이 문짝 판에 그대로 붙어 있다`, () => {
      const { doors } = hang(width, wall, userData);
      for (const d of doors) sameRelations(relations(pivotMeshes(d)), `${name} ${width}/${wall}`);
    });
  }
}

// 문짝과 문틀 사이 틈은 문 폭·깊이가 바뀌어도 기준 모델과 같다 (좁은 문에서 문짝이 문틀 턱에 파고들지 않게)
function frameGaps(made) {
  const slabs = made.filter((m) => m.material.name === "door_leaf"), frame = made.find((m) => m.material.name === "frame");
  const s = new THREE.Box3(); slabs.forEach((m) => s.union(new THREE.Box3().setFromObject(m)));
  const f = new THREE.Box3().setFromObject(frame);
  return [s.min.x - f.min.x, f.max.x - s.max.x, f.max.y - s.max.y, s.min.y - f.min.y];
}
const refGaps = frameGaps(hang(0.9, 0.10).made);
for (const width of [0.7, 1.2]) for (const userData of [{}, { hinge: "both" }]) {
  test(`폭 ${width} m ${userData.hinge || "start"}: 문짝과 문틀 사이 틈이 기준과 같다`, () => {
    frameGaps(hang(width, 0.20, userData).made).forEach((g, i) => assert.ok(Math.abs(g - refGaps[i]) < 0.001, `틈 ${i}: ${(refGaps[i] * 1000).toFixed(1)} mm여야 하는데 ${(g * 1000).toFixed(1)} mm`));
  });
}

// 꾸미기로 단 문(viewer.js doorExtras)도 같은 맞춤을 쓴다. 경첩 축(문짝 왼쪽 끝 = 폭/2 - 36 mm, 앞면 = 깊이/2 - 18 mm)이 문짝 판 모서리와 맞아야 한다
for (const [w, d] of [[0.7, 0.14], [0.9, 0.24], [1.2, 0.3]]) {
  test(`꾸미기 문 ${w}×${d} m: 문짝 판 왼쪽 앞 모서리가 경첩 축 자리이고 뒤 손잡이가 문짝 뒷면에 붙어 있다`, () => {
    const g = fitDoor(T.scene, T.ref, new THREE.Vector3(w, 2.1, d));
    g.updateMatrixWorld(true);
    const box = (name) => new THREE.Box3().setFromObject(g.getObjectByName(name));
    const slab = box("leaf");
    assert.ok(Math.abs(slab.min.x - (-w / 2 + 0.036)) < 0.001, `문짝 왼쪽 끝 ${slab.min.x.toFixed(4)}`);
    assert.ok(Math.abs(slab.max.z - (d / 2 - 0.018)) < 0.001, `문짝 앞면 ${slab.max.z.toFixed(4)}`);
    assert.ok(Math.abs(box("leaf_handle_b").max.z - slab.min.z) < 0.001, `뒤 손잡이 받침 ${box("leaf_handle_b").max.z.toFixed(4)} · 문짝 뒷면 ${slab.min.z.toFixed(4)}`);
    assert.ok(Math.abs(box("leaf_handle_f").min.z - slab.max.z) < 0.001, `앞 손잡이 받침 ${box("leaf_handle_f").min.z.toFixed(4)} · 문짝 앞면 ${slab.max.z.toFixed(4)}`);
  });
}
