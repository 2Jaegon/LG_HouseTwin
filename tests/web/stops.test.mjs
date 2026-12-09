// 둘러보기에서 들를 곳과 그 사이 길 (apps/web/js/stops.js). 실행: node --test tests/web/*.mjs
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { buildWorld, isBlocked } from "../../apps/web/js/walk.js";
import { tourStops, findPath, lookYaw, nearestStop } from "../../apps/web/js/stops.js";

// 6 m × 4 m 방. 아래 벽(w3)에 문, 오른쪽 벽(w2)에 큰 창, 위 벽에 작은 창
const ROOM = {
  walls: [
    { wall_id: "w1", start: [0, 0], end: [6, 0], thickness_m: 0.1 },
    { wall_id: "w2", start: [6, 0], end: [6, 4], thickness_m: 0.1 },
    { wall_id: "w3", start: [6, 4], end: [0, 4], thickness_m: 0.1 },
    { wall_id: "w4", start: [0, 4], end: [0, 0], thickness_m: 0.1 },
  ],
  openings: [
    { opening_id: "d1", type: "door", wall_id: "w3", offset_m: 4.5, width_m: 0.9 },
    { opening_id: "win1", type: "window", wall_id: "w2", offset_m: 1.0, width_m: 2.4 },
    { opening_id: "win2", type: "window", wall_id: "w1", offset_m: 1.0, width_m: 0.8 },
  ],
  objects: [
    { object_id: "o1", category: "table", position: [3, 0.37, 2], bbox_m: { w: 1.4, h: 0.74, d: 0.8 }, yaw_rad: 0 },
    { object_id: "o2", category: "chair", position: [3, 0.4, 1.3], bbox_m: { w: 0.45, h: 0.8, d: 0.45 }, yaw_rad: 0 },
    { object_id: "o3", category: "sofa", position: [5.3, 0.4, 0.6], bbox_m: { w: 1.2, h: 0.8, d: 0.8 }, yaw_rad: 0 },
  ],
};
// 왼쪽 벽에 붙인 냉장고 (yaw 0 = +x가 방 안쪽)
const FRIDGE = { placement_id: "pl1", sku: "F1", center_xz: [0.45, 2], size_m: [0.9, 1.8, 0.7], yaw_rad: 0 };
const NAMES = { objects: { table: "테이블", sofa: "소파", chair: "의자" }, placement: (p) => (p.sku === "F1" ? "냉장고" : null) };
const stopsOf = (pls = [FRIDGE], hidden = []) => tourStops(ROOM, pls, hidden, buildWorld(ROOM, pls, hidden), NAMES);

test("문 앞에서 시작하고 창 앞, 가구 앞, 놓은 가전 앞에 들른다", () => {
  const names = stopsOf().map((s) => s.name);
  assert.equal(names[0], "현관");
  for (const n of ["창 앞", "테이블 앞", "소파 앞", "냉장고 앞"]) assert.ok(names.includes(n), `${n} 없음: ${names}`);
  assert.ok(!names.includes("의자 앞"), "의자마다 들르지 않는다");
  assert.equal(new Set(names).size, names.length, "같은 이름이 두 번 나오지 않는다");
});

test("서는 자리는 모두 걸을 수 있는 곳이고 서로 떨어져 있다", () => {
  const world = buildWorld(ROOM, [FRIDGE]);
  const stops = stopsOf();
  for (const s of stops) assert.ok(!isBlocked(s.pos, world), `${s.name} 자리가 막혀 있다`);
  for (let i = 0; i < stops.length; i++) for (let j = i + 1; j < stops.length; j++)
    assert.ok(Math.hypot(stops[i].pos[0] - stops[j].pos[0], stops[i].pos[1] - stops[j].pos[1]) > 0.5);
});

