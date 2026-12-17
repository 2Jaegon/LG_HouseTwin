import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';
import {WEB, moduleUrl, readProductJson, loadProductGeometry, disposeProductGeometry} from './helpers/product-gltf.mjs';

const {RIG_MAKERS} = await import(await moduleUrl(new URL('js/rigs/handoff.js', WEB)));
const {rigParts, driveRig} = await import(await moduleUrl(new URL('js/rigs/parts.js', WEB)));
const {inspectRigSweep} = await import(await moduleUrl(new URL('js/rigs/sweep.js', WEB)));
const index = readProductJson('index.json').models;
const handoff = readProductJson('handoff.json').models;
const byFile = new Map();
for (const [sku, entry] of Object.entries(index)) {
  if (!byFile.has(entry.file)) byFile.set(entry.file, []);
  byFile.get(entry.file).push([sku, entry]);
}

function nodePose(root, ids) {
  return Object.fromEntries(ids.map(id => {
    const node = root.getObjectByName(id);
    assert.ok(node, `missing actual GLB node ${id}`);
    return [id, {position: node.position.toArray(), quaternion: node.quaternion.clone().normalize().toArray()}];
  }));
}

function assertSamePose(actual, expected, label) {
  for (const [id, pose] of Object.entries(expected)) {
    const got = actual[id];
    const distance = new THREE.Vector3(...pose.position).distanceTo(new THREE.Vector3(...got.position));
    const angle = new THREE.Quaternion(...pose.quaternion).angleTo(new THREE.Quaternion(...got.quaternion));
    assert.ok(distance < 1e-6 && angle < 1e-6, `${label}/${id}: displacement ${distance} m, angle ${angle} rad`);
  }
}

// Process one GLB at a time: the full suite must not retain hundreds of decoded meshes in memory.
test('every indexed appliance loads with its own envelope, variants and declared moving parts', async t => {
  let models = 0, rigs = 0, movingParts = 0;
  for (const [file, entries] of byFile) {
    const loaded = await loadProductGeometry(file);
    try {
      loaded.scene.updateMatrixWorld(true);
      const bounds = new THREE.Box3().setFromObject(loaded.scene);
      assert.ok(!bounds.isEmpty(), `${file}: empty model`);
      const size = bounds.getSize(new THREE.Vector3()).multiplyScalar(1000);
      const variants = (loaded.parser.json.extensions?.KHR_materials_variants?.variants || []).map(row => row.name);
      for (const [sku, entry] of entries) {
        models++;
        for (const [axis, value] of [['w', size.x], ['h', size.y], ['d', size.z]])
          assert.ok(Math.abs(value - entry.bbox_mm[axis]) <= 1, `${sku}/${axis}: ${value} != ${entry.bbox_mm[axis]}`);
        assert.ok(Math.abs(bounds.min.y * 1000 - handoff[sku].y0_mm) <= 1, `${sku}: wrong installation datum`);
        if (entry.variant) assert.ok(variants.includes(entry.variant), `${sku}: requested color variant is absent`);
        if (!entry.rig) continue; // A static GLB is not evidence of a physical hinge or an opening angle.
        rigs++;
        const spec = {...readProductJson(entry.rig), clips: loaded.animations};
        const parts = rigParts(spec), ids = parts.map(part => part.id);
        assert.ok(parts.length, `${sku}: empty rig`);
        assert.equal(typeof RIG_MAKERS[sku], 'function', `${sku}: missing controller`);
        const before = nodePose(loaded.scene, ids);
        const report = inspectRigSweep({template: loaded.scene, spec, makeController: RIG_MAKERS[sku],
          parts, obstacles: [], maxSamples: 16385});
        assert.equal(report.parts.length, parts.length);
        assertSamePose(nodePose(loaded.scene, ids), before, `${sku}: inspection mutated source`);
        assert.equal(report.physical_unverified, true);
        assert.equal(report.path_verified, false);
        for (const part of report.parts) {
          movingParts++;
          assert.equal(part.complete, true, `${sku}/${part.id}: ${part.reason || report.reason}`);
          assert.ok(part.mesh_count > 0, `${sku}/${part.id}: no moving meshes`);
          assert.equal(part.preview_limit.value, part.max);
        }

        const animated = loaded.scene.clone(true), immediate = loaded.scene.clone(true);
        const actualController = RIG_MAKERS[sku](animated, spec), expectedController = RIG_MAKERS[sku](immediate, spec);
        try {
          const actual = driveRig(actualController, parts), expected = driveRig(expectedController, parts);
          for (const open of [true, false]) {
            actual.setAll(open, {animate: true});
            expected.setAll(open, {animate: false});
            for (let frame = 0; frame < 200; frame++) { actual.update(.05); expected.update(.05); }
            assertSamePose(nodePose(animated, ids), nodePose(immediate, ids), `${sku}: all ${open ? 'open' : 'closed'}`);
          }
          assertSamePose(nodePose(loaded.scene, ids), before, `${sku}: controls mutated template`);
        } finally {
          actualController.dispose();
          expectedController.dispose();
        }
      }
    } finally {
      disposeProductGeometry(loaded.scene);
    }
  }
  assert.equal(models, Object.keys(index).length);
  assert.equal(rigs, Object.values(index).filter(entry => entry.rig).length);
  t.diagnostic(`${models} SKUs / ${byFile.size} GLBs / ${rigs} rigs / ${movingParts} moving parts checked`);
  t.diagnostic('Geometry and synchronized control checks only; texture decoding, independent-phase collisions and physical installation are not certified.');
});
