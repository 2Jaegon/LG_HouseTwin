// 도면에 맞추기 자리 계산 (apps/web/js/planmath.js). 실행: node --test tests/web/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { apply, hull, snapDeg, startPlace, turnAbout } from "../../apps/web/js/planmath.js";

const near = (a, b, e = 1e-9) => assert.ok(Math.abs(a - b) < e, `${a} ≠ ${b}`);

test("자리는 서버와 같은 식: 도면 = 배율·회전·스캔 + 옮기기", () => {
  const p = apply({ rot_deg: 90, scale: 2, tx: 1, ty: 0 }, [1, 0]);
  near(p[0], 1); near(p[1], 2);
});

test("돌리기·키우기는 고른 점을 제자리에 두고 한다", () => {
  const pl = { rot_deg: 10, scale: 1, tx: 3, ty: -2 };
  const c = [2, 1], before = apply(pl, c);
  const next = turnAbout(pl, c, 100, 1.2);
  const after = apply(next, c);
  near(after[0], before[0]); near(after[1], before[1]);
  assert.equal(next.rot_deg, 100);
  assert.equal(next.scale, 1.2);
});

test("90°의 배수 가까이면 붙고 Alt면 안 붙는다", () => {
  assert.equal(snapDeg(92.5), 90);
  assert.equal(snapDeg(-3), 0);
  assert.equal(snapDeg(357.5), 0);
  assert.equal(snapDeg(80), 80);
  assert.equal(snapDeg(92.5, true), 92.5);
});

test("못 찾은 스캔은 도면 가운데에서 시작한다", () => {
  const scan = [{ a: [0, 0], b: [2, 0] }, { a: [2, 0], b: [2, 1] }];
  const plan = [{ a: [10, 10], b: [20, 10] }, { a: [20, 10], b: [20, 30] }];
  const pl = startPlace(scan, plan);
  const c = apply(pl, [1, 0.5]);
  near(c[0], 15); near(c[1], 20);
});

test("잡기 면은 벽 끝점의 볼록 껍질", () => {
  const h = hull([[0, 0], [2, 0], [1, 1], [2, 2], [0, 2], [1, 0.5]]);
  assert.equal(h.length, 4);
});

// 스캔 + 도면 집 (2026-12-07 운영 p_033): 집은 스캔 좌표로 만들어져 올린 도면에서 돌아가 보였다. 화면만 도면 방향으로 돌린다.
test("화면을 돌릴 각도: 스캔한 집에 도면을 놓은 자리를 찾았을 때만 그 각도", async () => {
  const { viewTurnDeg } = await import("../../apps/web/js/planmath.js");
  const place = { found: true, rot_deg: 270.2, scale: 1, tx: 0, ty: 0 };
  assert.equal(viewTurnDeg({ floorplan: { place } }, { source: "ugscan_roomplan_usdz" }), 270.2);
  assert.equal(viewTurnDeg({ floorplan: { place: { ...place, found: false } } }, { source: "ugscan_roomplan_usdz" }), 0, "자리를 못 찾았으면 그대로");
  assert.equal(viewTurnDeg({ floorplan: { place } }, { source: "floorplan_image" }), 0, "도면으로 만든 집은 이미 도면 방향");
  assert.equal(viewTurnDeg({ floorplan: null }, { source: "ugscan_roomplan_usdz" }), 0);
  assert.equal(viewTurnDeg({}, null), 0);
  assert.equal(viewTurnDeg({ floorplan: { place: { ...place, rot_deg: "x" } } }, {}), 0, "숫자가 아니면 안 돌린다");
});

test("3D 첫 시점도 같은 만큼: 돌린 화면에서 보면 늘 같은 쪽(아래·왼쪽)에서 본다", async () => {
  const { viewToWorld } = await import("../../apps/web/js/planmath.js");
  assert.deepEqual(viewToWorld([-0.35, 0.55], 0), [-0.35, 0.55]);
  for (const deg of [90, 270.2, 37]) {
    const [x, z] = viewToWorld([-0.35, 0.55], deg), r = (deg * Math.PI) / 180;
    const back = [Math.cos(r) * x - Math.sin(r) * z, Math.sin(r) * x + Math.cos(r) * z]; // 화면 = R(deg)·집
    assert.ok(Math.abs(back[0] + 0.35) < 1e-9 && Math.abs(back[1] - 0.55) < 1e-9, `${deg}: ${back}`);
  }
});
