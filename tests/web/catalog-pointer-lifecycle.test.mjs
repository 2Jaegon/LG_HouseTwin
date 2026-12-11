// 여러 포인터가 섞여도 잡은 포인터의 수명만 따라간다.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import vm from 'node:vm';
const source = await readFile(new URL('../../apps/web/js/viewer.js', import.meta.url), 'utf8');
function constant(name, env) {
  const start = source.indexOf(`  const ${name} =`); assert.ok(start >= 0, name);
  const end = source.indexOf('\n  };', start); assert.ok(end >= 0, name);
  return vm.runInNewContext(source.slice(start, end + 5) + `;${name}`, env);
}
const pose = { center_xz: [2, 3], yaw_rad: .7 };
function setup() {
  const original = { pose, base_m: 0 }, drag = { pointerId: 7, moved: true, original, grab: [0, 0] }, cancelled = [];
  const e = { catalogDrag: drag, catalogPreview: original, down: { x: 50, y: 60 }, ctl: { enabled: false }, active: true, stops: 0,
    walk: null, held: null, stretchAt: () => 0, ringAt: () => false, pick: () => ({ type: 'preview' }),
    floorPoint: () => [1, 1], planePoint: () => [1, 1], grabOffset: () => [1, 2], structuredClone,
    renderer: { domElement: { setPointerCapture() {} } }, handlers: { onPreviewCancel: value => cancelled.push(value) }, cancelled,
  };
  e.stopEdgePan = () => { e.active = false; e.stops++; };
  return e;
}
const event = pointerId => ({ pointerId, clientX: 70, clientY: 80, button: 0, preventDefault() {} });

test('다른 손가락 pointerdown은 현재 카탈로그 드래그 소유자를 바꾸거나 자동 이동을 멈추지 않는다', () => {
  const e = setup(), old = e.catalogDrag; constant('onDown', e)(event(8));
  assert.equal(e.catalogDrag, old); assert.equal(e.active, true); assert.equal(e.ctl.enabled, false);
});
test('다른 손가락 pointerup은 현재 카탈로그 드래그를 놓지 않는다', () => {
  const e = setup(), old = e.catalogDrag; constant('onUp', e)(event(8));
  assert.equal(e.catalogDrag, old); assert.equal(e.active, true); assert.equal(e.ctl.enabled, false);
});
test('다른 손가락 pointercancel·lostcapture는 현재 카탈로그 드래그를 되돌리지 않는다', () => {
  const e = setup(), old = e.catalogDrag; constant('cancelPreviewDrag', e)(event(8));
  assert.equal(e.catalogDrag, old); assert.equal(e.cancelled.length, 0); assert.equal(e.active, true);
});
test('소유자의 pointerup은 정상적으로 드래그와 자동 이동을 끝낸다', () => {
  const e = setup(); constant('onUp', e)(event(7));
  assert.equal(e.catalogDrag, null); assert.equal(e.active, false); assert.equal(e.ctl.enabled, true);
});
test('명시적 cancelPlacementDrag는 이벤트 없이도 원래 미리보기 위치로 되돌린다', () => {
  const e = setup(); constant('cancelPreviewDrag', e)();
  assert.equal(e.catalogDrag, null); assert.equal(e.cancelled.length, 1); assert.equal(e.active, false);
});
