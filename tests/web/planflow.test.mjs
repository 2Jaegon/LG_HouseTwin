// 가전 여러 개 → 범위 → 벽 → 배치안 (apps/web/js/planflow.js). 실행: node --test tests/web/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { addSku, dropSku, findPlan, flowHtml, newFlow, planRequest, runLabel, samePlanRequest, setScope, setWall } from "../../apps/web/js/planflow.js";
import { adjustmentDraft } from "../../apps/web/js/planclient.js";

const PRODS = { refrigerator: [{ sku: "F1", name: "냉장고 하나", color: "베이지" }], dishwasher: [{ sku: "D1", name: "식세기", color: null }], kimchi_refrigerator: [], cooktop: [{ sku: "C1", name: "인덕션", color: null }] };
const h = {
  nameOf: (s) => s, wallNo: (w) => Number(w.slice(1)),
  products: (c) => PRODS[c] || [], product: (s) => Object.values(PRODS).flat().find((p) => p.sku === s),
};
const plan = (id, over = {}) => ({ id, layout: "straight", layout_ko: "일자형", island: null, walls: [{ wall_id: "w1", roles: ["tall", "dishwasher", "cooktop"] }],
  apps: { fridges: [{ sku: "F1" }], dishwasher: { sku: "D1" }, cooktop: { sku: "C1" } }, unplaced: [], replaces: [], notes: [], checks: [], ...over });

test("조정안은 선택 모델과 조치를 보여 주며 미리보기·적용 대상으로 찾을 수 없다", () => {
  const fs = newFlow(); addSku(fs, "F1"); setScope(fs, "wall"); setWall(fs, "w1");
  const draft = adjustmentDraft(planRequest(fs), ["500 mm 부족"]);
  fs.plans = { scope: "wall", candidates: [], partial: [], excluded: [], not_placed: [], adjustments: [draft] };
  const html = flowHtml(fs, h);
  assert.match(html, /조정안 1개/);
  assert.match(html, /배치 위치 미확정/);
  assert.match(html, /500 mm 부족/);
  assert.match(html, /F1/);
  assert.doesNotMatch(html, /data-pf-card|data-pf-apply/);
  assert.equal(findPlan(fs, draft.id), null);
});

test("공사 검토안과 호환 초안은 표시하지만 적용을 활성화하지 않는다", () => {
  const fs = newFlow(); addSku(fs, "F1"); setScope(fs, "wall"); setWall(fs, "w1");
  fs.plans = { scope: "wall", candidates: [plan("legacy", { can_apply: false })], partial: [], excluded: [], not_placed: [], work_plans: [plan("work")] };
  for (const id of ["legacy", "work"]) {
    fs.previewId = id;
    assert.doesNotMatch(flowHtml(fs, h), /data-pf-apply/);
    assert.equal(findPlan(fs, id).can_apply, false);
  }
  assert.match(flowHtml(fs, h), /공사 검토안 1개/);
});

test("계산 중 SKU나 벽을 바꿨다가 되돌려도 이전 요청 버전은 폐기된다", () => {
  const fs = newFlow(); addSku(fs, "F1"); setScope(fs, "wall"); setWall(fs, "w1");
  const req = planRequest(fs), version = fs.requestSeq;
  addSku(fs, "D1");
  assert.equal(samePlanRequest(fs, req), false);
  dropSku(fs, "D1");
  assert.equal(samePlanRequest(fs, req), true);
  assert.notEqual(fs.requestSeq, version);
  setWall(fs, "w2");
  assert.equal(samePlanRequest(fs, req), false);
});

test("가전부터: 제품 선택 전에는 범위·벽·배치안을 만들지 않는다", () => {
  const fs = newFlow();
  const html = flowHtml(fs, h);
  assert.match(html, /놓을 가전 먼저 선택/);
  assert.doesNotMatch(html, /data-pf-scope|data-pf-run/);
  assert.doesNotMatch(html, /벽 고르기/);
  assert.equal(setWall(fs, "w1"), false); // 범위 전에는 벽을 눌러도 아무것도 안 정한다
  assert.equal(fs.wall_id, null);
  addSku(fs, "F1");
  assert.match(flowHtml(fs, h), /주방 전체 꾸미기/);
  assert.match(flowHtml(fs, h), /벽 한 면 꾸미기/);
});

