import test from "node:test";
import assert from "node:assert/strict";
import { requestPlans } from "../../apps/web/js/planclient.js";

const req = { scope: "wall", wall_id: "w1", skus: ["F1", "D1"] };
const product = (s) => ({ category: { F1: "refrigerator", D1: "dishwasher", D2: "dishwasher" }[s] });
const candidate = (id, walls = ["w1"], apps = { fridges: [{ sku: "F1" }], dishwasher: { sku: "D1" }, cooktop: null }) => ({
  id, layout: "straight", layout_ko: "일자형", spec: { layout: "straight", walls: walls.map(wall_id => ({ wall_id, roles: ["tall", "dishwasher"] })) },
  walls: walls.map(wall_id => ({ wall_id, roles: ["tall", "dishwasher"] })), apps, checks: [], notes: [],
});
const failure = (status) => Object.assign(new Error("Method Not Allowed"), { status });

test("405: the legacy POST receives the exact selected SKUs; drafts cannot apply", async () => {
  const calls = [];
  const api = async (path, opt) => {
    calls.push([path, opt]);
    if (path.endsWith("/plans")) throw failure(405);
    return { candidates: [candidate("legacy")], excluded: [], tried: 2 };
  };
  const r = await requestPlans(api, "p1", req, { product });
  assert.equal(calls.length, 2);
  assert.ok(calls.every(([, opt]) => opt.method === "POST"));
  assert.deepEqual(JSON.parse(calls[1][1].body).apps.fridges, [{ sku: "F1", recommended: false }]);
  assert.equal(JSON.parse(calls[1][1].body).apps.dishwasher.sku, "D1");
  assert.equal(r.candidates.length, 1);
  assert.equal(r.candidates[0].can_apply, false);
  assert.equal(r.source, "legacy");
});

test("legacy results from another wall are never presented as this wall's plan", async () => {
  const r = await requestPlans(async path => {
    if (path.endsWith("/plans")) throw failure(405);
    return { candidates: [candidate("wrong-wall", ["w2"])], excluded: [], tried: 2 };
  }, "p1", req, { product });
  assert.deepEqual(r.candidates, []);
  assert.equal(r.adjustments.length, 1);
  assert.deepEqual(r.adjustments[0].requested_skus, req.skus);
  assert.equal(r.adjustments[0].can_apply, false);
});

test("the selected wall is rechecked through server preview when absent from legacy top results", async () => {
  const sent = [];
  const r = await requestPlans(async (path, opt) => {
    if (path.endsWith("/plans")) throw failure(405);
    if (path.endsWith("/candidates")) return { candidates: [candidate("other", ["w2"])], excluded: [] };
    const body = JSON.parse(opt.body); sent.push(body);
    return { ok: true, scene_state: { placements: [] } };
  }, "p1", req, { product });
  assert.equal(r.candidates.length, 2);
  assert.ok(sent.every(x => x.spec.walls.length === 1 && x.spec.walls[0].wall_id === "w1"));
  assert.ok(sent.every(x => !x.spec.walls[0].roles.includes("sink")));
  assert.ok(r.candidates.every(x => x.can_apply === false));
});

test("a dropped selected SKU is explicitly partial; extra unknown SKUs remain visible", async () => {
  const r = await requestPlans(async path => {
    if (path.endsWith("/plans")) throw failure(405);
    return { candidates: [candidate("partial", ["w1"], { fridges: [{ sku: "F1" }], dishwasher: null })], excluded: [] };
  }, "p1", { ...req, skus: ["F1", "D1", "D2", "MISSING"] }, { product });
  assert.equal(r.candidates.length, 0);
  assert.equal(r.partial.length, 1);
  assert.deepEqual(r.partial[0].unplaced.map(x => x.sku), ["D1", "D2", "MISSING"]);
  assert.equal(r.not_placed.length, 2);
});

test("disconnection and bounded timeout still yield a labelled adjustment draft", async () => {
  for (const api of [async () => { throw new TypeError("Failed to fetch"); }, () => new Promise(() => {})]) {
    const r = await requestPlans(api, "p1", req, { product, timeoutMs: 8 });
    assert.equal(r.adjustments.length, 1);
    assert.equal(r.adjustments[0].can_preview, false);
    assert.equal(r.adjustments[0].can_apply, false);
    assert.deepEqual(r.adjustments[0].requested_skus, req.skus);
  }
});

test("authentication and input errors are not retried through another API", async () => {
  for (const status of [401, 403, 422]) {
    let count = 0;
    await assert.rejects(requestPlans(async () => { count++; throw failure(status); }, "p1", req, { product }), e => e.status === status);
    assert.equal(count, 1);
  }
});

test("a modern empty response is completed with a non-applicable adjustment; work plans are preserved", async () => {
  const modern = { candidates: [], partial: [], work_plans: [], excluded: [{ why: "폭 부족" }], not_placed: [] };
  const r = await requestPlans(async () => modern, "p1", req, { product });
  assert.equal(r.adjustments.length, 1);
  assert.match(r.adjustments[0].blocking.join(" "), /폭 부족/);
  const work = await requestPlans(async () => ({ ...modern, work_plans: [candidate("work")] }), "p1", req, { product });
  assert.equal(work.work_plans.length, 1);
});

test("unknown SKUs never become a supposed partial plan containing no selected appliance", async () => {
  const r = await requestPlans(async path => {
    if (path.endsWith("/plans")) throw failure(405);
    return { candidates: [candidate("empty", ["w1"], { fridges: [] })], excluded: [] };
  }, "p1", { ...req, skus: ["UNKNOWN"] }, { product });
  assert.equal(r.candidates.length + r.partial.length, 0);
  assert.deepEqual(r.adjustments[0].requested_skus, ["UNKNOWN"]);
});

test("guided furniture review reports request failure without falling back to a different plan", async () => {
  const calls = [];
  const review = { ...req, scope: "kitchen", zone_id: "kit", furniture_review: true };
  const api = async path => {
    calls.push(path);
    throw failure(405);
  };
  await assert.rejects(requestPlans(api, "p1", review, { product }), e => e.status === 405);
  assert.deepEqual(calls, ["/api/projects/p1/assembly/plans"]);
});

test("guided furniture review requires a current response while allowing the missing-appliance question", async () => {
  const review = { ...req, scope: "kitchen", zone_id: "kit", furniture_review: true };
  const old = { candidates: [candidate("old")], partial: [] };
  await assert.rejects(requestPlans(async () => old, "p1", review, { product }), /가구 검토 결과/);
  await assert.rejects(requestPlans(async () => ({ ...old, furniture_search_limited: "false" }), "p1", review, { product }), /가구 검토 결과/);
  const current = await requestPlans(async () => ({ ...old, furniture_search_limited: false }), "p1", review, { product });
  assert.equal(current.furniture_search_limited, false);
  const pending = { kitchen_check: { missing: [{ key: "cold" }] } };
  const gated = await requestPlans(async () => pending, "p1", { ...review, kitchen_check: {} }, { product });
  assert.equal(gated, pending);
});