test("현관에서는 방 안쪽을, 가전 앞에서는 가전을, 창 앞에서는 창밖을 본다", () => {
  const stops = stopsOf();
  const fwd = (s) => [-Math.sin(s.yaw), -Math.cos(s.yaw)];
  const door = stops[0];
  assert.ok(fwd(door)[1] < -0.7, "문은 아래 벽이라 위쪽(-y)을 본다");
  const fr = stops.find((s) => s.name === "냉장고 앞");
  assert.ok(fr.pos[0] > FRIDGE.center_xz[0] + 0.8 && fwd(fr)[0] < -0.9, "냉장고 정면에서 냉장고를 본다");
  const win = stops.find((s) => s.name === "창 앞");
  assert.ok(win.pos[0] > 3.9 && fwd(win)[0] > 0.9, "큰 창(오른쪽 벽) 앞에서 밖을 본다");
});

test("가전을 안 놓았거나 가구를 치우면 그 곳은 빠진다", () => {
  assert.ok(!stopsOf([]).some((s) => s.name === "냉장고 앞"));
  assert.ok(!stopsOf([], ["o3"]).some((s) => s.name === "소파 앞"));
});

test("문이 없는 방도 들를 곳이 하나는 있다", () => {
  const room = { ...ROOM, openings: [], objects: [] };
  const stops = tourStops(room, [], [], buildWorld(room), NAMES);
  assert.ok(stops.length >= 1);
});

test("들를 곳은 여덟 곳을 넘지 않는다", () => {
  const many = Array.from({ length: 12 }, (_, i) => ({ ...FRIDGE, placement_id: `p${i}`, sku: `S${i}`, center_xz: [0.45 + (i % 6) * 0.95, i < 6 ? 0.45 : 3.5], yaw_rad: i < 6 ? Math.PI / 2 : -Math.PI / 2 }));
  const names = { ...NAMES, placement: (p) => `가전${p.sku}` };
  const stops = tourStops({ ...ROOM, objects: [] }, many, [], buildWorld({ ...ROOM, objects: [] }, many), names);
  assert.ok(stops.length <= 8, String(stops.length));
});

test("길은 가구를 돌아서 간다", () => {
  const world = buildWorld(ROOM, [FRIDGE]);
  const path = findPath([3, 3.2], [3, 0.5], world); // 테이블과 의자를 사이에 두고
  assert.ok(path && path.length > 2);
  assert.deepEqual(path[0], [3, 3.2]);
  assert.deepEqual(path[path.length - 1], [3, 0.5]);
  for (const p of path) assert.ok(!isBlocked(p, world, 0.15), `길이 가구를 지난다: ${p}`);
  for (let i = 1; i < path.length; i++) assert.ok(Math.hypot(path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]) < 0.5, "길이 끊기지 않는다");
});

test("갈 수 없는 곳이면 길이 없다", () => {
  const world = buildWorld(ROOM, []);
  assert.equal(findPath([3, 3.2], [9, 9], world), null);
});

test("보는 방향: yaw 0은 -z, 왼쪽으로 돌면 커진다", () => {
  assert.ok(Math.abs(lookYaw([0, 0], [0, -1])) < 1e-9);
  assert.ok(Math.abs(lookYaw([0, 0], [-1, 0]) - Math.PI / 2) < 1e-9);
});

test("지금 선 곳에서 가까운 들를 곳을 찾는다", () => {
  const stops = stopsOf();
  assert.equal(nearestStop(stops, stops[2].pos), 2);
  assert.equal(nearestStop(stops, [-50, -50]), -1);
});

test("가구 위를 고르면 그 옆 설 수 있는 자리를 준다", async () => {
  const { nearFree } = await import("../../apps/web/js/stops.js");
  const world = buildWorld(ROOM, []);
  const p = nearFree([3, 2], world); // 테이블 한가운데
  assert.ok(p && !isBlocked(p, world) && Math.hypot(p[0] - 3, p[1] - 2) < 1.5);
  assert.equal(nearFree([30, 30], world), null);
});

