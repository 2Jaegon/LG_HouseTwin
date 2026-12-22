// 영역 화면 도움 함수 (apps/web/js/areas.js)
import { test } from "node:test";
import assert from "node:assert/strict";
import { spotText, placedText, zoneName, closesAt, centroid, labelAt, paintPlaces, roomGroups } from "../../apps/web/js/areas.js";

test("배치하기 알림: 맞는 영역에 놓으면 그 영역 이름", () => {
  assert.match(placedText("냉장고를", { kind: "in", name: "주방" }), /^주방에 놓았어요/);
});

test("배치하기 알림: 맞는 영역에 자리가 없으면 한 줄로 알린다", () => {
  assert.equal(placedText("냉장고를", { kind: "avoid", name: null, missed: "주방" }), "주방 영역에 자리가 없어 다른 곳에 놓았어요");
});

test("배치하기 알림: 영역이 없는 집·예전 서버는 예전 문구", () => {
  assert.match(placedText("냉장고를", { kind: "any", name: null, missed: null }), /^냉장고를 공간에 놓았어요/);
  assert.match(placedText("냉장고를", undefined), /^냉장고를 공간에 놓았어요/);
});

test("영역 이름: 서버가 넣어 둔 용도 키는 한글 용도로", () => {
  assert.equal(zoneName({ purpose: "kitchen", name: "kitchen" }), "주방");
  assert.equal(zoneName({ purpose: "living", name: "거실·주방" }), "거실·주방");
});

test("영역 그리기: 점 3개 이상에서 첫 점 가까이 누르면 닫힌다", () => {
  const pts = [[0, 0], [2, 0], [2, 2]];
  assert.equal(closesAt(pts.slice(0, 2), [0.1, 0]), false);
  assert.equal(closesAt(pts, [0.1, 0.1]), true);
  assert.equal(closesAt(pts, [1, 1]), false);
  assert.deepEqual(centroid([[0, 0], [2, 0], [2, 2], [0, 2]]), [1, 1]);
});

// 지예(12-15): 점을 다 찍고 마지막 점을 다시 눌러도 닫힌다. 마지막 점 쪽은 화면 몇 px 안(lastTol)만이라 짧은 변은 그대로 찍힌다
test("영역 그리기: 점 3개 이상에서 마지막 점을 다시 눌러도 닫힌다", () => {
  const pts = [[0, 0], [2, 0], [2, 2]];
  assert.equal(closesAt(pts, [2.02, 1.99], 0.3, 0.1), true);
  assert.equal(closesAt(pts.slice(0, 2), [2, 0], 0.3, 0.1), false);
  assert.equal(closesAt(pts, [2, 2.2], 0.3, 0.1), false); // 마지막 점에서 20 cm 떨어진 곳은 새 꼭짓점
  assert.equal(closesAt(pts, [2.02, 1.99]), false); // lastTol을 안 주면 예전처럼 첫 점만
});

// 영역 점 찍기 도움: 벽 끝·다른 영역 꼭짓점 > 앞 점과 수평·수직 > 벽 위 > 10 cm 격자. Alt(free)면 그대로
test("snapZonePoint: 벽 끝·영역 꼭짓점 가까이면 그 점에", async () => {
  const { snapZonePoint } = await import("../../apps/web/js/areas.js");
  const walls = [{ start: [0, 0], end: [5, 0] }, { start: [5, 0], end: [5, 4] }];
  assert.deepEqual(snapZonePoint([4.93, 0.08], { walls, tol: 0.2 }), { point: [5, 0], kind: "end", guides: [] });
  const zones = [{ polygon_m: [[1, 1], [2, 1], [2, 2]] }];
  assert.equal(snapZonePoint([2.1, 1.92], { walls, zones, tol: 0.2 }).kind, "end");
  assert.deepEqual(snapZonePoint([2.1, 1.92], { walls, zones, tol: 0.2 }).point, [2, 2]);
});

test("snapZonePoint: 앞 점과 거의 수평·수직이면 반듯하게, 안내선도 준다", async () => {
  const { snapZonePoint } = await import("../../apps/web/js/areas.js");
  const r = snapZonePoint([3.37, 1.08], { walls: [], draft: [[1, 1]], tol: 0.2 });
  assert.deepEqual(r.point, [3.4, 1]); // y는 앞 점에 맞추고, x는 10 cm 격자
  assert.equal(r.kind, "align");
  assert.deepEqual(r.guides, [{ axis: "y", value: 1, from: [1, 1] }]);
  // 첫 점과도 맞춘다 (사각형을 닫을 때): x는 첫 점, y는 직전 점
  const s = snapZonePoint([1.06, 3.11], { walls: [], draft: [[1, 1], [3, 1], [3, 3]], tol: 0.2 });
  assert.deepEqual(s.point, [1, 3]);
  assert.equal(s.guides.length, 2);
});

