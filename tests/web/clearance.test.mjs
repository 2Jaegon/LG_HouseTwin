import test from "node:test";
import assert from "node:assert/strict";
// core.js가 불러올 때 브라우저 전역을 만지므로 먼저 채운다
globalThis.localStorage ??= { getItem: () => null, setItem: () => {}, removeItem: () => {} };
globalThis.window ??= globalThis;
globalThis.location ??= { hash: "", origin: "http://localhost", search: "" };
globalThis.document ??= { getElementById: () => null, querySelector: () => null, addEventListener: () => {} };
const { fitCardHtml } = await import("../../apps/web/js/guide.js");
const { wantsAlternatives } = await import("../../apps/web/js/alternatives.js");

const open = { code: "clearance_unknown", verdict: "conditional", label: "뒤 여유 정보 없음 (제품 크기만으로 판단)" };

test("이격 자료가 없으면 초록 '설치 가능' 대신 몸체는 들어가고 설치 여유는 확인 필요", () => {
  const html = fitCardHtml({ verdict: "conditional", reasons: [open] });
  assert.match(html, /몸체는 들어가요 · 설치 여유는 확인 필요/);
  assert.ok(!html.includes("설치 가능합니다!"));
  assert.match(html, /v-conditional/);
  assert.match(html, /설치 여유/);
  assert.match(html, /뒤 여유 정보 없음/);   // 빠진 쪽만
});

test("이격 자료가 다 있으면 그대로 초록, 대안 버튼 조건은 바뀌지 않는다", () => {
  assert.match(fitCardHtml({ verdict: "fit", reasons: [] }), /설치 가능합니다!/);
  assert.equal(wantsAlternatives({ verdict: "conditional", reasons: [open] }), false);
});

test("이미 안 들어가는 제품은 불가 그대로", () => {
  const html = fitCardHtml({ verdict: "no_fit", reasons: [{ code: "hits_wall", verdict: "no_fit", label: "벽과 겹침" }, open] });
  assert.match(html, /v-no_fit/);
  assert.ok(!html.includes("몸체는 들어가요"));
});
