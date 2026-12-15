import test from 'node:test';
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';

const VENDOR = new URL('../../apps/web/vendor/three/', import.meta.url);
registerHooks({ resolve(specifier, context, next) {
  if (specifier === 'three') return { url: new URL('three.module.min.js', VENDOR).href, shortCircuit: true };
  if (specifier.startsWith('three/addons/')) return { url: new URL(specifier.slice(6), VENDOR).href, shortCircuit: true };
  return next(specifier, context);
} });
const THREE = await import('three');
const module = await import('../../apps/web/js/door3d.js').catch(() => ({}));
const make = (options) => { assert.equal(typeof module.makeDoorLayer, 'function', '개구부 전용 문 렌더 레이어가 있어야 한다'); return module.makeDoorLayer(options); };
const flush = async () => { for (let i = 0; i < 6; i++) await Promise.resolve(); };
const deferred = () => { let resolve, reject; const promise = new Promise((a, b) => { resolve = a; reject = b; }); return { promise, resolve, reject }; };

function asset({ bad = false, rail = true } = {}) {
  const scene = new THREE.Group(), anchor = new THREE.Group(), leaf = new THREE.Group(), geom = new THREE.Group();
  anchor.name = 'DoorAnchor'; leaf.name = 'Leaf'; geom.name = bad ? 'WrongGeom' : 'LeafGeom';
  geom.add(new THREE.Mesh(new THREE.BoxGeometry(1, 2.1, .04), new THREE.MeshStandardMaterial()));
  leaf.add(geom); anchor.add(leaf); scene.add(anchor);
  for (const name of [...(rail ? ['Rail'] : []), 'Frame', 'SidePanel']) { const part = new THREE.Group(); part.name = name; part.position.set(.1, .2, .3); anchor.add(part); }
  return { scene };
}
function room() {
  const model = new THREE.Group(), source = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardMaterial());
  source.name = 'd1'; source.userData.kind = 'door';
  const drawn = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardMaterial()); drawn.userData.openingId = 'd1';
  const neighbor = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardMaterial()); neighbor.userData.openingId = 'd2';
  model.add(source, drawn, neighbor); return { model, source, drawn, neighbor };
}
function entry(patch = {}) {
  const operation = patch.operation || 'wall_slide';
  const value = { key: 'custom1', url: '/models/doors/d1.glb', opening_id: 'd1',
    res: { operation, status: 'full', railLen: 2300,
      F: { T: .15, sill: 0, wall: { wall_id: 'w1' }, opening: { opening_id: 'd1', type: 'door' }, origin: [1, 2], ex: [1, 0], ez: [0, 1] },
      fit: { W: 1, moving: [{ y: [0, 2.1] }], rail: { x0: -.6, y0: 2.2, nativeLen: 2.3 }, frameScale: [1.1, 1.2, 1.3] } },
    pose: { root: { x: 1, y: 0, z: 2, yaw: 0, mirror: false }, leaf: [.5, 0, .08], rotY: 0, leafScale: [1.1, 1.2, 1] },
    ...patch };
  return value;
}
const pocketEntry = () => entry({ operation: 'pocket', pocket: { length_mm: 1200, depth_mm: 70, structure_ok: true, services_ok: true, by: 'technician' } });

test('GLB가 오기 전에는 기본 문을 유지하고 포켓 벽도 자르지 않는다', async () => {
  const wait = deferred(), { model, source, drawn, neighbor } = room(); let changes = 0;
  const layer = make({ load: () => wait.promise, onChange: () => changes++ }); layer.attach(model);
  assert.deepEqual(layer.set([pocketEntry()]), []); assert.equal(drawn.visible, true); assert.equal(source.material.visible, true);
  assert.equal(model.userData.replacedOpenings.has('d1'), false);
  wait.resolve(asset()); await flush();
  assert.equal(drawn.visible, false); assert.equal(source.material.visible, false); assert.equal(neighbor.visible, true);
  assert.equal(layer.cuts().length, 1); assert.equal(changes, 1); assert.equal(model.userData.replacedOpenings.has('d1'), true);
  const cut = layer.cuts()[0]; assert.equal(cut.wall_id, 'w1'); assert.equal(cut.opening_id, 'd1'); assert.equal(cut.visualPocket, true);
  assert.equal(layer.info('custom1').pocketSkins, 2);
});

