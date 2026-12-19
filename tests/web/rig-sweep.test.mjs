import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';

const WEB = new URL('../../apps/web/', import.meta.url), urls = new Map();
async function moduleUrl(file) {
  if (urls.has(file.href)) return urls.get(file.href);
  const source = fs.readFileSync(file, 'utf8'), dependencies = new Map();
  const imports = /(^\s*import\s+[\s\S]*?\sfrom\s+)(["'])([^"']+)\2/gm;
  for (const m of source.matchAll(imports)) if (!dependencies.has(m[3]))
    dependencies.set(m[3], m[3] === 'three' ? new URL('vendor/three/three.module.min.js', WEB).href : await moduleUrl(new URL(m[3], file)));
  const code = source.replace(imports, (_, prefix, q, name) => prefix + JSON.stringify(dependencies.get(name)));
  const url = `data:text/javascript;base64,${Buffer.from(code).toString('base64')}`;
  urls.set(file.href, url); return url;
}
async function inspect(input) {
  const {inspectRigSweep} = await import(await moduleUrl(new URL('js/rigs/sweep.js', WEB)));
  return inspectRigSweep(input);
}
function fixture({drawer = false, broken = false} = {}) {
  const root = new THREE.Group(); root.userData.sku = 'synthetic';
  const pivot = new THREE.Group(); pivot.name = 'DoorHinge'; root.add(pivot);
  const leaf = new THREE.Mesh(new THREE.BoxGeometry(.6, .8, .025), new THREE.MeshBasicMaterial());
  leaf.name = 'Leaf'; leaf.position.set(.3, .5, 0); pivot.add(leaf);
  const handle = new THREE.Mesh(new THREE.BoxGeometry(.015, .06, .16), new THREE.MeshBasicMaterial());
  handle.name = 'Handle'; handle.position.set(.62, .5, .14); pivot.add(handle);
  const frame = new THREE.Mesh(new THREE.BoxGeometry(.2, .8, .2), new THREE.MeshBasicMaterial());
  frame.name = 'FixedFrame'; frame.position.set(-1, .5, 0); root.add(frame);
  const parts = [{id: 'DoorHinge', kind: 'door', max: 135, official: false, officialDeg: null}];
  const spec = {sku: 'synthetic', hinges: {DoorHinge: {max_deg: 135, official_max_deg: null}}, drawers: {}};
  if (drawer) {
    const tray = new THREE.Group(); tray.name = 'Drawer'; root.add(tray);
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(.4, .2, .25), new THREE.MeshBasicMaterial());
    mesh.name = 'DrawerBody'; mesh.position.set(0, .3, 0); tray.add(mesh);
    parts.push({id: 'Drawer', kind: 'drawer', max: 1, door: 'DoorHinge', needDeg: 80, official: false, officialMm: null});
    spec.drawers.Drawer = {travel_mm: 400, parent_door: 'DoorHinge', minimum_door_open_deg: 80};
  }
  const calls = [], makeController = clone => {
    let door = 0, dead = false;
    return {
      setDoor(id, deg) {if (broken) throw Error('broken path'); door = deg; clone.getObjectByName(id).rotation.y = -deg * Math.PI / 180; calls.push(['door', deg]); return deg;},
      setDrawer(id, frac) {if (frac > 0 && door < 80) throw Error('parent closed'); clone.getObjectByName(id).position.z = frac * .4; calls.push(['drawer', frac, door]); return frac;},
      closeAll() {door = 0; clone.getObjectByName('DoorHinge').rotation.y = 0; if (drawer) clone.getObjectByName('Drawer').position.z = 0;},
      update() {}, dispose() {dead = true; calls.push(['dispose', dead]);}
    };
  };
  return {template: root, spec, parts, makeController, calls};
}
function obstacle(id, center, size = [.012, .04, .012]) {
  return {id, box: new THREE.Box3().setFromCenterAndSize(new THREE.Vector3(...center), new THREE.Vector3(...size))};
}
function at(deg, worldMatrix = new THREE.Matrix4()) {
  return new THREE.Vector3(.62, .5, .14).applyAxisAngle(new THREE.Vector3(0, 1, 0), -deg * Math.PI / 180).applyMatrix4(worldMatrix).toArray();
}

test('actual handle trajectory detects intermediate collision above the old 90-degree model', async () => {
  const f = fixture(), r = await inspect({...f, obstacles: [obstacle('side-panel', at(112))]});
  const door = r.parts.find(p => p.id === 'DoorHinge');
  assert.ok(door.first_collision && door.first_collision.at > 90 && door.first_collision.at < 130);
  assert.equal(door.first_collision.obstacle, 'side-panel');
  assert.equal(door.first_collision.mesh, 'Handle');
  assert.ok(door.preview_limit.value < 135);
  assert.equal(r.approximate, true); assert.equal(r.physical_unverified, true);
  assert.equal(r.path_verified, false); assert.equal(r.status, 'needs_verification');
});

test('intermediate handle collision is found even when closed and fully open are clear', async () => {
  const r = await inspect({...fixture(), obstacles: [obstacle('narrow', at(55))]});
  const p = r.parts[0];
  assert.ok(p.first_collision.at > 20 && p.first_collision.at < 90);
  assert.equal(p.first_collision.mesh, 'Handle');
});

test('fixed rail or frame is not swept as though it were a moving door', async () => {
  const r = await inspect({...fixture(), obstacles: [obstacle('on-fixed-frame', [-1, .5, 0], [.1, .1, .1])]});
  assert.equal(r.candidate_count, 0);
  assert.equal(r.parts[0].preview_limit.value, 135);
});

test('inspection uses a clone and preserves the displayed open state and material', async () => {
  const f = fixture();
  f.template.getObjectByName('DoorHinge').rotation.y = -.4;
  const before = f.template.toJSON(), original = f.template.getObjectByName('Leaf').material;
  await inspect({...f, obstacles: [obstacle('test', at(55))]});
  assert.deepEqual(f.template.toJSON(), before);
  assert.equal(f.template.getObjectByName('Leaf').material, original);
  assert.equal(f.calls.filter(c => c[0] === 'dispose').length, 1);
});

test('world rotation and raised installation height apply to all moving nodes', async () => {
  const worldMatrix = new THREE.Matrix4().compose(new THREE.Vector3(3, 1.2, -2), new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), .7), new THREE.Vector3(1, 1, 1));
  const r = await inspect({...fixture(), worldMatrix, obstacles: [obstacle('world', at(55, worldMatrix))]});
  assert.ok(r.parts[0].first_collision);
  assert.equal(r.parts[0].first_collision.obstacle, 'world');
});

