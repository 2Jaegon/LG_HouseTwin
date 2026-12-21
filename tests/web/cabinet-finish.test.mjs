import test from "node:test";
import assert from "node:assert/strict";
import { finishRole, matSpec, withSurfaceTint } from "../../apps/web/js/cabinetfinish.js";

test("사진에서 읽은 색은 연결된 마감의 지정 부위에서만 쓴다", () => {
  const finish = { id: "oak_medium", kind: "wood", hex: "#B48357" };
  const cab = { finish: { front: finish.id, body: finish.id }, finish_tints: { front: { id: finish.id, hex: "#c1b0a1" } } };
  assert.deepEqual(withSurfaceTint(cab, "front", finish), { ...finish, hex: "#C1B0A1" });
  assert.equal(withSurfaceTint(cab, "body", finish), finish);
  assert.equal(withSurfaceTint(cab, "side", finish), finish);
  assert.equal(withSurfaceTint({ ...cab, finish: { front: "lightoak" } }, "front", finish), finish);
});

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

test("사진의 결 방향·굵기와 석재 결 색은 해당 마감에서만 반영한다", () => {
  const finish = { id: "marble_white", kind: "stone_veined", hex: "#e2dfdb", vein_hex: "#999999" };
  const tint = { id: finish.id, hex: "#d6d3cf", grain: "diag", pattern: "bold", detail_hex: "#867b73" };
  const cab = { finish: { top: finish.id }, finish_tints: { top: tint } };
  assert.deepEqual(withSurfaceTint(cab, "top", finish),
    { ...finish, hex: "#D6D3CF", grain: "diag", pattern: "bold", vein_hex: "#867B73" });
  assert.equal(matSpec({ kind: "metal", id: "steel_panel_brushed" }).map, "brushed");
  assert.equal(withSurfaceTint({ ...cab, finish: { top: "stone_white" } }, "top", finish), finish);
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
