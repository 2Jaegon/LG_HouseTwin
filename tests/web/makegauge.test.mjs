// '3D로 만드는 중' 게이지 한 걸음 (apps/web/js/makegauge.js). 실행: node --test tests/web/*.test.mjs
// 게이지가 다 차야 집 화면으로 넘어간다. 화면이 느리게 그려져도 같은 시간에 차야 한다.
import test from "node:test";
import assert from "node:assert/strict";
import { PLAY_SEC, stepGauge } from "../../apps/web/js/makegauge.js";

/** 초당 fps번 그리는 화면에서 게이지가 0에서 다 찰 때까지 걸리는 시간(초) */
const secondsToFill = (fps, limit = 120) => {
  let shown = 0, t = 0;
  while (shown < 1 && t < limit) { shown = stepGauge(shown, 1, 1 / fps); t += 1 / fps; }
  return t;
};
const play = (fps, seconds, target = 1) => {
  let shown = 0;
  for (let i = 0; i < fps * seconds; i++) shown = stepGauge(shown, target, 1 / fps);
  return shown;
};

test("화면이 초당 2번만 그려져도 게이지는 정해진 시간쯤에 다 찬다", () => {
  assert.ok(secondsToFill(2) <= PLAY_SEC + 2, `${secondsToFill(2)}초 걸림`);
});

test("탭이 뒤에 있어 1초에 한 번만 돌아도 게이지는 정해진 시간쯤에 다 찬다", () => {
  assert.ok(secondsToFill(1) <= PLAY_SEC + 2, `${secondsToFill(1)}초 걸림`);
});

test("빠른 화면에서도 정해진 시간보다 빨리 차지 않는다", () => {
  const shown = play(60, 3);
  assert.ok(shown <= 3 / PLAY_SEC + 0.01, `3초에 ${shown}`);
  assert.ok(shown > 0.3, `3초에 ${shown}`);
});

test("실제 진행보다 앞서가지 않는다", () => {
  assert.ok(play(60, 20, 0.5) <= 0.5);
});

test("오래 멈췄다 돌아와도 한 번에 끝까지 뛰지 않는다", () => {
  assert.ok(stepGauge(0.2, 1, 60) <= 0.2 + 1 / PLAY_SEC + 1e-9);
});

test("실제 진행이 낮아져도 게이지는 뒤로 가지 않는다", () => {
  assert.equal(stepGauge(0.6, 0.3, 0.1), 0.6);
});

test("시간이 거꾸로 들어와도 게이지는 그대로다", () => {
  assert.equal(stepGauge(0.4, 1, -0.5), 0.4);
});

test("거의 다 찼으면 100%로 맞춘다", () => {
  assert.equal(stepGauge(0.9985, 1, 1 / 60), 1);
});

test("3D를 다 그렸으면 남은 게이지는 금방 채운다", () => {
  let shown = 0.3, t = 0;
  while (shown < 1 && t < 10) { shown = stepGauge(shown, 1, 1 / 30, 0.6); t += 1 / 30; }
  assert.ok(t < 2.5, `${t}초 걸림`);
});
