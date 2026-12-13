// 방문 경첩 축은 문짝 판 앞면 모서리에 있어야 한다. 실행: node --test tests/web/door-hinge.test.mjs
// 예전에는 축을 문짝 쪽 부품 전부(손잡이·경첩 포함)를 감싼 상자로 잡아서, 앞으로 튀어나온 손잡이 끝(약 6 cm 앞)이 축이 됐다.
// 닫혀 있을 땐 멀쩡한데 열면 문짝과 손잡이가 문틀에서 떨어져 돌았다 (지예, 2026-12-11).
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
const { fittedOpening } = await import("../../apps/web/js/room3d.js");

// door.glb(build_furniture.py door)와 같은 배치: 문짝 판 + 앞뒤 레버 손잡이 + 경첩 + 문틀. 기준 0.9 × 2.1 × 0.14 m
const REF = { w: 0.9, h: 2.1, d: 0.14 };
function doorTemplate() {
  const g = new THREE.Group();
  const part = (name, mat, size, pos, rig) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(...size), new THREE.MeshStandardMaterial({ name: mat }));
    m.name = name;
    m.position.set(...pos);
    m.userData.rig = rig;
    g.add(m);
  };
  part("jamb_l", "frame", [0.045, 2.1, 0.14], [-0.4275, 1.05, 0], "ess");
  part("jamb_r", "frame", [0.045, 2.1, 0.14], [0.4275, 1.05, 0], "ess");
  part("leaf", "door_leaf", [0.825, 2.056, 0.036], [0, 1.036, 0.034], "sse");
  part("leaf_handle_f", "handle", [0.16, 0.2, 0.0585], [0.295, 0.963, 0.081], "eee"); // 앞면에서 약 6 cm 튀어나옴
  part("leaf_handle_b", "handle", [0.16, 0.2, 0.0585], [0.295, 0.963, -0.013], "eee");
  part("leaf_hinge_low", "steel", [0.013, 0.1, 0.013], [-0.4155, 0.24, 0.056], "eee");
  part("leaf_hinge_top", "steel", [0.013, 0.1, 0.013], [-0.4155, 1.86, 0.056], "eee");
  return g;
}

function hang(userData) {
  const o = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1));
  o.scale.set(0.9, 2.1, 0.12);
  o.position.set(0, 1.05, 0);
  o.userData = { kind: "door", ...userData };
  o.updateMatrixWorld(true);
  const doors = [];
  const made = fittedOpening(o, { scene: doorTemplate(), ref: REF }, new THREE.Vector3(0, 0, 3), new THREE.Vector3(0, 0, 3), doors);
  const root = made[0].userData.root;
  root.updateMatrixWorld(true);
  return { doors, root };
}

// 문짝 판(door_leaf) 꼭짓점 가운데 경첩 축에 가장 가까운 것까지의 평면 거리 (m)
function axisToSlab(d) {
  d.pivot.updateWorldMatrix(true, true);
  const axis = new THREE.Vector3().setFromMatrixPosition(d.pivot.matrixWorld);
  let best = Infinity;
  d.pivot.traverse((m) => {
    if (!m.isMesh || m.material.name !== "door_leaf") return;
    const p = m.geometry.attributes.position, v = new THREE.Vector3();
    for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i).applyMatrix4(m.matrixWorld);
      best = Math.min(best, Math.hypot(v.x - axis.x, v.z - axis.z));
    }
  });
  return best;
}

for (const [name, userData] of [["경첩 시작 쪽", {}], ["경첩 끝 쪽 (거울)", { hinge: "end" }], ["양개문", { hinge: "both" }]]) {
  test(`${name}: 경첩 축이 문짝 판 모서리에 붙어 있어 열어도 문틀에서 안 떨어진다`, () => {
    const { doors } = hang(userData);
    assert.ok(doors.length >= 1);
    for (const d of doors) {
      for (const open of [0, 0.5, 1]) {
        d.pivot.rotation.y = (-Math.PI / 2) * open; // viewer.js swingDoors와 같게
        const gap = axisToSlab(d);
        assert.ok(gap < 0.003, `열림 ${open}: 축이 문짝 판에서 ${(gap * 1000).toFixed(1)} mm 떨어짐`);
      }
    }
  });
}
