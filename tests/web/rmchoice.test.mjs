// 지예 (12-16): 제거하기에서 누른 자리에 문·창이 있으면 벽/문/창 중 무엇을 지울지 고른다
import test from "node:test";
import assert from "node:assert/strict";
import { removeChoices, menuSpot } from "../../apps/web/js/rmchoice.js";

test("고를 것: 벽과 누른 문·창 (이름은 종류대로)", () => {
  assert.deepEqual(removeChoices("door").map((c) => [c.key, c.label]), [["wall", "벽 지우기"], ["op", "문 지우기"]]);
  assert.equal(removeChoices("window")[1].label, "창 지우기");
  assert.equal(removeChoices("opening")[1].label, "트인 곳 막기");
});

test("메뉴는 누른 자리 옆에, 화면 밖으로 나가지 않게", () => {
  assert.deepEqual(menuSpot(100, 100, 160, 96, 1440, 900), [108, 108]);
  assert.deepEqual(menuSpot(1400, 880, 160, 96, 1440, 900), [1232, 776]); // 오른쪽·아래 끝이면 왼쪽·위로
  assert.deepEqual(menuSpot(2, 2, 160, 96, 390, 844), [10, 10]);
});

test("3D에서 문·창 상자를 못 맞혀도 누른 화면 자리가 그 문·창 면 안이면 그 문·창", async () => {
  const { opAtScreen } = await import("../../apps/web/js/rmchoice.js");
  const wall = { wall_id: "w1", start: [0, 0], end: [4, 0] };
  const ops = [{ opening_id: "d1", wall_id: "w1", offset_m: 1, width_m: 1, sill_m: 0, height_m: 2 }, { opening_id: "n1", wall_id: "w1", offset_m: 3, width_m: 0.5, sill_m: 1, height_m: 1 }];
  const toScreen = ([x], y) => [x * 100, 500 - y * 100]; // 벽을 앞에서 본 화면
  assert.equal(opAtScreen(150, 400, ops, wall, toScreen)?.opening_id, "d1");
  assert.equal(opAtScreen(320, 350, ops, wall, toScreen)?.opening_id, "n1");
  assert.equal(opAtScreen(50, 400, ops, wall, toScreen), null); // 벽만
  assert.equal(opAtScreen(320, 450, ops, wall, toScreen), null); // 창 아래 벽
});