test("창 앞은 창이 가려지지 않는 자리에 선다 (사이에 큰 장이 있으면 그 앞이 아니라 창 쪽)", () => {
  // 큰 창(오른쪽 벽 x=6)에서 1.3 m 안쪽에 키 큰 장이 창을 가로막고 있다
  const wall = { placement_id: "tall", sku: "decor:wardrobe", center_xz: [4.7, 2.2], size_m: [0.6, 2.2, 3.0], yaw_rad: Math.PI / 2 };
  const world = buildWorld(ROOM, [wall]);
  const win = tourStops(ROOM, [wall], [], world, NAMES).find((s) => s.name === "창 앞");
  if (win) assert.ok(win.pos[0] > 5.0, `장 뒤에서 장만 보게 된다: ${win.pos}`);
  // 창에 바짝 붙어 서면 유리만 보인다. 그럴 바에는 들르지 않는다
  if (win) assert.ok(6 - win.pos[0] >= 1.0, `창에 너무 붙어 선다: ${win.pos}`);
  const near = { ...wall, center_xz: [4.5, 2.2] }; // 장과 창 사이가 사람 하나 겨우 설 만큼
  const w2 = buildWorld(ROOM, [near]);
  const win2 = tourStops(ROOM, [near], [], w2, NAMES).find((s) => s.name === "창 앞");
  assert.ok(!win2 || 6 - win2.pos[0] >= 1.0, `창에 너무 붙어 선다: ${win2?.pos}`);
});

test("가구·가전을 볼 때도 사이에 다른 가구가 끼지 않는 자리를 고른다", () => {
  const stops = stopsOf();
  const world = buildWorld(ROOM, [FRIDGE]);
  const fr = stops.find((s) => s.name === "냉장고 앞");
  // 선 자리에서 냉장고 앞면까지 0.1 m 간격으로 막힌 곳이 없어야 한다
  const to = [FRIDGE.center_xz[0] + 0.45 + 0.2, FRIDGE.center_xz[1]];
  const n = Math.ceil(Math.hypot(to[0] - fr.pos[0], to[1] - fr.pos[1]) / 0.1);
  for (let i = 0; i <= n; i++) {
    const p = [fr.pos[0] + ((to[0] - fr.pos[0]) * i) / n, fr.pos[1] + ((to[1] - fr.pos[1]) * i) / n];
    assert.ok(!isBlocked(p, world, 0.05, 1.2), `사이에 키 큰 가구가 있다: ${p}`);
  }
});

test("도면에 현관이 적힌 집은 그 옆 집 밖으로 난 문이 현관이다: 방 사이 문이 더 넓어도 그 문이 아니다", () => {
  // 8 m × 4 m 집을 x = 5 벽이 둘로 나눈다. 가운데 벽에 1.7 m 양개문, 오른쪽 바깥벽에 0.9 m 현관문
  const HOME = {
    walls: [
      { wall_id: "w1", start: [0, 0], end: [8, 0], thickness_m: 0.1 },
      { wall_id: "w2", start: [8, 0], end: [8, 4], thickness_m: 0.1 },
      { wall_id: "w3", start: [8, 4], end: [0, 4], thickness_m: 0.1 },
      { wall_id: "w4", start: [0, 4], end: [0, 0], thickness_m: 0.1 },
      { wall_id: "w5", start: [5, 0], end: [5, 4], thickness_m: 0.1 },
    ],
    openings: [
      { opening_id: "d1", type: "door", wall_id: "w5", offset_m: 1.0, width_m: 1.7, hinge: "both" },
      { opening_id: "d2", type: "door", wall_id: "w2", offset_m: 1.5, width_m: 0.9 },
    ],
    objects: [],
    labels: [{ text: "거실", at: [2.5, 2] }, { text: "현관", at: [7.1, 1.95] }],
  };
  const stops = tourStops(HOME, [], [], buildWorld(HOME), NAMES);
  const entry = stops[0];
  assert.equal(entry.name, "현관");
  assert.ok(entry.pos[0] > 6.5 && Math.abs(entry.pos[1] - 1.95) < 0.3, `현관문 안쪽에 선다: ${entry.pos}`);
  assert.ok(-Math.sin(entry.yaw) < -0.9, "집 안쪽(-x)을 본다");
  // 방 이름이 없는 스캔은 어느 문이 현관인지 몰라 전처럼 가장 넓은 문에서 시작한다
  const scan = { ...HOME, labels: [] };
  const first = tourStops(scan, [], [], buildWorld(scan), NAMES)[0];
  assert.ok(first.name === "현관" && Math.abs(first.pos[0] - 5) < 1.2, `가장 넓은 문 옆: ${first.pos}`);
});

