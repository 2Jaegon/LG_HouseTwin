import test from "node:test";
import assert from "node:assert/strict";
import { nearestVertex, moveVertex, nearestMark } from "../../apps/web/js/zonevertex.js";

const sq = [[0, 0], [4, 0], [4, 3], [0, 3]];

test("누른 자리에서 가장 가까운 꼭짓점을 허용 거리 안에서만 고른다", () => {
  assert.equal(nearestVertex(sq, [3.9, 0.1], 0.3), 1);
  assert.equal(nearestVertex(sq, [0.05, 2.9], 0.3), 3);
  assert.equal(nearestVertex(sq, [2, 1.5], 0.3), -1);
  assert.equal(nearestVertex(null, [0, 0], 0.3), -1);
});

test("꼭짓점을 옮기면 그 점만 바뀐 새 다각형을 돌려준다", () => {
  const out = moveVertex(sq, 2, [5, 3.5]);
  assert.deepEqual(out, [[0, 0], [4, 0], [5, 3.5], [0, 3]]);
  assert.deepEqual(sq[2], [4, 3]); // 원래 것은 그대로
});

test("옮긴 꼭짓점 때문에 변끼리 엇갈리면 null", () => {
  // 오른쪽 위 꼭짓점을 왼쪽 변 너머로 끌면 나비 모양이 된다
  assert.equal(moveVertex(sq, 2, [-1, 1.5]), null);
});

test("옆 꼭짓점과 거의 겹치거나 넓이가 없어지면 null", () => {
  assert.equal(moveVertex(sq, 2, [4.01, 0.01]), null);
  assert.equal(moveVertex([[0, 0], [2, 0], [1, 1]], 2, [1, 0]), null);
});

test("핀·보유 가전 중 누른 자리에 가장 가까운 것을 고른다", () => {
  const marks = [{ id: "p1", xz: [1, 1] }, { id: "p2", xz: [1.3, 1] }, { id: "o1", xz: [3, 2] }];
  assert.equal(nearestMark(marks, [1.25, 1.02], 0.3)?.id, "p2");
  assert.equal(nearestMark(marks, [2, 2], 0.3), null);
});
