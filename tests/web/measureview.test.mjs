// 치수 재기 창 (apps/web/js/measureview.js)의 화면 없는 부분: 도면 대조표, 구간 표시선, 두 점 끝 설명
import test from "node:test";
import assert from "node:assert/strict";

globalThis.document = { getElementById: () => null };
globalThis.window = globalThis;
const { compareHtml, spanMarks, endText, tapeHint, savedText, dimChainSvg } = await import("../../apps/web/js/measureview.js");

const wall = (id, s, e) => ({ wall_id: id, start: s, end: e, thickness_m: 0.1 });
const room = { walls: [wall("l", [0, 0], [0, 9]), wall("entry", [14.52, 1], [14.52, 7]), wall("top", [0, 0], [19.86, 0]), wall("r", [19.86, 0], [19.86, 9])] };
const names = { l: { name: "거실 왼쪽 바깥벽" }, entry: { name: "현관 오른쪽 벽", rooms: ["현관"] }, hall: { name: "침실 3 왼쪽 벽", rooms: ["침실 3"] }, top: { name: "거실 위쪽 바깥벽" }, r: { name: "침실 오른쪽 바깥벽" } };
const row = (extra) => ({ side: "top", row: 0, index: 0, total: false, drawing_mm: 3550, built_mm: 3550, diff_mm: 0, status: "ok",
  from_wall: "l", to_wall: "entry", sum_mm: 14520, sum_built_mm: 14520, ...extra });
const result = {
  available: true, reason: "", tolerance_mm: 30, ok: 1, check: 2, notes: ["오른쪽 치수가 서로 맞지 않아요"],
  rows: [row({}), row({ side: "bottom", drawing_mm: 3800, built_mm: 3620, diff_mm: -180, status: "check", sum_mm: 14700 }),
    row({ side: "top", row: 1, total: true, drawing_mm: 19860, built_mm: null, diff_mm: null, status: "no_wall", to_wall: null, sum_built_mm: null })],
  conflicts: [{ axis: "x", a: { side: "top", mm: 14520 }, b: { side: "bottom", mm: 14700 }, built_mm: 14520, from_wall: "l", wall_id: "entry", line_walls: ["entry", "hall"] }],
};
const text = (html) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");

test("대조표는 도면 숫자와 집 길이, 차이, OK·확인 필요를 나란히 적는다", () => {
  const t = text(compareHtml(result, names));
  assert.match(t, /3곳 중 1곳 OK · 확인 필요 2곳/);
  assert.match(t, /거실 왼쪽 바깥벽 → 현관 오른쪽 벽/);
  assert.match(t, /3,550 3,550 0 OK/);
  assert.match(t, /3,800 3,620 −180 확인 필요/);
  assert.match(t, /벽 없음/);
  assert.match(t, /계단·엘리베이터처럼 집에 넣지 않은 자리일 수 있어요/);
  assert.match(t, /30 mm/);
});

test("구간 밑 누적 거리는 어느 벽부터 더한 값인지 적는다 (바깥선·치수선 같은 말 대신 벽 이름)", () => {
  const second = row({ index: 1, from_wall: "entry", to_wall: "r", sum_mm: 19860 });
  const t = text(compareHtml({ ...result, rows: [row({}), second], conflicts: [], notes: [] }, names));
  assert.match(t, /거실 왼쪽 바깥벽부터 더하면 19,860/);
  assert.doesNotMatch(t, /바깥선에서/);
});

test("14,520은 벽 길이가 아니라 왼쪽 바깥선에서 그 벽까지 거리라고 한 줄로 알린다", () => {
  const t = text(compareHtml(result, names));
  assert.match(t, /현관·침실 3 옆 세로줄 자리: 거실 왼쪽 바깥벽에서 위 치수줄로는 14,520, 아래 치수줄로는 14,700이에요\./);
  assert.match(t, /벽 길이가 아니라 거실 왼쪽 바깥벽에서 그 줄까지 거리예요\. 두 숫자가 달라서 집은 14,520에 맞췄어요/);
  assert.match(t, /오른쪽 치수가 서로 맞지 않아요/);
});

test("비교할 수 없으면 까닭만 적는다", () => {
  const html = compareHtml({ available: false, reason: "도면을 올리면 비교할 수 있어요", rows: [], conflicts: [], notes: [] }, names);
  assert.match(text(html), /도면을 올리면/);
  assert.ok(!html.includes("<table"));
});

test("구간 표시선은 두 벽 사이를 그 치수줄 쪽에 긋는다 (벽에서 선까지 보조선)", () => {
  const top = spanMarks(room, "top", "l", "entry", 0, 0.5);
  assert.deepEqual([top.a, top.b], [[0, -0.5], [14.52, -0.5]]);
  assert.deepEqual(top.ext, [[[0, 0], [0, -0.5]], [[14.52, 1], [14.52, -0.5]]]);
  const bottom = spanMarks(room, "bottom", "l", "entry", 0, 0.5);
  assert.equal(bottom.a[1], 9.5);
  assert.deepEqual([top.out, bottom.out], [[0, -1], [0, 1]]); // 길이 글자는 집 바깥쪽에 (벽 이름표와 겹치지 않게)
  assert.equal(spanMarks(room, "top", "l", null, 0, 0.5), null);
});

