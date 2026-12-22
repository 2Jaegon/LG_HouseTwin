// 내 짐: 스캔 물건·보유 가전·치수로 만든 모의 가전을 모으고, 이 집에 어떻게 있는지 (apps/web/js/belongings.js)
import { test } from "node:test";
import assert from "node:assert/strict";
import { scanCandidates, ownedCandidates, itemFromScan, itemFromOwned, customItem, mineRows, sizeText, mergeItems, loadLocal, saveLocal,
  CUSTOM_KINDS, skuOf } from "../../apps/web/js/belongings.js";

const objects = [
  { object_id: "o1", category: "refrigerator", bbox_m: { w: 0.9, h: 1.8, d: 0.7 } },
  { object_id: "o2", category: "chair", bbox_m: { w: 0.5, h: 0.85, d: 0.5 } },
  { object_id: "o3", category: "chair", bbox_m: { w: 0.5, h: 0.85, d: 0.5 } },
  { object_id: "o4", category: "toilet", bbox_m: { w: 0.4, h: 0.7, d: 0.7 } },
  { object_id: "o5", category: "sink", bbox_m: { w: 1.2, h: 0.9, d: 0.6 } },
];

test("스캔 물건 중 들고 갈 수 있는 것만 짐 후보가 된다 (변기·싱크대는 집에 붙은 것)", () => {
  const c = scanCandidates(objects, { pid: "p1", items: [], hidden: [] });
  assert.deepEqual(c.map((x) => x.object_id), ["o1", "o2", "o3"]);
  assert.deepEqual(c.map((x) => x.label), ["냉장고", "의자 1", "의자 2"]);
});

test("벽에 붙여 짠 장·도면 붙박이·매단 장은 가구여도 짐이 아니다. 가전은 붙박이여도 후보로 둔다", () => {
  const built = [
    { object_id: "s1", category: "storage", position: [0, 0.45, 0], bbox_m: { w: 0.6, h: 0.9, d: 1.2 }, scan_depth_m: 0.6 },
    { object_id: "s2", category: "storage", position: [0, 0.45, 0], bbox_m: { w: 1, h: 0.9, d: 0.6 }, plan_builtin: { id: "pb1" } },
    { object_id: "s3", category: "storage", position: [0, 1.9, 0], bbox_m: { w: 1, h: 0.7, d: 0.35 } },
    { object_id: "s4", category: "storage", position: [0, 0.45, 0], bbox_m: { w: 0.8, h: 0.9, d: 0.6 }, lidar: { counter_height_m: 0.9 } },
    { object_id: "s5", category: "storage", position: [0, 1, 0], bbox_m: { w: 1.2, h: 2, d: 0.6 } },
    { object_id: "s6", category: "storage", position: [0, 0.45, 0], bbox_m: { w: 0.8, h: 0.9, d: 0.6 } },
    { object_id: "a1", category: "oven", position: [0, 1.28, 0], bbox_m: { w: 0.6, h: 0.55, d: 0.6 }, scan_depth_m: 0.6 },
  ];
  const c = scanCandidates(built, { pid: "p1", items: [], hidden: [], joined: ["s6"] });
  assert.deepEqual(c.map((x) => x.object_id), ["s5", "a1"]);
});

test("이미 담은 스캔 물건은 담았다고 표시하고, 치운 물건은 치웠다고 표시한다", () => {
  const items = [itemFromScan(scanCandidates(objects, { pid: "p1", items: [], hidden: [] })[0], { pid: "p1", home: "지금 집" }, "b1")];
  const c = scanCandidates(objects, { pid: "p1", items, hidden: ["o2"] });
  assert.equal(c[0].taken, true);
  assert.equal(c[1].hidden, true);
  assert.equal(c[2].taken, false);
});

test("스캔에서 담은 짐은 스캔 크기와 어느 집에서 왔는지를 남긴다", () => {
  const it = itemFromScan(scanCandidates(objects, { pid: "p1", items: [], hidden: [] })[0], { pid: "p1", home: "지금 집" }, "b1");
  assert.deepEqual(it, { id: "b1", kind: "scan", category: "refrigerator", label: "냉장고", size_m: [0.9, 1.8, 0.7],
    from: { pid: "p1", object_id: "o1", home: "지금 집" } });
  assert.equal(skuOf(it), "decor:refrigerator");
});