test('네트워크 실패는 기본 문을 감추지 않고 명시 재시도로 복구한다', async () => {
  let attempt = 0; const errors = [], { model, source, drawn } = room();
  const layer = make({ load: async () => { if (!attempt++) throw new Error('offline'); return asset(); }, onError: (e) => errors.push(e) }); layer.attach(model);
  layer.set([entry()]); await flush();
  assert.equal(drawn.visible, true); assert.equal(source.material.visible, true); assert.equal(layer.group.children.length, 0); assert.equal(errors.length, 1);
  assert.equal(layer.info('custom1').status, 'error'); layer.retry('custom1'); await flush();
  assert.equal(drawn.visible, false); assert.equal(layer.group.children.length, 1); assert.equal(layer.info('custom1').status, 'ready');
});

test('계약 노드가 없는 GLB는 설치된 문으로 인정하지 않는다', async () => {
  const { model, drawn } = room(), errors = [];
  const layer = make({ load: async () => asset({ bad: true }), onError: (e) => errors.push(e) }); layer.attach(model);
  layer.set([pocketEntry()]); await flush();
  assert.equal(drawn.visible, true); assert.equal(layer.group.children.length, 0); assert.deepEqual(layer.cuts(), []);
  assert.match(errors[0].message, /LeafGeom/); assert.equal(model.userData.replacedOpenings.has('d1'), false);
});

test('문 미리보기를 취소한 뒤 도착한 GLB는 다시 나타나지 않는다', async () => {
  const wait = deferred(), { model, drawn } = room(); let changes = 0;
  const layer = make({ load: () => wait.promise, onChange: () => changes++ }); layer.attach(model);
  layer.set([entry()]); layer.set([]); wait.resolve(asset()); await flush();
  assert.equal(layer.group.children.length, 0); assert.equal(drawn.visible, true); assert.equal(changes, 0); assert.equal(layer.keys().length, 0);
});

test('같은 키의 모델을 바꿔도 먼저 요청한 GLB가 새 모델을 덮지 않는다', async () => {
  const old = deferred(), next = deferred();
  const layer = make({ load: (url) => url.endsWith('d1.glb') ? old.promise : next.promise });
  layer.set([entry()]); layer.set([entry({ url: '/models/doors/d2.glb' })]);
  old.resolve(asset()); await flush(); assert.equal(layer.group.children.length, 0);
  next.resolve(asset()); await flush(); assert.equal(layer.group.children.length, 1);
  assert.equal(layer.info('custom1').url, '/models/doors/d2.glb');
});

test('지웠다가 같은 키로 다시 만든 문은 낡은 로딩 콜백을 무시한다', async () => {
  const old = deferred(), next = deferred(); let i = 0;
  const layer = make({ load: () => i++ ? next.promise : old.promise });
  layer.set([entry()]); layer.set([]); layer.set([entry()]);
  old.resolve(asset()); await flush(); assert.equal(layer.group.children.length, 0);
  next.resolve(asset()); await flush(); assert.equal(layer.group.children.length, 1);
});

test('닫힘·중간·최대 갱신은 Leaf만 이동하고 고정 노드는 제자리에 둔다', async () => {
  const layer = make({ load: async () => asset() }); const initial = entry(); layer.set([initial]); await flush();
  const root = layer.group.children[0], rail = root.getObjectByName('Rail'), frame = root.getObjectByName('Frame'), side = root.getObjectByName('SidePanel');
  const before = [rail, frame, side].map((o) => o.matrix.toArray()); root.updateMatrixWorld(true);
  const states = [0, .45, .9];
  for (const x of states) {
    layer.set([entry({ pose: { ...initial.pose, leaf: [x, 0, .08] } })]); root.updateMatrixWorld(true);
    assert.equal(root.getObjectByName('Leaf').position.x, x);
    assert.deepEqual(root.getObjectByName('Leaf').scale.toArray(), [1, 1, 1]);
    assert.deepEqual(root.getObjectByName('LeafGeom').scale.toArray(), [1.1, 1.2, 1]);
    assert.equal(rail.position.x, -.6); assert.ok(Math.abs(rail.scale.x - 1) < 1e-12); assert.equal(frame.visible, false);
    assert.deepEqual(side.position.toArray(), [.1, .2, .3]);
  }
  assert.equal(before.length, 3);
});

test('여닫이 회전·설치면 반전은 루트와 힌지 문짝에 적용하고 프레임·옆 칸은 돌리지 않는다', async () => {
  const layer = make({ load: async () => asset() }); const e = entry({ operation: 'swing' });
  layer.set([e]); await flush(); const root = layer.group.children[0];
  layer.set([entry({ operation: 'swing', pose: { ...e.pose, root: { ...e.pose.root, yaw: Math.PI, mirror: true }, rotY: -.8 } })]);
  assert.equal(root.scale.x, -1); assert.equal(root.rotation.y, Math.PI); assert.equal(root.getObjectByName('Leaf').rotation.y, -.8);
  assert.equal(root.getObjectByName('Frame').rotation.y, 0); assert.equal(root.getObjectByName('SidePanel').rotation.y, 0);
  assert.equal(root.getObjectByName('Rail').visible, false);
  assert.equal(layer.openingOf(root.getObjectByName('LeafGeom').children[0]), 'd1');
  assert.equal(root.userData.placementId, undefined); assert.equal(root.userData.kind, undefined);
});

