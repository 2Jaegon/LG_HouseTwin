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
