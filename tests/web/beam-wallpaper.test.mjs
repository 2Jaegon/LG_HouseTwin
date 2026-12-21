// 보(천장 아래 내려온 벽)도 그 방 벽지를 따른다. 방마다 칠하면 보만 집 전체 색으로 남았다 (지예 12-16). 실행: node --test tests/web/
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
const { paintedRoomAt, dressRoom } = await import("../../apps/web/js/room3d.js");
const THREE = await import("three");

const F = { id: "w1" };
const rooms = {
  big: { finish: F, tone: "#112233", polygon: [[0, 0], [8, 0], [8, 5], [0, 5]] },
  small: { finish: F, tone: "#445566", polygon: [[2, 1], [4, 1], [4, 3], [2, 3]] },
};

test("보 가운데가 들어 있는 칠한 방 (겹치면 작은 방)", () => {
  assert.equal(paintedRoomAt({ rooms }, 6, 4), "big");
  assert.equal(paintedRoomAt({ rooms }, 3, 2), "small");
  assert.equal(paintedRoomAt({ rooms }, 9, 4), null); // 칠한 방 밖: 집 전체 벽지
  assert.equal(paintedRoomAt({}, 6, 4), null);
});

// 직접 세운 벽(decor:wall)도 벽지를 따른다. 3D에서 가구처럼 그려져 벽지를 아예 안 받았다 (지예 12-17)
const { builtWallLook } = await import("../../apps/web/js/room3d.js");
const wall = (center_xz, extra = {}) => ({ sku: "decor:wall", center_xz, yaw_rad: Math.PI / 2, size_m: [2, 2.3, 0.1], ...extra });
const WHOLE = { id: "w0" };

test("세운 벽: 그 자리 칠한 방 벽지, 없으면 집 전체 벽지", () => {
  assert.equal(builtWallLook({ rooms }, wall([3, 2])).tone, "#445566");
  assert.equal(builtWallLook({ rooms }, wall([6, 4])).tone, "#112233");
  assert.deepEqual(builtWallLook({ rooms, wall: WHOLE, wallTone: "#ABCDEF" }, wall([9, 4])), { finish: WHOLE, tone: "#ABCDEF" });
  assert.equal(builtWallLook({}, wall([9, 4])), null);
});

test("방 테두리에 세운 벽(창 자리 메움)은 안쪽 방 벽지", () => {
  // big 방 위 테두리 z=5에 x 방향으로 세운 벽: 안쪽(z<5)이 big
  assert.equal(builtWallLook({ rooms }, wall([6, 5], { yaw_rad: Math.PI / 2 })).tone, "#112233");
});

test("세운 벽에 직접 고른 색이 있으면 그 색 그대로", () => {
  assert.equal(builtWallLook({ rooms }, wall([3, 2], { hex: "#FF0000" })), null);
});

test("한 벽에 직접 고른 색은 그 벽의 기존 벽지 질감을 유지하고 다른 벽에는 적용하지 않는다", () => {
  document.createElement = () => ({ getContext: () => ({
    createImageData: (w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }), putImageData() {},
  }) });
  const meshes = ["chosen", "other"].map(name => {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial({ color: 0xffffff }));
    mesh.name = name;
    mesh.scale.set(2, 2.3, .1);
    mesh.userData.kind = "wall";
    return mesh;
  });
  const group = new THREE.Group();
  group.add(...meshes);
  const painted = { finish: { id: "registered-paint", texture: "paint" }, tone: "#112233" };
  dressRoom(group, { rooms: { room: painted }, sides: { chosen: { left: [[0, 1, "room"]] }, other: { left: [[0, 1, "room"]] } },
    wallColors: { chosen: "#994455" } });
  assert.deepEqual(meshes.map(m => m.material.color.getHexString()), ["994455", "112233"]);
  assert.ok(meshes[0].material.map);
  assert.equal(painted.tone, "#112233");
});
