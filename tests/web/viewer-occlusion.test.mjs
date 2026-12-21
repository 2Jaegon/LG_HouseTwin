import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';
import {coveredSkip,quietSkip} from '../../apps/web/js/framegate.js';
const shaders={busy:false,prepare:()=>Promise.resolve()},el={closest:()=>null}; // 셰이더 준비 끝, 만드는 중 화면에 안 가려짐

const source=await readFile(new URL('../../apps/web/js/viewer.js',import.meta.url),'utf8');
// 실제 viewer 메서드를 경계에서 분리한다. Node는 WebGL을 모사하지 않고 변경 신호·요청 순서만 검사한다.
function method(name,env){
  const start=source.indexOf(`    ${name}(`);assert.ok(start>=0,name+' method');
  const end=source.indexOf('\n    },',start);assert.ok(end>=0);
  return vm.runInNewContext('({'+source.slice(start,end+6)+'})',env)[name];
}
function constant(name,env){
  const start=source.indexOf(`  const ${name} =`);assert.ok(start>=0,name+' closure');
  const end=source.indexOf('\n  };',start);assert.ok(end>=0);
  return vm.runInNewContext(source.slice(start,end+5)+`;${name}`,env);
}
const placement={placement_id:'cab',sku:'test',center_xz:[0,0],size_m:[1,1,1],yaw_rad:0};
function placementsEnv(){
  const env={THREE,insideId:null,last:{list:[],selectedId:null},roomEnvDirty:false,warmSig:'',warmNeeded:false,templates:new Map(),products:new THREE.Group(),dragging:null,held:null,
    setCarve(){},openWalls(){},builtWallHoles:()=>[],builtGrow:()=>[0,0],wallLookKey:()=>'',modelKey:p=>p.sku,productBox:p=>{const g=new THREE.Group();g.userData.placementId=p.placement_id;return g;},clear:g=>g.clear(),renderer:{shadowMap:{needsUpdate:false}},occlusionDirty:false};
  env.invalidateOcclusion=()=>{env.renderer.shadowMap.needsUpdate=true;env.occlusionDirty=true;};
  env.placeBox=constant('placeBox',env);const box=env.productBox;env.productBox=p=>{const g=box(p);env.placeBox(g,p);return g;}; // 실제 productBox처럼 처음부터 그 자리에
  return env;
}
test('removing a placement removes geometry and dirties the shadow map before the next frame',()=>{
  const env=placementsEnv(),set=method('setPlacements',env);set([placement],null);env.renderer.shadowMap.needsUpdate=false;env.occlusionDirty=false;
  set([],null);assert.equal(env.products.children.length,0);assert.equal(env.renderer.shadowMap.needsUpdate,true);assert.equal(env.occlusionDirty,true);
});
test('unchanged placements do not force another shadow/GTAO refresh',()=>{
  const env=placementsEnv(),set=method('setPlacements',env);set([placement],null);env.renderer.shadowMap.needsUpdate=false;env.occlusionDirty=false;
  set([placement],null);assert.equal(env.products.children.length,1);assert.equal(env.renderer.shadowMap.needsUpdate,false);assert.equal(env.occlusionDirty,false);
});
test('moving or turning a placement keeps its 3D object and only refreshes shadows (arrow keys show at once)',()=>{
  const env=placementsEnv(),set=method('setPlacements',env);set([placement],null);const g=env.products.children[0];env.renderer.shadowMap.needsUpdate=false;env.occlusionDirty=false;
  set([{...placement,center_xz:[0.1,0],yaw_rad:Math.PI/2}],null);assert.equal(env.products.children[0],g);assert.equal(g.position.x,0.1);assert.equal(env.occlusionDirty,true);
});
test('one dirty geometry frame refreshes GTAO even in forced lite mode and then returns to lite rendering',()=>{
  let full=0,lite=0;const env={THREE,roomEnvDirty:false,roomEnvAt:0,ROOM_ENV_REST_MS:700,ROOM_ENV_EVERY_MS:2500,lastBusy:0,fullRun:0,fullMs:0,held:null,dragging:null,doorsBusy:false,walkers:[],walkersPaused:false,
    cam:{position:new THREE.Vector3(),quaternion:new THREE.Quaternion()},seenPos:new THREE.Vector3(),seenQuat:new THREE.Quaternion(),walk:null,starter:{visible:false},quietSkip,coveredSkip,shaders,el,warmNeeded:false,forceLite:true,sunBusy:false,wakeAt:0,drawnAt:0,QUIET_MS:500,QUIET_EVERY_MS:150,SETTLE_MS:220,WALK_SLOW_FRAME_MS:19,SLOW_FRAME_MS:28,liteFrames:0,
    renderer:{shadowMap:{autoUpdate:false,needsUpdate:true},setRenderTarget(){},render(){lite++;}},composer:{render(){full++;}},scene:{background:null},occlusionDirty:true,occlusionFrames:0};
  const frame=constant('renderFrame',env);frame(1000,16);assert.equal(full,1);assert.equal(env.occlusionDirty,false);
  frame(1016,16);assert.equal(full,1);assert.equal(lite,1);
});
function loadEnv(){
  const jobs=[],announced=[];const env={THREE,last:{list:[]},loader:{load(url,done,progress,fail){jobs.push({url,done,fail});}},scene:new THREE.Scene(),model:null,held:null,grid:null,walls:[],shell:null,finishSet:{},alive:true,sceneLoadGeneration:0,
    center:new THREE.Vector3(),framed:true,keepCam:false,openWalls(){},dressRoom:()=>[],furnish(){},applySun(){},flagLast:[],assetsLoading:false,announceScene:(url,ok)=>announced.push([url,ok]),toast(){},clear:g=>g.clear(),syncRoomVisibility:()=>false,restoreObjectOffsets(){},syncObjectOffsets(){},invalidateOcclusion(){},roomEnvDirty:false,warmNeeded:false,queueMicrotask,shaders,renderer:{},cam:{}};
  env.openingDoors={attach(){}};
  env.api={load:method('load',env)};return {env,jobs,announced};
}
test('a slower old scene.glb response cannot resurrect deleted furniture',()=>{
  const {env,jobs}=loadEnv();env.api.load('old.glb');env.api.load('new.glb');
  const old=new THREE.Group(),latest=new THREE.Group();old.name='deleted furniture';latest.name='latest';
  jobs[1].done({scene:latest});jobs[0].done({scene:old});assert.equal(env.model,latest);assert.deepEqual(env.scene.children,[latest]);
});
test('late scene load success and failure after disposal do not mutate or announce the viewer',()=>{
  const {env,jobs,announced}=loadEnv();env.api.load('room.glb');env.alive=false;
  jobs[0].done({scene:new THREE.Group()});jobs[0].fail();assert.equal(env.scene.children.length,0);assert.equal(announced.length,0);
});
function visibilityEnv(){
  const openingDoors={attach(){},setVisibility(){return [];}};
  const env=placementsEnv();env.model=new THREE.Group();env.sceneVisibility={objects:new Set(),walls:new Set(),openings:new Set()};env.sceneVisibilityKey='';env.hiddenVisibility=new WeakMap();
  Object.assign(env,{openingDoors,doorSpots:[]});
  env.isSceneNodeHidden=constant('isSceneNodeHidden',env);env.syncRoomVisibility=constant('syncRoomVisibility',env);return env;
}
test('hidden scan furniture and its late fitted mesh disappear without waiting for scene.glb',()=>{
  const env=visibilityEnv(),box=new THREE.Mesh();box.name='scanned';box.userData.kind='object';env.model.add(box);
  const set=method('setSceneVisibility',env);set({hidden_objects:['scanned']});assert.equal(box.visible,false);assert.equal(env.renderer.shadowMap.needsUpdate,true);
  const fitted=new THREE.Group();fitted.userData.objectId='scanned';fitted.add(new THREE.Mesh());env.model.add(fitted);env.syncRoomVisibility();assert.equal(fitted.visible,false);
  env.renderer.shadowMap.needsUpdate=false;set({hidden_objects:['scanned']});assert.equal(env.renderer.shadowMap.needsUpdate,false);
  set({hidden_objects:[]});assert.equal(box.visible,true);assert.equal(fitted.visible,true);
});
test('removing a wall rebuilds its shadow shell and hides its attached baseboard',()=>{
  const env=visibilityEnv(),wall=new THREE.Mesh(),baseboard=new THREE.Mesh();wall.name='w';wall.userData={kind:'wall',baseboard};env.model.add(wall,baseboard);let rebuilt=0;env.openWalls=()=>rebuilt++;
  method('setSceneVisibility',env)({hidden_walls:['w']});assert.equal(wall.visible,false);assert.equal(baseboard.visible,false);assert.equal(rebuilt,1);
});
test('rebuilt shadow shell excludes explicitly removed walls while retaining other walls',()=>{
  const env=visibilityEnv();for(const name of ['removed','kept']){const wall=new THREE.Mesh();wall.name=name;wall.userData.kind='wall';env.model.add(wall);}
  env.sceneVisibility.walls.add('removed');let cast=[];Object.assign(env,{glazedSpots:()=>[],spotKey:'',cutWalls(){},shell:null,realSun:null,refreshCeilings(){},shadowShell:root=>{root.traverse(o=>{if(o.userData.kind==='wall')cast.push(o.name);});return new THREE.Group();}});
  constant('openWalls',env)([],true);assert.deepEqual(cast,['kept']);
});
test('a late furnish job applies current hidden IDs before the next animation frame',async()=>{
  const {env,jobs}=loadEnv();env.sceneVisibility={objects:new Set(['scan']),walls:new Set(),openings:new Set()};env.hiddenVisibility=new WeakMap();
  env.isSceneNodeHidden=constant('isSceneNodeHidden',env);env.syncRoomVisibility=constant('syncRoomVisibility',env);
  let current;env.furnish=(root,isCurrent)=>{current=isCurrent;};env.api.load('room.glb');const root=new THREE.Group();jobs[0].done({scene:root});
  assert.equal(current(),true);const fitted=new THREE.Group();fitted.userData.objectId='scan';root.add(fitted);
  await Promise.resolve();assert.equal(fitted.visible,false);
});
test('a late fitted opening is registered for restoring its default door',()=>{
  const {env,jobs}=loadEnv();let later,attached=[];
  env.dressRoom=(root,fin,isCurrent,callback)=>{later=callback;return [];};
  env.openingDoors={attach:root=>attached.push(root)};
  env.api.load('room.glb');const root=new THREE.Group();jobs[0].done({scene:root});
  const before=attached.length;later([new THREE.Mesh()]);assert.equal(attached.length,before+1);assert.equal(attached.at(-1),root);
});
function lightsEnv(){
  let info=[];const env={alive:true,lightSetGeneration:0,lightGeometrySig:'[]',invalidations:0};
  env.lightingLayer={info:()=>info,set:lights=>{info=lights.map(l=>({light_id:l.light_id,visible:true,bounds_m:{min:[0,0,0],max:[1,l.height || 1,1]},lamps:[{cord_mm:l.cord || 500}]}));return Promise.resolve();},select(){}};
  env.invalidateOcclusion=()=>env.invalidations++;
  env.updateLightOcclusion=source.includes('  const updateLightOcclusion =')?constant('updateLightOcclusion',env):()=>{};
  return {env,set:method('setCeilingLights',env),setInfo:value=>{info=value;}};
}
test('light deletion invalidates shadow/GTAO immediately while identical sets and highlight do not',async()=>{
  const x=lightsEnv(),light={light_id:'l',model:'dome'};await x.set([light],[]);assert.equal(x.env.invalidations,1);
  await x.set([light],[]);method('selectCeilingLight',x.env)('l');assert.equal(x.env.invalidations,1);
  const removed=x.set([],[]);assert.equal(x.env.invalidations,2);await removed;assert.equal(x.env.invalidations,2);
});
test('actual light length and model changes invalidate occlusion even when the light ID is unchanged',async()=>{
  const x=lightsEnv();await x.set([{light_id:'l',model:'dome',cord:500}],[]);
  await x.set([{light_id:'l',model:'dome',cord:900}],[]);assert.equal(x.env.invalidations,2);
  await x.set([{light_id:'l',model:'other',cord:900}],[]);assert.equal(x.env.invalidations,3);
});
test('async light model load invalidates once after actual geometry arrives',async()=>{
  const x=lightsEnv();let finish;x.env.lightingLayer.set=()=>new Promise(resolve=>{finish=()=>{x.setInfo([{light_id:'l',visible:true,bounds_m:{min:[0,0,0],max:[1,1,1]},lamps:[]}]);resolve();};});
  const pending=x.set([{light_id:'l',model:'dome'}],[]);assert.equal(x.env.invalidations,0);finish();await pending;assert.equal(x.env.invalidations,1);
});
