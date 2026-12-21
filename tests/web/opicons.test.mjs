// 지예 12-22: 창·문 모드 '넣을 창·문' 버튼에 글만 말고 종류마다 맞춘 선 그림(hairline)도 같이. 실행: node --test tests/web/
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { WIN_PRESETS } from "../../apps/web/js/wallmove.js";
import { opIcon } from "../../apps/web/js/opicons.js";

const kinds = [...WIN_PRESETS.map((x) => ({ type: "window", ...x })), { type: "door" }];

test("종류마다 다른 그림이고, 글자·채움 없이 선만 (Hairline: 밝은 선은 창·문 하나)", () => {
  const svgs = kinds.map((k) => opIcon(k));
  assert.equal(new Set(svgs).size, svgs.length);
  for (const s of svgs) {
    assert.match(s, /^<svg class="op-ic" viewBox="[-\d. ]+" aria-hidden="true">/);
    assert.doesNotMatch(s, /<text|fill="(?!none)/);
    assert.match(s, /class="oi-h"/); // 창·문 테두리
    assert.match(s, /class="oi-s"/); // 벽 윤곽
    assert.doesNotMatch(s, /NaN|undefined/);
  }
});

test("통창·새시는 바닥까지, 일반 창·작은 창은 벽 중간에 (창 아래 높이 순서대로)", () => {
  const low = (k) => Math.max(...[...opIcon(k).matchAll(/class="oi-h" d="([^"]+)"/g)].flatMap((m) => m[1].match(/-?[\d.]+/g).filter((_, i) => i % 2).map(Number)));
  const [glass, sash, plain, small] = kinds.map(low);
  assert.ok(Math.abs(glass - sash) < 4, "통창·새시 밑변은 바닥");
  assert.ok(plain < glass - 4 && small < plain, "일반 창은 바닥보다 위, 작은 창은 그보다 위");
});

test("복사한 창·문은 복사한 것과 같은 그림 (문이면 문, 창이면 그 창 종류)", () => {
  assert.equal(opIcon({ type: "door", w: 900 }), opIcon({ type: "door" }));
  assert.match(opIcon({ type: "window", style: "sliding4", sill: 0, w: 3000 }), /oi-h/);
});

test("창·문 카드 버튼이 그림과 이름을 같이 보여 준다", () => {
  const src = fs.readFileSync(new URL("../../apps/web/js/remodel.js", import.meta.url), "utf8");
  assert.match(src, /import \{ opIcon \} from "\.\/opicons\.js";/);
  assert.match(src, /const tile = \(k, label, title\) => `<button class="chip op-tile[^`]*\$\{opIcon\(tileKind\(k\)\)\}<span>\$\{label\}<\/span><\/button>`/);
  const css = fs.readFileSync(new URL("../../apps/web/studio.css", import.meta.url), "utf8");
  assert.match(css, /\.op-tile \.op-ic \{/);
  const sw = fs.readFileSync(new URL("../../apps/web/sw.js", import.meta.url), "utf8");
  assert.match(sw, /js\/opicons\.js/);
});
