import fs from'node:fs';import path from'node:path';import{fileURLToPath,pathToFileURL}from'node:url';
import '../kimchi/viewer/node-image-metadata.mjs';import{GLTFLoader}from'../viewer/node_modules/three/examples/jsm/loaders/GLTFLoader.js';import*as T from'../viewer/node_modules/three/build/three.module.js';import{attachRig}from'./rig-adapter.mjs';import{meshCrossing,groupCrossing}from'./self-collision.mjs';
globalThis.ProgressEvent??=class{};
const R=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../..'),D=path.join(R,'docs/modeling/motion-self-collision-20261208/junction-v5-20261209'),read=p=>JSON.parse(fs.readFileSync(p)),plan=read(path.join(D,'revision-plan.json')),reports=[],actual=process.argv.includes('--actual'),current=actual?read(path.join(R,'docs/modeling/installation-20261204/registry.json')):null;
const lerp=(x,a,b,c,d)=>c+(x-a)/(b-a)*(d-c);
for(const row of plan.models){
 const c=actual?current.models.find(x=>x.sku===row.registry.sku):row.registry,mo=read(actual?path.join(R,c.model_path,'metadata/parts-motion.json'):path.join(D,'before',c.sku,'parts-motion.json'));
 for(const[id,v]of Object.entries(row.reference_pose_updates||{}))Object.assign(mo.hinges[id].reference_pose,v);
 const bytes=fs.readFileSync(path.join(R,c.model_path,c.asset)),g=await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),''),mod=await import(pathToFileURL(path.join(R,c.controller))),rig=attachRig(g.scene,g.animations,mo,mod,c);g.scene.updateMatrixWorld(true);for(const[child,parent]of Object.entries(row.reparent||{}))g.scene.getObjectByName(parent).attach(g.scene.getObjectByName(child));g.scene.updateMatrixWorld(true);const changes=[];
 for(const op of actual?[]:row.operations){
  const names=op.names||[];if(op.root)g.scene.getObjectByName(op.root).traverse(n=>{if(n.isMesh)names.push(n.name)});
  const groupBox=new T.Box3();for(const name of names)groupBox.union(new T.Box3().setFromObject(g.scene.getObjectByName(name),true));
  for(const name of names){const n=g.scene.getObjectByName(name);if(!n?.isMesh)throw Error('Missing editable mesh '+name);const old=new T.Box3().setFromObject(n,true);n.geometry=n.geometry.clone();const p=n.geometry.attributes.position,inv=n.matrixWorld.clone().invert();let from,to;
   if(op.mode==='clip_box_xy'){from=[old.min.x,old.max.x,old.min.y,old.max.y].map(x=>x*1000);to=[Math.max(from[0],op.bounds_mm[0]),Math.min(from[1],op.bounds_mm[1]),Math.max(from[2],op.bounds_mm[2]),Math.min(from[3],op.bounds_mm[3])];if(to[0]>=to[1]||to[2]>=to[3])throw Error('Collapsed liner '+name);}
   for(let i=0;i<p.count;i++){const v=new T.Vector3().fromBufferAttribute(p,i).applyMatrix4(n.matrixWorld).multiplyScalar(1000);
    if(op.mode==='clip_box_xy'){v.x=lerp(v.x,from[0],from[1],to[0],to[1]);v.y=lerp(v.y,from[2],from[3],to[2],to[3]);}
    if(op.mode==='map_box_xy'){v.x=lerp(v.x,op.from_mm[0],op.from_mm[1],op.to_mm[0],op.to_mm[1]);v.y=lerp(v.y,op.from_mm[2],op.from_mm[3],op.to_mm[2],op.to_mm[3]);}
    if(op.mode==='taper_x'){const w=T.MathUtils.clamp((op.rear_front_z_mm[1]-v.z)/(op.rear_front_z_mm[1]-op.rear_front_z_mm[0]),0,1);v.x+=w*(lerp(v.x,...op.from_x_mm,...op.to_x_mm)-v.x);}
    if(op.mode==='group_y_top')v.y=lerp(v.y,groupBox.min.y*1000,groupBox.max.y*1000,groupBox.min.y*1000,op.new_top_mm);
    v.multiplyScalar(.001).applyMatrix4(inv);p.setXYZ(i,v.x,v.y,v.z);
   }p.needsUpdate=true;n.geometry.computeVertexNormals();n.geometry.computeBoundingBox();n.geometry.computeBoundingSphere();changes.push({name,mode:op.mode,before_mm:old.min.toArray().concat(old.max.toArray()).map(x=>x*1000),after_mm:new T.Box3().setFromObject(n,true).min.toArray().concat(new T.Box3().setFromObject(n,true).max.toArray()).map(x=>x*1000)});
  }
 }
 const body=g.scene.getObjectByName('BodyCase')||g.scene.getObjectByName('Body'),fixed=[];body.traverse(n=>{if(n.isMesh)fixed.push(n)});const hits=[],excluded=new Set();let samples=0;
 for(const[id,h]of Object.entries(mo.hinges).filter(([,h])=>h.reference_pose)){
  const angles=[...new Set([...Array.from({length:Math.floor(h.max_deg)+1},(_,i)=>i),...Array.from({length:61},(_,i)=>i*.25),h.max_deg])].sort((a,b)=>a-b);
  for(const angle of angles){rig.reset();rig.native.setDoor(id,angle);g.scene.updateMatrixWorld(true);const moving=[];g.scene.getObjectByName(id).traverse(n=>{if(!n.isMesh)return;if(/seal|gasket/i.test(n.name)){excluded.add(n.name);return;}moving.push(n)});samples++;
   for(const n of moving)for(const f of fixed){const hit=meshCrossing(n,f);if(hit)hits.push({id,angle_deg:angle,...hit});}
  }
 }
 rig.reset();rig.all(1);const drawerHits=[];for(const dr of rig.controls.filter(x=>x.kind==='translation'))for(const door of rig.controls.filter(x=>x.kind==='rotation')){const hit=groupCrossing(g.scene.getObjectByName(dr.id),g.scene.getObjectByName(door.id));if(hit)drawerHits.push({drawer:dr.id,door:door.id,...hit});}
 rig.reset();const coupling=[];const left=Object.entries(mo.hinges).find(([id,h])=>id==='door_upper_left');if(mo.mullion&&left){for(let i=0;i<=60;i++){rig.native.setDoor(left[0],left[1].max_deg*i/60);const n=g.scene.getObjectByName(mo.mullion.node);coupling.push({frame:i,position_glb_m:n.position.toArray(),quaternion_glb_xyzw:n.quaternion.toArray()});}}rig.reset();for(const[id,h]of Object.entries(mo.hinges).filter(([,h])=>h.reference_pose))rig.native.setDoor(id,h.max_deg);const open_mullion=mo.mullion?{position_glb_m:g.scene.getObjectByName(mo.mullion.node).position.toArray(),quaternion_glb_xyzw:g.scene.getObjectByName(mo.mullion.node).quaternion.toArray()}:null;const result={sku:c.sku,coupled_mullion_samples:coupling,open_mullion,changes,body_samples:samples,body_crossings:hits,excluded_flexible_seals:[...excluded],drawer_door_crossings:drawerHits,limited_drawers:Object.keys(rig.motionSafety.by_control),physical_installation:'needs_verification'};reports.push(result);fs.writeFileSync(path.join(D,actual?'actual-body-probe.json':'candidate-probe.json'),JSON.stringify({models:reports,all_preview_checks_passed:reports.every(x=>!x.body_crossings.length&&!x.drawer_door_crossings.length&&!x.limited_drawers.length)},null,2)+'\n');console.log('JUNCTION_CANDIDATE',c.sku,'body',hits.length,'drawers',drawerHits.length,'limited',result.limited_drawers.length);rig.dispose();
}