test("돌려 그린 평면도에서도 구간은 화면의 가로·세로로 긋는다", () => {
  const m = spanMarks(room, "left", "l", "r", 90, 0.5); // 90° 돌리면 세로벽이 가로벽
  assert.ok(Math.abs(Math.hypot(m.b[0] - m.a[0], m.b[1] - m.a[1]) - 19.86) < 1e-9);
});

test("두 점 끝이 어디에 붙었는지 말로", () => {
  assert.equal(endText({ kind: "face", wall_id: "l" }, names), "거실 왼쪽 바깥벽 면");
  assert.equal(endText({ kind: "corner", wall_id: "l" }, names), "거실 왼쪽 바깥벽 모서리");
  assert.equal(endText({ kind: "free", wall_id: null }, names), "벽이 없는 자리");
});

test("줄자 값을 넣기 전에 집이 어떻게 바뀌는지 알린다 (서버 규칙: 도면에 맞춘 스캔 집만 늘리지 않는다)", () => {
  assert.match(tapeHint({ floorplan: { applied: { by: "plan" } } }), /이 벽에만 적어요/);
  assert.match(tapeHint({ floorplan: {} }), /오차율로 다른 벽도/);
  assert.match(tapeHint({}), /오차율로 다른 벽도/);
});

test("저장한 뒤에는 스캔 측정 오차율을 한 줄로 말한다 (지예 12-15)", () => {
  assert.equal(savedText({ scene_state: { house_scale: 0.996 } }), "측정 오차 0.4%를 다른 벽에도 반영했어요");
  assert.equal(savedText({ scene_state: { house_scale: 1.02 } }), "측정 오차 2.0%를 다른 벽에도 반영했어요");
  assert.equal(savedText({ scene_state: { house_scale: 1.05 } }), "측정 오차 5.0%를 다른 벽에도 반영했어요");
  assert.equal(savedText({ scene_state: {} }), "잰 길이를 저장했어요");
});

test("줄이 방 여럿을 지나면 문이 난 방으로 짧게 부른다 (방 이름 여덟 개를 늘어놓지 않는다)", () => {
  const rooms = ["발코니 1", "침실 1", "욕실 1", "현관", "침실 3"];
  const many = Object.fromEntries(rooms.map((r, i) => [`s${i}`, { name: `${r} 오른쪽 벽`, rooms: [r] }]));
  const house = { walls: rooms.map((_, i) => wall(`s${i}`, [14.52, i], [14.52, i + 1])), openings: [{ opening_id: "d1", type: "door", wall_id: "s3" }, { opening_id: "w1", type: "window", wall_id: "s0" }] };
  const out = { ...result, conflicts: [{ ...result.conflicts[0], wall_id: "s0", line_walls: Object.keys(many) }] };
  assert.match(text(compareHtml(out, { ...names, ...many }, house)), /현관 옆 세로줄 자리: 거실 왼쪽 바깥벽에서/);
  const shut = text(compareHtml(out, { ...names, ...many }, { ...house, openings: [] }));
  assert.match(shut, /발코니 1·침실 1 옆 세로줄 자리/, "문이 없으면 긴 벽부터 두 방까지만");
});

test("평면도 치수줄: 도면처럼 구간마다 집 치수를 적고, 도면과 다르면 도면 숫자를 같이 붉게 적는다", () => {
  const pv = { sw: (px) => px * 0.01 };
  const svg = dimChainSvg(pv, room, result, 0);
  const labels = [...svg.matchAll(/<text[^>]*class="([^"]*)"[^>]*>([^<]*)<\/text>/g)].map((m) => [m[1], m[2]]);
  assert.deepEqual(labels.map((l) => l[1]), ["3,550", "3,620 (도면 3,800)"]); // 벽이 없는 구간은 그을 자리가 없어 빠진다
  assert.ok(!labels[0][0].includes("warn") && labels[1][0].includes("warn"));
  assert.match(svg, /class="dim-chain"/);
  assert.equal(dimChainSvg(pv, room, { available: false, rows: [] }, 0), "");
});

test("평면도 치수줄은 줄마다 바깥으로 한 칸씩 물러나 겹치지 않는다 (나눈 줄 안쪽, 전체 줄 바깥)", () => {
  const pv = { sw: (px) => px * 0.01 };
  const two = { ...result, rows: [row({}), row({ row: 1, total: true, drawing_mm: 19860, built_mm: 19860, to_wall: "r" })] };
  const ys = [...dimChainSvg(pv, room, two, 0).matchAll(/<line class="dim-line dim-main"[^>]*y1="([-\d.]+)"/g)].map((m) => +m[1]);
  assert.equal(ys.length, 2);
  assert.ok(ys[1] < ys[0], "전체 줄이 더 위(바깥)");
});
