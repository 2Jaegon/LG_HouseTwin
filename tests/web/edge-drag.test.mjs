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

test("벽 고치기 카드는 벽 테두리(양 끝·위), 창·문 카드는 고른 창·문 테두리를 3D에 띄운다", () => {
  assert.match(src, /viewer\.setEdgeFrame\?\.\(\{ key: w\.wall_id, start: w\.start, end: w\.end, thick: w\.thickness_m, rect: edgeNow\(\), edges: \["l", "r", "t"\]/);
  assert.match(src, /opFrame = \{ key: sel\.opening_id, start: w\.start, end: w\.end, thick: w\.thickness_m, rect: \{ \.\.\.e0 \}, edges: \["l", "r", "b", "t"\]/);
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
  assert.equal((src.match(/box\.innerHTML = `<div class="wm edge3d">/g) || []).length, 2); // 벽 고치기 카드, 창·문 카드
});

test("창·문 모드는 고른 창·문에만 테두리 손잡이 (든 창·문이 있으면 그 자리 테두리만, 손잡이 없이)", () => {
  assert.match(src, /if \(!a\) viewer\.setEdgeFrame\?\.\(opFrame\)/);
  assert.match(src, /key: "new-op", [^\n]*edges: \[\] \}/);
});

test("테두리 가운데 쪽은 손잡이가 아니라 몸통: 멀리서 봐 손잡이가 커져도 가운데를 잡으면 끌어 옮긴다", () => {
  const at = viewer.slice(viewer.indexOf("const edgeAt = (e) => {"), viewer.indexOf("const edgePoint = (e) =>"));
  assert.match(at, /edgePoint\(e\)/);
  assert.match(at, /return null; \/\/ 가운데/);
});

test("테두리 손잡이 점은 작게 (지예 12-16: 잡아 끄는 점이 너무 크다). 잡는 자리는 그보다 넓게 둔다", () => {
  const pl = viewer.slice(viewer.indexOf("const placeEdge = () => {"), viewer.indexOf("const edgeAt = (e) => {"));
  const r = (name) => +pl.match(new RegExp(`${name} = new THREE\\.Mesh\\(new THREE\\.CircleGeometry\\(([0-9.]+)`))[1];
  assert.ok(r("rim") <= 0.045, r("rim"));
  assert.ok(r("grip") >= 2.5 * r("rim"));
  assert.match(pl, /h\.scale\.setScalar\(Math\.max\(1, cam\.position\.distanceTo\(h\.position\) \/ 6\)\)/);
});

test("사이드바 X 버튼은 네모 가운데 (grid면 숨긴 '닫기' 글자가 둘째 줄이 돼 X가 위로 뜬다)", () => {
  const css = fs.readFileSync(new URL("../../apps/web/redesign.css", import.meta.url), "utf8");
  for (const block of css.split("}")) {
    if (/font-size: 0/.test(block) && /(Close|insp-close|reCancel)/.test(block)) assert.doesNotMatch(block, /inline-grid/, block.slice(0, 120));
  }
});
