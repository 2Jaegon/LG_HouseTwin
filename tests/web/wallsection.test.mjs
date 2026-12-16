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

// 양 끝 슬라이더: 창·문을 왼쪽·오른쪽 끝, 아래·위 끝으로 다룬다 (지예: 양 옆으로 조절, 원래 크기는 반투명)
import { opEnds, moveEnd, opFromEnds } from "../../apps/web/js/wallsection.js";
import { openingSpan } from "../../apps/web/js/wallmove.js";

test("창·문 양 끝 (mm): 왼쪽·오른쪽·아래·위", () => {
  assert.deepEqual(opEnds(win), { l: 1000, r: 2500, b: 900, t: 2100 });
  assert.deepEqual(opEnds(door), { l: 3000, r: 3900, b: 0, t: 2100 });
});

test("한쪽 끝만 움직이면 다른 끝은 그대로, 빈 칸·최소 크기·위 50 mm 안에서 멈춘다", () => {
  const lim = { span: [50, 3950], top: 2400 };
  const e = opEnds(win);
  assert.deepEqual(moveEnd(e, "l", 600, lim), { ...e, l: 600 });
  assert.deepEqual(moveEnd(e, "l", 0, lim), { ...e, l: 50 });          // 벽 끝(빈 칸 끝)까지만
  assert.deepEqual(moveEnd(e, "l", 2400, lim), { ...e, l: 2100 });     // 폭 400 mm는 남긴다
  assert.deepEqual(moveEnd(e, "r", 9000, lim), { ...e, r: 3950 });
  assert.deepEqual(moveEnd(e, "t", 2400, lim), { ...e, t: 2350 });     // 위로 50 mm 남긴다
  assert.deepEqual(moveEnd(e, "b", 2000, lim), { ...e, b: 1800 });     // 높이 300 mm는 남긴다
  assert.deepEqual(moveEnd(opEnds(door), "b", 500, { ...lim, door: true }), opEnds(door)); // 문은 바닥에 붙어 있다
});

test("양 끝을 저장할 값으로 (m)", () => {
  assert.deepEqual(opFromEnds({ l: 600, r: 2500, b: 900, t: 2100 }), { offset_m: 0.6, width_m: 1.9, sill_m: 0.9, height_m: 1.2 });
});

test("창이 넓힐 수 있는 빈 칸: 벽 끝·닿은 벽·옆 문·창에서 5 cm 앞까지", () => {
  const walls = [wall, { wall_id: "w2", start: [4, 0], end: [4, 3], thickness_m: 0.1 }, { wall_id: "w3", start: [0, 3], end: [0, 0], thickness_m: 0.1 }];
  const [a, b] = openingSpan(win, walls, [win, door]);
  assert.ok(Math.abs(a - 0.1) < 1e-9, `a ${a}`);   // 닿은 벽 w3 두께 반 + 5 cm
  assert.ok(Math.abs(b - 2.95) < 1e-9, `b ${b}`);  // 문(3.0) 5 cm 앞
});

test("단면 그림: 끄는 중이면 원래 크기를 반투명하게 같이 그린다", () => {
  const svg = sectionSvg(wall, [win], { heightMm: 2000, sel: "o1", over: { o1: { w: 1900, h: 1200, sill: 900, off: 600 } } });
  assert.equal((svg.match(/class="ws-ghost"/g) || []).length, 2); // 원래 벽 높이 2,400, 원래 창
  assert.doesNotMatch(sectionSvg(wall, [win], { heightMm: 2400, sel: "o1" }), /ws-ghost/); // 안 바꿨으면 없다
});

import { endsHtml } from "../../apps/web/js/wallsection.js";

