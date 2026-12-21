// 벽지·바닥 칠할 곳 고르기: 누른 자리가 든 영역(방) 전체 (apps/web/js/areas.js paintPickAt)
import { test } from "node:test";
import assert from "node:assert/strict";
import { paintPickAt } from "../../apps/web/js/areas.js";

const sq = (x0, y0, x1, y1) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
const places = [
  { room_id: "living", polygon: sq(0, 0, 6, 4), area_m2: 24 },
  { room_id: "bed", polygon: sq(6, 0, 9, 4), area_m2: 12 },
  { room_id: "nook", polygon: sq(1, 1, 2, 2), area_m2: 1 }, // 거실 안 작은 영역
];

test("누른 자리가 든 영역 전체를 고른다", () => {
  assert.equal(paintPickAt([7, 2], places, null), "bed");
});

test("겹치면 작은 영역", () => {
  assert.equal(paintPickAt([1.5, 1.5], places, null), "nook");
});

test("고른 영역을 다시 누르면 푼다", () => {
  assert.equal(paintPickAt([7, 2], places, "bed"), null);
});

test("다른 영역을 누르면 그 영역으로 바뀐다", () => {
  assert.equal(paintPickAt([3, 3], places, "bed"), "living");
});

test("영역 밖: 고른 게 있으면 풀고(null), 없으면 할 일 없음(undefined)", () => {
  assert.equal(paintPickAt([20, 20], places, "bed"), null);
  assert.equal(paintPickAt([20, 20], places, null), undefined);
  assert.equal(paintPickAt(null, places, null), undefined);
});