test('low obstacles do not block a raised handle', async () => {
  const worldMatrix = new THREE.Matrix4().makeTranslation(0, 1.2, 0);
  const r = await inspect({...fixture(), worldMatrix, obstacles: [obstacle('low', at(55))]});
  assert.equal(r.candidate_count, 0);
});

test('drawers follow their actual translation and open the required parent first', async () => {
  const f = fixture({drawer: true});
  const r = await inspect({...f, partIds: ['Drawer'], obstacles: [obstacle('drawer-stop', [0, .3, .42], [.1, .1, .03])]});
  const drawer = r.parts.find(p => p.id === 'Drawer');
  assert.ok(drawer.first_collision);
  assert.equal(drawer.preview_limit.unit, 'fraction');
  assert.ok(drawer.preview_limit.value < 1 && drawer.preview_limit.value > 0);
  assert.ok(f.calls.filter(c => c[0] === 'drawer' && c[1] > 0).every(c => c[2] >= 80));
});

test('each obstacle mesh is used without filling a cabinet empty interior', async () => {
  const cabinet = new THREE.Group();
  const side = new THREE.Mesh(new THREE.BoxGeometry(.05, 1, .5), new THREE.MeshBasicMaterial());
  side.position.set(3, .5, 0); side.name = 'far-side'; cabinet.add(side);
  const r = await inspect({...fixture(), obstacles: [{id: 'cabinet', root: cabinet}]});
  assert.equal(r.candidate_count, 0);
});

test('missing or invalid rig data stays unconfirmed', async () => {
  const f = fixture(); f.parts[0].id = 'MissingDoor';
  const r = await inspect({...f, obstacles: []});
  assert.equal(r.physical_unverified, true);
  assert.equal(r.parts[0].complete, false);
  assert.equal(r.parts[0].preview_limit.value, null);
});

test('unverified model maximum never becomes an official installation limit', async () => {
  const r = await inspect({...fixture(), obstacles: []});
  assert.equal(r.parts[0].official_max_deg, null);
  assert.equal(r.parts[0].preview_limit.value, 135);
  assert.equal(r.physical_installation, 'needs_verification');
});

test('sampling budget exhaustion is not reported as clear', async () => {
  const r = await inspect({...fixture(), obstacles: [], maxSamples: 2});
  assert.equal(r.parts[0].complete, false);
  assert.equal(r.parts[0].reason, 'sampling_budget_exceeded');
  assert.equal(r.physical_unverified, true);
});

