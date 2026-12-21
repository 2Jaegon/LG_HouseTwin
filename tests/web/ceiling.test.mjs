// 걸어 보기 천장 높이 (apps/web/js/walk.js ceilingHeight). 실행: node --test tests/web/
// 스캔은 벽마다 높이를 따로 잰다 (강의실 스캔: 2.78 m 벽 6개, 2.89 m 벽 2개).
// 천장을 가장 높은 벽에 맞추면 낮은 벽 위로 틈이 보이므로, 천장까지 닿는 벽 중 가장 낮은 높이에 둔다.
import test from "node:test";
import assert from "node:assert/strict";
import { ceilingHeight, houseHeight } from "../../apps/web/js/walk.js";

test("높이가 조금씩 다른 벽: 가장 낮은 벽 높이에 천장 (틈이 안 생긴다)", () => {
  assert.equal(ceilingHeight([2.78, 2.78, 2.8927, 2.78, 2.8927, 2.78, 2.78, 2.78]), 2.78);
});

test("허리벽·난간 같은 낮은 벽은 천장 높이를 끌어내리지 않는다", () => {
  assert.equal(ceilingHeight([2.4, 2.4, 1.1, 2.42, 1.0]), 2.4);
});

test("벽이 없으면 2.4 m", () => {
  assert.equal(ceilingHeight([]), 2.4);
});

test("새 벽 기본 높이: 지금 집 벽 높이 (잰 높이가 있으면 그것, 낮은 난간은 빼고)", () => {
  const w = (scan, meas) => ({ scanned: { height_m: scan }, measured: meas ? { height_m: meas } : null });
  assert.equal(houseHeight([w(2.6), w(2.6), w(1.0), w(2.62)]), 2.6);
  assert.equal(houseHeight([w(2.4, 2.55), w(2.4, 2.55)]), 2.55);
  assert.equal(houseHeight([]), 2.4);
});
