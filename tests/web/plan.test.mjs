// 평면도 (apps/web/js/plan.js). 실행: node --test tests/web/
// 평면도 좌표는 m라 글자 크기가 0.2 같은 1 미만이 된다. Chrome은 그런 글자의 자간을 크게 틀려
// "1 m"·벽 길이가 한 자리에 겹쳐 보였다 (2026-12-07 스캔·도면 둘 다). 글자는 1 넘는 크기로 쓰고 scale로 줄인다.
import test from "node:test";
import assert from "node:assert/strict";

globalThis.document = { getElementById: () => null };
globalThis.window = globalThis;
const { planView } = await import("../../apps/web/js/plan.js");

const wall = (id, s, e) => ({ wall_id: id, start: s, end: e, thickness_m: 0.16, scanned: { length_m: Math.hypot(e[0] - s[0], e[1] - s[1]) } });
const room = {
  walls: [wall("w0", [0, 0], [4, 0]), wall("w1", [4, 0], [4, 3]), wall("w2", [4, 3], [0, 3]), wall("w3", [0, 3], [0, 0])],
  objects: [{ object_id: "o1", category: "fireplace", position: [2, 0, 1.5], yaw_rad: 0, bbox_m: { w: 1, h: 1, d: 0.5 } }],
  openings: [],
};

function texts(opts = {}, home = room) {
  const svg = { setAttribute() {}, innerHTML: "" };
  planView(svg, home, { zones: [{ zone_id: "z", purpose: "living", name: "거실", polygon_m: [[0, 0], [4, 0], [4, 3], [0, 3]] }], northDeg: 0, ...opts });
  return [...svg.innerHTML.matchAll(/<text\b([^>]*)>([^<]*)<\/text>/g)].map(([, attrs, body]) => {
    const fs = +/font-size:\s*([\d.e-]+)px/.exec(attrs)[1];
    const sc = /transform="scale\(([\d.e-]+)\)"/.exec(attrs);
    const num = (a) => +new RegExp(` ${a}="(-?[\\d.e-]+)"`).exec(attrs)[1];
    const k = sc ? +sc[1] : 1;
    return { body, fs, k, x: num("x") * k, y: num("y") * k };
  });
}

test("평면도 글자는 글자 크기 1 이상으로 쓰고 scale로 줄인다 (Chrome 자간 겹침)", () => {
  const ts = texts();
  assert.ok(ts.some((t) => t.body === "1 m"));
  assert.ok(ts.some((t) => t.body === "거실"));
  for (const t of ts) assert.ok(t.fs >= 1, `${t.body}: 글자 크기 ${t.fs}`);
});

test("보이는 글자 크기와 자리는 그대로다", () => {
  const ts = texts();
  const one = ts.find((t) => t.body === "1 m");
  const k = (4 + 1) / 600;  // 화면 1px ≈ k m (가로 4 m + 여백 0.5 × 2)
  assert.ok(Math.abs(one.fs * one.k - 10 * k) < 1e-9, `${one.fs * one.k}`);
  assert.ok(Math.abs(one.x - (-0.5 + 14 * k + 0.5)) < 1e-9, `${one.x}`);
  const zone = ts.find((t) => t.body === "거실");
  assert.ok(Math.abs(zone.x - 2) < 1e-9 && Math.abs(zone.y - 1.5) < 1e-9);
});

test("문 없이 트인 곳은 문짝·여는 호 없이 비워 둔다 (스캔 거실-주방 사이 2.8 m 트인 곳이 큰 문처럼 보였다)", () => {
  const svg = { setAttribute() {}, innerHTML: "" };
  const open = { ...room, openings: [
    { opening_id: "op1", type: "opening", wall_id: "w0", offset_m: 0.5, width_m: 2.8, height_m: 2.1, sill_m: 0 },
    { opening_id: "d1", type: "door", wall_id: "w2", offset_m: 1, width_m: 0.9, height_m: 2.1, sill_m: 0 },
  ] };
  planView(svg, open);
  const swings = svg.innerHTML.match(/class="swing"/g) || [];
  assert.equal(swings.length, 1, "문 하나만 호를 그린다");
  assert.ok(/class="door opening"/.test(svg.innerHTML), "트인 곳은 문처럼 벽만 비운다");
});

