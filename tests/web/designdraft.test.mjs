// 하우니와 설계하기: 왼쪽 패널과 채팅이 같이 고치는 설계 초안 (apps/web/js/designdraft.js). 실행: node --test tests/web/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { applyPatch, designPanelHtml, designSummary, draftOf, existingAppliances, planSkus, priceSplit, restoreDraft, reuseIds, setExisting, touch } from "../../apps/web/js/designdraft.js";
import { newFlow, planRequest, planReady, setScope, setZone } from "../../apps/web/js/planflow.js";

const zone = { zone_id: "z1", purpose: "kitchen", polygon_m: [[0,0],[4,0],[4,3],[0,3]] };
const CAT = { F1: "refrigerator", F2: "refrigerator", D1: "dishwasher", C1: "cooktop" };
const PRICE = { F1: 2_000_000, F2: 2_500_000, D1: 1_000_000, C1: 800_000 };
const h = {
  nameOf: s => `모델${s}`, wallNo: w => Number(w.slice(1)), category: s => CAT[s], price: s => PRICE[s] ?? null,
  thumb: () => null, product: s => CAT[s] ? { sku: s, name: `모델${s}`, category: CAT[s] } : null,
};
const hauniFlow = () => { const fs = newFlow({}); fs.hauni = true; return fs; };

test("고른 기존 가전은 기본으로 그 자리 유지이고, 설계에는 이동 허용한 것만 들어간다", () => {
  const fs = hauniFlow();
  setExisting(fs, { id: "pl_1", sku: "F1" }, true);
  assert.deepEqual(fs.existing, { pl_1: { sku: "F1", mode: "keep" } });
  assert.deepEqual(planSkus(fs), []);                   // 유지: 장애물로만 본다
  assert.deepEqual(reuseIds(fs), []);
  setExisting(fs, { id: "pl_1", sku: "F1" }, true, "move");
  fs.skus = ["D1"];
  assert.deepEqual(planSkus(fs), ["D1", "F1"]);
  assert.deepEqual(reuseIds(fs), ["pl_1"]);
  setExisting(fs, { id: "pl_1", sku: "F1" }, true, "move"); // 다시 골라도 두 번 들어가지 않는다
  assert.deepEqual(planSkus(fs), ["D1", "F1"]);
  setExisting(fs, { id: "pl_1", sku: "F1" }, false);
  assert.deepEqual(fs.existing, {});
});

test("주방 설계에서 유지할 독립형 가전은 기본으로 재배치 후보에 넣는다", () => {
  const fs = hauniFlow();
  fs.areaFirst = true; setScope(fs, "kitchen"); setZone(fs, zone); fs.pickMode = "keep";
  const placements = [
    { placement_id: "fridge", sku: "F1", center_xz: [1, 1] },
    { placement_id: "built_in", sku: "F2", center_xz: [2, 1], in_cab: "cabinet" },
    { placement_id: "fixed", sku: "F2", center_xz: [3, 1], locked: true },
    { placement_id: "cook", sku: "C1", center_xz: [3, 2] },
    { placement_id: "planned_fridge", sku: "F2", center_xz: [1, 2], in_cab: "planned_cabinet" },
    { placement_id: "planned_cabinet", sku: "cab:fridge", center_xz: [1, 2], cab: {run:"auto_run"} },
    { placement_id: "locked_in_scene", sku: "F2", center_xz: [2, 2] },
  ];
  const scene = {locked:["locked_in_scene"], kitchen_assembly:{runs:[{run_id:"auto_run",planning_zone_id:"z1"}]}};
  const {target} = existingAppliances(placements, [], {polygon:zone.polygon_m, category:h.category, scene, zoneId:zone.zone_id});
  target.forEach(item => setExisting(fs, item, true));
  assert.deepEqual(reuseIds(fs), ["fridge", "planned_fridge"]);
  assert.deepEqual(planSkus(fs), ["F1", "F2"]);
  setExisting(fs, target[0], true, "keep");
  setExisting(fs, target[0], true);
  assert.deepEqual(reuseIds(fs), ["planned_fridge"]);
});