test("snapZonePoint: 벽 가까이면 벽 위로, 아무것도 없으면 10 cm 격자, free면 그대로", async () => {
  const { snapZonePoint } = await import("../../apps/web/js/areas.js");
  const walls = [{ start: [0, 0], end: [5, 0] }];
  assert.deepEqual(snapZonePoint([2.33, 0.12], { walls, tol: 0.2 }), { point: [2.3, 0], kind: "line", guides: [] });
  assert.deepEqual(snapZonePoint([2.34, 2.26], { walls, tol: 0.2 }), { point: [2.3, 2.3], kind: "grid", guides: [] });
  assert.deepEqual(snapZonePoint([2.34, 2.26], { walls, tol: 0.2, free: true }), { point: [2.34, 2.26], kind: "free", guides: [] });
});

test("방·영역 고르기: 다른 것을 누르면 바꾸고, 같은 것을 다시 누르거나 빈 곳을 누르면 푼다", async () => {
  const { pickAgain } = await import("../../apps/web/js/areas.js");
  assert.equal(pickAgain(null, "r1"), "r1");
  assert.equal(pickAgain("r1", "r2"), "r2");
  assert.equal(pickAgain("r1", "r1"), null);
  assert.equal(pickAgain("r1", null), null);
  assert.equal(pickAgain(null, null), null);
});

// 2026-12-10 지예: 편집기 3D에서 바닥을 누르면 그 영역 범위를 보여 주던 게 벽지 탭에서만 됐다. 어느 탭에서든 누른 자리의 영역(없으면 방)을 찾는다
test("바닥 누른 자리의 영역: 그린 영역이 먼저, 겹치면 작은 것, 영역이 없으면 방, 밖이면 없음", async () => {
  const { areaAt } = await import("../../apps/web/js/areas.js");
  const sq = (x0, y0, x1, y1) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
  const zones = [{ zone_id: "z1", purpose: "living", name: "living", polygon_m: sq(0, 0, 6, 4) }, { zone_id: "z2", purpose: "kitchen", name: "아일랜드 주방", polygon_m: sq(4, 0, 6, 2) }];
  const rooms = [{ room_id: "r1", name: "거실", polygon: sq(0, 0, 6, 4), area_m2: 24 }, { room_id: "r2", name: "침실", polygon: sq(6, 0, 9, 4), area_m2: 12 }];
  assert.deepEqual(areaAt([1, 1], zones, rooms), { key: "zone:z1", name: "거실", polygon: zones[0].polygon_m });
  assert.equal(areaAt([5, 1], zones, rooms).name, "아일랜드 주방", "겹치면 작은 영역");
  assert.deepEqual(areaAt([7, 1], zones, rooms), { key: "room:r2", name: "침실", polygon: rooms[1].polygon });
  assert.equal(areaAt([20, 1], zones, rooms), null);
  assert.equal(areaAt(null, zones, rooms), null);
});

test("영역 용도: 침실 말고 방·욕실·드레스룸·식당·세탁실도 있다", async () => {
  const { PURPOSE } = await import("../../apps/web/js/areas.js");
  const core = await import("../../apps/web/js/core.js").catch(() => null);
  assert.equal(PURPOSE.room, "방");
  assert.equal(PURPOSE.bathroom, "욕실");
  assert.equal(PURPOSE.dressroom, "드레스룸");
  assert.equal(PURPOSE.dining, "식당");
  assert.equal(PURPOSE.laundry, "세탁실");
  if (core) assert.deepEqual(core.PURPOSE, PURPOSE); // 평면도(plan.js)도 같은 표
});

