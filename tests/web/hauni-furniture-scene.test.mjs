import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
import {Object3D, Quaternion, Vector3} from '../../apps/web/vendor/three/three.module.min.js';
import {previewObjectPoses} from '../../apps/web/js/areadesign.js';

const read = file => readFile(new URL('../../apps/web/js/'+file, import.meta.url), 'utf8');
const remodel = await read('remodel.js');
const viewer = await read('viewer.js');
const extract = (source, name) => {
  const start = source.indexOf('  const '+name+' =');
  assert.ok(start >= 0, 'missing '+name);
  return source.slice(start, source.indexOf('\n  };',start)+5);
};
const plain = value => JSON.parse(JSON.stringify(value));

test('temporary furniture selection filters rendering without changing the saved scene', () => {
  const state = {placements:[{placement_id:'table'},{placement_id:'fridge'}], hidden_objects:['old']};
  const overlay = vm.runInNewContext(extract(remodel,'reviewRenderState')+';reviewRenderState');
  assert.deepEqual(plain(overlay(state,['table','chair','old'])), {
    placements:[{placement_id:'fridge'}], hidden_objects:['old','table','chair'],
  });
  assert.equal(state.placements.length,2);
  assert.deepEqual(state.hidden_objects,['old']);
  assert.equal(overlay(state,[]),state);
});

test('3D review clicks consume the hit before any area switching or editing', () => {
  const aim=remodel.indexOf('if (aimPick)');
  const review=remodel.indexOf('runEd?.furnitureReviewActive?.()',aim);
  const route=remodel.indexOf('runEd.pickZoneAt?.(point)',aim);
  assert.ok(aim < review && review < route);
  assert.match(remodel.slice(review,route), /"object"[^\n]+"placement"[^\n]+pickReviewFurniture/);
});

test('scan previews transform only the moved object from the saved posed room', () => {
  const base = {table:{center_xz:[2,3],yaw_rad:1},other:{center_xz:[0,1],yaw_rad:2}};
  const poses = {...base,table:{center_xz:[5,1],yaw_rad:2}};
  const room = {objects:[
    {object_id:'table',position:[2,.5,3],yaw_rad:1},
    {object_id:'other',position:[0,.7,1],yaw_rad:2},
  ]};
  const result = previewObjectPoses(room,poses,base);
  assert.deepEqual(result.offsets,{table:[3,-2,1]});
  assert.deepEqual(result.room.objects[0].position,[5,.5,1]);
  assert.equal(result.room.objects[0].yaw_rad,2);
  assert.equal(result.room.objects[1],room.objects[1]);
  assert.deepEqual(room.objects[0].position,[2,.5,3]);
  assert.equal(room.objects[0].yaw_rad,1);
  assert.equal(previewObjectPoses(room,base,base).room,room);
});

test('3D preview restores original poses and transforms a late furniture mesh once', () => {
  const nodeAt = (y) => {
    const node = new Object3D();
    node.position.set(2,y,3);
    node.rotation.y = -.2;
    return node;
  };
  const nodes = [nodeAt(.3)], objectOffsetOrigins = new Map();
  const objectOffsetUp = new Vector3(0,1,0);
  const initialOrientation = nodes[0].quaternion.clone();
  const nextOrientation = new Quaternion().setFromAxisAngle(objectOffsetUp,-.2-Math.PI/2);
  const sync = vm.runInNewContext(extract(viewer,'restoreObjectOffsets')+'\n'+extract(viewer,'syncObjectOffsets')+';({syncObjectOffsets,restoreObjectOffsets})', {
    objectOffsetOrigins, objectOffsetUp, objectOffsets:{table:[3,-2,Math.PI/2]},
    heldNodes:item=>item.id==='table'?nodes:[],
  });
  sync.syncObjectOffsets();
  assert.deepEqual(nodes[0].position.toArray(),[5,.3,1]);
  assert.ok(nodes[0].quaternion.angleTo(nextOrientation) < 1e-6);
  sync.restoreObjectOffsets();
  assert.deepEqual(nodes[0].position.toArray(),[2,.3,3]);
  assert.ok(nodes[0].quaternion.angleTo(initialOrientation) < 1e-6);
  nodes.push(nodeAt(.1));
  sync.syncObjectOffsets();
  sync.syncObjectOffsets();
  assert.deepEqual(nodes.map(n=>n.position.toArray()),[[5,.3,1],[5,.1,1]]);
  assert.ok(nodes.every(n=>n.quaternion.angleTo(nextOrientation) < 1e-6));
});