test("같은 모델 두 대는 놓인 물건마다 따로 고른다", () => {
  const fs = hauniFlow();
  setExisting(fs, { id: "pl_1", sku: "F1" }, true, "move");
  setExisting(fs, { id: "pl_2", sku: "F1" }, true, "keep");
  assert.deepEqual(planSkus(fs), ["F1"]);
  assert.deepEqual(reuseIds(fs), ["pl_1"]);
});

test("배치안 요청은 새로 살 가전 + 이동 허용 가전, 그리고 옮겨도 되는 가전 목록을 보낸다", () => {
  const fs = hauniFlow();
  setScope(fs, "kitchen"); setZone(fs, zone);
  fs.skus = ["D1"];
  setExisting(fs, { id: "pl_1", sku: "F1" }, true, "move");
  const req = planRequest(fs);
  assert.deepEqual(req.skus, ["D1", "F1"]);
  assert.deepEqual(req.reuse_ids, ["pl_1"]);
  assert.ok(planReady(fs));
  const plain = newFlow({ skus: ["D1"] }); setScope(plain, "kitchen"); setZone(plain, zone);
  assert.equal(planRequest(plain).reuse_ids, undefined); // 예전 진입은 그대로
});

test("기존 가전만 유지해도 배치안을 만들 수 있다", () => {
  const fs = hauniFlow();
  setScope(fs, "kitchen"); setZone(fs, zone);
  assert.equal(planReady(fs), false);
  setExisting(fs, { id: "pl_1", sku: "F1" }, true);
  assert.equal(planReady(fs), true);
});

test("새 구매 금액에는 이미 있는 가전을 넣지 않는다", () => {
  const fs = hauniFlow();
  fs.skus = ["D1", "C1"];
  setExisting(fs, { id: "pl_1", sku: "F1" }, true, "move");
  assert.deepEqual(priceSplit(fs, h), { total: 1_800_000, count: 2, unknown: 0, existing: 1 });
  fs.skus.push("X9");
  assert.equal(priceSplit(fs, h).unknown, 1); // 가격 모르는 모델은 0원으로 치지 않고 따로 센다
});

test("기존 가전 목록: 설계 공간 안 먼저, 다른 곳은 따로, 스캔에서만 찾은 가전은 확인 필요", () => {
  const placements = [
    { placement_id: "pl_1", sku: "F1", center_xz: [1, 1] },
    { placement_id: "pl_2", sku: "D1", center_xz: [9, 9] },
    { placement_id: "pl_3", sku: "decor:sofa", center_xz: [1, 1] },
    { placement_id: "pl_4", sku: "F2", center_xz: [1, 2], in_cab: "pl_9" },
    { placement_id: "pl_9", sku: "cab:fridge", cab: { kind: "fridge" }, center_xz: [1, 2] },
  ];
  const objects = [{ object_id: "o1", category: "refrigerator", center_xz: [2, 2] }, { object_id: "o2", category: "sofa", center_xz: [2, 2] }];
  const r = existingAppliances(placements, objects, { polygon: zone.polygon_m, category: s => CAT[s] });
  assert.deepEqual(r.target.map(x => x.id), ["pl_1", "pl_4"]);
  assert.deepEqual(r.other.map(x => x.id), ["pl_2"]);
  assert.deepEqual(r.unverified.map(x => x.id), ["o1"]);
});

test("채팅 조건은 왼쪽 초안을 바꾸고, 먼저 왼쪽에서 바꾼 것은 늦은 답이 덮지 않는다", () => {
  const fs = hauniFlow();
  const sent = fs.draftRev || 0;
  touch(fs, "scope"); setScope(fs, "wall");              // 하우니가 답하는 동안 왼쪽에서 벽 한 면을 골랐다
  const r = applyPatch(fs, { scope: "kitchen", categories: ["dishwasher"], construction: "keep" }, sent, h);
  assert.equal(fs.scope, "wall");
  assert.deepEqual(r.kept, ["scope"]);
  assert.deepEqual(fs.wanted, ["dishwasher"]);
  assert.equal(fs.construction, "keep");
  assert.equal(fs.cat, "dishwasher");                       // 가전 목록은 말한 종류부터
});