test("양개문(경첩 양쪽)은 반 폭 문짝 두 개와 호 두 개로 그린다", () => {
  const svg = { setAttribute() {}, innerHTML: "" };
  planView(svg, { ...room, openings: [{ opening_id: "d1", type: "door", wall_id: "w0", offset_m: 1, width_m: 1.6, height_m: 2.1, sill_m: 0, hinge: "both" }] });
  const arcs = [...svg.innerHTML.matchAll(/class="swing" d="M [^"]* A ([\d.]+) /g)].map((m) => +m[1]);
  assert.deepEqual(arcs, [0.8, 0.8]);
});

test("벽 이름표는 서로 겹치지 않는다 (짧은 벽·가까운 나란한 벽은 긴 벽 이름표에 자리를 내준다)", () => {
  const walls = [...room.walls];
  for (let i = 0; i < 6; i++) walls.push(wall(`w${5 + i}`, [1 + i * 0.3, 0], [1 + i * 0.3, 0.3]));  // 0.3 m 간격 짧은 벽들
  walls.push(wall("w11", [0, 0.25], [4, 0.25]));                                                   // w0 바로 옆 나란한 벽
  const ls = texts({ zones: [], northDeg: null }, { ...room, walls }).filter((t) => /^w\d+ /.test(t.body));
  assert.ok(ls.some((l) => l.body.startsWith("w0 ")) && ls.some((l) => l.body.startsWith("w1 ")));
  const size = (l) => ({ w: l.body.length * 0.6 * l.fs * l.k, h: l.fs * l.k });
  for (let i = 0; i < ls.length; i++) for (let j = i + 1; j < ls.length; j++) {
    const a = ls[i], b = ls[j], A = size(a), B = size(b);
    assert.ok(Math.abs(a.x - b.x) >= (A.w + B.w) / 2 - 1e-9 || Math.abs(a.y - b.y) >= (A.h + B.h) / 2 - 1e-9, `${a.body} / ${b.body}`);
  }
});