test('문 빼기는 원래 가시성을 되돌리며 원래 숨겨진 메시를 켜지 않는다', async () => {
  const { model, source, drawn, neighbor } = room(); source.material.visible = false; neighbor.visible = false;
  const layer = make({ load: async () => asset() }); layer.attach(model); layer.set([entry()]); await flush();
  layer.set([]); assert.equal(drawn.visible, true); assert.equal(source.material.visible, false); assert.equal(neighbor.visible, false);
  assert.equal(model.userData.replacedOpenings.size, 0); assert.deepEqual(layer.cuts(), []);
});

test('개구부 또는 벽 숨김은 맞춤 문과 포켓 표현을 숨기고 저장 입력은 그대로 둔다', async () => {
  const e = pocketEntry(), before = JSON.stringify(e), { model, drawn } = room();
  const layer = make({ load: async () => asset() }); layer.attach(model); layer.set([e]); await flush();
  layer.setVisibility({ hidden_openings: ['d1'] }); assert.equal(layer.group.children[0].visible, false); assert.deepEqual(layer.cuts(), []); assert.equal(drawn.visible, false);
  layer.setVisibility({ hidden_walls: ['w1'] }); assert.equal(layer.group.children[0].visible, false); assert.deepEqual(layer.cuts(), []);
  layer.setVisibility({}); assert.equal(layer.group.children[0].visible, true); assert.equal(layer.cuts().length, 1);
  assert.equal(JSON.stringify(e), before);
});

test('방 GLB 교체 후 이전 방을 다시 참조하지 않고 새 기본 문만 숨긴다', async () => {
  const old = room(), next = room(), layer = make({ load: async () => asset() });
  layer.attach(old.model); layer.set([entry()]); await flush(); assert.equal(old.drawn.visible, false);
  layer.attach(next.model); assert.equal(old.drawn.visible, true); assert.equal(old.model.userData.replacedOpenings.size, 0); assert.equal(next.drawn.visible, false);
  layer.set([]); assert.equal(next.drawn.visible, true);
});

test('미확인 포켓과 invalid·hold 판정은 모델 로딩도 시작하지 않는다', async () => {
  let loads = 0; const layer = make({ load: async () => { loads++; return asset(); } });
  const p = pocketEntry(); delete p.pocket.services_ok;
  layer.set([p]); layer.set([entry({ res: { ...entry().res, status: 'hold' } })]); layer.set([entry({ res: { ...entry().res, status: 'invalid' } })]); await flush();
  assert.equal(loads, 0); assert.equal(layer.group.children.length, 0); assert.deepEqual(layer.cuts(), []);
});

test('dispose 뒤 늦게 도착한 모델은 부착하지 않고 기본 문을 복원한다', async () => {
  const wait = deferred(), { model, drawn } = room(), layer = make({ load: () => wait.promise });
  layer.attach(model); layer.set([entry()]); layer.dispose(); wait.resolve(asset()); await flush();
  assert.equal(drawn.visible, true); assert.equal(layer.group.children.length, 0); assert.equal(model.userData.replacedOpenings.size, 0);
});

test('적용 전 prepare와 awaitReady가 모델 계약 성공을 보증한다', async () => {
  let count = 0; const layer = make({ load: async () => { count++; return asset(); } });
  await layer.prepare('/models/doors/d1.glb', 'wall_slide');
  layer.set([entry()]); await layer.awaitReady('custom1'); assert.equal(count, 1);
  assert.equal(layer.info('custom1').status, 'ready');
  await assert.rejects(layer.awaitReady('gone'), /없어요/);
  const bad = make({ load: async () => asset({ rail: false }) });
  await assert.rejects(bad.prepare('/bad.glb', 'wall_slide'), /Rail/);
});

test('문 숨김 뒤 문을 빼고 다시 개구부를 켜면 원래 문이 복원된다', async () => {
  const { model, drawn } = room(), layer = make({ load: async () => asset() }); layer.attach(model);
  layer.set([entry()]); await flush(); layer.setVisibility({ hidden_openings: ['d1'] }); layer.set([]);
  assert.equal(drawn.visible, false); layer.setVisibility({}); assert.equal(drawn.visible, true);
});

