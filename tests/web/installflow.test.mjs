// 설치 판정 흐름 화면 문구: 한 문장, 숫자 나열 없음, 단계마다 할 일 하나
import { test } from "node:test";
import assert from "node:assert/strict";
import { stageLine, flowStepHtml, orderStepHtml, canBuy, newTargets, hauniMeasureText, basisKo } from "../../apps/web/js/installflow.js";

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
  const pls = [{ placement_id: "a", measure: M("measure", "built_in") }, { placement_id: "b", measure: M("ready") }];
  assert.deepEqual(newTargets(pls, new Set()).map((x) => x.placement_id), ["a"]);
  assert.deepEqual(newTargets(pls, new Set(["a"])), []);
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
