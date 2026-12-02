import fs from 'node:fs/promises';import assert from 'node:assert/strict';import{createHash}from'node:crypto';
import * as T from 'three';import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const base=new URL('../../../models/lg/refrigerators/D646GBB041.CKOR/',import.meta.url),read=p=>fs.readFile(new URL(p,base)),sha=b=>createHash('sha256').update(b).digest('hex');
const spec=JSON.parse(await read('metadata/parts-motion.json')),closed=process.argv.includes('--closed'),kind=closed?'closed':'interactive';
const bytes=await read('web/D646GBB041-'+kind+'.glb');const g=await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),'');
assert.equal(T.REVISION,'160');const root=g.scene;root.updateMatrixWorld(true);let count=0;root.traverse(n=>{if(n.isMesh)count++;});
const expected=[...Object.entries(spec.retained_original_parts).map(([id,[lo,hi]])=>({id,lo,hi})),...spec.parts];
assert.equal(count,expected.length+spec.editable_graphics.length);
for(const p of expected){const o=root.getObjectByName(p.id);assert(o,p.id);const b=new T.Box3().setFromObject(o),v=[...b.min.toArray(),...b.max.toArray()],want=[p.lo[0],p.lo[2],-p.hi[1],p.hi[0],p.hi[2],-p.lo[1]].map(x=>x/1000);assert(Math.max(...v.map((n,i)=>Math.abs(n-want[i])))<.00005,JSON.stringify({id:p.id,v,want}));}
const bb=new T.Box3().setFromObject(root),size=bb.getSize(new T.Vector3()).toArray();assert(size.every((v,i)=>Math.abs(v-spec.nominal_whd_mm[i]/1000)<.0001));assert(Math.abs(bb.min.y)<1e-6);
const handleless=root.clone(true);handleless.getObjectByName('RearCarryHandle-1').removeFromParent();handleless.getObjectByName('RearCarryHandle1').removeFromParent();const withoutRear=new T.Box3().setFromObject(handleless).getSize(new T.Vector3());assert(Math.abs(withoutRear.z-.698)<.0001);
const rayHits=[];for(const [x,y] of [[0,1.3],[0,.7],[0,.3]]){const hits=new T.Raycaster(new T.Vector3(x,y,1),new T.Vector3(0,0,-1)).intersectObject(root.getObjectByName('BodyCase'),false);assert(hits.length&&hits[0].point.z<-.30);rayHits.push({x,y,case_back_z:hits[0].point.z});}
const result={passed:true,sku:spec.sku,stage:spec.stage,three_revision:160,asset_sha256:sha(bytes),closed_whd_m:size,depth_excluding_rear_handles_m:withoutRear.z,mesh_count:count,shared_parts_checked:expected.length,hollow_case_rays:rayHits,physical_accuracy_percent:null,actual_browser_UI_verified:false};
if(!closed){
 const {createFridgeController,doorPose}=await import(new URL('integration/d646-controller.mjs',base));
 const a=root.clone(true),b=root.clone(true),c=createFridgeController(a,spec),d=createFridgeController(b,spec);assert.throws(()=>createFridgeController(a,spec),/already bound/);
 for(const[id,h]of Object.entries(spec.hinges)){
  c.reset();assert.throws(()=>c.setDoor(id,NaN),/Finite/);
  for(let i=0;i<20;i++){assert.equal(c.setDoor(id,720),110);assert.equal(c.setDoor(id,-360),0);}
  for(const deg of [0,22,45,90,110]){c.setDoor(id,deg);const o=a.getObjectByName(id),p=doorPose(h,deg);assert(o.position.distanceTo(new T.Vector3(...p.position))<1e-9);assert(Math.abs(o.rotation.y-p.radians)<1e-9);}
 }
 assert.throws(()=>c.setDoor('drawer_lower',110),/Unknown door/);
 c.reset();assert.throws(()=>c.setDrawer('drawer_veg_left',1),/Open/);assert.throws(()=>c.setDrawer('tray_lower',1),/Pull/);
 for(const yaw of [0,90,180,270,360]){
  a.position.set(2,0,-3);a.rotation.y=yaw*Math.PI/180;a.updateMatrix();const placement=a.matrix.clone();c.reset();c.openAll({animate:true});for(let i=0;i<120;i++)c.update(1/60);
  for(const id of Object.keys(spec.drawers))assert.equal(c.setDrawer(id,1),1);
  c.setShelf(1);c.closeAll({animate:true});for(let i=0;i<120;i++)c.update(1/60);
  const s=c.snapshot();assert(Object.values(s.doors).every(v=>v===0));assert(Object.values(s.drawers).every(v=>v===0));assert.equal(s.shelf,0);a.updateMatrix();assert(a.matrix.equals(placement));
 }
 assert(Object.values(d.snapshot().doors).every(v=>v===0));assert.notEqual(a.getObjectByName('Upper-1Panel').material,b.getObjectByName('Upper-1Panel').material);c.dispose();d.dispose();
 assert.equal(g.animations.length,11);const mixer=new T.AnimationMixer(root);const clipChecks=[];
 for(const[id,h]of Object.entries(spec.hinges)){
  const clip=g.animations.find(x=>x.name===id+'_open');assert(clip);assert(clip.tracks.some(t=>t.name.endsWith('.position')));assert(clip.tracks.some(t=>t.name.endsWith('.quaternion')));
  const action=mixer.clipAction(clip);action.setLoop(T.LoopOnce,1);action.clampWhenFinished=true;action.play();
  for(const t of [0,.25,.5,.75,1]){mixer.setTime(t*clip.duration);const o=root.getObjectByName(id),p=doorPose(h,110*t);assert(o.position.distanceTo(new T.Vector3(...p.position))<.00005);assert(Math.abs(2*Math.atan2(o.quaternion.y,o.quaternion.w)-p.radians)<.00005);}
  mixer.stopAllAction();mixer.uncacheAction(clip);clipChecks.push(id);
 }mixer.uncacheRoot(root);
 assert(g.animations.every(c=>c.tracks.every(t=>t.times[0]===0)));
 Object.assign(result,{door_clips_rotation_translation_checked:clipChecks,clips:g.animations.length,independent_doors:2,main_translation_drawers:2,all_drawers:7,repeated_inputs_bounded:true,root_rotation_preserved:true,one_stage_shelf:true,instance_materials_separate:true});
}
await fs.writeFile(new URL('qa/'+(closed?'closed-file-check':'motion-regression')+'.json',base),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