test("여러 가전을 고르고, 범위·벽을 바꿔도 목록은 남고 배치안만 지운다", () => {
  const fs = newFlow();
  setScope(fs, "kitchen"); setWall(fs, "w1");
  addSku(fs, "F1"); addSku(fs, "D1"); addSku(fs, "C1"); addSku(fs, "F1");
  assert.deepEqual(fs.skus, ["F1", "D1", "C1"]); // 같은 모델은 한 번만, 앞 선택이 사라지지 않는다
  fs.plans = { candidates: [], partial: [] };
  setScope(fs, "wall");
  assert.equal(fs.plans, null);
  assert.deepEqual(fs.skus, ["F1", "D1", "C1"]);
  fs.plans = { candidates: [], partial: [] };
  setWall(fs, "w2");
  assert.equal(fs.plans, null);
  assert.deepEqual(planRequest(fs), { scope: "wall", wall_id: "w2", skus: ["F1", "D1", "C1"] }); // 세 SKU 다 엔진으로
  dropSku(fs, "D1");
  assert.deepEqual(fs.skus, ["F1", "C1"]);
  const html = flowHtml(fs, h);
  assert.match(html, /선택한 가전 2개/);
  assert.match(html, /이 벽 배치안 보기/);
});

test("버튼 이름은 범위를 따른다", () => {
  assert.equal(runLabel("kitchen"), "주방 전체 배치안 보기");
  assert.equal(runLabel("wall"), "이 벽 배치안 보기");
});

test("배치안 카드: 미리보기 중인 카드에만 적용 버튼, 일부만 넣은 안은 따로, 막힌 까닭을 보여 준다", () => {
  const fs = newFlow();
  addSku(fs, "F1"); addSku(fs, "D1"); addSku(fs, "C1");
  setScope(fs, "wall"); setWall(fs, "w1");
  fs.plans = { scope: "wall", walls_allowed: ["w1"], walls_from: "wall", not_placed: [{ sku: "D2", why: "식기세척기는 한 주방에 1대만 배치해요" }], note: null, excluded: [],
    candidates: [plan("a"), plan("b", { replaces: [{ wall_id: "w2", label: "벽 2의 기존 장 3개를 새 배치로 바꿔요" }] })],
    partial: [plan("p", { unplaced: [{ sku: "C1", why: "함께 놓을 자리가 모자라요" }] })] };
  let html = flowHtml(fs, h);
  assert.doesNotMatch(html, /이 배치안 적용/); // 카드를 누르기 전에는 적용 버튼이 없다
  assert.match(html, /1대만/);
  assert.match(html, /벽 2의 기존 장 3개를 새 배치로 바꿔요/);
  assert.match(html, /일부 가전만 넣은 안 1개/);
  fs.previewId = "a";
  html = flowHtml(fs, h);
  assert.equal((html.match(/data-pf-apply/g) || []).length, 1);
  assert.equal(findPlan(fs, "p").unplaced[0].sku, "C1");
  fs.plans = { ...fs.plans, candidates: [], partial: [], note: "고른 가전을 이 벽에 한꺼번에 놓을 자리가 없어요", excluded: [{ layout_ko: "일자형", why: "1,114 mm가 더 필요해요" }] };
  html = flowHtml(fs, h);
  assert.match(html, /한꺼번에 놓을 자리가 없어요/); // 빈 화면으로 끝내지 않는다
  assert.match(html, /1,114 mm/);
});

test("온보딩에서 고른 구매 예정 가전이 처음부터 골라져 있고, 범위를 바꿔도 남는다", () => {
  const fs = newFlow({ skus: ["D1", "C1"], cat: "dishwasher" });
  assert.deepEqual(fs.skus, ["D1", "C1"]);
  assert.equal(fs.cat, "dishwasher");
  setScope(fs, "kitchen"); setScope(fs, "wall");
  assert.deepEqual(fs.skus, ["D1", "C1"]);
  assert.deepEqual(newFlow().skus, []);
});

