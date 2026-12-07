// 가입 설문 답으로 달라지는 것 (apps/web/js/prefs.js). 실행: node --test tests/web/*.test.mjs
// 답이 화면을 바꾸지 않는 질문은 두지 않는다: 목적 → 첫 화면, 관심 가전 → 제품 목록과 집 설문.
import test from "node:test";
import assert from "node:assert/strict";
import { PURPOSES, needsSurvey, startPlan, wants, plannedFor, surveyHtml, pickAnswer, paintChips } from "../../apps/web/js/prefs.js";

test("칩을 누르면 목적은 하나만(다시 누르면 해제), 가전은 여러 개. 원래 답은 바꾸지 않는다", () => {
  const s = { purpose: null, interests: ["tv"] };
  const a = pickAnswer(s, { purpose: "move" });
  assert.deepEqual(a, { purpose: "move", interests: ["tv"] });
  assert.equal(pickAnswer(a, { purpose: "move" }).purpose, null);
  assert.deepEqual(pickAnswer(a, { cat: "oven" }).interests, ["tv", "oven"]);
  assert.deepEqual(pickAnswer(a, { cat: "tv" }).interests, []);
  assert.deepEqual(s, { purpose: null, interests: ["tv"] });
});

// 누를 때 창을 새로 그리면 키보드 초점이 사라진다: 있는 단추의 눌림 표시만 바꾼다
test("눌림 표시는 있는 단추를 그 자리에서 바꾼다", () => {
  const chip = (dataset) => {
    const on = new Set();
    return { dataset, on, attrs: {}, classList: { toggle: (c, v) => (v ? on.add(c) : on.delete(c)) }, setAttribute(k, v) { this.attrs[k] = v; } };
  };
  const chips = [chip({ purpose: "move" }), chip({ purpose: "browse" }), chip({ cat: "tv" }), chip({ cat: "oven" })];
  paintChips(chips, { purpose: "browse", interests: ["tv"] });
  assert.deepEqual(chips.map((c) => c.attrs["aria-pressed"]), ["false", "true", "true", "false"]);
  assert.deepEqual(chips.map((c) => c.on.has("on")), [false, true, true, false]);
});

test("새 고객 계정에만 묻는다: 답했거나 건너뛰었으면, 기사·관리자면 묻지 않는다", () => {
  assert.equal(needsSurvey({ role: "customer" }), true);
  assert.equal(needsSurvey({ role: "customer", prefs: { purpose: null, interests: [] } }), false);
  assert.equal(needsSurvey({ role: "technician" }), false);
  assert.equal(needsSurvey({ role: "admin" }), false);
  assert.equal(needsSurvey(null), false);
});

test("둘러보기면 샘플 집을 앞에, 이사·입주면 도면만으로 되는 것을 알려 준다", () => {
  assert.deepEqual(startPlan({ purpose: "browse", interests: [] }), { sampleFirst: true, note: null });
  const move = startPlan({ purpose: "move", interests: [] });
  assert.equal(move.sampleFirst, false);
  assert.match(move.note, /도면/);
  for (const prefs of [undefined, { purpose: null }, { purpose: "remodel" }, { purpose: "appliance" }]) {
    assert.deepEqual(startPlan(prefs), { sampleFirst: false, note: null });
  }
});

test("관심 가전은 제품 목록에서 앞으로", () => {
  const prefs = { interests: ["dishwasher"] };
  const items = [{ category: "tv" }, { category: "dishwasher" }, { category: "oven" }];
  items.sort((a, b) => wants(prefs, b.category) - wants(prefs, a.category));
  assert.deepEqual(items.map((i) => i.category), ["dishwasher", "tv", "oven"]); // 나머지 순서는 그대로
  assert.equal(wants(undefined, "tv"), 0);
});

test("새 집 설문의 '살 가전'은 관심 가전으로 미리 골라 둔다. 이미 답한 집은 건드리지 않는다", () => {
  const prefs = { interests: ["refrigerator", "dishwasher"] };
  assert.deepEqual(plannedFor([], true, prefs), [{ category: "refrigerator", sku: null }, { category: "dishwasher", sku: null }]);
  assert.deepEqual(plannedFor([{ category: "tv", sku: "T1" }], true, prefs), [{ category: "tv", sku: "T1" }]);
  assert.deepEqual(plannedFor([], false, prefs), []); // 설문을 마치고 아무것도 안 고른 집
  assert.deepEqual(plannedFor(undefined, true, undefined), []);
});

test("설문 창: 목적 넷 중 하나, 가전은 여러 개, 건너뛸 수 있고 고른 것은 눌려 있다", () => {
  const groups = [["kitchen", "주방", ["refrigerator", "dishwasher"]]];
  const h = surveyHtml({ purpose: "move", interests: ["dishwasher"] }, groups, (c) => ({ refrigerator: "냉장고", dishwasher: "식기세척기" })[c]);
  assert.deepEqual([...h.matchAll(/data-purpose="([a-z]+)"/g)].map((m) => m[1]), PURPOSES.map(([k]) => k));
  assert.deepEqual([...h.matchAll(/data-cat="([a-z_]+)"/g)].map((m) => m[1]), ["refrigerator", "dishwasher"]);
  assert.match(h, /aria-pressed="true" data-purpose="move"/);
  assert.match(h, /aria-pressed="true" data-cat="dishwasher"/);
  assert.match(h, /aria-pressed="false" data-cat="refrigerator"/);
  assert.match(h, /data-skip>나중에 할게요/);
  assert.match(h, /data-save>저장/);
});
