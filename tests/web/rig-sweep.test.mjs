import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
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
