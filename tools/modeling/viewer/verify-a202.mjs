import fs from'node:fs/promises';import assert from'node:assert/strict';import{createHash}from'node:crypto';import * as T from'three';import{GLTFLoader}from'three/addons/loaders/GLTFLoader.js';
import{createA202Controller}from'../../../models/lg/refrigerators/A202S.AKOR/integration/a202-controller.mjs';
const base=new URL('../../../models/lg/refrigerators/A202S.AKOR/',import.meta.url),read=p=>fs.readFile(new URL(p,base)),sha=x=>createHash('sha256').update(x).digest('hex'),spec=JSON.parse(await read('metadata/parts-motion.json')),exterior=process.argv.includes('--exterior'),kind=exterior?'closed':'interactive',raw=await read('web/A202S-'+kind+'.glb'),g=await new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'');assert.equal(T.REVISION,'160');const a=g.scene;
let meshes=0;a.traverse(o=>{if(o.isMesh)meshes++});assert.equal(meshes,20+spec.parts.length+spec.editable_graphics.length);
const bbox=new T.Box3().setFromObject(a),size=bbox.getSize(new T.Vector3());assert(size.toArray().every((v,i)=>Math.abs(v-[.6,1.383,.629][i])<.001),size.toArray().join(','));assert(Math.abs(bbox.min.y)<.00001);
const expected=[...Object.entries(spec.retained_b77_parts).map(([id,[lo,hi]])=>({id,lo,hi})),...spec.parts];
for(const p of expected){const n=a.getObjectByName(p.id);assert(n,p.id);const box=new T.Box3().setFromObject(n),actual=[...box.min.toArray(),...box.max.toArray()],want=[p.lo[0],p.lo[2],-p.hi[1],p.hi[0],p.hi[2],-p.lo[1]].map(x=>x/1000);assert(Math.max(...actual.map((v,i)=>Math.abs(v-want[i])))<.00005,p.id);}
const noRear=a.clone(true);for(const side of[-1,1])noRear.getObjectByName('RearCarry_'+side).removeFromParent();const noRearSize=new T.Box3().setFromObject(noRear).getSize(new T.Vector3());
a.updateMatrixWorld(true);const rays=[];for(const y of[.7,1.2]){const hits=new T.Raycaster(new T.Vector3(0,y,1.2),new T.Vector3(0,0,-1)).intersectObject(a.getObjectByName('BodyCase'),false);assert(hits.length&&hits[0].point.z<-.232);rays.push({height_m:y,first_case_surface_z_m:hits[0].point.z});}
const report={passed:true,stage:spec.stage,three_revision:T.REVISION,asset_sha256:sha(raw),mesh_count:meshes,shared_parts_checked:expected.length,closed_whd_m:size.toArray(),without_rear_projection_whd_m:noRearSize.toArray(),hollow_case_rays:rays,physical_accuracy_percent:null};
if(!exterior){
 assert(Math.abs(noRearSize.z-.599)<.001,'Manual E599: '+noRearSize.z);assert.equal(g.animations.length,8);for(const clip of g.animations)assert(clip.tracks.every(t=>t.times[0]===0),clip.name);
 const otherRoot=a.clone(true),control=createA202Controller(a,spec),other=createA202Controller(otherRoot,spec);assert.throws(()=>createA202Controller(a,spec),/already bound/);
 assert.throws(()=>control.setDrawer('drawer_freezer_1',1),/Open main door/);assert.throws(()=>control.setDoor(NaN),/Finite/);
 for(let i=0;i<20;i++){assert.equal(control.setDoor(720),135);assert.equal(control.setDoor(-360),0);}
 control.setDoor(135);const openWidth=new T.Box3().setFromObject(a).getSize(new T.Vector3()).x;assert(Math.abs(openWidth-1.025)<.001,'Manual G1025 envelope: '+openWidth);let sweptDepth=0;
 for(let deg=0;deg<=135;deg+=.5){control.setDoor(deg);sweptDepth=Math.max(sweptDepth,new T.Box3().setFromObject(a).getSize(new T.Vector3()).z);}assert(Math.abs(sweptDepth-1.160)<.001,'Manual F1160 swept envelope: '+sweptDepth);
 control.setDoor(67.5);assert.equal(control.snapshot().door_deg,67.5);const node=a.getObjectByName('door_main');assert(Math.abs(node.rotation.y-67.5*Math.PI/180)<1e-8);assert.deepEqual(node.position.toArray(),spec.door.closed_position_glb_m);
 a.position.set(2,0,-3);a.rotation.y=3*Math.PI/2;a.updateMatrix();const placement=a.matrix.clone();control.openAll({toLimits:true,pullDrawers:true,animate:true});for(let i=0;i<180;i++)control.update(1/60);assert.equal(control.snapshot().door_deg,135);
 for(const[id,d]of Object.entries(spec.drawers)){assert.equal(control.setDrawer(id,2),1);assert.equal(control.snapshot().drawers[id],1);assert(Math.abs(a.getObjectByName(id).position.z-d.travel_mm/1000)<1e-10);assert.equal(control.setDrawer(id,-1),0);control.setDrawer(id,1);}
 control.closeAll({animate:true});let held=false;
 for(let i=0;i<180;i++){control.update(1/60);const s=control.snapshot();if(s.door_deg===100&&Object.values(s.drawers).some(v=>v>0))held=true;assert(s.door_deg>=100||Object.values(s.drawers).every(v=>v===0),'Closing door must wait for drawer retraction');}
 assert(held);assert.equal(control.snapshot().door_deg,0);assert(Object.values(control.snapshot().drawers).every(v=>v===0));a.updateMatrix();assert(a.matrix.equals(placement));assert.equal(other.snapshot().door_deg,0);
 for(const yaw of[0,90,180,270,360]){a.rotation.y=yaw*Math.PI/180;control.openAll();assert.equal(control.snapshot().door_deg,125);control.reset();assert.equal(a.rotation.y,yaw*Math.PI/180);}
 const first=a.getObjectByName('DoorPanel'),second=otherRoot.getObjectByName('DoorPanel');assert.notEqual(first.material,second.material);const originalGeometry=first.geometry;control.dispose();other.dispose();assert.equal(first.geometry,originalGeometry);
 a.position.set(0,0,0);a.rotation.set(0,0,0);const mixer=new T.AnimationMixer(a),clips=[];
 for(const clip of g.animations){const action=mixer.clipAction(clip);action.setLoop(T.LoopOnce,1);action.clampWhenFinished=true;action.play();const id=clip.name.replace(/_open$/,'');
  for(const f of[0,.25,.5,.75,1]){mixer.setTime(clip.duration*f);const n=a.getObjectByName(id);if(id==='door_main'){const deg=2*Math.atan2(n.quaternion.y,n.quaternion.w)*180/Math.PI;assert(Math.abs(deg-135*f)<.002);assert(n.position.distanceTo(new T.Vector3(...spec.door.closed_position_glb_m))<.00005);}else assert(Math.abs(n.position.z-spec.drawers[id].travel_mm*f/1000)<.00005);}
  mixer.stopAllAction();mixer.uncacheAction(clip);clips.push({clip:clip.name,passed:true});
 }
 mixer.uncacheRoot(a);Object.assign(report,{open135_width_m:openWidth,swept_0_135_depth_m:sweptDepth,official_max_angle_deg:null,software_cap_deg:135,animation_clips:8,all_clips_start_at_zero:true,serialized_clips:clips,independent_instances:true,root_placement_preserved:true,animated_close_waits_for_drawer_retraction:true,controller_sha256:sha(await read('integration/a202-controller.mjs'))});
}else {assert(Math.abs(noRearSize.z-.599)<.001,'Manual E599: '+noRearSize.z);report.remaining_detail='Interior/motion and final detail review still WIP.';}
await fs.writeFile(new URL('qa/'+(exterior?'closed-file-check':'motion-regression')+'.json',base),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));
