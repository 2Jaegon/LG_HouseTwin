import test from "node:test";
import assert from "node:assert/strict";
import { nearOffset } from "../../apps/web/js/edgepan.js";

// 알맞은 자리에 놓기: 방 전체를 보던 먼 시점 그대로 옮기면 1 m 남짓한 제품이 몇 픽셀이라 안 놓인 줄 안다 (12-21 지예)
test("멀리서 보던 시점은 같은 방향으로 가까이 당긴다", () => {
  const off = nearOffset([6, 8, 0], 4.5); // 10 m 거리
  assert.ok(Math.abs(Math.hypot(...off) - 4.5) < 1e-9);
  assert.ok(Math.abs(off[0] / off[1] - 6 / 8) < 1e-9); // 보던 방향은 그대로
});

test("이미 가까우면 그대로", () => {
  assert.deepEqual(nearOffset([1, 2, 2], 4.5), [1, 2, 2]);
  assert.deepEqual(nearOffset([1, 2, 2]), [1, 2, 2]); // 거리 한계를 안 주면 바꾸지 않는다
});
