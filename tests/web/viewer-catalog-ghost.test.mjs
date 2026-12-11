import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import vm from 'node:vm';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';

const source = await readFile(new URL('../../apps/web/js/viewer.js', import.meta.url), 'utf8');
function method(name, env) {
  const start = source.indexOf(`    ${name}(`); assert.ok(start >= 0);
  const end = source.indexOf('\n    },', start); assert.ok(end >= 0);
  return vm.runInNewContext('({' + source.slice(start, end + 6) + '})', env)[name];
}
function requester(env) {
  const start = source.indexOf('  const requestModel ='); assert.ok(start >= 0);
  const end = source.indexOf('\n  });', start); assert.ok(end >= 0);
  return vm.runInNewContext(source.slice(start, end + 6) + ';requestModel', env);
}
function setup() {
  let resolve; const loaded = new Promise(r => { resolve = r; });
  const env = { THREE, last: { list: [], selectedId: null, ghost: null }, alive: true, dragging: null,
    ghost: new THREE.Group(), cam: new THREE.PerspectiveCamera(), walk: null, GHOST_NEAR_M: .35, templates: new Map(),
    clear: group => group.clear(), setCarve() {}, modelKey: p => p.sku, topY: () => 0,
    productBox(p) { const group = new THREE.Group(); group.position.set(p.center_xz[0], p.base_m || 0, p.center_xz[1]); group.userData.sku = p.sku; return group; },
    loadModel: () => loaded,
  };
  env.api = { setPlacements() {}, setGhost: method('setGhost', env) };
  return { env, resolve, request: requester(env) };
}
const preview = (sku = 'fridge') => ({ sku, size_m: [.6, 1.8, .6], pose: { center_xz: [.1, .1], yaw_rad: .6 }, verdict: 'unknown', catalog_preview: true });

test('카탈로그 미리보기는 늦게 도착한 GLB로 다시 그려도 가까운 카메라 앞에서 사라지지 않는다', async () => {
  const { env, resolve, request } = setup(), res = preview();
  env.api.setGhost(res); env.ghost.visible = true; // setPlacementPreview의 최초 표시
  const job = request(res.sku); env.templates.set(res.sku, {}); resolve(true); await job;
  assert.equal(env.ghost.visible, true, 'requestModel의 마지막 상태 재그리기도 카탈로그 미리보기 가시성을 보존해야 한다');
  assert.equal(env.ghost.children[0].userData.sku, 'fridge'); assert.deepEqual(env.ghost.children[0].position.toArray(), [.1, 0, .1]);
});

test('카탈로그 취소 뒤 도착한 GLB는 미리보기 메시를 다시 만들지 않는다', async () => {
  const { env, resolve, request } = setup(); env.api.setGhost(preview()); const job = request('fridge');
  env.api.setGhost(null); resolve(true); await job;
  assert.equal(env.ghost.children.length, 0); assert.equal(env.last.ghost, null);
});

test('다른 모델을 선택한 뒤 이전 GLB가 도착해도 현재 모델·위치를 유지한다', async () => {
  const { env, resolve, request } = setup(); env.api.setGhost(preview()); const job = request('fridge');
  const next = preview('table'); next.pose.center_xz = [.2, .3]; env.api.setGhost(next); env.ghost.visible = true;
  resolve(true); await job; assert.equal(env.ghost.children[0].userData.sku, 'table');
  assert.deepEqual(env.ghost.children[0].position.toArray(), [.2, 0, .3]); assert.equal(env.ghost.visible, true);
});

test('기존 마우스를 따라가는 근접 미리보기의 화면 가림 방지는 그대로 유지한다', async () => {
  const { env, resolve, request } = setup(), res = preview(); delete res.catalog_preview;
  env.api.setGhost(res); assert.equal(env.ghost.visible, false); const job = request(res.sku); resolve(true); await job;
  assert.equal(env.ghost.visible, false);
});
