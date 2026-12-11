// 고른 벽 단면(벽을 앞에서 본 모습): 벽 높이·문·창을 슬라이더와 mm 칸으로 고친다 (apps/web/js/wallsection.js)
import test from "node:test";
import assert from "node:assert/strict";
import { sectionSvg, opLimits, wallHeightLimits } from "../../apps/web/js/wallsection.js";

const wall = { wall_id: "w1", start: [0, 0], end: [4, 0], thickness_m: 0.1, scanned: { height_m: 2.4 } };
const win = { opening_id: "o1", wall_id: "w1", type: "window", offset_m: 1, width_m: 1.5, height_m: 1.2, sill_m: 0.9 };
const door = { opening_id: "o2", wall_id: "w1", type: "door", offset_m: 3, width_m: 0.9, height_m: 2.1, sill_m: 0 };

test("단면 그림: 벽 하나와 문·창마다 누를 수 있는 칸, 고른 것은 표시", () => {
  const svg = sectionSvg(wall, [win, door], { heightMm: 2400, sel: "o1" });
  assert.match(svg, /^<svg/);
  assert.equal((svg.match(/data-op="/g) || []).length, 2);
  assert.match(svg, /class="ws-op on"[^>]*data-op="o1"|data-op="o1"[^>]*class="ws-op on"/);
  assert.doesNotMatch(svg, /data-op="o2"[^>]*class="ws-op on"/);
});

test("단면 그림: 높이를 바꾸면 벽이 그만큼 낮아진다 (같은 길이일 때 비율대로)", () => {
  const tall = sectionSvg(wall, [], { heightMm: 2400 }), low = sectionSvg(wall, [], { heightMm: 1200 });
  const h = (s) => +s.match(/class="ws-wall"[^>]*height="([\d.]+)"/)[1];
  assert.ok(Math.abs(h(low) * 2 - h(tall)) < 0.6);
});

test("문·창 슬라이더 범위 (mm): 위로 50 mm 남기고, 벽 길이 안에서", () => {
  const r = opLimits(win, 2400, 4000);
  assert.deepEqual(r.w, [400, 4000]);
  assert.deepEqual(r.h, [300, 2400 - 50 - 900]);
  assert.deepEqual(r.sill, [0, 2400 - 50 - 1200]);
  assert.deepEqual(r.off, [0, 4000 - 1500]);
  assert.equal(opLimits(door, 2400, 4000).sill, null); // 문은 창 아래 높이가 없다
});

test("벽 높이 슬라이더: 100 mm ~ 5,000 mm", () => {
  assert.deepEqual(wallHeightLimits(), [100, 5000]);
});
