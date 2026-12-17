// '3D로 만드는 중' 게이지가 뚝 건너뛰지 않는다 (지예 12-16: 퍼센트와 그림이 버벅여 렉처럼 보였다).
// 집이 생기면 게이지를 '그리는 중' 시작점으로 한 번에 옮기던 줄 때문에 7 %에서 81 %로 한 장 만에 뛰었다.
// 지금은 목표만 바뀌고 보이는 값은 stepGauge가 시간에 맞춰 따라간다.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const src = readFileSync(new URL("../../apps/web/js/makeflow.js", import.meta.url), "utf8");

test("집이 생겨도 게이지 값을 한 번에 올리지 않는다", () => {
  assert.doesNotMatch(src, /shown\s*=\s*Math\.max\(\s*shown\s*,/);
  const sets = src.split("\n").filter((l) => /\bshown\s*=(?!=)/.test(l) && !/let\s.*shown\s*=\s*0/.test(l));
  assert.deepEqual(sets.map((l) => l.trim().startsWith("shown = stepGauge(")), [true], sets.join("\n"));
});

test("만드는 중 화면에 가려진 제품 목록은 화면 밖 카드 계산을 건너뛴다 (카드 280여 개, 높이 6만 px)", () => {
  const css = readFileSync(new URL("../../apps/web/studio.css", import.meta.url), "utf8");
  assert.doesNotMatch(css, /(^|\n)\s*#lib\s*>\s*li\.prod\s*\{[^}]*content-visibility/); // 평소에는 그대로 (색을 바꿀 때 목록이 밀리지 않게)
  const rule = css.match(/\[inert\]\s+#lib\s*>\s*li\.prod\s*\{[^}]*\}/)?.[0] || "";
  assert.match(rule, /content-visibility:\s*auto/);
  assert.match(rule, /contain-intrinsic-size:\s*auto\s+\d+px/); // 처음 보기 전에도 스크롤 길이가 비슷하게
});

// 휴대폰 (지예 12-16 이어서): 가려진 동안 제품 목록을 몇 번이고 새로 그리고(한 번에 0.1초 넘게),
// 아래 시트 높이를 매 장 재느라 마지막 '3D 화면을 그리는 중' 구간이 5~10fps였다.
const remodel = readFileSync(new URL("../../apps/web/js/remodel.js", import.meta.url), "utf8");

test("가려진 동안 제품 목록은 다시 그리지 않고, 만드는 중 화면이 닫히면 한 번 그린다", () => {
  const body = remodel.slice(remodel.indexOf("  renderLib = () => {"), remodel.indexOf("  renderLib = () => {") + 400);
  assert.match(body, /renderLib = \(\) => \{\s*\n\s*if \(covered\(\)\) \{ libLater = true; return; \}/);
  const made = remodel.slice(remodel.indexOf("const onMade = async () => {"), remodel.indexOf("document.addEventListener(MADE, onMade)"));
  assert.match(made, /if \(libLater\) \{ libLater = false; renderLib\(\); \}/);
  assert.ok(made.indexOf("renderLib()") < made.indexOf("await"), "다시 읽기를 기다리기 전에 그린다 (빈 목록이 보이지 않게)");
});

test("가려진 동안 아래 시트 높이는 매 장이 아니라 가끔 잰다", () => {
  assert.match(remodel, /const kick = \(\) => \{ if \(!raf\) raf = covered\(\) \? setTimeout\(sync, \d+\) : requestAnimationFrame\(sync\); \};/);
});
