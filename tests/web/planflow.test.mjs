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

// ---- 제품별 상태 · 한 면 초안 표시 (주방 설계 개선 11·12절) ----
import { productStatus, statusHtml } from "../../apps/web/js/planflow.js";

test("제품별 상태: 위치 계산 · 3D 표시 · 모델 실패(치수 상자) · 배치 못 함을 따로 보여 준다", () => {
  const placements = [{ placement_id: "p1", sku: "F1" }, { placement_id: "p2", sku: "D1" }, { placement_id: "c1", cab: true, sku: null }];
  const list = productStatus(["F1", "D1", "C1", "K1"], placements, { C1: "벽 길이가 모자라요" }, { F1: "ok", D1: "fail", K1: "loading" });
  const by = Object.fromEntries(list.map((x) => [x.sku, x]));
  assert.equal(by.F1.state, "shown");
  assert.equal(by.D1.state, "box");
  assert.equal(by.C1.state, "none");
  assert.equal(by.C1.why, "벽 길이가 모자라요");
  assert.equal(by.K1.state, "none", "장면에 없으면 모델을 불러와도 배치 못 함");
  assert.equal(by.K1.why, "이 배치안에 들어가지 않았어요");
  const loading = productStatus(["F1"], placements, {}, {});
  assert.equal(loading[0].state, "loading");
  const html = statusHtml(list, h);
  assert.match(html, /3D 표시 완료/);
  assert.match(html, /치수 상자로 표시/);
  assert.match(html, /배치하지 못함/);
  assert.match(html, /벽 길이가 모자라요/);
});

test("주방 전체인데 한 면 초안만 나오면 '주방 전체 검토 미완료 · 한 면 초안'과 뺀 까닭을 보여 준다", () => {
  const fs = newFlow(); addSku(fs, "F1"); setScope(fs, "kitchen"); setWall(fs, "w1");
  fs.plans = { scope: "kitchen", source: "legacy", walls_allowed: ["w1"], candidates: [plan("legacy-wall-l", { can_apply: false, layout_ko: "일자형 · 배치 초안" })],
    partial: [], not_placed: [], excluded: [{ layout: "l_shape", layout_ko: "ㄱ자형", why: "벽 2가 주방 영역에 닿지 않아요" }] };
  const html = flowHtml(fs, { ...h, allWalls: () => ["w1", "w2"] });
  assert.match(html, /주방 전체 검토 미완료 · 한 면 초안/);
  assert.match(html, /ㄱ자형/);
  assert.match(html, /주방 영역에 닿지 않아요/);
});

test("서버 배치안(주방 전체)이면 한 면 초안 표시를 하지 않고, 뺀 형태는 접어서 보여 준다", () => {
  const fs = newFlow(); addSku(fs, "F1"); setScope(fs, "kitchen"); setWall(fs, "w1");
  fs.plans = { scope: "kitchen", source: "plans", walls_allowed: ["w1", "w2"], candidates: [plan("a")], partial: [], not_placed: [],
    excluded: [{ layout: "island", layout_ko: "아일랜드형", why: "통로가 900 mm보다 좁아요" }] };
  const html = flowHtml(fs, { ...h, allWalls: () => ["w1", "w2"] });
  assert.doesNotMatch(html, /한 면 초안/);
  assert.match(html, /<details class="pfl-part pfl-exd"><summary>뺀 형태 1개/);
  assert.match(html, /통로가 900 mm보다 좁아요/);
});

test("벽을 바꾸면 열어 둔 주방 영역 편집기를 닫는다 (시작 벽·초기화 기준이 바뀐다)", () => {
  const fs = newFlow(); addSku(fs, "F1"); setScope(fs, "kitchen"); setWall(fs, "w1");
  fs.ka = { rect: { x: 0, y: 0, w: 1, d: 1 }, wall_id: "w1" };
  setWall(fs, "w2");
  assert.equal(fs.ka, null);
});

test("주방 영역을 못 읽으면 '없음'으로 보지 않고 다시 읽기를 보여 준다 (영역이 두 개 생기지 않게)", () => {
  const fs = newFlow(); addSku(fs, "F1"); setScope(fs, "kitchen"); setWall(fs, "w1");
  fs.zoneError = "서버에 연결하지 못했어요";
  const room = { walls: [{ wall_id: "w1", start: [0, 0], end: [4, 0] }, { wall_id: "w2", start: [4, 0], end: [4, 3] }] };
  const html = flowHtml(fs, { ...h, room: () => room });
  assert.match(html, /data-ka-retry/);
  assert.doesNotMatch(html, /data-ka-open/);
});
