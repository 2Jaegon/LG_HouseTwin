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
function constant(name, env) {
  const start = source.indexOf(`  const ${name} =`); assert.ok(start >= 0, `${name} closure`);
  const end = source.indexOf('\n  };', start); assert.ok(end >= 0);
  return vm.runInNewContext(source.slice(start, end + 5) + `;${name}`, env);
}
const close = (a, b) => assert.ok(Math.abs(a - b) < 1e-6, `${a} != ${b}`);
const preview = (patch = {}) => ({ sku: 'cooktop', size_m: [.6, .06, .5], pose: { center_xz: [1, 2], yaw_rad: .8 }, base_m: .0005,
  verdict: 'unknown', catalog_preview: true, floor_preview: true, ...patch });
function setup(minY = -.055) {
  let builds = 0, measurements = 0;
  const env = { THREE, last: { ghost: null }, ghost: new THREE.Group(), cam: new THREE.PerspectiveCamera(), walk: null, GHOST_NEAR_M: .35,
    templates: new Map(), modelKey: p => p.sku, clear: g => g.clear(), setCarve() {}, topY: () => .9 };
  env.productBox = p => {
    builds++; const root = new THREE.Group(); root.position.set(p.center_xz[0], p.base_m, p.center_xz[1]); root.rotation.y = .9;
    const body = new THREE.Mesh(new THREE.BoxGeometry(.6, .06, .5), new THREE.MeshStandardMaterial()); body.position.y = minY + .03; body.name = 'native-body';
    const compute = body.geometry.computeBoundingBox.bind(body.geometry); body.geometry.computeBoundingBox = () => { measurements++; compute(); };
    const plate = new THREE.Mesh(new THREE.BoxGeometry(4, .02, 4), new THREE.MeshBasicMaterial()); plate.position.y = -5; plate.userData.verdictPlate = true;
    const line = new THREE.LineSegments(new THREE.BoxGeometry(1, 10, 1), new THREE.LineBasicMaterial());
    root.add(body, plate, line); return root;
  };
  env.floorPreviewLift = source.includes('  const floorPreviewLift =') ? constant('floorPreviewLift', env) : () => 0;
  env.set = method('setGhost', env);
  return { env, builds: () => builds, measurements: () => measurements };
}
function bottom(root) {
  root.updateMatrixWorld(true); return new THREE.Box3().setFromObject(root.getObjectByName('native-body')).min.y;
}

test('설치 기준점 아래 본체가 있는 인덕션 미리보기는 실제 밑면을 바닥에 맞추고 모델 크기를 유지한다', () => {
  const { env } = setup(); const res = preview(); env.set(res); const root = env.ghost.children[0], body = root.getObjectByName('native-body');
  close(bottom(root), res.base_m); close(root.position.y, .0555); close(root.userData.floorPreviewLift, .055);
  assert.deepEqual(root.scale.toArray(), [1, 1, 1]); assert.deepEqual(body.scale.toArray(), [1, 1, 1]);
  close(body.geometry.parameters.height, .06); assert.deepEqual(env.last.ghost.size_m, [.6, .06, .5]);
});

test('설치 기준점을 보정해도 바닥 판과 본체 테두리가 함께 떠오르지 않는다',()=>{
  for(const drop_m of [undefined,.055]){
    const {env}=setup(),build=env.productBox;
    env.productBox=p=>{const root=build(p);root.children.find(x=>x.userData.verdictPlate).position.y=.006;root.children.find(x=>x.isLineSegments).position.y=.03-(p.drop_m || 0);return root;};
    env.set(preview({drop_m}));const root=env.ghost.children[0];root.updateMatrixWorld(true);
    const y=o=>o.getWorldPosition(new THREE.Vector3()).y;
    close(y(root.children.find(x=>x.userData.verdictPlate)),.0065);close(y(root.children.find(x=>x.isLineSegments)),.0305);
  }
});

test('양수 높이 기준점인 모델도 밑면이 바닥에 닿게 내리고 판정판·선은 측정에 넣지 않는다', () => {
  const { env } = setup(.2); const res = preview({ base_m: .04 }); env.set(res); const root = env.ghost.children[0];
  close(bottom(root), .04); close(root.position.y, -.16); close(root.userData.floorPreviewLift, -.2);
});