test('controller failures are isolated and leave source scene intact', async () => {
  const f = fixture({broken: true}), before = f.template.toJSON();
  const r = await inspect({...f, obstacles: []});
  assert.equal(r.parts[0].complete, false);
  assert.deepEqual(f.template.toJSON(), before);
  assert.equal(f.calls.filter(c => c[0] === 'dispose').length, 1);
});

test('viewer exposes the same cloned-rig inspection entry point', () => {
  const source = fs.readFileSync(new URL('js/viewer.js', WEB), 'utf8');
  assert.match(source, /inspectRigSweep\(id[,)]/);
  assert.match(source, /from "\.\/rigs\/sweep\.js"/);
});

const assetDir = process.env.RIG_SWEEP_MODEL_ROOT;
const readAsset = relative => assetDir ? fs.readFileSync(`${assetDir}/${relative}`) : fs.readFileSync(new URL(`models/products/${relative}`, WEB));
async function actual(sku) {
  const {MeshoptDecoder} = await import(new URL('vendor/meshopt/meshopt_decoder.module.js', WEB));
  const {GLTFLoader} = await import(await moduleUrl(new URL('vendor/three/addons/loaders/GLTFLoader.js', WEB)));
  const {RIG_MAKERS} = await import(await moduleUrl(new URL('js/rigs/handoff.js', WEB)));
  const {rigParts} = await import(await moduleUrl(new URL('js/rigs/parts.js', WEB)));
  const index = JSON.parse(readAsset('index.json').toString('utf8')).models;
  const spec = JSON.parse(readAsset(`rigs/${sku}.json`).toString('utf8'));
  const raw = readAsset(index[sku].file), jsonLength = raw.readUInt32LE(12);
  const json = JSON.parse(raw.subarray(20, 20 + jsonLength).toString('utf8'));
  // 실제 형상·계층·리그·BIN을 보존하고 Node에서 사용할 수 없는 이미지 디코딩만 생략한다.
  json.materials = (json.materials || []).map(m => ({name: m.name})); delete json.images; delete json.textures;
  const text = Buffer.from(JSON.stringify(json)), padded = Buffer.alloc(Math.ceil(text.length / 4) * 4, 0x20); text.copy(padded);
  const header = Buffer.from(raw.subarray(0, 12)), chunk = Buffer.alloc(8), binary = raw.subarray(20 + jsonLength);
  header.writeUInt32LE(20 + padded.length + binary.length, 8); chunk.writeUInt32LE(padded.length); chunk.writeUInt32LE(0x4e4f534a, 4);
  const bytes = Buffer.concat([header, chunk, padded, binary]);
  const loaded = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).parseAsync(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), '');
  loaded.scene.userData.sku = spec.sku;
  return {template: loaded.scene, spec: {...spec, clips: loaded.animations}, parts: rigParts(spec), makeController: RIG_MAKERS[sku]};
}

for (const sku of ['B053S14', 'S836MEE022', 'K135LW123', 'DEE6BGE', 'MLJ32ERS', 'F24WDLPR'])
  test(`actual ${sku}: every declared door/drawer maps to moving GLB meshes and keeps the original state`, async () => {
    const f = await actual(sku), before = f.template.toJSON();
    const r = await inspect({...f, obstacles: [], maxSamples: 16385});
    assert.ok(f.parts.length > 0);
    assert.equal(r.parts.length, f.parts.length);
    for (const p of r.parts) {
      assert.equal(p.complete, true, `${sku}/${p.id}: ${p.reason}`);
      assert.ok(p.mesh_count > 0, `${sku}/${p.id}`);
      assert.equal(p.preview_limit.value, p.max);
    }
    assert.deepEqual(f.template.toJSON(), before);
    assert.equal(r.physical_unverified, true);
  });

for (const sku of ['B053S14', 'S836MEE022'])
  test(`actual ${sku}: an obstacle on an actual halfway handle path is detected`, async () => {
    const f = await actual(sku), part = f.parts.find(p => p.kind === 'door');
    const oracle = f.template.clone(true), controller = f.makeController(oracle, f.spec);
    controller.setDoor(part.id, part.max / 2, {animate: false}); oracle.updateMatrixWorld(true);
    const pivot = oracle.getObjectByName(part.id); let handle;
    pivot.traverse(o => {if (!handle && o.isMesh && /handle|grip/i.test(o.name + " " + o.material?.name)) handle = o;});
    assert.ok(handle, `${sku}: actual handle under ${part.id}`);
    const center = new THREE.Box3().setFromObject(handle).getCenter(new THREE.Vector3());
    controller.dispose();
    const r = await inspect({...f, partIds: [part.id], obstacles: [obstacle('actual-handle-stop', center.toArray(), [.002, .002, .002])]});
    assert.ok(r.parts[0].first_collision, `${sku}: actual node sweep ${JSON.stringify(r.parts)}`);
    assert.ok(r.parts[0].preview_limit.value < part.max);
  });

