// 카메라 쪽 벽은 허리 높이로 잘라 보인다 (apps/web/js/cutaway.js). 실행: node --test tests/web/
import test from "node:test";
import assert from "node:assert/strict";
import { CUT_H, isCut } from "../../apps/web/js/cutaway.js";

const C = [10, 8]; // 집 가운데 (x, z)

test("카메라가 있는 쪽 벽은 잘리고, 반대쪽·옆쪽 벽은 그대로 선다", () => {
  const cam = [10, 30], pitch = 35;
  assert.equal(isCut([10, 15], C, cam, pitch, false), true, "카메라 앞 바깥벽");
  assert.equal(isCut([10, 1], C, cam, pitch, false), false, "건너편 벽");
  assert.equal(isCut([19, 8], C, cam, pitch, false), false, "옆 벽");
});

test("경계에 걸친 벽은 조금 돌려도 깜빡이지 않는다 (한 번 잘리면 조금 더 돌아야 다시 선다)", () => {
  const pitch = 35, wall = [10, 18]; // 카메라를 70° 언저리로 돌리면 딱 경계
  const angle = (deg) => [C[0] + 20 * Math.sin((deg * Math.PI) / 180), C[1] + 20 * Math.cos((deg * Math.PI) / 180)];
  let cut = false, flips = 0;
  for (const deg of [66, 68, 70, 72, 70, 68, 66, 68, 70, 72, 70]) {
    const next = isCut(wall, C, angle(deg), pitch, cut);
    if (next !== cut) flips += 1;
    cut = next;
  }
  assert.ok(flips <= 1, `돌리는 동안 ${flips}번 바뀜`);
});

test("위에서 거의 내려다보면 벽을 자르지 않는다 (가릴 게 없다)", () => {
  assert.equal(isCut([10, 15], C, [10, 9], 80, true), false);
});

test("가운데에 딱 붙은 벽은 방향이 없으니 자르지 않는다", () => {
  assert.equal(isCut([10, 8], C, [10, 30], 35, false), false);
});

test("잘린 벽은 문·창 위가 아니라 허리 높이에서 끊긴다", () => {
  assert.ok(CUT_H >= 0.8 && CUT_H <= 1.2);
});
