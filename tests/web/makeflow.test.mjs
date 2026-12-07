// '3D로 만드는 중' 화면(apps/web/js/makeflow.js)은 처음부터 끝까지 진행만 보여 준다. 실행: node --test tests/web/*.test.mjs
// 설문 창이 이 화면을 덮으면 게이지가 0 %에 멈춘 것처럼 보이고, 설문을 닫기 전에는 집이 열리지 않았다.
// 설문은 집이 열린 뒤 본 화면(remodel.js)이 묻는다. 브라우저 흐름은 tests/e2e/make_flow.js가 본다.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const read = (p) => readFileSync(new URL(`../../apps/web/${p}`, import.meta.url), "utf8");
const flow = read("js/makeflow.js");

test("만드는 중 화면은 설문 창을 띄우지 않는다", () => {
  assert.doesNotMatch(flow, /homeinfo\.js|openOnboarding/);
});

test("집 열기는 설문 답을 기다리지 않는다", () => {
  assert.doesNotMatch(flow, /await survey/);
});

test("게이지는 처음부터 돈다 (설문을 마칠 때까지 멈춰 두지 않는다)", () => {
  assert.doesNotMatch(flow, /playing/);
  assert.doesNotMatch(flow + read("make.css"), /mk-asking/);
});
