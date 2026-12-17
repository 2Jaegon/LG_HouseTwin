import test from "node:test";
import assert from "node:assert/strict";
import { newFlow, flowHtml, plansHtml, planRequest, findPlan, planReady } from "../../apps/web/js/planflow.js";
import { requestPlans } from "../../apps/web/js/planclient.js";
import { candidateDesignSpec } from "../../apps/web/js/areadesign.js";
import { existingAppliances, setExisting } from "../../apps/web/js/designdraft.js";

const h = { nameOf: sku => sku, wallNo: () => 1, products: () => [], areaFinishes: () => [],
  designApps: () => '<section data-panel-section="appliances">가전 선택</section>' };
const app = sku => ({ sku, recommended: false });
const candidate = apps => ({ id: "p", apps, can_apply: true, layout_ko: "가전 배치", spec: { walls: [], layout: "straight", appliance_only: true } });
const results = async (fs, c) => {
  fs.plans = await requestPlans(async () => ({ candidates: [c], partial: [] }), "test", planRequest(fs));
  fs.previewId = "p";
};

test("정수기 두 대와 주방 가전의 혼합 배치에서 수량을 보존하고 완성된 안만 적용한다", async () => {
  const fs = Object.assign(newFlow({ skus: ["F", "P", "P", "O"] }), { scope: "kitchen", zone: { zone_id: "k" } });
  const c = candidate({ fridges: [app("F")], extra: [app("P"), app("P"), app("O")] });
  await results(fs, c);
  assert.equal(findPlan(fs, "p").can_apply, true);
  assert.equal(plansHtml(fs, h).match(/<li>P<\/li>/g)?.length, 2);
  assert.match(plansHtml(fs, h), /data-pf-apply="p"/);
  c.apps.extra.shift();
  assert.equal(findPlan(fs, "p").can_apply, false);
  assert.doesNotMatch(plansHtml(fs, h), /data-pf-apply/);
});

test("거실 영역에서도 가전 선택과 단독 배치 미리보기 및 설치 차단이 유지된다", async () => {
  const fs = Object.assign(newFlow(), { scope: "space", areaFirst: true, hauni: true, existing: {},
    zone: { zone_id: "living-1", purpose: "living" }, zones: [] });
  assert.match(flowHtml(fs, h), /data-panel-section="appliances"/);
  fs.skus = ["TV"];
  assert.equal(planReady(fs), true);
  const req = planRequest(fs);
  assert.deepEqual(JSON.parse(JSON.stringify(req)), { scope: "space", zone_id: "living-1", skus: ["TV"], reuse_ids: [] });
  const c = candidate({ extra: [app("TV")] });
  await results(fs, c);
  assert.deepEqual(candidateDesignSpec(fs, c), c.spec);
  assert.match(flowHtml(fs, h), /data-pf-run>미리보기 만들기/);
  assert.match(flowHtml(fs, h), /data-pf-apply="p"/);
  assert.doesNotMatch(flowHtml(fs, h), /후드 외형|싱크대/);
  c.assessment = { installation: { status: "blocked", blocked_reasons: ["TV 설치 폭 부족"] } };
  assert.equal(findPlan(fs, "p").can_preview, false);
  assert.match(flowHtml(fs, h), /배치안 0개/);
  assert.match(flowHtml(fs, h), /<details class="pfl-part" open><summary>설치불가로 제외한 안[\s\S]*TV 설치 폭 부족/);
  assert.doesNotMatch(flowHtml(fs, h), /data-pf-apply/);
});

test("기존 가전은 이동을 허용한 대수와 배치 ID만 요청한다", () => {
  const placements = ["a","b"].map(placement_id => ({ placement_id, sku:"TV", center_xz:[1,1] }));
  const {target} = existingAppliances(placements, [], {polygon:[[0,0],[3,0],[3,3],[0,3]], category: () => "tv"});
  assert.equal(target.length, 2);
  const fs = Object.assign(newFlow(), { hauni:true, areaFirst:true, scope:"space", zone:{zone_id:"z"} });
  setExisting(fs, target[0], true, "keep");
  setExisting(fs, target[1], true, "move");
  assert.deepEqual(planRequest(fs).reuse_ids, ["b"]);
  assert.deepEqual(planRequest(fs).skus, ["TV"]);
});

test("선택 가전을 처리할 수 없는 구형 서버에 일부만 보내지 않는다", async () => {
  const calls = [];
  const r = await requestPlans(async url => { calls.push(url); throw new Error("offline"); }, "test",
    { scope: "wall", wall_id: "w", skus: ["F", "P"] },
    { product: sku => ({ category: sku === "F" ? "refrigerator" : "water_purifier" }) });
  assert.equal(calls.length, 1);
  assert.equal(r.adjustments[0].can_apply, false);
  assert.deepEqual(r.adjustments[0].requested_skus, ["F", "P"]);
});
