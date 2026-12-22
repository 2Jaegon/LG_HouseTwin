// 설치 판정 흐름 화면 문구: 한 문장, 숫자 나열 없음, 단계마다 할 일 하나
import { test } from "node:test";
import assert from "node:assert/strict";
import { stageLine, flowStepHtml, orderStepHtml, canBuy, newTargets, hauniMeasureText, basisKo, utilityWarnHtml, newUtilityWarns, utilityToast, utilityWarnAct } from "../../apps/web/js/installflow.js";

const M = (stage, need = null, done = false) => ({ stage, need, done });

test("단계마다 숫자 없는 한 문장", () => {
  for (const m of [M("hold"), M("measure", "built_in"), M("ready"), M("ready", "niche", true), M("final_hold", "niche", true)]) {
    const s = stageLine(m);
    assert.ok(s.length > 5 && !/\d(?!D)/.test(s), s); // 3D는 숫자 아님
  }
  assert.match(stageLine(M("measure", "in_cab")), /가구장/);
});

test("판정 기준: 잰 적 있는 실측 대상만 최종", () => {
  assert.match(basisKo(M("ready", "niche", true)), /최종/);
  assert.match(basisKo(M("ready")), /1차/);
  assert.match(basisKo(M("measure", "niche")), /1차/);
});

test("오른쪽 칸 한 줄은 단계 이름을 보인다", () => {
  assert.match(flowStepHtml(M("final_hold", "niche", true)), /구매 보류/);
  assert.equal(flowStepHtml(null), "");
});

test("구매 창: 실측 먼저·설치 상담 단추, 구매 링크는 구매 검토일 때만", () => {
  assert.match(orderStepHtml({ placement_id: "p1", measure: M("measure", "niche") }), /data-measure="p1"/);
  assert.match(orderStepHtml({ placement_id: "p1", measure: M("final_hold", "niche", true) }), /data-consult="p1"/);
  assert.equal(orderStepHtml({ placement_id: "p1", measure: M("ready") }), "");
  assert.equal(canBuy({ measure: M("measure", "niche") }), false);
  assert.equal(canBuy({ measure: M("final_hold", "niche", true) }), false);
  assert.equal(canBuy({ measure: M("ready", "niche", true) }), true);
  assert.equal(canBuy({}), true); // 가구·소품 등 흐름 밖
});

test("하우니는 새 실측 대상만 한 번 알린다", () => {
  const pls = [{ placement_id: "a", sku: "S", measure: M("measure", "built_in") }, { placement_id: "b", sku: "S", measure: M("ready") }];
  assert.deepEqual(newTargets(pls, new Set()).map((x) => x.placement_id), ["a"]);
  assert.deepEqual(newTargets(pls, new Set(["a:S"])), []);
});

test("하우니 말은 받침에 맞춘 조사", () => {
  assert.match(hauniMeasureText("냉장고", M("measure", "built_in")), /^냉장고는 빌트인/);
  assert.match(hauniMeasureText("식기세척기 오븐", M("measure", "in_cab")), /^식기세척기 오븐은 가구장/);
});

test("3D 글자가 화면에서 겹치면 아래로 비켜 놓는다", async () => {
  const { spreadTags } = await import("../../apps/web/js/installflow.js");
  const out = spreadTags([{ x: 774, y: 461, w: 80 }, { x: 788, y: 460, w: 90 }, { x: 300, y: 100, w: 80 }]);
  assert.equal(out[0], 461);
  assert.ok(Math.abs(out[1] - out[0]) >= 26, String(out));
  assert.equal(out[2], 100); // 떨어진 글자는 그대로
});

test("소수점 화면 좌표에서 9·4 mm 경고가 겹쳐도 한 프레임 안에 배치를 마친다", async () => {
  const { runInNewContext } = await import("node:vm");
  const { spreadTags } = await import("../../apps/web/js/installflow.js");
  const y = 486.6923076923077;
  const pts = [y, y, y].map(value => ({ x: 300, y: value, w: 100 }));
  // A regression would hang the test runner as well as the animation frame.
  const result = runInNewContext("(" + spreadTags.toString() + ")(pts)", { pts }, { timeout: 250 });
  assert.deepEqual(Array.from(result), [y, y + 26, y + 52]);
});

// ---- 장 안 가전: 실측은 그 장 안쪽 (지예 12-17) ----
test("장 안 가전의 잴 곳은 그 장 치수 칸", async () => {
  const { measureGoal } = await import("../../apps/web/js/installflow.js");
  assert.deepEqual(measureGoal({ placement_id: "app", in_cab: "cab1", measure: { ...M("measure", "in_cab"), cab: "cab1" } }), { id: "cab1", cab: true });
  assert.deepEqual(measureGoal({ placement_id: "app", measure: M("measure", "niche") }), { id: "app", cab: false });
});

test("장 안 가전 문장은 장 안쪽을 재라고 한다", () => {
  assert.match(stageLine(M("measure", "in_cab")), /장 안쪽/);
  assert.match(hauniMeasureText("냉장고", M("measure", "in_cab")), /장 안쪽/);
});

