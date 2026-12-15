// 지예 12-15: 벽 고치기에서 창·문·벽은 3D에서 테두리를 잡고 끌어 크기를 바꾼다 (카드의 숫자 칸은 보조). 실행: node --test tests/web/
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { alongWallMm } from "../../apps/web/js/wallsection.js";

const read = (p) => fs.readFileSync(new URL(`../../apps/web/js/${p}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const src = read("remodel.js"), viewer = read("viewer.js");

test("3D 벽 면 위 한 점을 벽 시작에서 잰 mm(벽 따라 u, 높이 y)로", () => {
  const w = { start: [1, 2], end: [5, 2] };
  assert.deepEqual(alongWallMm(w, [2.5, 3, 7]), { u: 1500, y: 3000 }); // 벽에서 떨어진 쪽(z)은 안 본다
  const v = { start: [0, 0], end: [0, -4] };
  assert.deepEqual(alongWallMm(v, [0.3, 1.2, -1]), { u: 1000, y: 1200 });
});

test("뷰어: 테두리 손잡이를 그리고, 누르면 다른 것보다 먼저 끈다", () => {
  assert.match(viewer, /setEdgeFrame\(f\)/);
  const down = viewer.slice(viewer.indexOf("const edge = edgeAt(e)"), viewer.indexOf("const end = stretchAt(e)"));
  assert.match(down, /startEdge\(e, edge\)/);
  assert.match(viewer, /if \(edgeDrag\) \{ moveEdge\(e\); return; \}/);
  assert.match(viewer, /if \(edgeDrag\) \{ down = null; endEdge\(\); return; \}/);
  assert.match(viewer, /handlers\.edgeDrag\?\.\(/);
  assert.match(viewer, /handlers\.onEdgeDrop\?\.\(/);
});

test("벽 고치기 카드: 고른 창·문은 그 창·문 테두리, 아니면 벽 테두리(양 끝·위)를 3D에 띄운다", () => {
  assert.match(src, /viewer\.setEdgeFrame\?\.\(wsSel \?/);
  assert.match(src, /edgeDrag: \(key, k, mmv, fine\) =>/);
  assert.match(src, /onEdgeDrop: \(key, k\) =>/);
});

test("벽 고치기를 끄면 테두리 손잡이도 없앤다", () => {
  const set = src.slice(src.indexOf("  moveWallHandlers = {\n"), src.indexOf("    pick: (id"));
  assert.match(set, /viewer\.setEdgeFrame\?\.\(null\)/);
});

test("벽 고치기·창·문 카드에 슬라이더가 안 보인다 (옮기기 막대까지, mm 칸만)", () => {
  const css = fs.readFileSync(new URL("../../apps/web/studio.css", import.meta.url), "utf8");
  assert.match(css, /\.wm\.edge3d \.ws-ends, \.wm\.edge3d \.ws-row input\[type="range"\], \.wm\.edge3d \.wm-range \{ display: none; \}/);
  assert.match(src, /box\.innerHTML = `<div class="wm edge3d \$\{opk \? "opk" : "wallk"\}">/);
});

test("창·문 모드는 고른 창·문에만 테두리 손잡이, 벽 고치기는 벽 테두리", () => {
  assert.match(src, /if \(!opk \|\| wsSel\) viewer\.setEdgeFrame\?\.\(wsSel \? \{/);
});