function swingsOf(openings) {
  const svg = { setAttribute() {}, innerHTML: "" };
  planView(svg, { ...room, openings });
  return [...svg.innerHTML.matchAll(/class="swing" d="M ([-\d.e]+) ([-\d.e]+) L ([-\d.e]+) ([-\d.e]+) A ([\d.e]+)/g)]
    .map(([, x, y, tx, ty, r]) => ({ hinge: [+x, +y].map((v) => +v.toFixed(3)), tip: [+tx, +ty].map((v) => +v.toFixed(3)), r: +r }));
}

test("도면에서 읽은 문은 경첩 끝과 열리는 쪽 그대로 돈다", () => {
  const [a, b] = swingsOf([
    { opening_id: "d1", type: "door", wall_id: "w0", offset_m: 1, width_m: 0.8, height_m: 2.1, hinge: "end", swing: "left" },   // 경첩 (1.8, 0), 왼쪽 = y+
    { opening_id: "d2", type: "door", wall_id: "w2", offset_m: 1, width_m: 0.9, height_m: 2.1, hinge: "start", swing: "right" }, // 경첩 (3, 3), 오른쪽 = y+ (집 밖)
  ]);
  assert.deepEqual([a.hinge, a.tip, a.r], [[1.8, 0], [1.8, 0.8], 0.8]);
  assert.deepEqual([b.hinge, b.tip, b.r], [[3, 3], [3, 3.9], 0.9]);
});

test("양개문도 그린 쪽으로 연다", () => {
  const s = swingsOf([{ opening_id: "d1", type: "door", wall_id: "w0", offset_m: 1, width_m: 1.6, height_m: 2.1, hinge: "both", swing: "right" }]);
  assert.deepEqual(s.map((x) => x.tip), [[1, -0.8], [2.6, -0.8]]);   // 오른쪽 = y− (집 밖)
});

// 2026-12-08 지예: 도면에 열리는 호가 없는 문(전실 d5, 드레스룸 d14)을 여닫이 두 짝으로 그렸다.
// 미닫이문은 호 없이, 벽 줄 위에 서로 겹친 문짝 두 장으로 그린다 (walk.js slidePanels, 3D와 같은 자리).
test("미닫이문은 호 없이 벽 줄 위에 겹친 문짝 두 장으로 그린다", () => {
  const svg = { setAttribute() {}, innerHTML: "" };
  planView(svg, { ...room, openings: [{ opening_id: "d5", type: "door", wall_id: "w0", offset_m: 1, width_m: 1, height_m: 2.1, sill_m: 0, operation: "sliding" }] });
  assert.equal([...svg.innerHTML.matchAll(/class="swing" d="/g)].length, 0, "열리는 호가 없다");
  const panels = [...svg.innerHTML.matchAll(/class="swing slide" x1="([-\d.e]+)" y1="([-\d.e]+)" x2="([-\d.e]+)" y2="([-\d.e]+)"/g)].map((m) => m.slice(1).map(Number));
  assert.equal(panels.length, 2);
  const [a, b] = panels;   // 문은 w0 (y = 0) 위 x = 1..2
  assert.ok(Math.abs(a[0] - 1) < 1e-9 && Math.abs(b[2] - 2) < 1e-9, "문 양 끝에서 시작한다");
  assert.ok(a[2] > 1.5 && b[0] < 1.5 && a[2] > b[0], "가운데에서 서로 겹친다");
  assert.ok(a[1] === a[3] && b[1] === b[3] && a[1] * b[1] < 0, "벽 줄과 나란히, 벽 가운데 줄 양쪽에 한 장씩");
  assert.ok(Math.abs(a[1]) < 0.08 && Math.abs(b[1]) < 0.08, "벽 두께 안");
  assert.ok(/class="door" x1="1" y1="0" x2="2" y2="0"/.test(svg.innerHTML), "벽은 문 폭만큼 비운다");
});

// ---- 2026-12-07 운영 집 (도면만 p_031 · 스캔 + 도면 p_033) ----
// 벽 이름표가 변기·욕조 이름 위에 놓이고, 벽 선에 그어지고, 문 자리에 잘리고, 평면도 위·아래 밖으로 나가 잘렸다.
// 스캔 + 도면 집은 스캔 좌표라 올린 도면에서 90° 돌아가 보였다 → 도면을 놓은 각도(floorplan.place.rot_deg)만큼 돌려 그린다.
import fs from "node:fs";
const house = (n) => JSON.parse(fs.readFileSync(new URL(`./fixtures/${n}.json`, import.meta.url)));
const KO = /[\u3131-\uD7A3]/;
const textW = (s, f) => [...s].reduce((a, c) => a + (KO.test(c) ? 1 : 0.6), 0) * f;

/** 평면도를 그려 화면 좌표(돌린 뒤)로 읽는다: 글자 상자, 벽·문 선분, 보이는 범위 */
function drawn(home, opts = {}) {
  let vb = null;
  const svg = { setAttribute(k, v) { if (k === "viewBox") vb = v.split(" ").map(Number); }, innerHTML: "" };
  const pv = planView(svg, home, opts);
  const deg = opts.viewDeg || 0, r = (deg * Math.PI) / 180, V = ([x, y]) => [Math.cos(r) * x - Math.sin(r) * y, Math.sin(r) * x + Math.cos(r) * y];
  const layer = /<g id="planLayer" transform="rotate\(([-\d.e]+)\)">/.exec(svg.innerHTML);
  const end = layer ? svg.innerHTML.lastIndexOf('<g id="ghost">') : -1;
  const inLayer = (i) => layer && i > layer.index && i < end;
  const texts = [...svg.innerHTML.matchAll(/<text\b([^>]*)>([^<]*)<\/text>/g)].map((m) => {
    const [, attrs, body] = m;
    const k = +/scale\(([\d.e-]+)\)/.exec(attrs)[1], fs_ = +/font-size:\s*([\d.e-]+)px/.exec(attrs)[1] * k;
    const num = (a) => +new RegExp(` ${a}="(-?[\\d.e-]+)"`).exec(attrs)[1] * k;
    const turn = /rotate\((-?[\d.e]+) /.exec(attrs);
    const at = inLayer(m.index) ? V([num("x"), num("y")]) : [num("x"), num("y")];
    return { body, x: at[0], y: at[1], w: textW(body, fs_), h: fs_, upright: inLayer(m.index) ? !!turn && Math.abs(+turn[1] + deg) < 1e-9 : !turn };
  });
  const walls = Object.fromEntries(home.walls.map((w) => [w.wall_id, w]));
  const segs = home.walls.map((w) => ({ id: w.wall_id, a: V(w.start), b: V(w.end), half: Math.max(w.thickness_m || 0.1, pv.sw(5)) / 2 }));
  const gaps = home.openings.filter((o) => walls[o.wall_id]).map((o) => {
    const w = walls[o.wall_id], L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]);
    const at = (m) => [w.start[0] + ((w.end[0] - w.start[0]) * m) / L, w.start[1] + ((w.end[1] - w.start[1]) * m) / L];
    return { id: o.opening_id, a: V(at(o.offset_m)), b: V(at(o.offset_m + o.width_m)), half: Math.max(w.thickness_m || 0.1, pv.sw(5)) / 2 };
  });
  return { texts, labels: texts.filter((t) => /^f?w\d+ [\d.]+m$/.test(t.body)), segs, gaps, vb, html: svg.innerHTML, layer: layer && +layer[1], pv };
}
/** 선분(굵기 half)이 글자 상자를 지나는지 */
function strikes(s, t) {
  const x0 = t.x - t.w / 2 - s.half, x1 = t.x + t.w / 2 + s.half, y0 = t.y - t.h / 2 - s.half, y1 = t.y + t.h / 2 + s.half;
  let lo = 0, hi = 1;
  for (const [p, d, a, b] of [[s.a[0], s.b[0] - s.a[0], x0, x1], [s.a[1], s.b[1] - s.a[1], y0, y1]]) {
    if (Math.abs(d) < 1e-12) { if (p <= a || p >= b) return false; continue; }
    const u = (a - p) / d, v = (b - p) / d;
    lo = Math.max(lo, Math.min(u, v)); hi = Math.min(hi, Math.max(u, v));
  }
  return lo < hi - 1e-9;
}
const overlap = (a, b) => Math.abs(a.x - b.x) < (a.w + b.w) / 2 - 1e-9 && Math.abs(a.y - b.y) < (a.h + b.h) / 2 - 1e-9;
const ZONES = (home) => (home.labels || []).map((l, i) => ({ zone_id: `z${i}`, purpose: "other", name: l.text, polygon_m: [[l.at[0] - 1, l.at[1] - 1], [l.at[0] + 1, l.at[1] - 1], [l.at[0] + 1, l.at[1] + 1], [l.at[0] - 1, l.at[1] + 1]] }));

for (const [name, opts] of [["house-plan", {}], ["house-merged", {}], ["house-merged", { viewDeg: 270.2 }], ["house-scan", {}]]) {
  const tag = `${name}${opts.viewDeg ? " (도면 방향으로 돌림)" : ""}`;
  test(`운영 집 ${tag}: 벽 이름표가 벽 선·문 자리·다른 글자와 겹치지 않고 평면도 안에 있다`, () => {
    const home = house(name), d = drawn(home, { ...opts, zones: ZONES(home) });
    const others = d.texts.filter((t) => !d.labels.includes(t));
    assert.ok(others.some((t) => KO.test(t.body)), "가구·방 이름이 그려져 있다");
    assert.ok(d.labels.length >= Math.min(12, home.walls.length / 2), `이름표가 너무 적다: ${d.labels.length}`);
    for (const l of d.labels) {
      for (const s of d.segs) assert.ok(!strikes(s, l), `${l.body}에 벽 ${s.id} 선이 그어진다`);
      for (const g of d.gaps) assert.ok(!strikes(g, l), `${l.body}가 ${g.id} 자리에 잘린다`);
      for (const t of others) assert.ok(!overlap(l, t), `${l.body}가 '${t.body}' 위에 놓였다`);
      for (const m of d.labels) assert.ok(m === l || !overlap(l, m), `${l.body} / ${m.body}`);
      assert.ok(l.x - l.w / 2 >= d.vb[0] && l.x + l.w / 2 <= d.vb[0] + d.vb[2] && l.y - l.h / 2 >= d.vb[1] && l.y + l.h / 2 <= d.vb[1] + d.vb[3], `${l.body}가 평면도 밖으로 나간다`);
    }
  });
}

test("스캔 + 도면 집은 도면을 놓은 각도만큼 돌려 그린다: 올린 도면처럼 가로로 길고, 글자는 똑바로", () => {
  const home = house("house-merged"), flat = drawn(home), turned = drawn(home, { viewDeg: 270.2, northDeg: 0 });
  assert.ok(flat.vb[3] > flat.vb[2] && flat.layer === null, "안 돌리면 스캔 좌표 그대로 세로로 길다 (감싸는 층도 없다)");
  assert.ok(turned.vb[2] > turned.vb[3], `돌리면 가로로 길다: ${turned.vb}`);
  assert.equal(turned.layer, 270.2);
  const plan = house("house-plan"), xs = plan.walls.flatMap((w) => [w.start[0], w.end[0]]), ys = plan.walls.flatMap((w) => [w.start[1], w.end[1]]);
  const pad2 = (v) => v[2] - (Math.max(...xs) - Math.min(...xs));
  assert.ok(Math.abs((turned.vb[2] - pad2(turned.vb)) - (Math.max(...xs) - Math.min(...xs))) < 1e-9);
  assert.ok(Math.abs(turned.vb[3] - turned.vb[2] + (Math.max(...xs) - Math.min(...xs)) - (Math.max(...ys) - Math.min(...ys))) < 0.25, "도면만으로 만든 집과 같은 크기 상자");
  for (const t of turned.texts) assert.ok(t.upright, `${t.body} 글자가 누웠다`);
  assert.ok(turned.texts.some((t) => t.body === "N") && turned.texts.some((t) => t.body === "1 m"));
  // 3D 위에 겹치는 그림(와이파이·동선)은 집 좌표 범위를 그대로 쓴다
  const wx = home.walls.flatMap((w) => [w.start[0], w.end[0]]);
  assert.ok(Math.abs(turned.pv.worldBox[0] - (Math.min(...wx) - (turned.vb[2] - (Math.max(...xs) - Math.min(...xs))) / 2)) < 0.05);
});

test("보는 평면도에 벽이 아니라 점선 두 줄로 그린다 (밑은 통로, 벽 목록·벽 길이 이름표에 없다)", () => {
  const svg = { setAttribute() {}, innerHTML: "" };
  const home = { ...room, beams: [{ beam_id: "b1", start: [2, 0], end: [2, 3], thickness_m: 0.16, bottom_m: 2.12, top_m: 2.31 }] };
  planView(svg, home, {});
  const beams = [...svg.innerHTML.matchAll(/<line class="beam"[^>]*>/g)].map(([s]) => s);
  assert.equal(beams.length, 2);
  assert.ok(beams.every((s) => /stroke-dasharray/.test(s)));
  assert.deepEqual(beams.map((s) => +/ x1="([\d.-]+)"/.exec(s)[1]).sort(), [1.92, 2.08]); // 보 두께만큼 벌어진 두 줄
  assert.equal([...svg.innerHTML.matchAll(/<line class="wall/g)].length, 4);
  planView(svg, room, {});
  assert.ok(!svg.innerHTML.includes('class="beam"')); // 보가 없는 집
});