test("보유 가전은 놓을 모양이 있는 종류만 짐 후보가 된다", () => {
  const owned = [{ id: "own1", category: "kimchi_refrigerator", size_m: [0.6, 1.8, 0.7], model: "Z330" },
    { id: "own2", category: "water_purifier", size_m: [0.2, 0.4, 0.4] },
    { id: "own3", category: "dryer", size_m: [0.686, 0.99, 0.83] }];
  const c = ownedCandidates(owned, { pid: "p1", items: [] });
  assert.deepEqual(c.map((x) => [x.owned_id, x.category, x.label]), [["own1", "refrigerator", "김치냉장고 Z330"], ["own3", "washer_dryer", "건조기"]]);
  const it = itemFromOwned(c[0], { pid: "p1", home: "지금 집" }, "b2");
  assert.equal(it.kind, "owned");
  assert.deepEqual(it.from, { pid: "p1", owned_id: "own1", home: "지금 집" });
});

test("모의 가전은 종류와 가로·높이·깊이 mm로 만든다", () => {
  const kimchi = CUSTOM_KINDS.find((k) => k.label === "김치냉장고");
  const r = customItem({ kind: kimchi.key, label: "", w: "795", h: "1860", d: "  800" }, "b3");
  assert.equal(r.ok, true);
  assert.deepEqual(r.item, { id: "b3", kind: "custom", category: "refrigerator", label: "김치냉장고", size_m: [0.795, 1.86, 0.8] });
  assert.equal(customItem({ kind: kimchi.key, label: "우리 냉장고", w: 795, h: 1860, d: 800 }, "b4").item.label, "우리 냉장고");
});

test("모의 가전 치수가 비었거나 말이 안 되면 무엇이 틀렸는지 알려 준다", () => {
  const k = CUSTOM_KINDS[0].key;
  assert.deepEqual(customItem({ kind: k, w: "", h: 1800, d: 700 }, "x"), { ok: false, error: "가로를 mm로 넣어 주세요" });
  assert.deepEqual(customItem({ kind: k, w: 900, h: 30, d: 700 }, "x"), { ok: false, error: "높이는 50~5000 mm 사이로 넣어 주세요" });
  assert.equal(customItem({ kind: "spaceship", w: 900, h: 900, d: 700 }, "x").ok, false);
});

test("짐마다 이 집에서의 상태: 놓은 개수, 스캔 그 자리에 있는지·치웠는지", () => {
  const items = [
    { id: "b1", kind: "scan", category: "refrigerator", label: "냉장고", size_m: [0.9, 1.8, 0.7], from: { pid: "p1", object_id: "o1" } },
    { id: "b2", kind: "scan", category: "sofa", label: "소파", size_m: [2, 0.8, 0.9], from: { pid: "p1", object_id: "o9" } },
    { id: "b3", kind: "custom", category: "dishwasher", label: "식기세척기", size_m: [0.6, 0.85, 0.6] },
  ];
  const placements = [{ placement_id: "pl1", sku: "decor:dishwasher", mine_id: "b3" }];
  const here = mineRows(items, { pid: "p1", placements, hidden: ["o9"] });
  assert.deepEqual(here.map((r) => r.state), ["scan", "away", "placed"]);
  assert.equal(here[2].placed[0], "pl1");
  const there = mineRows(items, { pid: "p2", placements: [], hidden: [] });
  assert.deepEqual(there.map((r) => r.state), ["none", "none", "none"]);
});

test("크기는 cm로 읽기 쉽게", () => {
  assert.equal(sizeText([0.912, 1.86, 0.93]), "91 × 186 × 93 cm");
});

test("계정 목록과 이 기기 목록을 합칠 때 같은 짐은 한 번만, 계정 것이 먼저", () => {
  const a = [{ id: "b1", label: "계정" }], b = [{ id: "b1", label: "기기" }, { id: "b2", label: "기기만" }];
  assert.deepEqual(mergeItems(a, b).map((x) => x.label), ["계정", "기기만"]);
});

test("이 기기에 저장하고 다시 읽는다. 깨진 값은 빈 목록", () => {
  const box = new Map(), storage = { getItem: (k) => box.get(k) ?? null, setItem: (k, v) => box.set(k, v) };
  saveLocal(storage, [{ id: "b1" }]);
  assert.deepEqual(loadLocal(storage), [{ id: "b1" }]);
  box.set([...box.keys()][0], "{깨짐");
  assert.deepEqual(loadLocal(storage), []);
});
