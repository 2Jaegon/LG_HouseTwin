// 벽 꼭짓점 메우기: 서버 worker/wall_gaps.py와 같은 답 (tests/unit/test_wall_gaps.py와 같은 벽)
import { test } from "node:test";
import assert from "node:assert/strict";
import { slab, slabOfPlacement, cornerGrow, endGrow } from "../../apps/web/js/wallcorner.js";

const near = (a, b, tol = 1e-6) => assert.ok(Math.abs(a - b) <= tol, `${a} != ${b}`);

test("도면 벽 ㄱ자: 두꺼운 벽을 상대 벽 두께 반만큼", () => {
  const g = cornerGrow([slab("w1", [0, 0], [4, 0], 0.1, 2.4), slab("w2", [4, 0], [4, 3], 0.05, 2.4)]);
  assert.deepEqual(Object.keys(g), ["w1"]);
  near(g.w1[1], 0.05);
});

test("낮은 벽과 만나는 모서리는 높은 벽이 채운다", () => {
  const g = cornerGrow([slab("w1", [0, 0], [4, 0], 0.1, 1.2), slab("w2", [4, 0], [4, 3], 0.1, 2.4)]);
  assert.deepEqual(Object.keys(g), ["w2"]);
  near(g.w2[0], 0.1);
});

test("스캔 벽이 상대 벽 바깥 면에 못 미치면 못 미친 벽만 그만큼 (w9·w10은 그대로)", () => {
  const g = cornerGrow([
    slab("w2", [-5.6003, -1.172], [-5.5972, -6.7424], 0.08, 2.3133),
    slab("w9", [-5.5183, -6.6722], [1.2814, -6.7457], 0.08975, 2.3133),
    slab("w10", [1.3605, -6.6559], [1.3605, -6.6755], 0.08, 2.21),
  ]);
  assert.deepEqual(Object.keys(g), ["w2"]);
  assert.ok(g.w2[1] > 0.015 && g.w2[1] < 0.022, String(g.w2));
});

test("옮긴 벽: 끝이 한 점에서 안 만나도 덜 늘여도 되는 벽을 늘인다", () => {
  const g = cornerGrow([slab("w28", [10.97, 0.207], [14.52, 0.207], 0.14, 1.2), slab("w52", [10.97, 0.3], [10.97, 0.661], 0.1, 2.4)]);
  near(g.w28[0], 0.1);
  assert.equal(g.w52, undefined);
});

test("직접 그린 벽 둘이 ㄱ자로 만나면 둘 다 상대 벽 바깥 면까지", () => {
  const a = slabOfPlacement({ placement_id: "a", center_xz: [2, 3], yaw_rad: Math.PI / 2, size_m: [2, 2.4, 0.1] });
  const b = slabOfPlacement({ placement_id: "b", center_xz: [3, 4], yaw_rad: Math.PI, size_m: [2, 2.4, 0.1] });
  const ga = endGrow(a, [b]), gb = endGrow(b, [a]);
  near(ga[0], 0); near(ga[1], 0.05); near(gb[0], 0.05); near(gb[1], 0);
});

test("직접 그린 벽이 집 벽 가운데에 T자로 닿으면 그 벽 먼 쪽 면까지, 떨어진 끝은 그대로", () => {
  const wall = slab("w1", [0, 0], [6, 0], 0.1, 2.4);
  const b = slabOfPlacement({ placement_id: "b", center_xz: [3, 1.5], yaw_rad: Math.PI, size_m: [3, 2.4, 0.1] });
  const g = endGrow(b, [wall]);
  near(g[0], 0.1); near(g[1], 0);
});
