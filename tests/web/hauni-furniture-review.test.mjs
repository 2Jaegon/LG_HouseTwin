import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { flowHtml, newFlow, planRequest, plansHtml } from "../../apps/web/js/planflow.js";
import { applyPatch, designPrefsHtml, designStyleHtml } from "../../apps/web/js/designdraft.js";
import { areaDraftOf, restoreAreaDraft } from "../../apps/web/js/areadesign.js";

const zone = { zone_id: "k1", purpose: "kitchen", polygon_m: [[0, 0], [5, 0], [5, 4], [0, 4]] };
const design = (options = {}) => Object.assign(newFlow(), {
  hauni: true, areaFirst: true, scope: "kitchen", zone, zones: [zone], pickMode: "manual",
  skus: ["cold"], furniture_review_started: true,
  area: { allowed: ["w1"], items: [{ id: "chair", label: "의자" }] }, ...options,
});
const h = {
  nameOf: String, wallNo: String, product: sku => ({ sku }), products: () => [],
  designPrefs: () => "", areaFinishes: () => [],
};

test("guided kitchen sends reviewed furniture selection and no dining or seating constraints", () => {
  const req = planRequest(design({
    clear: ["chair"], priority: "storage", walls: ["w1"], dining_mode: "island", dining_seats: 6, island_seating: 4,
  }));
  assert.equal(req.furniture_review, true);
  assert.deepEqual(req.clear, ["chair"]);
  assert.deepEqual(req.walls, ["w1"]);
  assert.equal(req.priority, "storage");
  assert.equal(req.dining_mode, "none");
  assert.ok(!("dining_seats" in req) && !("dining_required" in req) && !("island_seating" in req));
  assert.ok(!req.island_shapes.includes("dining_recess"));
});

test("design conditions expose scope before style and preview, including chat answers", () => {
  const fs = design({ clear: ["chair"], furniture_review_step: "construction" });
  assert.match(designPrefsHtml(fs), /기존 설비 그대로.*가구 변경만.*전기·급배수 변경 검토/s);
  assert.doesNotMatch(designPrefsHtml(fs), /aria-pressed="true"/);
  assert.equal(designStyleHtml(fs, h, "", ""), "");
  assert.doesNotMatch(flowHtml(fs, h), /data-hd-start-preview/);
  fs.touched = { construction: 2 };
  assert.deepEqual(applyPatch(fs, { construction: "keep" }, 1).kept, ["construction"]);
  assert.equal(fs.furniture_review_step, "construction");
  const result = applyPatch(fs, { construction: "utilities", finish: ["화이트"] }, 2);
  assert.ok(result.actions.includes("review-finishes"));
  assert.equal(fs.furniture_review_step, "finish");
  assert.deepEqual(fs.clear, ["chair"]);
  assert.deepEqual(fs.skus, ["cold"]);
  assert.equal(planRequest(fs).construction, "utilities");
  assert.match(designStyleHtml(fs, h, "", ""), /스타일·마감.*data-hd-finish="화이트"[^>]*aria-pressed="true"/s);
  fs.busy = true;
  const html = flowHtml(fs, h);
  assert.equal((html.match(/data-hd-start-preview/g) || []).length, 1);
  assert.doesNotMatch(html, /data-hd-furniture-undo|치울 가구 1개|data-pf-furniture-keep|data-pf-keep-all|옮겨도 돼요/);
  assert.match(html, /role="status">배치안을 계산하고 있어요/);
  assert.doesNotMatch(html, /data-pf-(clear|wall-toggle|dining-mode|run)|미리보기 만들기/);
  assert.doesNotMatch(designPrefsHtml(fs), /data-hd-priority/);
  assert.doesNotMatch(designStyleHtml(fs, h, "", "배치 참고 사진"), /배치 참고 사진/);
  assert.match(designStyleHtml(design({ pickMode: "none", no_appliances: true, design_profile_id: "x" }), h, "", ""), /data-hd-style-preview/);
});

