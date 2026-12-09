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
