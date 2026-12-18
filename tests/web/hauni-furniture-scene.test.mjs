import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';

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

test('scan previews translate only the moved object in 2D from the saved posed room', () => {
  const base = {table:{center_xz:[2,3],yaw_rad:1},other:{center_xz:[0,1],yaw_rad:2}};
  const poses = {...base,table:{center_xz:[5,1],yaw_rad:1}};
  const room = {objects:[{object_id:'table',position:[2,.5,3]}, {object_id:'other',position:[0,.7,1]}]};
  const preview = vm.runInNewContext(extract(remodel,'reviewObjectScene')+';reviewObjectScene');
  const result = preview(room,poses,base);
  assert.deepEqual(plain(result.offsets),{table:[3,-2]});
  assert.deepEqual(plain(result.room.objects[0].position),[5,.5,1]);
  assert.equal(result.room.objects[1],room.objects[1]);
  assert.deepEqual(room.objects[0].position,[2,.5,3]);
  assert.equal(preview(room,base,base).room,room);
});

test('3D preview movement restores original nodes and also applies to a late furniture mesh', () => {
  const nodeAt = (x,y,z) => ({position:{x,y,z,clone(){return {...this};},copy(old){Object.assign(this,old);}}});
  const nodes = [nodeAt(2,.3,3)], objectOffsetOrigins = new Map();
  const sync = vm.runInNewContext(extract(viewer,'restoreObjectOffsets')+'\n'+extract(viewer,'syncObjectOffsets')+';({syncObjectOffsets,restoreObjectOffsets})', {
    objectOffsetOrigins, objectOffsets:{table:[3,-2]}, heldNodes:item=>item.id==='table'?nodes:[],
  });
  sync.syncObjectOffsets();
  assert.deepEqual([nodes[0].position.x,nodes[0].position.y,nodes[0].position.z],[5,.3,1]);
  sync.restoreObjectOffsets();
  assert.deepEqual([nodes[0].position.x,nodes[0].position.z],[2,3]);
  nodes.push(nodeAt(2,.1,3));
  sync.syncObjectOffsets();
  sync.syncObjectOffsets();
  assert.deepEqual(nodes.map(n=>[n.position.x,n.position.z]),[[5,1],[5,1]]);
});