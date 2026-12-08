// 속성 패널의 문 열어 보기 칸 (apps/web/js/doorpanel.js). 실행: node --test tests/web/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { doorPanelHtml, interferenceText } from "../../apps/web/js/doorpanel.js";
import { rigParts } from "../../apps/web/js/rigs/parts.js";

const spec = (sku) => JSON.parse(fs.readFileSync(new URL(`../../apps/web/models/products/rigs/${sku}.json`, import.meta.url), "utf8"));
const doorsFor = (sku, state = {}) => {
  const parts = rigParts(spec(sku));
  return { open: Object.values(state).some((v) => v > 0), knock: false, parts, state: { ...Object.fromEntries(parts.map((p) => [p.id, 0])), ...state } };
};

test("문 없는 제품(공기청정기 등)에는 아무것도 안 보인다", () => {
  assert.equal(doorPanelHtml({ category: "air_purifier", doors: null }), "");
});

test("문이 있는데 데이터가 없는 모델은 '준비 중'이라고만 하고 버튼은 없다", () => {
  const h = doorPanelHtml({ category: "washer", doors: null });
  assert.match(h, /문 열림 미리보기 준비 중/);
  assert.doesNotMatch(h, /<button/);
});

test("냉장고: 문마다 닫힘·중간·완전 열림 버튼, 지금 상태가 눌려 있다", () => {
  const h = doorPanelHtml({ category: "refrigerator", doors: doorsFor("G646GBB021", { door_upper_left: 55 }) });
  for (const name of ["왼쪽 위 문", "오른쪽 위 문", "왼쪽 아래 문", "오른쪽 아래 문"]) assert.match(h, new RegExp(name));
  assert.match(h, /data-part="door_upper_left" data-v="55" aria-pressed="true"/);
  assert.match(h, /data-part="door_upper_left" data-v="0" aria-pressed="false"/);
  assert.match(h, /55°/);
  assert.match(h, /서랍 10개/);
});

test("공식 근거 없는 문은 미리보기, 식기세척기는 자동문열림 단계가 따로 있다", () => {
  const h = doorPanelHtml({ category: "dishwasher", doors: doorsFor("DUE6BGE") });
  assert.match(h, /자동문열림/);
  assert.match(h, /미리보기/);
  assert.match(h, /아래 래크/);
});

test("문 간섭: 맞춤장 근사 검사 결과가 있으면 걸린 각도를, 없으면 확인 필요", () => {
  assert.match(interferenceText({ clear: false, hits: [{ label: "측판", fromDeg: 48 }], openDeg: 90, stepDeg: 3 }), /측판.*48°/);
  assert.match(interferenceText({ clear: true, hits: [], openDeg: 90, stepDeg: 3 }), /걸리는 곳 없음/);
  assert.match(interferenceText(null), /확인 필요/);
});

test("문 상태와 판정은 따로라는 안내가 있다", () => {
  const h = doorPanelHtml({ category: "refrigerator", doors: doorsFor("A202S") });
  assert.match(h, /설치 판정은 바뀌지 않아요/);
});

test("v2 가구(generic): 문 버튼은 같고, 가전 맞춤장 간섭 문구 대신 가구 안내를 단다", async () => {
  const { f2Parts } = await import("../../apps/web/js/rigs/furniture2.js");
  const parts = f2Parts([{ node: "Door_00", type: "hinge", axis: "Y", closed: 0, open: -Math.PI / 2 }]);
  const doors = { open: false, knock: false, parts, state: { Door_00: 0 } };
  const h = doorPanelHtml({ category: undefined, doors, generic: true });
  assert.match(h, /문 1/);
  assert.match(h, /data-part="Door_00"/);
  assert.doesNotMatch(h, /맞춤장|LGE\.COM/);
  assert.match(h, /사진 참고 가구/);
});
