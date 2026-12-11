import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';

const spec = JSON.parse(await readFile(new URL('../../data/curtains/double_wave.json', import.meta.url)));
const models = {models: [spec]};
const mod = () => import('../../apps/web/js/curtain3d.js');

// GLTFLoader가 만드는 모양: 노드 이름, 칸은 같은 재질을 같이 쓰고 모양 키 2칸
function fakeGlb() {
  const mats = {Rail_Metal: new THREE.MeshStandardMaterial({name: 'Rail_Metal'}),
    Inner_Sheer: new THREE.MeshStandardMaterial({name: 'Inner_Sheer', transparent: true, color: 0xf2ede2}),
    Outer_Fabric: new THREE.MeshStandardMaterial({name: 'Outer_Fabric', color: 0xe8dcc3})};
  const box = new THREE.BoxGeometry(.1, .1, .1);
  const scene = new THREE.Group(), set = new THREE.Group(); set.name = 'CurtainSet'; scene.add(set);
  const rail = new THREE.Group(); rail.name = 'Rail'; set.add(rail);
  for (const n of ['Rail_Body', 'Rail_Cap_L', 'Rail_Cap_R', ...Array.from({length: 8}, (_, i) => `Rail_Bracket_${String(i + 1).padStart(2, '0')}`)]) {
    const m = new THREE.Mesh(box, mats.Rail_Metal); m.name = n; rail.add(m);
  }
  for (const [key, L] of Object.entries(spec.layers)) for (const side of ['L', 'R']) {
    const host = new THREE.Group(); host.name = `${L.prefix}_${side}`; host.position.z = spec.rail[`${key}_z_mm`] / 1000; set.add(host);
    for (let i = 0; i < L.modules_max; i++) {
      const m = new THREE.Mesh(box, mats[L.material]); m.name = `${L.prefix}_${side}_M${String(i).padStart(2, '0')}`;
      m.morphTargetInfluences = [0, 0]; m.morphTargetDictionary = {stack: 0, drop: 1}; m.position.set(-1.4, 0, 0); host.add(m);
    }
  }
  return {scene};
}

const panel = (sign, count, layer) => {  // 서버 solve와 같은 모양 (레일 2,800 mm, 확장 400 mm)
  const stack = count * spec.layers[layer].pitch_stack_mm, fixed = sign * 1385;
  return {count, fixed_mm: fixed, lead_closed_mm: -sign * 10, lead_open_mm: fixed - sign * stack, stack_mm: stack};
};
const record = (id, extra = {}) => ({
  curtain_id: id, model: 'double_wave', target: {kind: 'opening', id: 'o-' + id}, mount: 'ceiling',
  inner_open: 0, outer_open: 0, outer_color: 'cream', geometry_state: 'ok',
  rail: {y_mm: 2600, length_mm: 2800, extend_left_mm: 400, extend_right_mm: 400, origin_xz: [3, 0.1], normal_xz: [0, 1],
    inner_z_mm: spec.rail.inner_z_mm, outer_z_mm: spec.rail.outer_z_mm, brackets: [], mount: 'ceiling'},
  panels: {inner: {L: panel(-1, 14, 'inner'), R: panel(1, 14, 'inner')}, outer: {L: panel(-1, 12, 'outer'), R: panel(1, 12, 'outer')}},
  drop_mm: 2560, ...extra});

test('closed panel spans fixed to lead and open leaves bundle', async () => {
  const {panelPose} = await mod();
  const L = spec.layers.outer, n = Math.round(1375 / L.pitch_closed_mm), P = panel(-1, n, 'outer');  // 서버 _count와 같은 칸 수
  const closed = panelPose(P, L, 0);
  assert.equal(closed.modules.length, n);
  assert.ok(Math.abs(closed.modules[n - 1].x_mm - P.fixed_mm) < 1e-9);
  assert.ok(Math.abs(closed.modules[0].x_mm + closed.pitch_mm - P.lead_closed_mm) < 1e-9);
  assert.ok(closed.weight < 0.05 && closed.weight > -0.25);
  const open = panelPose(P, L, 1);
  assert.ok(Math.abs(open.pitch_mm - L.pitch_stack_mm) < 1e-9 && open.weight === 1);
  assert.ok(Math.abs(open.modules[0].x_mm + open.pitch_mm - open.modules[n - 1].x_mm - n * L.pitch_stack_mm) < 1e-9);
  const R = panelPose(panel(1, n, 'outer'), L, 1);
  assert.ok(Math.abs(R.modules[n - 1].x_mm + R.pitch_mm - 1385) < 1e-9 && Math.abs(R.modules[0].x_mm - (1385 - n * L.pitch_stack_mm)) < 1e-9);
});

