// 가만히 있을 때 3D를 쉬게 하는 판단 (apps/web/js/framegate.js). 실행: node --test tests/web/
// 지예 (2026-12-10): 벽·창·가구 고치기가 버벅인다. 편집기는 아무것도 안 할 때도 매 장 곱게(GTAO) 다시 그려
// 메인 스레드를 42% 쓰고 있었다. 걸어 보기에만 있던 '서 있으면 가끔만 그리기'를 편집기에도 쓴다.
import test from "node:test";
import assert from "node:assert/strict";
import { QUIET_MS, quietSkip, quietEvery } from "../../apps/web/js/framegate.js";

const base = { walk: false, forceLite: false, sunBusy: false, now: 10000, lastBusy: 0, wakeAt: 0, drawnAt: 9990 };

test("편집기에서 한참 가만히 있으면 방금 그린 장을 그대로 둔다", () => {
  assert.equal(quietSkip(base), true);
});

test("쉬는 동안에도 가끔은 다시 그린다 (놓친 변화가 오래 남지 않게)", () => {
  assert.equal(quietSkip({ ...base, drawnAt: base.now - quietEvery(false) }), false);
  assert.ok(quietEvery(false) <= 500);
});

test("방금 움직였거나 깨웠으면 계속 그린다", () => {
  assert.equal(quietSkip({ ...base, lastBusy: base.now - QUIET_MS + 1 }), false);
  assert.equal(quietSkip({ ...base, wakeAt: base.now - 10 }), false);
  assert.equal(quietSkip({ ...base, wakeAt: base.now + 500 }), false);
});

test("해가 움직이거나 가볍게 그리기를 켜 두면 쉬지 않는다", () => {
  assert.equal(quietSkip({ ...base, sunBusy: true }), false);
  assert.equal(quietSkip({ ...base, forceLite: true }), false);
});

test("걸어 보기는 전처럼 더 자주 다시 그린다", () => {
  assert.ok(quietEvery(true) < quietEvery(false));
  assert.equal(quietSkip({ ...base, walk: true, drawnAt: base.now - quietEvery(true) }), false);
});