test("잰 뒤에도 판정 불가면 설치 상담, 구매 링크 없음", () => {
  const m = M("consult", "in_cab", true);
  assert.match(flowStepHtml(m), /설치 상담/);
  assert.ok(!/\d(?!D)/.test(stageLine(m)), stageLine(m));
  assert.match(orderStepHtml({ placement_id: "p1", measure: m }), /data-consult="p1"/);
  assert.equal(canBuy({ measure: m }), false);
});

test("잰 뒤 조건부면 확인할 것이 남았다고 한다", () => {
  assert.match(stageLine(M("ready", "in_cab", true), "conditional"), /확인/);
});

test("같은 장 자리에 다른 제품을 넣으면 다시 알린다", async () => {
  const { toldKey } = await import("../../apps/web/js/installflow.js");
  const a = { placement_id: "a", sku: "G646GBB031", measure: M("measure", "in_cab") };
  const seen = new Set([toldKey(a)]);
  assert.deepEqual(newTargets([a], seen), []);
  assert.deepEqual(newTargets([{ ...a, sku: "Z386GBB281" }], seen).map((x) => x.sku), ["Z386GBB281"]);
});

test("설비 경고: 줄마다 한 칸, 없으면 빈 문자열, 글자는 이스케이프", () => {
  assert.equal(utilityWarnHtml(undefined), "");
  const h = utilityWarnHtml(["근처에 표시된 콘센트가 없어요", "<b>"]);
  assert.equal((h.match(/data-utility-warn/g) || []).length, 2);
  assert.ok(h.includes("<span>&lt;b&gt;</span>"));
});

test("설비 경고 알림: 처음 한 번만, 문장이 바뀌면 다시", () => {
  const pls = [{ placement_id: "pl_1", utility_warn: ["콘센트 없음"] }, { placement_id: "pl_2" }];
  const first = newUtilityWarns(pls, { o_tub: ["급수·배수 없음"] }, new Set());
  assert.deepEqual(first.map((r) => r.id), ["pl_1", "o_tub"]);
  const seen = new Set(first.map((r) => r.key));
  assert.equal(newUtilityWarns(pls, { o_tub: ["급수·배수 없음"] }, seen).length, 0);
  assert.deepEqual(newUtilityWarns([{ placement_id: "pl_1", utility_warn: ["배수 없음"] }], {}, seen).map((r) => r.line), ["배수 없음"]);
});

test("설비 경고 줄: 짧은 판정 + 그 설비 찍기 단추, 긴 문장은 툴팁", () => {
  const none = utilityWarnAct("근처에 표시된 콘센트·급수가 없어요. 영역·설비 창에서 찍어 두거나 현장에서 확인해 주세요");
  assert.deepEqual(none, { kind: "power", short: "콘센트·급수 표시 없음", label: "콘센트 찍기" });
  assert.deepEqual(utilityWarnAct("근처 배수는 신설·이설 후보뿐이라 공사가 필요해요"), { kind: "drain", short: "배수 신설 필요", label: "배수 보기" });
  assert.equal(utilityWarnAct("무엇인가"), null);
  const h = utilityWarnHtml(["근처에 표시된 콘센트가 없어요. 영역·설비 창에서 찍어 두거나 현장에서 확인해 주세요"]);
  assert.ok(h.includes('data-pin-kind="power"') && h.includes(">콘센트 찍기<") && h.includes(">콘센트 표시 없음<"));
  assert.ok(h.includes('title="근처에 표시된 콘센트가 없어요.'));
});

test("방금 놓은 제품의 설비 경고는 '놓았어요' 알림을 지우지 않고 뒤에 붙는다", () => {
  const placed = { id: "pl_1", text: "LG 스탠바이미 2를 공간에 놓았어요" };
  assert.equal(utilityToast(placed, { id: "pl_1", line: "근처에 콘센트가 없어요" }, "LG 스탠바이미 2"),
    "LG 스탠바이미 2를 공간에 놓았어요 · 근처에 콘센트가 없어요");
  // 다른 것을 옮겨 생긴 경고는 예전처럼 이름: 경고
  assert.equal(utilityToast(placed, { id: "pl_2", line: "배수 없음" }, "식기세척기"), "식기세척기: 배수 없음");
  assert.equal(utilityToast(null, { id: "pl_1", line: "배수 없음" }, "식기세척기"), "식기세척기: 배수 없음");
});

test("고른 제품 판정 카드: 공간만 본 pose-check 결과에 저장된 설비 핀 없음(설치 불가)을 얹는다", async () => {
  const { withUtility } = await import("../../apps/web/js/installflow.js");
  const u = { code: "utility_missing", label: "근처에 콘센트 표시 없음", verdict: "no_fit", ref: null };
  const r = { verdict: "conditional", reasons: [{ code: "tight", verdict: "conditional", label: "여유" }], required: [1] };
  const out = withUtility(r, { verdict: "no_fit", reasons: [u] });
  assert.equal(out.verdict, "no_fit");
  assert.deepEqual(out.reasons.map((q) => q.code), ["tight", "utility_missing"]);
  assert.deepEqual(out.required, [1]);
  assert.equal(withUtility(r, { verdict: "conditional", reasons: [] }), r); // 핀이 있으면 그대로
});