test('modules only move along x and keep y/z, extra modules hidden, morph = [weight, drop]', async () => {
  const {applyCurtainPose} = await mod(), root = fakeGlb().scene, C = record('a');
  applyCurtainPose(root, spec, C, {inner: 0, outer: 0});
  const m = root.getObjectByName('Outer_L_M03'), y = m.position.y, z = m.position.z, x0 = m.position.x;
  assert.equal(m.parent.position.z, spec.rail.outer_z_mm / 1000);
  applyCurtainPose(root, spec, C, {inner: 0, outer: 1});
  assert.notEqual(m.position.x, x0); assert.equal(m.position.y, y); assert.equal(m.position.z, z);
  assert.equal(m.morphTargetInfluences[0], 1); assert.ok(Math.abs(m.morphTargetInfluences[1] - 0.3) < 1e-9);
  assert.equal(root.getObjectByName('Outer_L_M11').visible, true); assert.equal(root.getObjectByName('Outer_L_M12').visible, false);
  assert.equal(root.getObjectByName('Inner_R_M13').visible, true); assert.equal(root.getObjectByName('Inner_R_M14').visible, false);
  assert.ok(Math.abs(root.getObjectByName('CurtainSet').position.y - 0.3) < 1e-9);
  assert.ok(Math.abs(root.getObjectByName('Rail_Body').scale.x - 2.77) < 1e-9);
  assert.ok(Math.abs(root.getObjectByName('Rail_Cap_R').position.x - 1.3925) < 1e-9);
  assert.equal(root.getObjectByName('Rail_Bracket_01').visible, false);
  applyCurtainPose(root, spec, {...C, rail: {...C.rail, mount: 'wall_top', brackets: [-1300, 0, 1300]}}, {inner: 0, outer: 0});
  assert.equal(root.getObjectByName('Rail_Bracket_03').visible, true); assert.equal(root.getObjectByName('Rail_Bracket_04').visible, false);
  assert.equal(root.getObjectByName('Rail_Bracket_03').position.x, 1.3);
});

test('stepOpen continues from current value', async () => {
  const {stepOpen} = await mod();
  let v = stepOpen(0, 1, 600); assert.equal(v, 0.5);
  v = stepOpen(v, 0, 300); assert.ok(v > 0.2 && v < 0.5);
  assert.equal(stepOpen(0.9, 1, 1000), 1);
});

test('outer colour is per curtain and leaves the sheer alone', async () => {
  const {createCurtainLayer} = await mod(), scene = new THREE.Scene(), glb = fakeGlb();
  const layer = createCurtainLayer(scene, {loadModel: async () => glb});
  await layer.set([record('a'), record('b')], models);
  await layer.set([record('a', {outer_color: 'charcoal'}), record('b')], models);
  const mat = (id, name) => { let found; layer.group.getObjectByName('curtain:' + id).traverse(o => { if (o.isMesh && o.material.name === name) found = o.material; }); return found; };
  assert.equal('#' + mat('a', 'Outer_Fabric').color.getHexString(), '#4b4946');
  assert.equal('#' + mat('b', 'Outer_Fabric').color.getHexString(), '#e8dcc3');
  assert.equal(mat('a', 'Inner_Sheer').color.getHexString(), 'f2ede2');
  assert.notEqual(mat('a', 'Outer_Fabric'), mat('b', 'Outer_Fabric'));
  assert.equal(glb.scene.getObjectByName('Outer_L_M00').material.color.getHexString(), 'e8dcc3'); // 원본 그대로
  const w = layer.group.getObjectByName('curtain:a');
  assert.deepEqual(w.position.toArray(), [3, 0, 0.1]); assert.ok(Math.abs(w.rotation.y) < 1e-12);
  layer.dispose(); assert.equal(scene.children.length, 0);
});

