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

test("제품 목록 카드는 화면 밖이면 그리기·배치 계산을 건너뛴다 (카드 280여 개, 높이 6만 px)", () => {
  const css = readFileSync(new URL("../../apps/web/studio.css", import.meta.url), "utf8");
  const rule = css.match(/#lib\s*>\s*li\.prod\s*\{[^}]*\}/)?.[0] || "";
  assert.match(rule, /content-visibility:\s*auto/);
  assert.match(rule, /contain-intrinsic-size:\s*auto\s+\d+px/); // 처음 보기 전에도 스크롤 길이가 비슷하게
});
