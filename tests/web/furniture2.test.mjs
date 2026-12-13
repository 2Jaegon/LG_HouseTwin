// v2 가구 카탈로그 (apps/web/js/furniture2.js, apps/web/js/rigs/furniture2.js). 실행: node --test tests/web/*.test.mjs
// 편집기 가구 탭이 catalog.json(스키마 3)으로 목록·크기 선택·3D 모델·문 열기를 만든다. 서버도 같은 파일로 판정한다 (core/furniture2.py)
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { decorFromCatalog, variantsOf, categoriesOf, loadFurniture2, registerF2, f2Of, ensureF2, dimsText, SIZE_LABEL } from "../../apps/web/js/furniture2.js";
import { f2Parts, createF2Controller } from "../../apps/web/js/rigs/furniture2.js";
import { driveRig } from "../../apps/web/js/rigs/parts.js";

const CATALOG = JSON.parse(fs.readFileSync(new URL("../../apps/web/models/furniture2/catalog.json", import.meta.url), "utf8"));
const BASE = "models/furniture2/";
const near = (a, b) => Math.abs(a - b) < 1e-9;

test("바닥에 놓는 가구는 전부 decor:<id>로 들어오고 치수는 mm 그대로 (폭·높이·깊이)", () => {
  const list = decorFromCatalog(CATALOG, BASE);
  const floor = CATALOG.assets.filter((a) => a.mounting === "floor");
  assert.equal(list.length, floor.length);
  const it = list.find((d) => d.sku === "decor:storage_metal_modular_white_m");
  assert.deepEqual(it.size_mm, { w: 2328.6, h: 992.5, d: 399.8 });
  assert.equal(it.group, "storage");
  assert.equal(it.listed, false); // 기본 가구 칸에는 안 나오고 v2 칸에서만 고른다
  assert.equal(it.v2.glb, BASE + "models/storage_metal_modular_white_m/storage_metal_modular_white_m.glb");
  assert.equal(it.v2.thumb, BASE + "previews/metal_modular_white.webp");
  assert.equal(it.v2.size, "m");
  assert.deepEqual(it.v2.motions, CATALOG.assets.find((a) => a.id === "storage_metal_modular_white_m").motions);
  assert.ok(it.v2.motions.length >= 4);
});

test("벽에 거는 가구는 아직 목록에 안 나온다 (서버 벽걸이 판정이 붙은 뒤)", () => {
  const list = decorFromCatalog(CATALOG, BASE);
  assert.ok(!list.some((d) => d.sku.startsWith("decor:cupboard_upper_shelf_white")));
  assert.ok(!list.some((d) => d.sku.startsWith("decor:tv_console_floating_white")));
});

test("다른 스키마는 받지 않는다", () => {
  assert.throws(() => decorFromCatalog({ schemaVersion: 2, assets: [] }, BASE), /스키마/);
});

test("형태(variant)마다 타일 하나, 그 안에 S·M·L", () => {
  const list = decorFromCatalog(CATALOG, BASE);
  const vs = variantsOf(list, { category: "storage" });
  const metal = vs.find((v) => v.variant === "metal_modular_white");
  assert.deepEqual(Object.keys(metal.sizes), ["s", "m", "l"]);
  assert.equal(metal.sizes.l.sku, "decor:storage_metal_modular_white_l");
  assert.equal(metal.thumb, BASE + "previews/metal_modular_white.webp");
  assert.ok(vs.every((v) => v.category === "storage"));
  assert.deepEqual(SIZE_LABEL, { s: "S", m: "M", l: "L" });
});

test("가구 탭·수납 탭마다 분류 칩: 있는 분류만, 정해 둔 순서로", () => {
  const list = decorFromCatalog(CATALOG, BASE);
  assert.deepEqual(categoriesOf(list, "furniture").map((c) => c.key), ["sofa", "armchair", "chair", "dining_table", "coffee_table"]);
  assert.deepEqual(categoriesOf(list, "storage").map((c) => c.key), ["tv_console", "storage", "island"]);
  assert.equal(categoriesOf(list, "storage")[0].label, "TV장");
});

test("좌석 가구는 몇 인용인지 배지, 치수 글자는 폭×깊이×높이", () => {
  const list = decorFromCatalog(CATALOG, BASE);
  const sofa = list.find((d) => d.sku === "decor:sofa_slim_cream_s");
  assert.equal(sofa.v2.seatLabel, "2인용");
  assert.equal(dimsText(sofa), "1900×853×790 mm");
  assert.equal(list.find((d) => d.sku === "decor:storage_metal_modular_white_m").v2.seatLabel, null);
});

test("로더: 카탈로그를 받아 등록하고, 못 받으면 빈 목록 (편집기는 기본 가구로 계속)", async () => {
  const ok = async () => ({ ok: true, json: async () => CATALOG });
  const list = await loadFurniture2(BASE, ok);
  assert.ok(list.length > 100);
  registerF2(list);
  assert.equal(f2Of("decor:sofa_slim_cream_m").v2.variant, "slim_cream");
  assert.equal(f2Of("decor:sofa"), null);
  const bad = async () => ({ ok: false, status: 404 });
  assert.deepEqual(await loadFurniture2(BASE, bad), []);
});