test("appliance completion starts reversible 3D furniture review before Preview", () => {
  const path = new URL("../../apps/web/js/wallrun.js", import.meta.url);
  const source = readFileSync(path, "utf8");
  const section = name => source.slice(source.indexOf(`  const ${name} =`), source.indexOf("\n  };", source.indexOf(`  const ${name} =`)) + 5);
  const flow = design({ furniture_review_started: false });
  const st = { flow, hdTab: "apps" }, hidden = [];
  let runs = 0, shown;
  const env = {
    st, closed: false, selectionChange: null, usesFurnitureReview: () => true, planReady: () => true,
    furnitureReviewStep: fs => fs.furniture_review_started ? fs.furniture_review_step || "furniture" : null,
    showReviewSection: name => { shown = name; env.review.updateFurnitureReviewScene(); },
    ctx: {
      reviewableFurniture: () => [{ id: "chair", name: "식탁 의자" }],
      markReviewFurniture: ids => hidden.push(ids === null ? null : [...ids]),
    },
    flowOff() {}, invalidateFlow() {}, touch() {}, render: () => env.review.updateFurnitureReviewScene(),
    flowRun: () => { ++runs; flow.busy = true; },
  };
  const names = ["furnitureReviewStage", "furnitureReviewActive", "canFinishFurnitureReview", "updateFurnitureReviewScene",
    "setReviewFurniture", "pickReviewFurniture", "undoReviewFurniture", "completeAppliances", "startFurniturePreview", "finishFurnitureReview"];
  const stage = source.slice(source.indexOf("  let reviewOverlayKey ="), source.indexOf("  const flowRun ="));
  env.review = runInNewContext(stage + names.slice(-3).map(section).join("\n") + `;({${names.join(",")}})`, env);
  env.review.completeAppliances();
  env.review.completeAppliances();
  assert.equal(st.hdTab, "wish");
  assert.equal(flow.furniture_review_started, true);
  assert.equal(env.review.furnitureReviewActive(), true);
  assert.equal(runs, 0);
  assert.equal(env.review.canFinishFurnitureReview(), true);
  assert.equal(env.review.pickReviewFurniture("another-area"), false);
  assert.equal(env.review.pickReviewFurniture("chair"), true);
  assert.deepEqual(Array.from(flow.clear), ["chair"]);
  assert.deepEqual(hidden.at(-1), ["chair"]);
  assert.equal(env.review.canFinishFurnitureReview(), true);
  assert.equal(env.review.pickReviewFurniture("chair"), false);
  assert.equal(env.review.undoReviewFurniture(), true);
  assert.deepEqual(Array.from(flow.clear), []);
  assert.deepEqual(hidden.at(-1), []);
  assert.equal(env.review.undoReviewFurniture(), false);
  assert.equal(env.review.canFinishFurnitureReview(), true);
  assert.equal(env.review.pickReviewFurniture("chair"), true);
  assert.equal(env.review.finishFurnitureReview(), true);
  assert.equal(env.review.finishFurnitureReview(), false);
  assert.equal(st.hdTab, "wish");
  assert.equal(flow.furniture_review_step, "construction");
  assert.equal(shown, "wishes");
  env.review.startFurniturePreview();
  assert.equal(runs, 0);
  assert.deepEqual(hidden.at(-1), ["chair"]);
  applyPatch(flow, { construction: "furniture" }, 0);
  env.review.startFurniturePreview();
  assert.equal(st.hdTab, "preview");
  assert.equal(runs, 1);
  assert.deepEqual(Array.from(flow.clear), ["chair"]);
  assert.deepEqual(hidden.at(-1), ["chair"]);
  flow.previewId = "candidate";
  env.review.updateFurnitureReviewScene();
  assert.equal(hidden.at(-1), null);
});

test("review state and hidden furniture stay in the matching area draft", () => {
  const fs = design({ clear: ["chair"], furniture_review_step: "construction" }), restored = newFlow();
  assert.equal(restoreAreaDraft(restored, areaDraftOf(fs), [zone]), true);
  assert.equal(restored.furniture_review_started, true);
  assert.equal(restored.furniture_review_step, "construction");
  assert.deepEqual(restored.clear, ["chair"]);
});

test("the furniture tab stays available without a left completion button", () => {
  const html = flowHtml(design(), h);
  assert.match(html, /data-panel-section="furniture-review"/);
  assert.doesNotMatch(html, /data-hd-furniture-complete|가구 선택 완료/);
});

test("results name the moved items and require an explicit button to preview extra removals", () => {
  const candidate = (id, furniture_changes) => ({ id, layout_ko: "일자형", apps: { fridges: [{ sku: "cold" }] }, furniture_changes });
  const html = plansHtml(design({ plans: {
    candidates: [candidate("move", { moves: [{ label: "식탁" }] })],
    clear_plans: [candidate("remove", { hide: [{ label: "수납장" }] })],
    excluded: [], partial: [], not_placed: [],
  } }), h);
  assert.match(html, /배치안 2개 · 가구를 치우면 가능한 안 1개/);
  assert.match(html, /식탁 이동/);
  assert.match(html, /수납장을 치우면 선택한 가전 1대를 모두 넣을 수 있어요/);
  assert.match(html, /data-pf-review-clear="remove"/);
  assert.doesNotMatch(html, /data-pf-card="remove"/);
  const fallback = plansHtml(design({ plans: {
    candidates: [], clear_plans: [candidate("remove", { hide: [{ label: "수납장" }] })],
    excluded: [{ layout_ko: "일자형", why: "가구에 걸려요" }], partial: [], not_placed: [], furniture_search_limited: true,
  } }), h);
  assert.match(fallback, /배치안 1개 · 가구를 치우면 가능한 안 1개.*data-pf-review-clear="remove".*가구에 걸려요/s);
  assert.doesNotMatch(fallback, /탐색 한도에 도달했어요/);
  const empty = plansHtml(design({ plans: {
    candidates: [], clear_plans: [], excluded: [], partial: [], not_placed: [], furniture_search_limited: true,
  } }), h);
  assert.match(empty, /배치안 0개.*탐색 한도에 도달했어요/s);
});
