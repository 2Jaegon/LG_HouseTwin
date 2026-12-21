import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { newFlow, planRequest, plansHtml } from "../../apps/web/js/planflow.js";

const zone = { zone_id: "k1", purpose: "kitchen", polygon_m: [[0, 0], [5, 0], [5, 4], [0, 4]] };
const design = (options = {}) => Object.assign(newFlow(), {
  hauni: true, areaFirst: true, scope: "kitchen", zone, zones: [zone], pickMode: "manual",
  skus: ["dw", "cook"], furniture_review_started: true, area: { allowed: ["w1"], items: [] }, ...options,
});
const h = { nameOf: String, wallNo: String, product: sku => ({ sku }), products: () => [], designPrefs: () => "" };
const assessment = { installation: { status: "check", checks: [] }, movement: {}, aesthetics: {} };
const card = (extra = {}) => ({
  id: "p1", layout: "straight", layout_ko: "일자형", walls: [{ wall_id: "w1", roles: ["sink"] }],
  apps: { dishwasher: { sku: "dw" }, cooktop: { sku: "cook" } }, assessment, notes: [], checks: [], ...extra,
});
const plans = (candidates, extra = {}) => ({
  candidates, partial: [], not_placed: [], excluded: [], clear_plans: [], work_plans: [], rejected: [],
  adjustments: [], top_count: candidates.length, scope: "kitchen", walls_allowed: ["w1"], furniture_search_limited: false, ...extra,
});
const rearrangement = {
  moved: [{ id: "table", kind: "furniture", label: "식탁", distance_m: 1.34, turned: true },
          { id: "pl_1", kind: "appliance", sku: "cold", label: "기존 냉장고 (디오스)" }],
  kept: [{ id: "pl_2", kind: "appliance", label: "기존 식기세척기", reason: "급배수 연결을 확인하기 전에는 현재 자리에 둬요" },
         { id: "sink", kind: "fixed", label: "싱크대", reason: "고정 설비라 이번 작업에서 옮기지 않아요" }],
  added: [{ kind: "appliance", sku: "dw", label: "식기세척기" }, { kind: "built_in", id: "pl_7", label: "하부장" }, { kind: "built_in", id: "pl_8", label: "하부장" }],
  removed: [], checks: ["기존 식기세척기: 급배수 연결 확인 필요"],
};

test("guided request still honors the customer's existing appliance choice", () => {
  const fs = design({ existing: { pl_9: { sku: "cold", mode: "keep" } } });
  assert.deepEqual(planRequest(fs).keep_objects, ["pl_9"]);
  assert.ok(!("keep_objects" in planRequest(design())));
});

test("result card separates moved, kept, newly added and to-check items", () => {
  const fs = design();
  fs.plans = plans([card({ rearrangement })]);
  const html = plansHtml(fs, h);
  for (const label of ["옮긴 기존 물건", "제자리에 둔 물건", "새로 넣은 가전·빌트인", "확인 필요"]) assert.match(html, new RegExp(label));
  assert.match(html, /식탁 · 1\.3 m 이동 · 방향 90° 바꿈/);
  assert.match(html, /기존 냉장고 \(디오스\) · 같은 제품 그대로/);
  assert.match(html, /급배수 연결을 확인하기 전에는 현재 자리에 둬요/);
  assert.match(html, /새 맞춤장: 하부장 2개/);
});

test("the card never says nothing needs checking while install checks remain", () => {
  const fs = design();
  fs.plans = plans([card({ checks: ["인덕션 전용 회로"], rearrangement: { ...rearrangement, checks: [] } })]);
  const html = plansHtml(fs, h);
  assert.match(html, /설치 전 확인할 것<\/b> 현장 정보 확인 필요 · 1개/);
  assert.doesNotMatch(html, /<b>확인 필요<\/b> 없음/);
});

test("a removal-only plan can be previewed but must be confirmed by selecting the required furniture in 3D before applying", () => {
  const clearing = card({ id: "c1", furniture_changes: { moves: [], hide: [{ object_id: "table", label: "식탁" }] },
                          clears: [{ id: "table", label: "식탁" }] });
  const fs = design();
  fs.plans = plans([], { clear_plans: [clearing], note: "선택한 가전을 모두 놓을 배치안을 찾지 못했어요" });
  let html = plansHtml(fs, h);
  assert.match(html, /data-pf-review-clear="c1"[^>]*>치우는 안 보기/);
  assert.match(html, /data-pf-select-furniture/);
  assert.doesNotMatch(html, /data-pf-review-keep/);
  fs.previewId = "c1";
  html = plansHtml(fs, h);
  assert.match(html, /data-pf-select-furniture/);
  assert.doesNotMatch(html, /data-pf-apply/);
  fs.clear = ["table"];
  html = plansHtml(fs, h);
  assert.match(html, /data-pf-apply="c1"/);
});

test("wallrun opens 3D selection from the conditional card and guards apply", () => {
  const source = readFileSync(new URL("../../apps/web/js/wallrun.js", import.meta.url), "utf8");
  assert.match(source, /data-pf-select-furniture[\s\S]*?ctx\.showDesign3D/);
  assert.match(source, /const flowApply[\s\S]*?fs\.previewId !== id \|\| needsRemovalSelection\(fs, c\)/);
});