test("벽지 칠할 방: 지정한 영역 이름을 쓰고 같은 종류끼리 묶는다", async () => {

  const sq = (x, y, s = 3) => [[x, y], [x + s, y], [x + s, y + s], [x, y + s]];
  const rooms = [
    { room_id: "r1", name: "거실", polygon: sq(0, 0, 6) },
    { room_id: "r2", name: "방 1", polygon: sq(10, 0) },
    { room_id: "r3", name: "방 2", polygon: sq(14, 0) },
    { room_id: "r4", name: "방 3", polygon: sq(18, 0) },
    { room_id: "r5", name: "방 4", polygon: sq(22, 0) },
  ];
  const zones = [
    { zone_id: "z1", purpose: "bedroom", name: "안방", polygon_m: sq(10, 0) },
    { zone_id: "z2", purpose: "bathroom", name: "bathroom", polygon_m: sq(14, 0) },
    { zone_id: "z3", purpose: "bedroom", name: "bedroom", polygon_m: sq(18, 0) },
  ];
  const g = roomGroups(rooms, zones);
  const flat = g.flatMap((x) => x.items.map((i) => [x.label, i.room_id, i.name, i.short]));
  // 영역을 지정한 방은 영역 이름, 종류는 영역 용도. 영역 없는 방은 도면 이름 그대로, 묶음은 용도 차례
  assert.deepEqual(flat, [
    ["거실", "r1", "거실", "거실"],
    ["침실", "r2", "안방", "안방"], ["침실", "r4", "침실", "침실"],
    ["방", "r5", "방 4", "방 4"],
    ["욕실", "r3", "욕실", "욕실"],
  ]);
  // 같은 이름이 여럿이면 번호만 짧게
  const many = roomGroups([{ room_id: "a", name: "방 1", polygon: sq(0, 0) }, { room_id: "b", name: "방 2", polygon: sq(4, 0) }], []);
  assert.deepEqual(many.map((x) => [x.label, x.items.map((i) => i.short)]), [["방", ["1", "2"]]]);
});

test("영역 용도를 바꾸면 용도 이름 그대로인 이름(주방·주방 2)은 새 용도 이름으로, 직접 붙인 이름은 그대로", async () => {
  const { nameForPurpose } = await import("../../apps/web/js/areas.js");
  assert.equal(nameForPurpose({ purpose: "kitchen", name: "kitchen" }, "bathroom"), "bathroom");
  assert.equal(nameForPurpose({ purpose: "kitchen", name: "주방" }, "bathroom"), "bathroom");
  assert.equal(nameForPurpose({ purpose: "kitchen", name: "주방 2" }, "bathroom"), "욕실 2");
  assert.equal(nameForPurpose({ purpose: "bedroom", name: "침실1" }, "room"), "방 1");
  assert.equal(nameForPurpose({ purpose: "bedroom", name: "안방" }, "room"), null); // 직접 붙인 이름은 두기
});

test("예전에 '기타'로 만든 욕실·드레스룸 영역도 이름으로 묶는다", async () => {

  const sq = (x) => [[x, 0], [x + 3, 0], [x + 3, 3], [x, 3]];
  const rooms = [0, 4, 8].map((x, i) => ({ room_id: `r${i}`, name: "방", polygon: sq(x) }));
  const zones = [{ zone_id: "a", purpose: "other", name: "욕실 1", polygon_m: sq(0) }, { zone_id: "b", purpose: "other", name: "욕실 2", polygon_m: sq(4) },
    { zone_id: "c", purpose: "other", name: "창고", polygon_m: sq(8) }];
  assert.deepEqual(roomGroups(rooms, zones).map((g) => [g.label, g.items.map((i) => i.short)]), [["욕실", ["1", "2"]], ["기타", ["창고"]]]);
});

test("paintPlaces: 영역을 그렸으면 벽지·바닥은 영역 단위로, 없으면 벽으로 닫힌 방으로", () => {
  const rs = { rooms: [{ room_id: "rm_1", name: "방 1", polygon: [[0, 0], [3, 0], [3, 3], [0, 3]], area_m2: 9 }], sides: { w1: { left: [[0, 1, "rm_1"]], right: [] } }, zone_sides: { w1: { left: [[0, 1, "z_a"]], right: [] } } };
  assert.deepEqual(paintPlaces(rs, []).places.map((p) => p.room_id), ["rm_1"]);
  assert.equal(paintPlaces(rs, []).sides, rs.sides);
  const zones = [{ zone_id: "z_a", purpose: "bedroom", name: "안방", polygon_m: [[0, 0], [2, 0], [2, 2], [0, 2]] }, { zone_id: "z_b", purpose: "bedroom", name: "bedroom", polygon_m: [[2, 0], [3, 0], [3, 2], [2, 2]] }, { zone_id: "z_c", purpose: "kitchen", polygon_m: [] }];
  const got = paintPlaces(rs, zones);
  assert.equal(got.zoned, true);
  assert.equal(got.sides, rs.zone_sides);
  assert.deepEqual(got.places.map((p) => [p.room_id, p.name, p.area_m2]), [["z_a", "안방", 4], ["z_b", "침실", 2]]);
  // 영역 이름이 용도와 달라도 용도로 묶는다
  assert.deepEqual(roomGroups(got.places).map((g) => [g.key, g.items.map((i) => i.room_id)]), [["bedroom", ["z_a", "z_b"]]]);
});

