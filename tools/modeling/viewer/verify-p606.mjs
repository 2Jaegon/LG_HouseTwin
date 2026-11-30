import fs from 'node:fs/promises';import assert from 'node:assert/strict';import{createHash}from'node:crypto';import * as T from'three';import{GLTFLoader}from'three/addons/loaders/GLTFLoader.js';
import{createP606Controller}from'../../../models/lg/refrigerators/P606GBB092.CKOR/integration/p606-controller.mjs';
const base=new URL('../../../models/lg/refrigerators/P606GBB092.CKOR/',import.meta.url),read=p=>fs.readFile(new URL(p,base)),spec=JSON.parse(await read('metadata/parts-motion.json')),exterior=process.argv.includes('--exterior'),kind=exterior?'closed':'interactive',raw=await read('web/P606GBB092-'+kind+'.glb'),sha=x=>createHash('sha256').update(x).digest('hex');
const g=await new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'');assert.equal(T.REVISION,'160');const a=g.scene;let meshes=0;a.traverse(o=>{if(o.isMesh)meshes++});assert.equal(meshes,15+spec.parts.length+spec.graphics.length);
const size=new T.Box3().setFromObject(a).getSize(new T.Vector3());assert(size.toArray().every((v,i)=>Math.abs(v-[.914,1.863,.709][i])<.001),JSON.stringify(size));
for(const p of spec.parts){const box=new T.Box3().setFromObject(a.getObjectByName(p.id)),actual=[...box.min.toArray(),...box.max.toArray()],expected=[p.lo[0],p.lo[2],-p.hi[1],p.hi[0],p.hi[2],-p.lo[1]].map(v=>v/1000);assert(Math.max(...actual.map((v,i)=>Math.abs(v-expected[i])))<.00005,p.id);}
const without=a.clone(true);for(const side of['left','right'])without.remove(without.getObjectByName('rear_handle_'+side));const noHandle=new T.Box3().setFromObject(without).getSize(new T.Vector3());assert(Math.abs(noHandle.z-.698)<.001,JSON.stringify(noHandle));
const report={passed:true,stage:spec.stage,three_revision:T.REVISION,asset_sha256:sha(raw),mesh_count:meshes,shared_parts_checked:spec.parts.length,closed_whd_m:size.toArray(),without_rear_handle_whd_m:noHandle.toArray(),physical_accuracy_percent:null};
if(!exterior){
 assert.equal(g.animations.length,10,g.animations.map(x=>x.name).join(','));const b=a.clone(true),c=createP606Controller(a,spec),other=createP606Controller(b,spec);assert.throws(()=>createP606Controller(a,spec),/already bound/);assert.equal(a.getObjectByName('tray_freezer_upper').parent.name,'drawer_freezer');
 a.position.set(2,0,-3);a.rotation.y=Math.PI/2;a.updateMatrix();const placement=a.matrix.clone();
 for(let repeat=0;repeat<20;repeat++)for(const id of Object.keys(spec.hinges)){assert.equal(c.setDoor(id,720),110);assert.equal(c.setDoor(id,-360),0);}
 assert.throws(()=>c.setDrawer('drawer_upper_left_produce',1),/associated/);c.openAll({animate:true});for(let i=0;i<120;i++)c.update(1/60);
 for(const id of Object.keys(spec.drawers)){assert.equal(c.setDrawer(id,1),1);assert.equal(c.snapshot().drawers[id],1);}
 c.setTray(1);assert.equal(c.snapshot().tray,1);c.setFoldedShelf(1);assert.equal(c.snapshot().foldedShelf,1);c.setDoor('door_upper_left',0);assert.equal(c.snapshot().drawers.drawer_upper_left_produce,0);c.setDrawer('drawer_freezer',0);assert.equal(c.snapshot().tray,0);
 c.closeAll({animate:true});for(let i=0;i<120;i++)c.update(1/60);assert(Object.values(c.snapshot().doors).every(v=>v===0));assert(Object.values(c.snapshot().drawers).every(v=>v===0));a.updateMatrix();assert(a.matrix.equals(placement));assert(Object.values(other.snapshot().doors).every(v=>v===0));c.dispose();other.dispose();
 const mixer=new T.AnimationMixer(g.scene),clips=[];
 for(const[id,d]of Object.entries(spec.hinges)){
  const clip=g.animations.find(x=>x.name===id+'_open');assert(clip);const action=mixer.clipAction(clip);action.setLoop(T.LoopOnce,1);action.clampWhenFinished=true;action.play();const n=g.scene.getObjectByName(id),p=d.closed_position_glb_m;
  for(const f of[0,.25,.5,.75,1]){mixer.setTime(clip.duration*f);const deg=2*Math.atan2(n.quaternion.y,n.quaternion.w)*180/Math.PI;assert(Math.abs(deg-d.sign*110*f)<.002);const s=Math.sin(Math.PI*f);assert(Math.abs(n.position.x-(p[0]-d.sign*d.inboard_peak_mm*s/1000))<.00005);}
  mixer.stopAllAction();mixer.uncacheAction(clip);clips.push({clip:clip.name,passed:true});
 }
 for(const[id,d]of Object.entries(spec.drawers)){
  const clip=g.animations.find(x=>x.name===id+'_open');assert(clip);const action=mixer.clipAction(clip);action.setLoop(T.LoopOnce,1);action.clampWhenFinished=true;action.play();mixer.setTime(clip.duration);assert(Math.abs(g.scene.getObjectByName(id).position.z-d.travel_mm/1000)<.00005);
  if(id==='drawer_freezer')assert(Math.abs(g.scene.getObjectByName('tray_freezer_upper').position.z+spec.tray.parent_compensation_mm/1000)<.00005);
  mixer.stopAllAction();mixer.uncacheAction(clip);clips.push({clip:clip.name,passed:true});
 }
 mixer.uncacheRoot(g.scene);Object.assign(report,{animation_clips:g.animations.length,serialized_door_drawer_clips:clips,independent_instances:true,root_placement_preserved:true,temporary_drawer_caps_retained:true,controller_sha256:sha(await read('integration/p606-controller.mjs'))});
}
await fs.writeFile(new URL('qa/'+(exterior?'closed-file-check':'motion-regression')+'.json',base),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));