test("양 끝 슬라이더 HTML: 한 줄에 두 손잡이, 원래 자리 반투명 띠, 손잡이마다 읽어 줄 이름", () => {
  const h = endsHtml("x", "좌우", [0, 4000], [1000, 2500], { names: ["왼쪽 끝", "오른쪽 끝"] });
  assert.equal((h.match(/type="range"/g) || []).length, 2);
  assert.match(h, /data-end="l"[^>]*min="0"[^>]*max="4000"[^>]*value="1000"[^>]*aria-label="왼쪽 끝"/);
  assert.match(h, /data-end="r"[^>]*value="2500"[^>]*aria-label="오른쪽 끝"/);
  assert.match(h, /class="ws-ends-ghost"/);
  assert.match(h, /--ga:25%;--gb:62\.5%/);
  // 문의 아래·위: 위 끝만 (아래는 바닥)
  const d = endsHtml("y", "아래·위", [0, 2400], [0, 2100], { keys: ["b", "t"], only: "t", names: ["아래 끝", "위 끝"] });
  assert.equal((d.match(/type="range"/g) || []).length, 1);
  assert.match(d, /data-end="t"/);
});

import { sectionInset } from "../../apps/web/js/wallsection.js";

test("단면 그림에서 벽이 차지하는 가로 자리: 좌우 슬라이더를 벽 양 끝에 맞춘다", () => {
  const [a, b] = sectionInset(wall, [win], { heightMm: 2400 }); // 높이에 맞춰 줄어 양옆이 빈다
  assert.ok(Math.abs(a - b) < 1e-9 && a > 0.1 && a < 0.12, `${a}`);
  const long = { ...wall, end: [12, 0] }, [c] = sectionInset(long, [], { heightMm: 2400 }); // 긴 벽은 폭에 맞춰 여백만
  assert.ok(Math.abs(c - 6 / 296) < 1e-9);
  assert.match(endsHtml("x", "", [0, 4000], [1000, 2500], { inset: [0.1, 0.2] }), /--l0:10%;--r0:20%/);
});

test("양 끝 슬라이더 묶기는 창·문 줄(x·y)만 건드린다 (벽 길이 줄은 따로)", async () => {
  const src = (await import("node:fs")).readFileSync(new URL("../../apps/web/js/wallsection.js", import.meta.url), "utf8");
  assert.match(src, /const OP_ROWS = '\[data-ends="x"\], \[data-ends="y"\]'/);
  const { endsBand } = await import("../../apps/web/js/wallsection.js");
  const set = {}, row = { dataset: { lo: "-1000", hi: "3000" }, style: { setProperty: (k, v) => (set[k] = v) } };
  endsBand(row, 0, 2000);
  assert.deepEqual(set, { "--a": "25%", "--b": "75%" });
});

test("단면 그림: 벽 길이를 바꾸는 중이면 원래 벽 자리를 반투명하게", () => {
  const svg = sectionSvg(wall, [], { heightMm: 2400, was: { x: 500, w: 3000 } });
  assert.equal((svg.match(/class="ws-ghost"/g) || []).length, 1);
});

test("창·문 그림은 벽 높이 기준 같은 비율: 높이를 낮춰도 그림 폭은 그대로 (지예 12-16)", async () => {
  const { opFigure } = await import("../../apps/web/js/wallsection.js");
  const tall = opFigure({ l: 0, r: 1200, b: 900, t: 2100 }, 2400);
  const low = opFigure({ l: 0, r: 1200, b: 900, t: 1500 }, 2400);
  assert.equal(low.w, tall.w);
  assert.ok(low.h < tall.h);
  assert.equal(low.b, tall.b); // 창 아래 높이도 그대로
  const door = opFigure({ l: 0, r: 900, b: 0, t: 2100 }, 2400);
  assert.equal(door.b, 0);
  assert.ok(Math.abs(door.h / door.w - 2100 / 900) < 0.01); // 실제 비율 그대로
  assert.ok(opFigure({ l: 0, r: 2400, b: 0, t: 2400 }, 2400).h <= 120); // 벽 높이 = 그림 칸 높이
});
