// 평면도 SVG(plan.js planView): 글자가 겹치거나 깨지지 않고, 문은 그린 경첩·열리는 쪽대로 돈다
import { test } from "node:test";
import assert from "node:assert/strict";

globalThis.localStorage ??= { getItem: () => null, setItem: () => {}, removeItem: () => {} };
globalThis.window ??= globalThis;
globalThis.location ??= { hash: "", origin: "http://localhost", search: "" };
globalThis.document ??= { getElementById: () => null, querySelector: () => null, addEventListener: () => {} };
const { planView } = await import("../../apps/web/js/plan.js");

const fakeSvg = () => ({ style: {}, attrs: {}, innerHTML: "", setAttribute(k, v) { this.attrs[k] = v; } });
const wall = (id, start, end) => ({ wall_id: id, start, end, thickness_m: 0.1, scanned: { length_m: Math.hypot(end[0] - start[0], end[1] - start[1]), height_m: 2.4 } });
const BOX = [wall("w1", [0, 0], [6, 0]), wall("w2", [6, 0], [6, 4]), wall("w3", [6, 4], [0, 4]), wall("w4", [0, 4], [0, 0])];
const draw = (room) => { const svg = fakeSvg(); planView(svg, { objects: [], openings: [], ...room }); return svg; };

test("평면도 글자는 화면 글자 간격(letter-spacing)을 물려받지 않는다", () => {
  // 페이지 글자 간격(-0.14px)이 m 단위 SVG에서는 글자 하나 폭만큼이라 글자가 서로 겹쳐 깨졌다
  assert.equal(draw({ walls: BOX }).style.letterSpacing, "0");
});

function labels(html) {
  return [...html.matchAll(/<text x="([-\d.e]+)" y="([-\d.e]+)"[^>]*font-size:([\d.e]+)px[^>]*>(w\d+ [\d.]+m)<\/text>/g)]
    .map(([, x, y, f, t]) => ({ x: +x, y: +y, f: +f, t }));
}

test("벽 이름표는 서로 겹치지 않는다 (짧은 벽·가까운 나란한 벽은 긴 벽 이름표에 자리를 내준다)", () => {
  const walls = [...BOX];
  for (let i = 0; i < 6; i++) walls.push(wall(`w${5 + i}`, [1 + i * 0.3, 0], [1 + i * 0.3, 0.3]));  // 0.3 m 간격 짧은 벽들
  walls.push(wall("w11", [0, 0.25], [6, 0.25]));                                                   // w1 바로 옆 나란한 벽
  const ls = labels(draw({ walls }).innerHTML);
  assert.ok(ls.some((l) => l.t.startsWith("w1 ")) && ls.some((l) => l.t.startsWith("w2 ")));
  const box = (l) => ({ w: l.t.length * 0.6 * l.f, h: l.f });
  for (let i = 0; i < ls.length; i++) for (let j = i + 1; j < ls.length; j++) {
    const a = ls[i], b = ls[j], A = box(a), B = box(b);
    const apart = Math.abs(a.x - b.x) >= (A.w + B.w) / 2 || Math.abs(a.y - b.y) >= (A.h + B.h) / 2;
    assert.ok(apart, `${a.t} / ${b.t}`);
  }
});

function swings(html) {
  return [...html.matchAll(/<path class="swing" d="M ([-\d.e]+) ([-\d.e]+) L ([-\d.e]+) ([-\d.e]+) A ([\d.e]+)/g)]
    .map(([, x, y, tx, ty, r]) => ({ hinge: [+x, +y], tip: [+tx, +ty], r: +r }));
}

test("도면에서 읽은 문은 경첩 끝과 열리는 쪽 그대로, 문짝 폭으로 돈다", () => {
  const openings = [
    { opening_id: "d1", type: "door", wall_id: "w1", offset_m: 1, width_m: 0.8, hinge: "end", swing: "left" },   // 경첩 (1.8, 0), 왼쪽 = y+
    { opening_id: "d2", type: "door", wall_id: "w3", offset_m: 1, width_m: 0.9, hinge: "start", swing: "right" }, // 경첩 (5, 4), 오른쪽 = y+ 바깥
  ];
  const [a, b] = swings(draw({ walls: BOX, openings }).innerHTML);
  assert.deepEqual(a.hinge.map((v) => +v.toFixed(3)), [1.8, 0]);
  assert.deepEqual(a.tip.map((v) => +v.toFixed(3)), [1.8, 0.8]);
  assert.equal(a.r, 0.8);
  assert.deepEqual(b.hinge.map((v) => +v.toFixed(3)), [5, 4]);
  assert.deepEqual(b.tip.map((v) => +v.toFixed(3)), [5, 4.9]);
});

test("문짝 없는 트인 곳은 호를 그리지 않고, 붙박이장 문짝은 짝마다 돈다", () => {
  const openings = [
    { opening_id: "op1", type: "opening", wall_id: "w2", offset_m: 0.5, width_m: 2 },
    { opening_id: "op2a", type: "opening", wall_id: "w4", offset_m: 0.5, width_m: 0.45, hinge: "start", swing: "right" },
    { opening_id: "op2b", type: "opening", wall_id: "w4", offset_m: 0.95, width_m: 0.45, hinge: "end", swing: "right" },
  ];
  const s = swings(draw({ walls: BOX, openings }).innerHTML);
  assert.equal(s.length, 2);
  assert.ok(s.every((x) => x.r === 0.45));
});