test('relink and unknown-ceiling curtains are not drawn', async () => {
  const {createCurtainLayer} = await mod(), layer = createCurtainLayer(new THREE.Scene(), {loadModel: async () => fakeGlb()});
  await layer.set([record('a', {geometry_state: 'relink', rail: null, panels: null}), record('b', {geometry_state: 'need_ceiling', rail: null, panels: null})], models);
  assert.equal(layer.info('a').visible, false); assert.equal(layer.info('b').visible, false);
});

test('re-set with new target animates instead of jumping', async () => {
  const {createCurtainLayer} = await mod();
  let woke = 0;
  const layer = createCurtainLayer(new THREE.Scene(), {loadModel: async () => fakeGlb(), wake: () => woke++});
  await layer.set([record('a')], models);
  await layer.set([record('a', {inner_open: 1})], models);
  assert.equal(layer.info('a').inner, 0);
  layer.update(0.3); const mid = layer.info('a').inner; assert.ok(mid > 0.2 && mid < 0.3);
  layer.setOpen('a', {inner: 0}); layer.update(0.1); assert.ok(layer.info('a').inner < mid);
  layer.setOpen('a', {inner: 1}); for (let i = 0; i < 20; i++) layer.update(0.1);
  assert.equal(layer.info('a').inner, 1); assert.equal(layer.info('a').outer, 0); assert.ok(woke > 0);
});

test('picking returns the curtain id and skips hidden modules', async () => {
  const {createCurtainLayer} = await mod(), scene = new THREE.Scene();
  const layer = createCurtainLayer(scene, {loadModel: async () => fakeGlb()});
  await layer.set([record('a')], models); scene.updateMatrixWorld(true);
  const hit = new THREE.Raycaster(new THREE.Vector3(2.885, 0.3, 2), new THREE.Vector3(0, 0, -1));  // 가짜 칸은 0.1 m 상자, 세트 높이 +0.3 m
  assert.equal(layer.pick(hit), 'a');
  layer.group.visible = false; assert.equal(layer.pick(hit), null);
});

test('panelPose matches the shared fixture (same numbers as Python panel_pose)', async () => {
  const {panelPose} = await import('../../apps/web/js/curtain3d.js');
  const spec = JSON.parse(await readFile(new URL('../../data/curtains/double_wave.json', import.meta.url)));
  const fx = JSON.parse(await readFile(new URL('./fixtures/curtain_pose.json', import.meta.url)));
  const r3 = (v) => Math.round(v * 1000) / 1000;
  for (const c of fx.cases) {
    const p = panelPose(c.panel, spec.layers[c.layer], c.f);
    assert.equal(r3(p.pitch_mm), c.expect.pitch_mm, c.name);
    assert.equal(r3(p.weight), c.expect.weight, c.name);
    assert.deepEqual(p.modules.map((m) => r3(m.x_mm)), c.expect.modules_x_mm, c.name);
  }
});

test('node probe reports the real GLB node pose (editor QA and e2e read it)', async () => {
  const {createCurtainLayer} = await mod(), layer = createCurtainLayer(new THREE.Scene(), {loadModel: async () => fakeGlb()});
  await layer.set([record('a')], models);
  const shut = layer.node('a', 'Inner_L_M00'), outer = layer.node('a', 'Outer_L_M00');
  layer.setOpen('a', {inner: 1}); for (let i = 0; i < 20; i++) layer.update(0.1);
  const open = layer.node('a', 'Inner_L_M00');
  assert.ok(open.x < shut.x - 0.5, `${shut.x} -> ${open.x}`);  // 왼쪽 칸은 고정 끝(왼쪽)으로 모인다
  assert.ok(open.stack > shut.stack);
  assert.equal(open.y, shut.y); assert.equal(open.z, shut.z); assert.equal(open.visible, true);
  assert.deepEqual(layer.node('a', 'Outer_L_M00'), outer);  // 속만 열면 겉 노드는 그대로
  assert.equal(layer.node('a', 'Nope'), null); assert.equal(layer.node('zz', 'Inner_L_M00'), null);
});