test("주방 전체: 쓸 벽 칩을 켜고 끄면 요청에 실리고, 시작 벽은 끌 수 없다", async () => {
  const { toggleWall } = await import("../../apps/web/js/planflow.js");
  const fs = newFlow({ skus: ["F1"] });
  setScope(fs, "kitchen"); setWall(fs, "w1");
  assert.deepEqual(planRequest(fs), { scope: "kitchen", wall_id: "w1", skus: ["F1"] }); // 처음엔 자동 (walls 없음)
  fs.plans = { scope: "kitchen", walls_allowed: ["w1", "w2", "w4"], walls_auto: ["w1", "w2", "w4"], walls_from: "linked", candidates: [], partial: [],
    clear_plans: [], items: [], not_placed: [], excluded: [], note: null };
  let html = flowHtml(fs, { ...h, allWalls: () => ["w1", "w2", "w3", "w4"] });
  assert.match(html, /data-pf-wall-toggle="w3"[^>]*aria-pressed="false"/);
  assert.match(html, /data-pf-wall-toggle="w1"[^>]*disabled/); // 시작 벽
  assert.equal(toggleWall(fs, "w1"), false);
  const req0 = planRequest(fs);
  assert.equal(toggleWall(fs, "w2"), true);
  assert.deepEqual(planRequest(fs).walls, ["w1", "w4"]);
  assert.equal(fs.plans, null); // 바뀌면 배치안은 다시 계산
  assert.equal(samePlanRequest(fs, req0), false);
  toggleWall(fs, "w3");
  assert.deepEqual(planRequest(fs).walls, ["w1", "w3", "w4"]);
  setWall(fs, "w2"); // 시작 벽을 바꾸면 자동으로 돌아간다
  assert.equal(planRequest(fs).walls, undefined);
});

test("주방 전체: 벽 앞 스캔 가구를 유지/치우기로 고르고, 치우면 되는 안은 따로 보여 준다", async () => {
  const { toggleClear } = await import("../../apps/web/js/planflow.js");
  const fs = newFlow({ skus: ["F1", "D1", "C1"] });
  setScope(fs, "kitchen"); setWall(fs, "w1");
  fs.plans = { scope: "kitchen", walls_allowed: ["w1", "w4"], walls_auto: ["w1", "w4"], walls_from: "linked", candidates: [], partial: [], not_placed: [],
    excluded: [{ layout_ko: "일자형", why: "기존 가구와 겹침" }], note: "한꺼번에 놓을 자리가 없어요. 스캔한 가구를 치우면 되는 안은 아래에 따로 있어요",
    items: [{ id: "o4", label: "수납장", cleared: false, blocks: 2 }, { id: "o12", label: "거실장", cleared: false, blocks: 0 }],
    clear_plans: [plan("k1", { layout: "l", layout_ko: "ㄱ자형", clears: [{ id: "o4", label: "수납장" }], notes: ["스캔한 수납장을 치우면 되는 안이에요"],
      spec: { layout: "l", walls: [], clear_objects: ["o4"] } })] };
  let html = flowHtml(fs, h);
  assert.match(html, /치우면 되는 안 1개/);
  assert.match(html, /ㄱ자형/);
  assert.match(html, /수납장[\s\S]*배치안 2개를 막아요/);
  assert.match(html, /data-pf-clear="o4"[^>]*>치우기</);
  assert.equal(findPlan(fs, "k1").spec.clear_objects[0], "o4"); // 카드를 눌러 미리보기·적용할 수 있다
  fs.previewId = "k1";
  assert.match(flowHtml(fs, h), /수납장 치우고 이 안 적용/);
  assert.equal(toggleClear(fs, "o4"), true);
  assert.deepEqual(planRequest(fs).clear, ["o4"]);
  assert.equal(fs.plans, null);
  fs.plans = { scope: "kitchen", walls_allowed: ["w1"], walls_auto: ["w1"], walls_from: "linked", candidates: [plan("a")], partial: [], not_placed: [], excluded: [],
    note: null, clear_plans: [], items: [{ id: "o4", label: "수납장", cleared: true, blocks: 0 }] };
  html = flowHtml(fs, h);
  assert.match(html, /data-pf-clear="o4"[^>]*>되돌리기</);
  assert.match(html, /치우기로 고른 가구 1개/);
  toggleClear(fs, "o4");
  assert.equal(planRequest(fs).clear, undefined);
});