test('cleanup errors stay isolated from the editor', async () => {
  const f = fixture(), make = f.makeController;
  f.makeController = root => ({...make(root), dispose() {throw Error('cleanup failed');}});
  const r = await inspect({...f, obstacles: []});
  assert.equal(r.physical_unverified, true);
  assert.equal(r.reason, 'cleanup_failed');
});

test('non-finite obstacle boxes remain unconfirmed instead of reporting clear', async () => {
  const r = await inspect({...fixture(), obstacles: [obstacle('invalid', [NaN, 0, 0])]});
  assert.equal(r.reason, 'invalid_obstacle');
  assert.ok(r.parts.every(p => p.complete === false));
});

for (const kind of ['drawers-mm', 'drawers-m', 'nodes-mm', 'tray-m'])
  test(`modeled drawer travel is reported separately in mm (${kind})`, async () => {
    const f = fixture({drawer: true});
    if (kind === 'drawers-m') f.spec.drawers.Drawer = {travel_m: .4};
    if (kind === 'nodes-mm') {f.spec.drawers = {}; f.spec.nodes = {Drawer: {kind: 'translation', travel_mm: 400}};}
    if (kind === 'tray-m') {f.spec.drawers = {}; f.spec.tray = {node: 'Drawer', travel_m: .4};}
    const r = await inspect({...f, partIds: ['Drawer'], obstacles: [obstacle('stop', [0, .3, .42], [.1, .1, .03])]});
    const drawer = r.parts[0];
    assert.equal(drawer.preview_travel_mm, 400);
    assert.equal(drawer.preview_limit_mm, drawer.preview_limit.value * 400);
    assert.equal(drawer.official_travel_mm, null);
    assert.equal(r.physical_unverified, true);
  });

test('missing modeled drawer travel stays null instead of inventing a distance', async () => {
  const f = fixture({drawer: true}); f.spec.drawers.Drawer = {};
  const r = await inspect({...f, partIds: ['Drawer'], obstacles: []});
  assert.equal(r.parts[0].preview_travel_mm, null);
  assert.equal(r.parts[0].preview_limit_mm, null);
  assert.equal(r.parts[0].official_travel_mm, null);
});

async function stateKey(rigs, openings, obstacleRoots) {
  const {rigSweepStateKey} = await import(await moduleUrl(new URL('js/rigs/sweep.js', WEB)));
  return rigSweepStateKey(rigs, openings, obstacleRoots);
}
test('sweep cache key follows actual controller state rather than a changed target', async () => {
  let current = 0, goal = 0;
  const rigs = new Map([['one', {c: {snapshot: () => ({door_deg: current})}, d: {state: () => ({door: goal})}}]]);
  const before = await stateKey(rigs);
  goal = 90; assert.equal(await stateKey(rigs), before);
  current = 30; assert.notEqual(await stateKey(rigs), before);
});

test('sweep cache key includes actual door-layer movement and visibility', async () => {
  const openings = new THREE.Group(), leaf = new THREE.Group(); leaf.name = 'Leaf'; openings.add(leaf);
  const before = await stateKey(new Map(), openings);
  leaf.rotation.y = .3; assert.notEqual(await stateKey(new Map(), openings), before);
  const rotated = await stateKey(new Map(), openings);
  leaf.visible = false; assert.notEqual(await stateKey(new Map(), openings), rotated);
});

test('cache key is stable across rig-map insertion order', async () => {
  const a = {c: {snapshot: () => ({doors: {left: 20, right: 0}})}}, b = {c: {snapshot: () => ({door_deg: 40})}};
  assert.equal(await stateKey(new Map([['a', a], ['b', b]])), await stateKey(new Map([['b', b], ['a', a]])));
});

test('missing snapshots use real node transforms and snapshot failures disable caching', async () => {
  const root = new THREE.Group(), rigs = new Map([['one', {c: {}, root}]]), before = await stateKey(rigs);
  root.position.x = .2; assert.notEqual(await stateKey(rigs), before);
  rigs.get('one').c.snapshot = () => {throw Error('unavailable');};
  assert.equal(await stateKey(rigs), null);
});