// ---- 문 열기: motions (hinge = 노드 rotation[axis], slide = 노드 position[axis]) ----
const node = (name) => ({ name, rotation: { x: 0, y: 0, z: 0 }, position: { x: 0, y: 0, z: 0 } });
const fakeRoot = (names) => {
  const m = new Map(names.map((n) => [n, node(n)]));
  return { nodes: m, getObjectByName: (n) => m.get(n) ?? null };
};
const motionsOf = (id) => CATALOG.assets.find((a) => a.id === id).motions;

test("경첩 문: 문마다 0~90°, 열린 쪽(±π/2)은 카탈로그 그대로", () => {
  const motions = motionsOf("storage_tall_white_m");
  const parts = f2Parts(motions);
  assert.ok(parts.length >= 2 && parts.every((p) => p.kind === "door" && p.max === 90 && p.official === false));
  assert.equal(parts[0].label, "문 1");
  const root = fakeRoot(motions.map((m) => m.node));
  const c = createF2Controller(root, motions);
  c.setDoor(motions[0].node, 90);
  assert.ok(near(root.nodes.get(motions[0].node).rotation.y, motions[0].open));
  c.setDoor(motions[0].node, 45);
  assert.ok(near(root.nodes.get(motions[0].node).rotation.y, motions[0].open / 2));
});

test("아래 경첩 플랩 문(Door_XX_axis + worldAxis X)도 노드 rotation.y로 열린다 (부모 축이 돌려 둠)", () => {
  const motions = motionsOf("storage_metal_modular_white_m");
  assert.equal(motions[0].pivot, "bottom_flap");
  assert.equal(f2Parts(motions)[0].label, "플랩 문 1");
  const root = fakeRoot(motions.map((m) => m.node));
  const c = createF2Controller(root, motions);
  c.openAll();
  for (const m of motions) assert.ok(near(root.nodes.get(m.node).rotation.y, m.open));
  c.closeAll();
  for (const m of motions) assert.ok(near(root.nodes.get(m.node).rotation.y, 0));
});

test("미닫이 문은 옆으로, 서랍은 앞으로 (position[axis] += open × 열린 정도)", () => {
  const motions = motionsOf("storage_string_modular_m");
  const parts = f2Parts(motions);
  const slide = parts.find((p) => p.id === "Sliding_upper_0"), drawer = parts.find((p) => p.id === "Lower_drawer_0");
  assert.equal(slide.kind, "door");
  assert.equal(slide.label, "위 미닫이 문 1");
  assert.equal(drawer.kind, "drawer");
  assert.equal(drawer.label, "아래 서랍 1");
  assert.equal(drawer.door, null);
  const root = fakeRoot(motions.map((m) => m.node));
  const c = createF2Controller(root, motions);
  c.setDoor("Sliding_upper_0", 1);
  assert.ok(near(root.nodes.get("Sliding_upper_0").position.x, 0.444));
  assert.ok(near(c.setDrawer("Lower_drawer_0", 0.5), 0.5));
  assert.ok(near(root.nodes.get("Lower_drawer_0").position.z, 0.234 / 2));
});

test("천천히 열 때는 update로 다가가고, 치우면 닫힌다", () => {
  const motions = motionsOf("storage_tall_white_m");
  const root = fakeRoot(motions.map((m) => m.node)), n = root.nodes.get(motions[0].node);
  const c = createF2Controller(root, motions);
  c.setDoor(motions[0].node, 90, { animate: true });
  assert.ok(near(n.rotation.y, 0));
  c.update(0.05);
  assert.ok(Math.abs(n.rotation.y) > 0 && Math.abs(n.rotation.y) < Math.abs(motions[0].open));
  for (let i = 0; i < 40; i++) c.update(0.05);
  assert.ok(near(n.rotation.y, motions[0].open));
  c.dispose();
  assert.ok(near(n.rotation.y, 0));
});

test("모델에 없는 노드는 건너뛰고, 문 열어 보기 운전자(driveRig)와 그대로 붙는다", () => {
  const motions = motionsOf("storage_string_modular_m");
  const root = fakeRoot(["Sliding_upper_0"]);
  const c = createF2Controller(root, motions);
  const d = driveRig(c, f2Parts(motions));
  d.setAll(true);
  for (let i = 0; i < 40; i++) d.update(0.05);
  assert.ok(near(root.nodes.get("Sliding_upper_0").position.x, 0.444));
  assert.equal(d.anyOpen(), true);
  d.set("Lower_drawer_0", 1);
  assert.equal(d.state().Lower_drawer_0, 1);
});

test("ensureF2: 여러 화면이 불러도 카탈로그는 한 번만 받는다", async () => {
  let calls = 0;
  const f = async () => { calls += 1; return { ok: true, json: async () => CATALOG }; };
  const [a, b] = await Promise.all([ensureF2(BASE, f), ensureF2(BASE, f)]);
  assert.equal(calls, 1);
  assert.equal(a, b);
  assert.ok(f2Of("decor:storage_tall_white_m"));
});
