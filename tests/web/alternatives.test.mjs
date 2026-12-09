import test from "node:test";
import assert from "node:assert/strict";
// core.js가 불러올 때 브라우저 전역을 만지므로 homeinfo.test.mjs처럼 먼저 채운다
globalThis.localStorage ??= { getItem: () => null, setItem: () => {}, removeItem: () => {} };
globalThis.window ??= globalThis;
globalThis.location ??= { hash: "", origin: "http://localhost", search: "" };
globalThis.document ??= { getElementById: () => null, querySelector: () => null, addEventListener: () => {} };
const { wantsAlternatives, altButtonHtml, altPanelHtml, diffText } = await import("../../apps/web/js/alternatives.js");

const item = {
  sku: "M874GBB031", name: "LG 디오스 냉장고 <테스트>", thumb: "img/products/M874GBB031.webp", price_krw: 3680000,
  capacity_l: 638, dims_mm: { w: 844, h: 1860, d: 709 }, verdict: "fit", label: "적합", demo_only: false,
  diff: { price_krw: -320000, price_pct: -8, capacity_l: -12, w_mm: -70, h_mm: 0, d_mm: 0 },
  reasons: ["선택한 제품보다 폭이 70mm 작아 현재 공간에 배치할 수 있어요.", "용량은 12L 작고 가격은 8% 낮아요."],
  remaining: ["급배수 연결은 현장 확인이 필요해요."],
};

test("불가·조건부로 보이는 제품만 대안 버튼을 띄운다", () => {
  assert.equal(wantsAlternatives({ verdict: "no_fit", reasons: [] }), true);
  assert.equal(wantsAlternatives({ verdict: "conditional", reasons: [{ code: "tight", verdict: "conditional" }] }), true);
  assert.equal(wantsAlternatives({ verdict: "fit", reasons: [] }), false);
  assert.equal(wantsAlternatives({ verdict: "unknown", reasons: [] }), false);
  assert.match(altButtonHtml({ verdict: "no_fit", reasons: [] }), /이 자리에 들어가는 제품 보기/);
  assert.match(altButtonHtml({ verdict: "conditional", reasons: [{ code: "tight", verdict: "conditional" }] }), /더 여유 있는 제품 보기/);
  assert.equal(altButtonHtml({ verdict: "fit", reasons: [] }), "");
});

test("차이는 크기·용량·가격 순으로 짧게", () => {
  assert.equal(diffText(item.diff), "폭 70mm 작음 · 용량 12L 작음 · 가격 8% 낮음");
  assert.equal(diffText({ price_krw: 0, price_pct: 0, capacity_l: null, w_mm: 0, h_mm: 20, d_mm: -15 }),
    "높이 20mm 높음 · 깊이 15mm 얕음 · 가격 같음");
});

test("추천 카드에 이미지·이름·모델명·가격·용량·크기·판정·차이·이유·남은 확인·배치 버튼", () => {
  const html = altPanelHtml({ status: "recommend", base_verdict: "no_fit", message: "지금 자리에는 놓을 수 없어요.", base_checks: ["다른 제품과 겹침"], items: [item] });
  assert.match(html, /지금 자리에 놓을 수 없는 까닭/);
  assert.ok(!html.includes("지금 제품을 두려면 확인할 것"));
  for (const s of ["img/products/M874GBB031.webp", "LG 디오스 냉장고 &lt;테스트&gt;", "M874GBB031", "3,680,000원", "638L",
    "844 × 1860 × 709 mm", "적합", "폭 70mm 작음", "폭이 70mm 작아", "급배수 연결은 현장 확인이 필요해요.",
    'data-alt-apply="M874GBB031"', "이 위치에 배치하기"]) assert.ok(html.includes(s), s);
  assert.ok(!html.includes("<테스트>"));   // 이름은 이스케이프
});

test("조건부 제품은 지금 제품의 확인 항목을 먼저, 가상 데이터는 배지", () => {
  const html = altPanelHtml({ status: "recommend", base_verdict: "conditional", message: "m", base_checks: ["여유가 마진보다 적음"],
    items: [{ ...item, demo_only: true, verdict: "conditional", label: "조건부" }] });
  assert.match(html, /지금 제품을 두려면 확인할 것/);
  assert.match(html, /여유가 마진보다 적음/);
  assert.match(html, /가상/);
  assert.match(html, /v-conditional/);
});

test("못 찾았거나 정보가 모자라면 안내만", () => {
  assert.match(altPanelHtml({ status: "recommend", message: "찾지 못했어요", items: [], base_checks: [] }), /찾지 못했어요/);
  const need = altPanelHtml({ status: "need_info", message: "모자란 정보를 먼저 넣어 주세요", missing: ["제품 치수 정보 없음"], items: [] });
  assert.match(need, /모자란 정보/);
  assert.match(need, /제품 치수 정보 없음/);
  assert.ok(!need.includes("data-alt-apply"));
});
