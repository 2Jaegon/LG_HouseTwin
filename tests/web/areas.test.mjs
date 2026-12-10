// 영역 화면 도움 함수 (apps/web/js/areas.js)
import { test } from "node:test";
import assert from "node:assert/strict";
import { placedText, zoneName, closesAt, centroid } from "../../apps/web/js/areas.js";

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
