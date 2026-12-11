import test from 'node:test';
import assert from 'node:assert/strict';

const mod = await import('../../apps/web/js/edgepan.js').catch(() => ({}));
const velocity = (...args) => { assert.equal(typeof mod.edgePanVelocity, 'function', '드래그 가장자리 이동 계산이 있어야 한다'); return mod.edgePanVelocity(...args); };
const controller = (...args) => { assert.equal(typeof mod.createEdgePan, 'function'); return mod.createEdgePan(...args); };
const rect = { left: 100, top: 80, right: 900, bottom: 680, width: 800, height: 600 };
const zero = { x: 0, y: 0 };
const close = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} != ${b}`);

test('3D 영역 중앙과 가장자리 띠 밖에서는 카메라를 움직이지 않는다', () => {
  assert.deepEqual(velocity({ x: 500, y: 380 }, rect), zero);
  assert.deepEqual(velocity({ x: 164, y: 616 }, rect), zero);
});

test('4방향 가장자리에서는 화면 방향대로 이동하고 경계에 가까워질수록 제곱 비율로 빨라진다', () => {
  assert.deepEqual(velocity({ x: 100, y: 380 }, rect), { x: -360, y: 0 });
  assert.deepEqual(velocity({ x: 900, y: 380 }, rect), { x: 360, y: 0 });
  assert.deepEqual(velocity({ x: 500, y: 80 }, rect), { x: 0, y: -360 });
  assert.deepEqual(velocity({ x: 500, y: 680 }, rect), { x: 0, y: 360 });
  close(velocity({ x: 132, y: 380 }, rect).x, -90);
  close(velocity({ x: 148, y: 380 }, rect).x, -22.5);
  assert.ok(Math.abs(velocity({ x: 116, y: 380 }, rect).x) > 90);
});

test('모서리의 대각 이동도 한 방향 최대 속도를 넘지 않는다', () => {
  const v = velocity({ x: 100, y: 80 }, rect);
  assert.ok(v.x < 0 && v.y < 0); close(Math.hypot(v.x, v.y), 360);
});

test('카탈로그·도구모음으로 나간 포인터는 화면 가장자리로 간주하지 않는다', () => {
  for (const p of [{ x: 99, y: 380 }, { x: 901, y: 380 }, { x: 500, y: 79 }, { x: 500, y: 681 }]) assert.deepEqual(velocity(p, rect), zero);
  const exclusions = [{ left: 820, top: 80, width: 80, height: 600 }, { left: 100, top: 80, width: 400, height: 50 }];
  assert.deepEqual(velocity({ x: 880, y: 380 }, rect, { exclusions }), zero);
  assert.deepEqual(velocity({ x: 132, y: 100 }, rect, { exclusions }), zero);
  assert.ok(velocity({ x: 120, y: 300 }, rect, { exclusions }).x < 0);
});

test('좁은 3D 창에서도 중앙은 멈추고 두 가장자리 띠가 서로 겹치지 않는다', () => {
  const tiny = { left: 10, top: 20, width: 40, height: 30 };
  assert.deepEqual(velocity({ x: 30, y: 35 }, tiny), zero);
  const v = velocity({ x: 20, y: 35 }, tiny); close(v.x, -90); assert.equal(v.y, 0);
});

test('영역·포인터·속도가 잘못되거나 크기가 0이면 멈추고 원본 입력을 바꾸지 않는다', () => {
  const p = Object.freeze({ x: 100, y: 380 }), r = Object.freeze({ ...rect });
  velocity(p, r);
  for (const bad of [null, {}, { x: NaN, y: 80 }, { x: Infinity, y: 80 }]) assert.deepEqual(velocity(bad, r), zero);
  for (const bad of [null, {}, { left: 100, top: 80, width: 0, height: 600 }, { left: 100, top: 80, right: 90, bottom: 680 }]) assert.deepEqual(velocity(p, bad), zero);
  for (const opts of [{ speedPx: 0 }, { speedPx: -10 }, { speedPx: Infinity }, { edgePx: 0 }]) assert.deepEqual(velocity(p, r, opts), zero);
  assert.deepEqual(velocity(p, r, { exclusions: [{ invalid: true }] }), { x: -360, y: 0 });
});

test('포인터 이동만으로 시작하지 않고 실제 드래그 시작 뒤에만 움직인다', () => {
  const c = controller(); c.move({ x: 100, y: 380, pointerId: 7 });
  assert.equal(c.active(), false); assert.deepEqual(c.tick(.016, rect), zero);
  assert.equal(c.start({ x: 100, y: 380, pointerId: 7 }), true); assert.equal(c.active(), true);
  assert.deepEqual(c.tick(.016, rect), zero, '시작 직전 프레임 시간을 재사용하지 않는다');
  close(c.tick(.016, rect).x, -5.76);
});

test('pointerup·cancel·Esc·모드 종료에서 stop하면 즉시 멈추고 새 드래그까지 재개하지 않는다', () => {
  const c = controller(); c.start({ x: 100, y: 380 }); c.tick(.016, rect); assert.ok(c.tick(.016, rect).x < 0);
  c.stop(); assert.equal(c.active(), false); assert.deepEqual(c.tick(.016, rect), zero);
  c.move({ x: 900, y: 380 }); assert.deepEqual(c.tick(.016, rect), zero);
  c.start({ x: 900, y: 380 }); assert.deepEqual(c.tick(30, rect), zero); assert.ok(c.tick(.016, rect).x > 0);
  assert.deepEqual(c.tick(.016, rect, { enabled: false }), zero); assert.equal(c.active(), false);
});

test('긴 프레임 정지 후에도 1/30초분까지만 움직이고 시간을 쌓아 두지 않는다', () => {
  const c = controller(); c.start({ x: 900, y: 380 }); c.tick(.016, rect);
  close(c.tick(60, rect).x, 12); close(c.tick(.016, rect).x, 5.76);
  assert.deepEqual(c.tick(-1, rect), zero); assert.deepEqual(c.tick(NaN, rect), zero);
});

test('잡고 있는 pointerId만 추적하며 다른 손가락 이동은 카메라 방향을 바꾸지 않는다', () => {
  const c = controller(); c.start({ x: 100, y: 380, pointerId: 3 }); c.tick(.016, rect);
  assert.equal(c.move({ x: 900, y: 380, pointerId: 4 }), false); assert.ok(c.tick(.016, rect).x < 0);
  assert.equal(c.move({ x: 900, y: 380, pointerId: 3 }), true); assert.ok(c.tick(.016, rect).x > 0);
  assert.equal(c.start({ x: NaN, y: 80 }), false); assert.equal(c.active(), false);
});

test('드래그 포인터가 영역 밖이나 도구 위에 있으면 잠시 멈추고 돌아오면 새 위치로 이동한다', () => {
  const c = controller(); c.start({ x: 100, y: 380 }); c.tick(.016, rect);
  c.move({ x: 950, y: 380 }); assert.deepEqual(c.tick(.016, rect), zero); assert.equal(c.active(), true);
  c.move({ x: 900, y: 380 }); assert.ok(c.tick(.016, rect).x > 0);
  assert.deepEqual(c.tick(.016, rect, { exclusions: [{ left: 850, top: 80, width: 50, height: 600 }] }), zero);
});

test('카메라 거리와 줌에 맞춘 픽셀당 이동량은 줌·시야각을 변경하지 않고 계산만 한다', () => {
  assert.equal(typeof mod.perspectiveWorldPerPixel, 'function');
  const base = mod.perspectiveWorldPerPixel(10, 60, 1000, 1);
  close(base, 2 * 10 * Math.tan(Math.PI / 6) / 1000);
  close(mod.perspectiveWorldPerPixel(20, 60, 1000, 1), base * 2);
  close(mod.perspectiveWorldPerPixel(10, 60, 1000, 2), base / 2);
  close(mod.perspectiveWorldPerPixel(10, 60, 500, 1), base * 2);
  for (const args of [[0, 60, 1000], [10, 0, 1000], [10, 180, 1000], [10, 60, 0], [10, 60, 1000, 0], [Infinity, 60, 1000]]) assert.equal(mod.perspectiveWorldPerPixel(...args), 0);
});

test('화면 이동을 현재 카메라의 바닥 방향으로 바꾸되 카메라·대상 객체는 받거나 수정하지 않는다', () => {
  assert.equal(typeof mod.groundPanDelta, 'function');
  const delta = Object.freeze({ x: 10, y: 20 });
  const axes = Object.freeze({ right: Object.freeze([1, 0]), up: Object.freeze([0, -1]), worldPerPixel: .02 });
  assert.deepEqual(mod.groundPanDelta(delta, axes), [.2, .4]);
  assert.deepEqual(mod.groundPanDelta(delta, { right: [0, 1], up: [1, 0], worldPerPixel: .02 }), [-.4, .2]);
  assert.deepEqual(mod.groundPanDelta(delta, { ...axes, worldPerPixel: 0 }), [0, 0]);
  assert.deepEqual(mod.groundPanDelta(delta, { ...axes, right: [NaN, 1] }), [0, 0]);
});
