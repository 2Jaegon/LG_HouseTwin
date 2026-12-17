// 지예 (12-16): 제거하기에서 누른 자리에 문·창이 있으면 벽/문/창 중 무엇을 지울지 고른다
import test from "node:test";
import assert from "node:assert/strict";
import { removeItems, menuSpot } from "../../apps/web/js/rmchoice.js";

test("고를 것: 벽, 그 벽에 달린 문·창을 벽을 따라 순서대로 (같은 종류가 여럿이면 번호)", () => {
  const ops = [
    { id: "n2", type: "window", offset_m: 3 },
    { id: "d1", type: "door", offset_m: 0.5 },
    { id: "n1", type: "window", offset_m: 1.5 },
    { id: "o1", type: "opening", offset_m: 4 },
  ];
  assert.deepEqual(removeItems(ops).map((c) => [c.key, c.label]), [
    ["wall", "벽 지우기"], ["d1", "문 지우기"], ["n1", "창 1 지우기"], ["n2", "창 2 지우기"], ["o1", "트인 곳 막기"],
  ]);
  assert.deepEqual(removeItems([]).map((c) => c.key), ["wall"]);
});

test("메뉴는 누른 자리 옆에, 화면 밖으로 나가지 않게", () => {
  assert.deepEqual(menuSpot(100, 100, 160, 96, 1440, 900), [108, 108]);
  assert.deepEqual(menuSpot(1400, 880, 160, 96, 1440, 900), [1232, 776]); // 오른쪽·아래 끝이면 왼쪽·위로
  assert.deepEqual(menuSpot(2, 2, 160, 96, 390, 844), [10, 10]);
});