// 2026-12-07 운영: 도면으로 만든 집(벽 89장)에서 현관에 서서 작은 도면의 먼 발코니를 누르면 탭이 3분 넘게 멈췄다.
// 길 값(cost)을 32비트로 적어 두고 64비트로 견줘서, 같은 길이의 길이 나올 때마다 "더 짧다"고 보고 같은 칸을 끝없이 다시 넣었다.
const HOUSE = JSON.parse(fs.readFileSync(new URL("./fixtures/house-plan.json", import.meta.url)));

test("큰 집에서 먼 발코니까지 가는 길도 0.2초 안에 찾는다", () => {
  const world = buildWorld(HOUSE, [], []);
  const from = tourStops(HOUSE, [], [], world, { objects: {} })[0].pos; // 현관
  for (const far of [[14.07, 13.89], [17, 14.6], [17.83, 14.84]]) {
    const t0 = performance.now();
    const path = findPath(from, far, world);
    const ms = performance.now() - t0;
    assert.ok(path && path.length > 2, `${far}까지 길이 없다`);
    assert.ok(ms < 200, `${far}까지 ${ms.toFixed(0)} ms`);
    for (const p of path.slice(1, -1)) assert.ok(!isBlocked(p, world, 0.2), `길이 벽을 지난다: ${p}`);
  }
});

test("갈 수 없는 곳은 집 전체를 한 번만 훑고 길이 없다고 답한다", () => {
  const world = buildWorld(HOUSE, [], []);
  world.walls.push({ a: [13, 0], b: [13, 16], t: 0.2 }); // 집을 둘로 막는 벽
  const from = tourStops(HOUSE, [], [], world, { objects: {} })[0].pos;
  const t0 = performance.now();
  const far = from[0] > 13 ? [2, 12] : [17, 14.6]; // 막는 벽 건너편 (현관은 오른쪽, 왼쪽 침실은 건너편)
  assert.ok(!isBlocked(far, world), "건너편 자리는 설 수 있는 곳");
  assert.equal(findPath(from, far, world), null);
  assert.ok(performance.now() - t0 < 200);
});

// 2026-12-08: 우리 집 현관은 깊이 2.35 m라, 현관문을 등지고 똑바로 보면 걸어 보기 첫 화면이 맞은편 회색 벽이었다.
// 현관에서는 집 안으로 들어가는 중문 쪽을 본다 (도면만 올린 집, 스캔 + 도면을 합쳐 270° 돌아간 집 둘 다).
const MERGED = JSON.parse(fs.readFileSync(new URL("./fixtures/house-merged.json", import.meta.url)));
const fwdOf = (s) => [-Math.sin(s.yaw), -Math.cos(s.yaw)];
/** s가 보는 쪽으로 벽·키 큰 가구에 막히기 전까지 트인 거리 (m, 5 cm 간격) */
const openAhead = (s, world, max = 6) => {
  const f = fwdOf(s);
  for (let d = 0.05; d <= max; d += 0.05) if (isBlocked([s.pos[0] + f[0] * d, s.pos[1] + f[1] * d], world, 0.05, 1.2)) return d;
  return max;
};
const openingMid = (room, id) => {
  const o = room.openings.find((x) => x.opening_id === id), w = room.walls.find((x) => x.wall_id === o.wall_id);
  const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]), t = (o.offset_m + o.width_m / 2) / L;
  return [w.start[0] + (w.end[0] - w.start[0]) * t, w.start[1] + (w.end[1] - w.start[1]) * t];
};

