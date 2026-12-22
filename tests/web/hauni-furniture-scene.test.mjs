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

test('3D review hides placed and scanned furniture without outlines or saved scene changes', () => {
  const table = {placement_id:'table',center_xz:[2,3],yaw_rad:0,base_m:0,size_m:[1,.75,.8]};
  const chair = {object_id:'chair',position:[3,.45,3],yaw_rad:0,bbox_m:{w:.5,h:.9,d:.5}};
  const state = {placements:[table],hidden_objects:['already-hidden']};
  let outlines, rendered;
  const status = {};
  const update = vm.runInNewContext(`let reviewFurnitureIds = null;\n${extract(remodel,'syncOutlines')}\n${extract(remodel,'markReviewFurniture')}\n${extract(remodel,'furnitureReviewScene')};\nconst draw = () => { syncOutlines(); render(furnitureReviewScene(project.scene_state)); }; markReviewFurniture`, {
    document:{getElementById:()=>status}, viewer:{setOutlines: value=>{ outlines=value; }}, project:{scene_state:state},
    render:value=>{rendered=value;}, syncUndo(){},
    multi:new Set(), selTemp:()=>null, boxRun:null, groupOf:()=>null, selPl:null,
  });
  update(['table',chair.object_id],true);
  assert.deepEqual(plain(outlines),[]);
  assert.deepEqual(plain(rendered.placements),[]);
  assert.ok(rendered.hidden_objects.includes(chair.object_id));
  assert.equal(status.hidden,false);
  assert.match(status.textContent,/가구 2개 치웠어요/);
  update(['table'],true);
  assert.deepEqual(plain(rendered.hidden_objects.filter(id=>id!=='table')),['already-hidden']);
  update(null);
  assert.equal(status.hidden,true);
  assert.equal(rendered,state);
  assert.deepEqual(state,{placements:[table],hidden_objects:['already-hidden']});
});

test('3D review clicks consume the hit before any area switching or editing', () => {
  const aim=remodel.indexOf('if (aimPick)');
  const review=remodel.indexOf('runEd?.furnitureReviewActive?.()',aim);
  const route=remodel.indexOf('runEd.pickZoneAt?.(point)',aim);
  assert.ok(aim < review && review < route);
  assert.match(remodel.slice(review,route), /"object"[^\n]+"placement"[^\n]+pickReviewFurniture/);
});

test('kitchen review can select built-ins but leaves walls and attached appliances in place', () => {
  const upper = {object_id:"upper",category:"cabinet",plan_builtin:{},position:[1,1.8,1],bbox_m:{h:.5}};
  const joined = {object_id:"joined",category:"storage",position:[2,1.3,1],bbox_m:{h:.5}};
  const absent = {object_id:"outside",category:"cabinet",plan_builtin:{},position:[4,1.8,1],bbox_m:{h:.5}};
  const wall = {object_id:"structure",category:"wall",position:[2,1,1],bbox_m:{h:2}};
  const builtIn = {placement_id:"cab",sku:"decor:cab_base",size_m:[1,.9,.6],cab:{}};
  const sink = {placement_id:"sink",sku:"decor:sink",size_m:[1,.9,.7]};
  const host = {placement_id:"fridge-host",sku:"decor:cab_fridge",size_m:[1,2,.7],cab:{}};
  const fridge = {placement_id:"fridge",sku:"fridge",size_m:[.9,1.9,.7],in_cab:"fridge-host"};
  const room = {objects:[upper,joined,absent,wall],joined_groups:[{object_ids:["joined"]}]};
  const scene = {placements:[builtIn,sink,host,fridge],hidden_objects:[]};
  const reviewable = vm.runInNewContext(extract(remodel,"reviewableFurniture")+"\nreviewableFurniture",{
    room,realState:null,project:{scene_state:scene},
    fitsFloor:([body])=>body.id!=="outside",
    bodyOf:({o})=>({id:o.object_id}),colBody:p=>({id:p.placement_id}),
    objName:o=>o.object_id,nameOf:String,clearablePl:()=>false,decorOf:()=>null,
  });
  assert.deepEqual(plain(reviewable({polygon_m:[]}).map(x=>x.id)),["upper","joined","cab","sink"]);
});

test('choosing a built-in immediately hides the overlapping assembled countertop in review', () => {
  const cab = id=>({placement_id:id,cab:{asm:{counter:true}}});
  const run = {cabinets:[{placement_id:"take",tier:"base"},{placement_id:"keep",tier:"base"}],
    finishes:{countertops:[{box:{}}]}};
  const original = {placements:[cab("take"),cab("keep")],kitchen_assembly:{runs:[run]},hidden_objects:[]};
  const scene = vm.runInNewContext(extract(remodel,"furnitureReviewScene")+"\nfurnitureReviewScene",{
    reviewFurnitureIds:["take"],
  })(original);
  assert.deepEqual(plain(scene.placements.map(x=>x.placement_id)),["keep"]);
  assert.equal(scene.placements[0].cab.asm,undefined);
  assert.equal(scene.kitchen_assembly.runs.length,0);
  assert.equal(original.kitchen_assembly.runs[0],run);
  assert.equal(original.placements[1].cab.asm.counter,true);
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