test('late non-rig model geometry invalidates the previously clear sweep cache', async () => {
  const f = fixture(), productRoot = new THREE.Group(), other = new THREE.Group();
  productRoot.add(other);
  const placeholder = new THREE.Mesh(new THREE.BoxGeometry(.1, .1, .1), new THREE.MeshBasicMaterial());
  placeholder.position.set(3, .5, 3); other.add(placeholder);
  const rigs = new Map([['A', {c: {snapshot: () => ({door_deg: 0})}}]]), cache = new Map();
  const savedPlacement = Object.freeze({placement_id: 'B', center_xz: [3, 3], size_m: [.6, .8, .6]});
  let checks = 0;
  async function cachedCheck() {
    const key = await stateKey(rigs, null, productRoot);
    if (!cache.has(key)) {checks++; cache.set(key, await inspect({...f, obstacles: [{id: savedPlacement.placement_id, root: other}]}));}
    return cache.get(key);
  }
  assert.equal((await cachedCheck()).candidate_count, 0);
  await cachedCheck(); assert.equal(checks, 1);
  // 일반 가구의 실제 GLB 자식만 늦게 붙는다. 저장 위치·모델번호·리그 A의 snapshot은 그대로다.
  const actual = new THREE.Mesh(new THREE.BoxGeometry(.01, .04, .01), new THREE.MeshBasicMaterial());
  actual.name = 'ChairArmActual'; actual.position.set(...at(55)); other.add(actual);
  const result = await cachedCheck();
  assert.equal(checks, 2, 'the new obstacle geometry must trigger a new sweep');
  assert.ok(result.candidate_count > 0);
  assert.equal(result.parts[0].first_collision.obstacle, 'B');
  await cachedCheck(); assert.equal(checks, 2);
});

test('viewer includes current non-rig product geometry in its cache key', async () => {
  const {rigSweepStateKey} = await import(await moduleUrl(new URL('js/rigs/sweep.js', WEB)));
  const source = fs.readFileSync(new URL('js/viewer.js', WEB), 'utf8');
  const line = source.match(/    rigSweepStateKey\(\) \{[^\n]+/)[0].trim().replace(/,$/, '');
  const products = new THREE.Group(), model = new THREE.Group(), openingDoors = {group: new THREE.Group()};
  const api = vm.runInNewContext(`({${line}})`, {rigs: new Map(), products, model, openingDoors, actualRigSweepStateKey: rigSweepStateKey});
  const before = api.rigSweepStateKey();
  products.add(new THREE.Mesh(new THREE.BoxGeometry(.2, .3, .4), new THREE.MeshBasicMaterial()));
  assert.notEqual(api.rigSweepStateKey(), before, 'the real viewer method must expose late-loaded geometry changes');
  const loaded = api.rigSweepStateKey();
  products.children[0].material.color.set('#ff0000');
  assert.equal(api.rigSweepStateKey(), loaded, 'material-only changes do not need another physical sweep');
});

// 걸어 보기에서 철망 래크 누르기: 외곽 상자는 제품 기준으로 재야 비스듬히 놓아도 닫힌 몸통 밖으로 나오지 않는다
test('비스듬히 놓은 제품도 닫힌 옆판을 누르면 서랍이 아니고, 열린 앞에서 누르면 래크다', async () => {
  const {drawerAt} = await import(await moduleUrl(new URL('js/rigs/sweep.js', WEB)));
  for (const yaw of [0, Math.PI / 4, 2]) {
    const root = new THREE.Group(), body = new THREE.Mesh(new THREE.BoxGeometry(.6, .8, .6)), rack = new THREE.Group();
    rack.name = 'Rack_lower'; rack.add(new THREE.Mesh(new THREE.BoxGeometry(.5, .2, .5)));
    root.add(body, rack); root.position.set(3, 0, -2); root.rotation.y = yaw; root.updateMatrixWorld(true);
    const cast = (from, to) => { const a = new THREE.Vector3(...from).applyMatrix4(root.matrixWorld), b = new THREE.Vector3(...to).applyMatrix4(root.matrixWorld); return new THREE.Ray(a, b.sub(a).normalize()); };
    const parts = [{ id: 'DoorHinge', kind: 'door' }, { id: 'Rack_lower', kind: 'drawer' }];
    for (const z of [-.28, 0, .28]) assert.equal(drawerAt(root, parts, cast([2, 0, z], [.3, 0, z]), 1.7), null, `${yaw} 옆판 ${z}`);
    assert.equal(drawerAt(root, parts, cast([0, .05, 2], [0, 0, -.3]), 2.3), 'Rack_lower', `${yaw} 안쪽 벽 앞의 래크`);
    assert.equal(drawerAt(root, parts, cast([0, .35, 2], [0, .35, -.3]), 2.3), null, `${yaw} 래크 위 빈 곳`);
  }
});