test('움직이는 문짝 아래 고정 레일이나 잘못된 기준점을 둔 GLB도 거부한다', async () => {
  const moved = asset(); moved.scene.getObjectByName('DoorAnchor').position.x = 1;
  await assert.rejects(make({ load: async () => moved }).prepare('/moved.glb'), /DoorAnchor/);
  const nested = asset(), rail = nested.scene.getObjectByName('Rail'); nested.scene.getObjectByName('Leaf').add(rail);
  await assert.rejects(make({ load: async () => nested }).prepare('/nested.glb'), /Rail/);
  const repeated = asset(), duplicate = new THREE.Group(); duplicate.name = 'Leaf'; repeated.scene.add(duplicate);
  await assert.rejects(make({ load: async () => repeated }).prepare('/duplicate.glb'), /중복/);
});

test('잘못된 위치·포켓 폭은 기본 문을 가리지 않고 적용 전 검수에서 실패한다', async () => {
  const { model, drawn } = room(), layer = make({ load: async () => asset() }); layer.attach(model);
  const bad = entry(); bad.pose.root.x = NaN; layer.set([bad]); await flush(); assert.equal(drawn.visible, true);
  await assert.rejects(layer.awaitReady('custom1'), /위치/);
  const pocket = pocketEntry(); pocket.pocket.depth_mm = 200;
  layer.set([pocket]); await flush(); await assert.rejects(layer.awaitReady('custom1'), /포켓/);
  assert.equal(drawn.visible, true); assert.deepEqual(layer.cuts(), []);
  layer.dispose(); await assert.rejects(layer.prepare('/later.glb'), /닫혔어요/);
});

test('기본 문 모델이 늦게 도착한 뒤 문을 빼면 최신 기본 모델만 복원한다', async () => {
  const { model, source, drawn } = room(), layer = make({ load: async () => asset() }); layer.attach(model);
  layer.set([entry()]); await flush();
  // room3d는 새 기본 모델이 로딩되면 plain을 폐기하고 source를 숨긴다.
  drawn.userData.gone = true; source.userData.fitted = true; source.material.visible = false;
  const fitted = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardMaterial()); fitted.userData.openingId = 'd1';
  fitted.visible = false; model.add(fitted); // replacedOpenings를 보고 처음부터 숨겨 붙인다.
  layer.attach(model); layer.set([]);
  assert.equal(source.material.visible, false, '스캔 원본 상자는 최신 기본 문을 가리면 안 된다');
  assert.equal(drawn.visible, false, '폐기한 임시 문선은 다시 보이면 안 된다');
  assert.equal(fitted.visible, true, '늦게 온 기본 문 모델이 복원되어야 한다');
});

// 2026-12-15 지예: 걸어 보기에서 문은 눌러야 열린다. 들어가면 단 문도 닫고, 누르면 공간이 허락하는 만큼 열고, 나오면 저장한 열림으로.
test('걸어 보기에서 단 문은 닫고 시작해 누른 만큼 열리고, 나오면 저장한 열림으로 돌아간다', async () => {
  const slideFit = (type) => { const e = entry({ pose: { root: { x: 1, y: 0, z: 2, yaw: 0, mirror: false }, leaf: [.8, 0, .08], rotY: 0, leafScale: [1.1, 1.2, 1] } });
    e.res.limit = 600; e.res.fit = { ...e.res.fit, operation: 'wall_slide', leafPos: [.5, 0, .08], leafScale: [1.1, 1.2, 1] }; e.res.F.opening.type = type; return e; };
  for (const [type, moves] of [['door', true], ['opening', false]]) {
    const { model } = room(), layer = make({ load: async () => asset() }); layer.attach(model);
    layer.set([slideFit(type)]); await flush();
    assert.equal(layer.info('custom1').leafLocalX_mm, 800, '저장한 열림');
    layer.walkMode(true);
    assert.equal(layer.info('custom1').leafLocalX_mm, moves ? 500 : 800, `${type}: 들어가면 닫힘`);
    layer.walkOpen('d1', 1);
    assert.equal(layer.info('custom1').leafLocalX_mm, moves ? 1100 : 800, `${type}: 누르면 600 mm 열림`);
    layer.set([slideFit(type)]);
    assert.equal(layer.info('custom1').leafLocalX_mm, moves ? 1100 : 800, `${type}: 다시 읽어도 연 채로`);
    layer.walkMode(false);
    assert.equal(layer.info('custom1').leafLocalX_mm, 800, '나오면 저장한 열림');
  }
});
