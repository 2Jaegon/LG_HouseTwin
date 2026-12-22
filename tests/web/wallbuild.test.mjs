// 벽면 맞춤가구를 하나씩 조립하는 편집기의 화면 계산 (apps/web/js/wallbuild.js). 실행: node --test tests/web/
// 정면도 좌표 s(mm): 방 안에서 벽을 봤을 때 왼쪽 끝 0.
import test from "node:test";
import assert from "node:assert/strict";
import { josa, snapS, placeable, nextState, firstChips, swapKinds } from "../../apps/web/js/wallbuild.js";

test("끌어 옮길 때 옆 장 모서리 가까이 가면 붙고, 아니면 10 mm 단위로", () => {
  const others = [[0, 600], [1500, 2100]];
  assert.equal(snapS(620, 600, others, 4000), 600);    // 왼쪽 장 오른쪽 면에 붙음
  assert.equal(snapS(888, 600, others, 4000), 900);    // 오른쪽 장 왼쪽 면(1500)에 내 오른쪽 면이 붙음
  assert.equal(snapS(1103, 600, others, 4000), 1100);  // 10 mm 단위
  assert.equal(snapS(3420, 600, others, 4000), 3400);  // 벽 끝에 붙음
  assert.equal(snapS(-30, 600, others, 4000), 0);
});

test("놓을 수 있는 구간: 하부는 문을 빼고, 상부는 창까지 뺀다. 너무 짧은 틈은 버린다", () => {
  const rep = { wall: { length_mm: 4000 },
    usage: { base: { free: [[600, 4000]] }, wall: { free: [[0, 4000]] } },
    openings: [{ type: "door", s0: 3000, s1: 3900, y0: 0, y1: 2100 }, { type: "window", s0: 1000, s1: 2000, y0: 1000, y1: 2200 }] };
  assert.deepEqual(placeable(rep, "base"), [[600, 3000]]);
  assert.deepEqual(placeable(rep, "wall"), [[0, 1000], [2000, 3000]]);
});

test("필수 구성 상태 이름: 배치됨과 설치 조건 확인됨은 다르다", () => {
  assert.equal(nextState("placed"), "배치됨");
  assert.equal(nextState("checked"), "설치 조건 확인됨");
  assert.equal(nextState("kept"), "기존 것 유지");
  assert.equal(nextState("missing"), "아직 없음");
});

test("조사는 받침을 따른다", () => {
  assert.equal(josa("선반형 팬트리", "을를"), "선반형 팬트리를");
  assert.equal(josa("싱크 하부장 800", "을를"), "싱크 하부장 800을");
  assert.equal(josa("냉장고 위 수납장", "을를"), "냉장고 위 수납장을");
});

test("먼저 넣을 가전 칩: 빌트인으로 넣을 수 있는 가전만, 같은 모델은 하나로 묶어 개수를 붙인다", () => {
  const placed = [
    { placement_id: "a", sku: "FRIDGE_GEN" }, { placement_id: "b", sku: "FRIDGE_GEN" }, { placement_id: "c", sku: "FRIDGE_GEN" },
    { placement_id: "d", sku: "DW_BI" }, { placement_id: "e", sku: "FIT_MAX" },
    { placement_id: "f", sku: "DW_BI" },
    { placement_id: "g", sku: "decor:sofa" }, { placement_id: "h", sku: "CAB", cab: { kind: "base" } }, { placement_id: "i", sku: "DW_BI", in_cab: "h" },
  ];
  const fits = (sku) => sku === "DW_BI" || sku === "FIT_MAX"; // 빌트인·빌트인 핏이고 들어갈 칸이 있는 것
  assert.deepEqual(firstChips(placed, fits), [
    { sku: "DW_BI", id: "d", count: 2 },
    { sku: "FIT_MAX", id: "e", count: 1 },
  ]);
});

// 편집기 '고른 장 → 종류': 서버 kinds는 host가 늘 배열이라(빈 배열도) 빈 배열을 '가전 장 아님'으로 봐야 한다.
// 배포 사이트에서 host: [] 때문에 목록이 늘 비어 팬트리를 유리장으로 못 바꿨다.
test("swapKinds: 키큰장은 키큰장끼리, 하부장은 하부장끼리, 가전 장·거실장은 빼고", () => {
  const kinds = {
    tall: { band: "tall", host: [] }, glass_tall: { band: "tall", host: [] }, base: { band: "base", host: [] },
    drawer: { band: "base", host: [] }, glass_wall: { band: "wall", host: [] }, wall: { band: "wall", host: [] },
    fridge: { band: "tall", host: ["refrigerator"] },
  };
  const presets = [
    { id: "tall_pantry", kind: "tall" }, { id: "tall_glass", kind: "glass_tall" }, { id: "living_glass", kind: "glass_tall" },
    { id: "base_door", kind: "base" }, { id: "base_drawer3", kind: "drawer" }, { id: "wall_glass", kind: "glass_wall" },
    { id: "wall_door", kind: "wall" }, { id: "bay_fridge", kind: "fridge", bay: true },
    { id: "wardrobe_hang", kind: "tall", room: "bedroom" }, { id: "shoe_tall", kind: "tall", room: "entrance" },
  ];
  const ids = (cab) => swapKinds(presets, kinds, cab).map((p) => p.id);
  assert.deepEqual(ids({ type: "tall", tier: "base", preset: "tall_pantry" }), ["tall_glass"]);
  assert.deepEqual(ids({ type: "storage", tier: "base", preset: "base_door" }), ["base_drawer3"]);
  assert.deepEqual(ids({ type: "upper", tier: "wall", preset: "wall_door" }), ["wall_glass"]);
});

