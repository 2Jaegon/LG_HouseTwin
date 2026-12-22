// 지예(12-17): 영역·설비를 누르면 서버를 기다리는 동안 빈 흰 판이 화면을 덮었다.
// 편집기가 이미 가진 집 정보·영역으로 바로 그리고, 그게 없으면 다 읽은 뒤에야 창을 붙인다.
import test from "node:test";
import assert from "node:assert/strict";

// 어떤 속성을 읽거나 불러도 자기 자신을 돌려주는 가짜 DOM 조각 (창 안 버튼·평면도는 이 시험의 관심 밖)
const stub = new Proxy(function () {}, {
  get: (_t, k) => (k === Symbol.toPrimitive ? () => 0 : k === Symbol.iterator ? [][Symbol.iterator].bind([]) : k === "then" ? undefined : k === "length" ? 0 : stub),
  apply: () => stub,
  set: () => true,
});
const body = [];
const element = () => ({
  innerHTML: "", className: "", style: {}, dataset: {}, classList: stub,
  setAttribute() {}, getAttribute: () => null, addEventListener() {}, removeEventListener() {},
  querySelector: () => stub, querySelectorAll: () => [], closest: () => null, append() {}, replaceChildren() {},
  remove() { const i = body.indexOf(this); if (i >= 0) body.splice(i, 1); },
  get isConnected() { return body.includes(this); },
  get parentNode() { return body.includes(this) ? doc.body : null; },
});
const doc = {
  body: { append: (e) => body.push(e), appendChild: (e) => body.push(e) },
  createElement: element, createElementNS: element,
  getElementById: () => stub, querySelector: () => null, querySelectorAll: () => [],
  addEventListener() {}, removeEventListener() {}, documentElement: stub, activeElement: null,
};
globalThis.localStorage ??= { getItem: () => null, setItem: () => {}, removeItem: () => {} };
globalThis.window ??= globalThis;
globalThis.location ??= { hash: "", origin: "http://localhost", search: "" };
globalThis.document = doc;
let answer = null; // 서버 응답: 정하기 전까지 계속 기다린다 (느린 운영 서버)
const waiting = [];
globalThis.fetch = () => new Promise((r) => waiting.push(r));
const flush = () => new Promise((r) => setTimeout(r, 0));
const serve = async () => { while (waiting.length) { waiting.shift()({ status: 200, ok: true, json: async () => answer() }); await flush(); } };
const { openHomePanel } = await import("../../apps/web/js/homeinfo.js");

const wall = (id, start, end) => ({ wall_id: id, start, end, height_m: 2.4, thickness_m: 0.1, scanned: { length_m: Math.hypot(end[0] - start[0], end[1] - start[1]) } });
const room = { walls: [wall("w1", [0, 0], [4, 0]), wall("w2", [4, 0], [4, 3]), wall("w3", [4, 3], [0, 3]), wall("w4", [0, 3], [0, 0])], openings: [], objects: [] };
const home = { owned: [], pins: [], suggestions: { owned: [], pins: [] } };
const zones = [{ zone_id: "z1", purpose: "kitchen", name: "주방", polygon_m: [[0, 0], [2, 0], [2, 2], [0, 2]] }];

test("편집기가 가진 집 정보가 있으면 서버를 기다리지 않고 다 그린 창을 바로 띄운다", async () => {
  body.length = 0; waiting.length = 0;
  const p = openHomePanel({ pid: "p1", room, placements: [], initial: { home, zones } });
  assert.equal(body.length, 1, "창이 바로 붙어야 한다");
  assert.match(body[0].innerHTML, /hp-card/, "빈 판이 아니라 그린 창이어야 한다");
  answer = () => []; await serve();
  p.close();
});

test("가진 정보가 없으면 서버에서 다 읽은 뒤에 창을 붙인다 (그 사이 빈 흰 판을 띄우지 않는다)", async () => {
  body.length = 0; waiting.length = 0;
  const p = openHomePanel({ pid: "p1", room, placements: [] });
  await flush();
  assert.equal(body.length, 0, "읽는 동안에는 창을 붙이지 않는다");
  let n = 0;
  answer = () => (n++ === 0 ? home : zones);
  await serve();
  assert.equal(body.length, 1);
  assert.match(body[0].innerHTML, /hp-card/);
  p.close();
});

test("읽기에 실패하면 빈 창을 남기지 않고 닫는다", async () => {
  body.length = 0; waiting.length = 0;
  const p = openHomePanel({ pid: "p1", room, placements: [] });
  await flush();
  while (waiting.length) { waiting.shift()({ status: 500, ok: false, json: async () => ({}) }); await flush(); }
  assert.equal(await p.done, "done");
  assert.equal(body.length, 0);
});

test("막 만든 집처럼 가진 영역이 없으면 창 안에 채우는 중 표시를 두고, 다 채우면 영역을 그린다 (그 사이 빈 목록에 그리지 않게)", async () => {
  body.length = 0; waiting.length = 0;
  const p = openHomePanel({ pid: "p1", room, placements: [], first: true, initial: { home, zones: [] } });
  assert.equal(body.length, 1, "창은 바로 붙는다");
  assert.match(body[0].innerHTML, /hp-loading/, "영역을 채우는 동안은 채우는 중 표시");
  // 지예(12-22): 채우는 중 그림은 오른쪽 칸 구석이 아니라 창 가운데에 크게
  const side = body[0].innerHTML.match(/<aside class="hp-side"[\s\S]*?<\/aside>/)?.[0] || "";
  assert.doesNotMatch(side, /hp-loading/, "채우는 중 그림은 오른쪽 칸 안에 두지 않는다");
  assert.match(body[0].innerHTML, /<div class="hp-main">[\s\S]*class="hp-loading"/, "평면도·오른쪽 칸을 덮는 가운데 덮개로 띄운다");
  let n = 0;
  answer = () => [home, [], { zones }][n++];
  await serve();
  assert.doesNotMatch(body[0].innerHTML, /hp-loading/);
  assert.match(body[0].innerHTML, /주방/);
  p.close();
});

test("영역을 채우면 뒤따르는 겹침 정리를 기다리지 않고 바로 영역을 보여 준다", async () => {
  body.length = 0; waiting.length = 0;
  const two = [...zones, { zone_id: "z2", purpose: "living", name: "거실", polygon_m: [[2, 0], [4, 0], [4, 3], [2, 3]] }];
  const p = openHomePanel({ pid: "p1", room, placements: [], first: true, initial: { home, zones: [] } });
  const reply = async (v) => { waiting.shift()({ status: 200, ok: true, json: async () => v }); await flush(); };
  await reply(home); await reply([]); // 집 정보·영역 (아직 없음)
  await reply({ zones: two }); // 도면 방 이름으로 채움
  assert.equal(waiting.length, 1, "겹침 정리를 보내 놓고 기다리는 중");
  assert.doesNotMatch(body[0].innerHTML, /hp-loading/, "정리를 기다리는 동안에도 채운 영역은 보인다");
  assert.match(body[0].innerHTML, /거실/);
  await reply({ changed: false });
  p.close();
});
