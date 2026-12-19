import test from "node:test";
import assert from "node:assert/strict";
import { finishRole, matSpec } from "../../apps/web/js/cabinetfinish.js";

test("새 무늬 종류는 자기 텍스처를 쓴다", () => {
  assert.equal(matSpec({ kind: "stone_veined" }).map, "vein");
  assert.equal(matSpec({ kind: "travertine" }).map, "travertine");
  assert.equal(matSpec({ kind: "plaster" }).map, "plaster");
  assert.equal(matSpec({ kind: "wood", grain: "h" }).map, "wood_h");
  assert.equal(matSpec({ kind: "wood" }).map, "wood");
  assert.equal(matSpec({ kind: "stone" }).map, "stone");
  assert.equal(matSpec({ kind: "glass_ribbed" }).map, "rib");
  assert.equal(matSpec({ kind: "matte" }).map, null);
});

test("기존 재질 값은 그대로 (거칠기·금속감)", () => {
  assert.equal(matSpec({ kind: "matte" }).roughness, 0.88);
  assert.equal(matSpec({ kind: "gloss" }).roughness, 0.16);
  assert.equal(matSpec({ kind: "wood" }).roughness, 0.62);
  assert.equal(matSpec({ kind: "stone", id: "ceramic_dark" }).roughness, 0.5);
  assert.equal(matSpec({ kind: "metal", id: "black" }).metalness, 0.4);
  assert.equal(matSpec({ kind: "metal", id: "steel" }).metalness, 0.95);
  assert.equal(matSpec({ kind: "glass", opacity: 0.12 }).transparent, true);
});

test("걸레받이는 accent, 없으면 몸통", () => {
  assert.deepEqual(finishRole({ finish: { body: "warmwhite_matte", accent: "oak_medium" } }, "kick"), { group: "panel", id: "oak_medium" });
  assert.deepEqual(finishRole({ finish: { body: "warmwhite_matte" } }, "kick"), { group: "panel", id: "warmwhite_matte" });
  assert.deepEqual(finishRole({ finish: { handle: "push" } }, "handle"), { group: "handle", id: "steel" });
  assert.deepEqual(finishRole({ finish: { handle: "groove_oak" } }, "handle"), { group: "handle", id: "groove_oak" });
  assert.deepEqual(finishRole({ glass: "bronze", finish: {} }, "glass"), { group: "glass", id: "bronze" });
  assert.deepEqual(finishRole({ finish: {} }, "glass"), { group: "glass", id: "clear" });
});

test("측판과 워터폴은 상판과 문짝에서 독립된 마감을 쓴다", () => {
  const cab = { finish: { side: "stone_lightgreige", top: "stone_white", body: "lightoak", front: "lightoak" } };
  assert.deepEqual(finishRole(cab, "body", "side_l"), { group: "side", id: "stone_lightgreige" });
  assert.deepEqual(finishRole(cab, "body", "l_side_l"), { group: "side", id: "stone_lightgreige" });
  assert.deepEqual(finishRole(cab, "top", "waterfall_-1"), { group: "side", id: "stone_lightgreige" });
  assert.deepEqual(finishRole(cab, "body", "back"), { group: "panel", id: "lightoak" });
  assert.deepEqual(finishRole(cab, "top", "counter"), { group: "top", id: "stone_white" });
  assert.deepEqual(finishRole({ finish: cab.finish }, "front", "door1"), { group: "panel", id: "lightoak" });
  assert.deepEqual(finishRole({ finish: { top: "stone_white" } }, "top", "waterfall_-1"), { group: "top", id: "stone_white" });
});