test("paintPlaces: 다른 영역이 대부분 덮은 큰 영역(도면 방 이름으로 미리 만든 것)은 칠할 곳에서 뺀다", () => {
  const big = { zone_id: "z_auto", purpose: "veranda", name: "발코니·주방 및 식당·거실", polygon_m: [[0, 0], [8, 0], [8, 5], [0, 5]] };
  const kitchen = { zone_id: "z_k", purpose: "kitchen", polygon_m: [[0, 0], [4, 0], [4, 5], [0, 5]] };
  const living = { zone_id: "z_l", purpose: "living", polygon_m: [[4, 0], [8, 0], [8, 4], [4, 4]] };
  assert.deepEqual(paintPlaces({}, [big, kitchen, living]).places.map((p) => p.room_id), ["z_k", "z_l"]);
  // 큰 영역 안 한 귀퉁이에만 영역을 그리면 큰 영역은 그대로 남는다
  const corner = { zone_id: "z_c", purpose: "other", polygon_m: [[0, 0], [1, 0], [1, 1], [0, 1]] };
  assert.deepEqual(paintPlaces({}, [big, corner]).places.map((p) => p.room_id), ["z_auto", "z_c"]);
});

test("labelAt: ㄷ자 영역 이름표는 비어 있는 오목한 곳이 아니라 영역 안에", () => {
  assert.deepEqual(labelAt([[0, 0], [2, 0], [2, 2], [0, 2]]), [1, 1]);
  // 겹친 새 영역에 자리를 내주고 남은 ㄷ자 (오른쪽 띠가 가장 넓다)
  const c = [[5, 0], [8, 0], [8, 3], [5, 3], [5, 2.5], [7, 2.5], [7, 0.5], [5, 0.5]];
  const [x, y] = labelAt(c);
  assert.ok(x > 7 && x < 8 && y > 0.5 && y < 2.5, `${x},${y}`);
});

test('배치하기 미리 보기 한 줄: 어느 영역 어디에 놓일지', () => {
  assert.equal(spotText({ kind: 'in', name: '주방' }, 'wall'), '주방 벽 쪽에 놓을게요');
  assert.equal(spotText({ kind: 'in', name: '거실' }, 'hang'), '거실 벽에 걸게요');
  assert.equal(spotText({ kind: 'in', name: '주방' }, 'top'), '주방 상판 위에 놓을게요');
  assert.equal(spotText({ kind: 'in', name: '주방' }, 'bay'), '주방 장 줄 안에 넣을게요');
  assert.equal(spotText({ kind: 'in', name: '거실' }, 'free'), '거실 빈 곳에 놓을게요');
  assert.equal(spotText({ kind: 'any', name: null, missed: '주방' }, 'wall'), '주방 영역에 자리가 없어 다른 벽 쪽에 놓을게요');
  assert.equal(spotText({ kind: 'any', name: null }, 'hang'), '벽에 걸게요');
  assert.equal(spotText(null), '놓을 자리를 찾았어요');
});