test("채팅이 말한 모델은 이미 담겨 있으면 또 담지 않는다", () => {
  const fs = hauniFlow(); fs.skus = ["D1"];
  applyPatch(fs, { skus: ["D1", "C1", "NOPE"] }, fs.draftRev || 0, h);
  assert.deepEqual(fs.skus, ["D1", "C1"]); // 카탈로그에 없는 모델은 넣지 않는다
});

test("처음부터는 고른 것을 모두 지우고, 미리보기 요청은 동작으로 돌려준다", () => {
  const fs = hauniFlow(); fs.skus = ["D1"]; fs.construction = "keep"; setExisting(fs, { id: "pl_1", sku: "F1" }, true);
  const r = applyPatch(fs, { reset: true, preview: true }, fs.draftRev || 0, h);
  assert.deepEqual(fs.skus, []); assert.deepEqual(fs.existing, {}); assert.equal(fs.construction, null);
  assert.ok(r.actions.includes("preview"));
});

test("초안은 저장했다가 같은 프로젝트에서 그대로 되살린다 (영역이 여러 개면 저장한 것만)", () => {
  const fs = hauniFlow();
  setScope(fs, "kitchen"); setZone(fs, zone); fs.skus = ["D1"]; fs.construction = "furniture"; fs.finish = ["화이트"];
  setExisting(fs, { id: "pl_1", sku: "F1" }, true, "move");
  const saved = JSON.parse(JSON.stringify(draftOf(fs)));
  const back = hauniFlow();
  restoreDraft(back, saved, { zones: [zone, { ...zone, zone_id: "z2" }] });
  assert.equal(back.scope, "kitchen"); assert.equal(back.zone.zone_id, "z1");
  assert.deepEqual(back.skus, ["D1"]); assert.equal(back.construction, "furniture"); assert.deepEqual(back.finish, ["화이트"]);
  assert.deepEqual(back.existing, { pl_1: { sku: "F1", mode: "move" } });
  const gone = hauniFlow();
  restoreDraft(gone, { ...saved, existing: { pl_1: { sku: "F1", mode: "move" } } }, { zones: [zone], alive: () => false });
  assert.deepEqual(gone.existing, {}); // 지운 가전은 초안에서도 뺀다
});

test("하우니에 보내는 요약은 아는 것만 담는다", () => {
  const fs = hauniFlow(); setScope(fs, "wall"); fs.skus = ["D1"]; setExisting(fs, { id: "pl_1", sku: "F1" }, true);
  fs.wanted = ["dishwasher"]; fs.skipped = ["finish"]; fs.asked = "priority";
  assert.deepEqual(designSummary(fs), { scope: "wall", skus: ["D1"], existing: 1, categories: ["dishwasher"], displayed_skus: [], construction: null,
    priority: null, finish: [], skipped: ["finish"], asked: "priority" });
});

test("'내 설계' 요약은 늘 맨 위에 있고, 상세를 열어도 남는다", () => {
  const fs = hauniFlow(); setScope(fs, "kitchen"); setZone(fs, { ...zone, name: "주방" }); fs.skus = ["D1"]; fs.construction = "utilities";
  setExisting(fs, { id: "pl_1", sku: "F1" }, true);
  let html = designPanelHtml(fs, h);
  assert.ok(html.startsWith('<section class="hd-mine"'));
  assert.match(html, /유지할 가전/); assert.match(html, /현재 자리 유지/); assert.match(html, /새로 살 가전/);
  assert.match(html, /1,000,000원/); assert.match(html, /전기·급배수 변경은 현장 확인이 필요해요/);
  fs.detail = "C1";
  html = designPanelHtml(fs, h);
  assert.ok(html.startsWith('<section class="hd-mine"'));
  assert.match(html, /data-hd-pick="C1"/);   // 보기와 고르기는 따로
  assert.match(html, /data-hd-detail-close/);
});