for (const [what, house, inner] of [["도면만 올린 집", HOUSE, "d7"], ["스캔 + 도면을 합친 집", MERGED, "fd7"]]) {
  test(`${what}: 현관에서는 맞은편 벽이 아니라 집 안으로 들어가는 중문 쪽을 본다`, () => {
    const world = buildWorld(house, [], []);
    const entry = tourStops(house, [], [], world, { objects: {} })[0];
    assert.equal(entry.name, "현관");
    assert.ok(openAhead(entry, world) >= 3, `보는 쪽이 ${openAhead(entry, world).toFixed(2)} m 앞에서 막힌다`);
    const c = openingMid(house, inner), d = Math.hypot(c[0] - entry.pos[0], c[1] - entry.pos[1]), f = fwdOf(entry);
    const cos = (f[0] * (c[0] - entry.pos[0]) + f[1] * (c[1] - entry.pos[1])) / d;
    assert.ok(cos > 0.95, `중문(${inner}) 쪽을 보지 않는다: cos ${cos.toFixed(2)}`);
  });
}

test("현관 앞이 벽으로 막혔고 보이는 안쪽 문도 없으면 집 가운데 쪽을 본다", () => {
  // 8 m × 4 m 집. 오른쪽 벽에 현관문, 문에서 2 m 앞(x = 6)에 위쪽 절반만 가리는 벽이 서 있다
  const home = {
    walls: [
      { wall_id: "w1", start: [0, 0], end: [8, 0], thickness_m: 0.1 },
      { wall_id: "w2", start: [8, 0], end: [8, 4], thickness_m: 0.1 },
      { wall_id: "w3", start: [8, 4], end: [0, 4], thickness_m: 0.1 },
      { wall_id: "w4", start: [0, 4], end: [0, 0], thickness_m: 0.1 },
      { wall_id: "w5", start: [6, 0], end: [6, 2.2], thickness_m: 0.1 },
    ],
    openings: [{ opening_id: "d1", type: "door", wall_id: "w2", offset_m: 0.5, width_m: 0.9 }],
    objects: [],
    labels: [{ text: "현관", at: [7.1, 1] }],
  };
  const world = buildWorld(home), entry = tourStops(home, [], [], world, NAMES)[0], f = fwdOf(entry);
  const to = [4 - entry.pos[0], 2 - entry.pos[1]], cos = (f[0] * to[0] + f[1] * to[1]) / Math.hypot(...to);
  assert.ok(cos > 0.99, `집 가운데(4, 2) 쪽을 보지 않는다: cos ${cos.toFixed(2)}`);
});

// 2026-12-08: 우리 집 전실 미닫이(d5) 앞은 현관 중문 열린 문짝이 절반을 가려 0.66 m만 남는다.
// 몸(지름 0.5 m)은 지나가는데, 몸 중심이 설 수 있는 띠가 0.14 ~ 0.16 m라 0.15 m 칸 가운데가 하나도 그 안에 들지 않으면
// 길이 없다고 했다 (침실 둘과 전실이 집에서 끊겼다). 문이 놓인 자리가 조금씩 달라도 길이 나와야 한다
test("몸이 겨우 지나가는 좁은 문도 칸 자리와 상관없이 길을 찾는다", () => {
  for (let k = 0; k < 6; k++) {
    const off = 1.2 + k * 0.025;
    const room = {
      walls: [
        { wall_id: "w1", start: [0, 0], end: [6, 0], thickness_m: 0.2 }, { wall_id: "w2", start: [6, 0], end: [6, 3], thickness_m: 0.2 },
        { wall_id: "w3", start: [6, 3], end: [0, 3], thickness_m: 0.2 }, { wall_id: "w4", start: [0, 3], end: [0, 0], thickness_m: 0.2 },
        { wall_id: "w5", start: [3, 0], end: [3, 3], thickness_m: 0.2 },
      ],
      openings: [{ opening_id: "g1", type: "opening", wall_id: "w5", offset_m: off, width_m: 0.65 }], objects: [],
    };
    const world = buildWorld(room, [], []);
    assert.equal(isBlocked([3, off + 0.325], world), false, "문 한가운데는 설 수 있다");
    const path = findPath([1.5, 1.5], [4.5, 1.5], world);
    assert.ok(path, `문 시작 ${off.toFixed(3)} m`);
    assert.ok(path.some((p) => Math.abs(p[0] - 3) < 0.15 && p[1] > off && p[1] < off + 0.65), "문 자리를 지난다");
  }
});