test('위치·바닥 높이를 반복 갱신해도 저장한 보정만 한 번 더하고 카메라 이동으로 재측정하지 않는다', () => {
  const { env, builds, measurements } = setup(); env.set(preview()); const root = env.ghost.children[0];
  env.set(preview({ base_m: .2, pose: { center_xz: [3, 4], yaw_rad: 1.3 } }));
  assert.equal(env.ghost.children[0], root); close(root.position.y, .255); close(bottom(root), .2);
  const at = root.position.toArray(); env.cam.position.set(20, 4, 2);
  env.set(preview({ base_m: .2, pose: { center_xz: [3, 4], yaw_rad: 1.3 } }));
  assert.deepEqual(root.position.toArray(), at); assert.equal(builds(), 1); assert.equal(measurements(), 1);
});

test('상판 설치면을 선택하면 floor 플래그가 key를 바꿔 새 본체를 만들고 native 설치 기준점으로 돌아온다', () => {
  const { env, builds } = setup(); env.set(preview()); const floor = env.ghost.children[0];
  env.set(preview({ floor_preview: false, base_m: .9 })); const host = env.ghost.children[0];
  assert.notEqual(host, floor); assert.equal(builds(), 2); close(host.position.y, .9); close(bottom(host), .845);
  assert.equal(host.userData.floorPreviewLift || 0, 0);
});

test('기존 hover·설치 미리보기에는 밑면 보정을 적용하지 않는다', () => {
  const { env } = setup(); const res = preview({ base_m: .9 }); delete res.floor_preview; delete res.catalog_preview;
  env.set(res); close(env.ghost.children[0].position.y, .9); close(bottom(env.ghost.children[0]), .845);
});

test('Mesh의 중첩 위치·회전·스케일은 반영하고 숨긴 부모와 비 Mesh는 실제 밑면에서 제외한다', () => {
  const { env } = setup(); const root = new THREE.Group(); root.position.set(2, 3, 4); root.rotation.y = .7;
  const nested = new THREE.Group(); nested.position.y = -.1; nested.scale.y = 2;
  const body = new THREE.Mesh(new THREE.BoxGeometry(.6, .06, .5), new THREE.MeshStandardMaterial()); body.position.y = -.025; nested.add(body); root.add(nested);
  const hidden = new THREE.Group(); hidden.visible = false; const low = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1)); low.position.y = -50; hidden.add(low); root.add(hidden);
  close(env.floorPreviewLift(root), .21); assert.deepEqual(root.position.toArray(), [2, 3, 4]);
  assert.equal(env.floorPreviewLift(new THREE.Group()), 0);
});

test('임시 치수 상자 뒤 실제 GLB가 도착하면 새 실제 밑면으로 다시 측정한다', () => {
  const { env } = setup(0); env.set(preview()); const placeholder = env.ghost.children[0]; close(bottom(placeholder), .0005);
  env.templates.set('cooktop', {});
  const build = env.productBox; env.productBox = p => { const root = build(p); root.getObjectByName('native-body').position.y = -.025; return root; };
  env.set(preview()); const model = env.ghost.children[0]; assert.notEqual(model, placeholder); close(bottom(model), .0005); close(model.position.y, .0555);
});

test('최신 판정의 매립 깊이·본체 외곽·맞춤장 부재를 그대로 그리고 변경 시 캐시를 다시 만든다', () => {
  const { env, builds } = setup(); const make = env.productBox; let received;
  env.productBox = p => { received = p; return make(p); };
  const res = preview({ drop_m: .055, env_m: { front: .06, top: .02 }, cab: { kind: 'island_storage', parts: [{ kind: 'panel', w: 600 }] } });
  env.set(res); assert.equal(received.drop_m, .055); assert.deepEqual(received.env_m, res.env_m); assert.deepEqual(received.cab, res.cab);
  let current = env.ghost.children[0];
  for (const patch of [{ drop_m: .03 }, { env_m: { front: .1, top: .02 } }, { cab: { kind: 'island_storage', parts: [{ kind: 'panel', w: 700 }] } }]) {
    env.set({ ...res, ...patch }); assert.notEqual(env.ghost.children[0], current); current = env.ghost.children[0];
  }
  assert.equal(builds(), 4);
});