test("squareZone: 벽 방향에서 조금 어긋난 모서리는 직각, 일부러 기운 변은 그대로 (core.zone_square와 같은 규칙)", async () => {
  const { squareZone } = await import("../../apps/web/js/areas.js");
  const walls = [{ start: [0, 0], end: [6, 0] }, { start: [6, 0], end: [6, 4] }, { start: [6, 4], end: [0, 4] }, { start: [0, 4], end: [0, 0] }];
  const ang = (P, i) => { const a = P.at(i - 1), b = P[i], c = P[(i + 1) % P.length]; const u = [a[0] - b[0], a[1] - b[1]], v = [c[0] - b[0], c[1] - b[1]];
    return (Math.acos((u[0] * v[0] + u[1] * v[1]) / (Math.hypot(...u) * Math.hypot(...v))) * 180) / Math.PI; };
  const out = squareZone([[1, 1], [4, 1], [4.03, 3], [1, 3]], walls);
  for (let i = 0; i < 4; i++) assert.ok(Math.abs(ang(out, i) - 90) < 1e-4, `${i}: ${ang(out, i)}`);
  assert.deepEqual(out[0], [1, 1]);
  const trap = [[0, 0], [4, 0], [3.3, 4], [0, 4]];
  assert.equal(squareZone(trap, walls), trap);
  const cham = squareZone([[0, 0], [3, 0], [3, 2], [2, 3], [0.02, 3]], walls);
  assert.equal(cham.length, 5);
  assert.ok(Math.abs(ang(cham, 2) - 135) < 0.5 && Math.abs(ang(cham, 0) - 90) < 1e-4);
  // 집이 20° 돌아가 있으면 그 방향으로
  const r = (p) => { const t = (20 * Math.PI) / 180; return [p[0] * Math.cos(t) - p[1] * Math.sin(t), p[0] * Math.sin(t) + p[1] * Math.cos(t)]; };
  const rot = squareZone([[1, 1], [4, 1], [4.03, 3], [1, 3]].map(r), walls.map((w) => ({ start: r(w.start), end: r(w.end) })));
  for (let i = 0; i < 4; i++) assert.ok(Math.abs(ang(rot, i) - 90) < 1e-4);
});

test('평면도 벽 고르기 여유: 벽 면에서 여유 안이면 그 벽, 벗어나면 없음, 둘이면 가까운 벽', async () => {
  const { wallNear } = await import('../../apps/web/js/areas.js');
  const walls = [{ wall_id: 'w1', start: [0, 0], end: [4, 0], thickness_m: 0.2 }, { wall_id: 'w2', start: [0, 0.5], end: [4, 0.5], thickness_m: 0.2 }];
  assert.equal(wallNear(walls, [2, 0.15], 0.1), 'w1');   // 면(0.1)에서 5 cm
  assert.equal(wallNear(walls, [2, 0.32], 0.1), 'w2');   // w2 면(0.4)에서 8 cm, w1 면에서 22 cm
  assert.equal(wallNear(walls, [2, 0.25], 0.1), null);   // 둘 다 15 cm: 여유 밖이면 영역
  assert.equal(wallNear(walls, [6, 0], 0.1), null);       // 벽 끝 밖
  assert.equal(wallNear(walls, [2, -0.5], 0.1), null);
});

test('벽지·바닥 꾸밈(finishLook): 고객 편집기와 기사 화면이 같은 규칙으로 3D에 넘긴다', async () => {
  const { finishLook } = await import('../../apps/web/js/areas.js');
  const FIN = [{ id: 'silk', kind: 'wall' }, { id: 'oak', kind: 'floor' }];
  const sq = [[0, 0], [3, 0], [3, 3], [0, 3]];
  const rooms = { rooms: [{ room_id: 'r1', name: '안방', polygon: sq }], sides: { w1: 'r1' } };
  const scene = {
    finish_ids: { wall: { id: 'silk', tone: '#EEEEEE' }, floor: { id: 'oak', tone: '#AA8866' } },
    wall_colors: { w1: '#112233' }, materials: { door: 'walnut' },
    room_finishes: { r1: { id: 'silk', tone: '#DDEEFF' }, gone: { id: 'silk', tone: '#000000' } },
    room_floors: { r1: { id: 'nope', tone: '#000000' } },
  };
  const out = finishLook(scene, FIN, rooms, []);
  assert.equal(out.wall.id, 'silk'); assert.equal(out.wallTone, '#EEEEEE');
  assert.equal(out.floor.id, 'oak'); assert.equal(out.floorTone, '#AA8866');
  assert.deepEqual(out.wallColors, { w1: '#112233' });
  assert.equal(out.doorTone, 'walnut');
  assert.deepEqual(Object.keys(out.rooms), ['r1']); // 없는 방은 뺀다
  assert.equal(out.rooms.r1.tone, '#DDEEFF'); assert.deepEqual(out.rooms.r1.polygon, sq);
  assert.deepEqual(out.sides, { w1: 'r1' });
  assert.equal(out.floors, undefined); // 모르는 마감은 뺀다
  assert.deepEqual(finishLook(null, FIN, rooms, []), {});
  assert.deepEqual(finishLook(scene, [], rooms, []), { wallColors: { w1: '#112233' }, doorTone: 'walnut' }); // 마감표를 아직 못 받았으면 색만
});
