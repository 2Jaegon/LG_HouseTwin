// 문 여는 쪽 뒤집기 버튼이 쓰는 값: 지금 달린 모양(비어 있으면 화면이 그리는 기본값)과 뒤집은 모양
import test from "node:test";
import assert from "node:assert/strict";
import { doorHang, hangOf, flipHang } from "../../apps/web/js/walk.js";

// 4 × 4 m 방, 아래 벽 w1 (0,0)→(4,0). 집 가운데는 (2, 2)라 벽 왼쪽(+y)이 집 안
const room = {
  walls: [
    { wall_id: "w1", start: [0, 0], end: [4, 0] }, { wall_id: "w2", start: [4, 0], end: [4, 4] },
    { wall_id: "w3", start: [4, 4], end: [0, 4] }, { wall_id: "w4", start: [0, 4], end: [0, 0] },
  ],
};
const door = (extra = {}) => ({ opening_id: "c1", type: "door", wall_id: "w1", offset_m: 1, width_m: 0.9, hinge: null, swing: null, ...extra });

test("정하지 않은 문은 화면이 그리는 대로: 시작 쪽 경첩, 집 가운데 쪽으로", () => {
  assert.deepEqual(hangOf(room, door()), { hinge: "start", swing: "left" });
  const { n } = doorHang(door(), [1, 0], [1.9, 0], [2, 2]);
  assert.ok(n[1] > 0); // 같은 규칙: 왼쪽(+y)이 집 안
});

test("정해 둔 문은 그대로", () => {
  assert.deepEqual(hangOf(room, door({ hinge: "end", swing: "right" })), { hinge: "end", swing: "right" });
  assert.deepEqual(hangOf(room, door({ hinge: "both" })), { hinge: "both", swing: "left" });
});

test("안팎 바꾸기는 열리는 쪽만, 경첩 바꾸기는 경첩 끝만 뒤집는다", () => {
  assert.deepEqual(flipHang({ hinge: "start", swing: "left" }, "swing"), { hinge: "start", swing: "right" });
  assert.deepEqual(flipHang({ hinge: "start", swing: "left" }, "hinge"), { hinge: "end", swing: "left" });
  assert.deepEqual(flipHang({ hinge: "end", swing: "right" }, "hinge"), { hinge: "start", swing: "right" });
  assert.deepEqual(flipHang({ hinge: "both", swing: "right" }, "hinge"), { hinge: "both", swing: "right" }); // 양여닫이는 경첩이 양쪽
});

test("벽이 없는 문은 모른다", () => {
  assert.equal(hangOf(room, door({ wall_id: "w9" })), null);
});
