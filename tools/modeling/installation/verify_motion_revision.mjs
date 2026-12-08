import fs from 'node:fs';import path from'node:path';import crypto from'node:crypto';import{fileURLToPath,pathToFileURL}from'node:url';
import '../kimchi/viewer/node-image-metadata.mjs';import * as T from'../viewer/node_modules/three/build/three.module.js';import{GLTFLoader}from'../viewer/node_modules/three/examples/jsm/loaders/GLTFLoader.js';import{attachRig}from'./rig-adapter.mjs';import{reconstructedPose}from'./reconstruct_g646_pose.mjs';import{groupCrossing}from'./self-collision.mjs';
globalThis.ProgressEvent??=class{};
const R=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../..'),D=path.join(R,'docs/modeling/motion-self-collision-20261208/geometry-v3'),read=p=>JSON.parse(fs.readFileSync(p)),sha=b=>crypto.createHash('sha256').update(b).digest('hex'),stable=x=>Array.isArray(x)?x.map(stable):x&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,stable(x[k])])):x,semantic=x=>sha(JSON.stringify(stable(x))),reg=read(path.join(R,'docs/modeling/installation-20261204/registry.json')),plan=read(path.join(D,'revision-plan.json')),reports=[];
function assert(v,s){if(!v)throw Error(s);}
for(const item of plan.models){
 const c=reg.models.find(x=>x.sku===item.sku),m=path.join(R,c.model_path),mo=read(path.join(m,'metadata/parts-motion.json')),b=fs.readFileSync(path.join(m,c.asset));assert(sha(b)===c.asset_sha256,'GLB binding');const g=await new GLTFLoader().parseAsync(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),''),module=await import(pathToFileURL(path.join(R,c.controller))),rig=attachRig(g.scene,g.animations,mo,module,c);assert(g.scene.userData.factory_hinge_path_verified===false,'Estimated label');
 const bbox=new T.Box3().setFromObject(g.scene,true).getSize(new T.Vector3()),whd=bbox.toArray().map(x=>x*1000);assert(Math.max(...whd.map((v,i)=>Math.abs(v-c.nominal_whd_mm[i])))<1,'Closed dimensions');
 let maxError=0,samples=0;
 for(const[id,h]of Object.entries(mo.hinges)){
  if(!h.display_revision)continue;
  const clip=g.animations.find(a=>a.name===id+'_open');assert(clip,'Actual exported door clip');const clone=g.scene.clone(true),mixer=new T.AnimationMixer(clone),action=mixer.clipAction(clip);action.setLoop(T.LoopOnce,1);action.clampWhenFinished=true;action.play();
  for(let i=0;i<=60;i++){const f=i/60;mixer.setTime(clip.duration*f);clone.updateMatrixWorld(true);const pose=reconstructedPose(h,h.max_deg*f),n=clone.getObjectByName(id),error=n.position.distanceTo(new T.Vector3(...pose.position))*1000;maxError=Math.max(maxError,error);assert(error<.002,'Source clip/runtime mismatch '+c.sku+' '+id+' '+f+' '+error);samples++;}
  mixer.stopAllAction();mixer.uncacheRoot(clone);
 }
 rig.all(1);const limited=Object.keys(rig.motionSafety.by_control);assert(!limited.length,'Continuous rendered contact '+c.sku+' '+limited);assert(rig.controls.filter(c=>c.kind==='translation').every(c=>Math.abs(rig.values[c.id]-1)<1e-9),'Full configured visual travel');
 const hits=[];for(const dr of Object.keys(mo.drawers))for(const door of Object.keys(mo.hinges)){const hit=groupCrossing(g.scene.getObjectByName(dr),g.scene.getObjectByName(door));if(hit)hits.push(hit);}assert(!hits.length,'Full-pose crossings');
 rig.set(Object.keys(mo.hinges)[0],.5);assert(rig.controls.filter(c=>c.kind==='translation').every(c=>rig.values[c.id]===0),'Retract before door motion');rig.reset();
 for(const old of item.previous_registry.preserved_assets)assert(sha(fs.readFileSync(path.join(m,old.path)))===old.sha256,'Previous binary changed');
 const contract=read(path.join(m,'metadata/inspection-contract.json'));contract.motion_semantic_sha256=semantic(mo);for(const[key,name]of[['shapes','inspection-shapes'],['policy','installation-policy']]){const data=fs.readFileSync(path.join(m,'metadata/'+name+'.json'));contract[key+'_sha256']=sha(data);contract[key+'_semantic_sha256']=semantic(JSON.parse(data));}
 contract.delivery_state='motion_v4_source_clip_and_runtime_checked_physical_unverified';fs.writeFileSync(path.join(m,'metadata/inspection-contract.json'),JSON.stringify(contract,null,2)+'\n');
 const report={sku:c.sku,asset_sha256:c.asset_sha256,three_revision:T.REVISION,closed_whd_mm:whd,exported_door_clips_checked:Object.keys(item.hinges).length,source_clip_samples:samples,source_clip_runtime_max_position_delta_mm:maxError,continuous_linear_drawer_contact_guard_at_open_doors:'all configured display travel reached; not official maximum travel',rendered_full_pose_crossings:0,previous_CAD_BLEND_GLB_preserved:true,physical_kinematics:'needs_verification',verification_complete:false};reports.push(report);rig.dispose();console.log('MOTION_V4_PASS',c.sku,samples,maxError);
}
fs.writeFileSync(path.join(D,'source-runtime-regressions.json'),JSON.stringify({models:reports,passed:true,physical_certification:false},null,2)+'\n');