test("setRows: 방 세트 응답을 저장 안 한 장 줄로 (자리·폭·높이는 서버 값 그대로)", async () => {
  const { setRows } = await import("../../apps/web/js/wallbuild.js");
  let n = 0;
  const res = { rows: { base: [{ preset: "wardrobe_hang", outer_mm: { w: 1000, h: 2360 }, s_mm: 120 },
                               { preset: "wardrobe_shelf", outer_mm: { w: 750, h: 2360 }, s_mm: 1120 }], wall: [] } };
  const rows = setRows(res, () => `u${++n}`);
  assert.deepEqual(rows.base, [
    { uid: "u1", preset: "wardrobe_hang", outer_mm: { w: 1000, h: 2360 }, s_mm: 120, fill: true },
    { uid: "u2", preset: "wardrobe_shelf", outer_mm: { w: 750, h: 2360 }, s_mm: 1120, fill: true },
  ]);
  assert.deepEqual(rows.wall, []);
  assert.deepEqual(setRows({ rows: { base: [], wall: [] } }, () => "x"), { base: [], wall: [] });
  assert.deepEqual(setRows(null, () => "x"), { base: [], wall: [] });
});

test("setRows: 하우니 맞춤장 안의 가전 칸(app)·문 색(finish)도 넘긴다. 가전 칸 크기는 서버가 모델로 잰다", async () => {
  const { setRows } = await import("../../apps/web/js/wallbuild.js");
  const res = { rows: { base: [{ preset: "bay_fridge", app: { sku: "G646GBB341" }, finish: { front: "lightoak" }, s_mm: 70 },
                               { preset: "tall_pantry", outer_mm: { w: 600, h: 2200 }, finish: { front: "lightoak" }, s_mm: 1025 }], wall: [] } };
  const rows = setRows(res, () => "u");
  assert.deepEqual(rows.base[0], { uid: "u", preset: "bay_fridge", app: { sku: "G646GBB341" }, finish: { front: "lightoak" }, s_mm: 70, fill: true });
  assert.deepEqual(rows.base[1].finish, { front: "lightoak" });
});

test("setRows: 천장이 낮아 줄인 가전 칸 위 수납장(parts)도 그대로 넘긴다", async () => {
  const { setRows } = await import("../../apps/web/js/wallbuild.js");
  const res = { rows: { base: [{ preset: "bay_laundry", outer_mm: { w: 800, h: 2240 }, parts: { upper_h: 290 }, s_mm: 0 }], wall: [] } };
  assert.deepEqual(setRows(res, () => "u").base[0], { uid: "u", preset: "bay_laundry", outer_mm: { w: 800, h: 2240 }, parts: { upper_h: 290 }, s_mm: 0, fill: true });
});

test("setRows: 주방 한 줄의 틈막이판(kind)·상부장 높이(base_mm)·천장 마감 여부(fill)도 서버 값 그대로", async () => {
  const { setRows } = await import("../../apps/web/js/wallbuild.js");
  const res = { rows: {
    base: [{ kind: "filler", outer_mm: { w: 50, h: 870, d: 600 }, s_mm: 0, fill: false },
           { preset: "sink_800", parts: { end_l: 0 }, s_mm: 50, fill: false }],
    wall: [{ preset: "bay_hood", base_mm: 1600, s_mm: 1650, fill: false }] } };
  const rows = setRows(res, () => "u");
  assert.deepEqual(rows.base[0], { uid: "u", kind: "filler", outer_mm: { w: 50, h: 870, d: 600 }, s_mm: 0, fill: false });
  assert.equal(rows.base[1].fill, false);
  assert.deepEqual(rows.wall[0], { uid: "u", preset: "bay_hood", base_mm: 1600, s_mm: 1650, fill: false });
});

test("장 안 가전만 옮기는 단추는 그 가전 이름을 쓴다 (식기세척기 장에 '냉장고'가 뜨지 않게)", async () => {
  const { moveOutLabel } = await import("../../apps/web/js/wallbuild.js");
  assert.equal(moveOutLabel("식기세척기"), "식기세척기만 옮기기");
  assert.equal(moveOutLabel("냉장고"), "냉장고만 옮기기");
  assert.equal(moveOutLabel(undefined), "안의 가전만 옮기기");
});

test("넣을 가전 목록은 모델명과 다른 점만 보인다 (같은 이름 23줄 대신)", async () => {
  const { optionNames } = await import("../../apps/web/js/wallbuild.js");
  const list = [
    { sku: "DUE6BGL", name: "LG 디오스 오브제컬렉션 식기세척기 (빌트인/14인용)" },
    { sku: "DUE5BGE", name: "LG 디오스 오브제컬렉션 식기세척기 (빌트인/12인용)" },
    { sku: "DUE6BGM", name: "LG 디오스 오브제컬렉션 식기세척기 (빌트인/14인용)" },
  ];
  assert.deepEqual(optionNames(list), ["DUE6BGL · 14인용", "DUE5BGE · 12인용", "DUE6BGM · 14인용"]);
  // 하나뿐이면 이름을 줄이지 않는다
  assert.deepEqual(optionNames(list.slice(0, 1)), ["LG 디오스 오브제컬렉션 식기세척기 (빌트인/14인용) · DUE6BGL"]);
});
