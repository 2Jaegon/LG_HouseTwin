// Candidate probe only: source/registry/production assets are not modified here.
import fs from 'node:fs';import path from 'node:path';import {fileURLToPath,pathToFileURL}from'node:url';
import '../kimchi/viewer/node-image-metadata.mjs';import * as T from '../viewer/node_modules/three/build/three.module.js';import{GLTFLoader}from'../viewer/node_modules/three/examples/jsm/loaders/GLTFLoader.js';import{groupCrossing}from'./self-collision.mjs';import{createDisplayRevision}from'./reconstruct_g646_pose.mjs';
globalThis.ProgressEvent??=class{constructor(t,p={}){Object.assign(this,p)}};
const R=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../..'),reg=JSON.parse(fs.readFileSync(path.join(R,'docs/modeling/installation-20261204/registry.json'))),rows=[];
for(const c of reg.models.filter(c=>/^[GD]646/.test(c.model))){
 const mo=JSON.parse(fs.readFileSync(path.join(R,c.model_path,'metadata/parts-motion.json'))),b=fs.readFileSync(path.join(R,c.model_path,c.asset)),g=await new GLTFLoader().parseAsync(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),''),original=await import(pathToFileURL(path.join(R,c.controller)));
 const native=original[c.factory](g.scene,mo);native.reset();g.scene.updateMatrixWorld(true);const closed=new T.Box3().setFromObject(g.scene,true);native.dispose();
 for(const[id,h]of Object.entries(mo.hinges)){
  if(h.parent)continue;h.closed_position_glb_m??=h.motion_path?.closed_position_glb_m??[h.pivot_mm[0]/1000,h.pivot_mm[2]/1000,-h.pivot_mm[1]/1000];const box=new T.Box3();for(const name of h.baseline)box.union(new T.Box3().setFromObject(g.scene.getObjectByName(name),true));
  const x=h.sign<0?box.min.x:box.max.x;
  h.display_revision={virtual_origin_offset_glb_mm:[(x-h.closed_position_glb_m[0])*1000,0,0],retained_inward_peak_mm:h.visualization_motion?.inward_mm??h.motion_path?.panel_thickness_mm??0,retained_forward_peak_mm:h.visualization_motion?.forward_mm??h.motion_path?.forward_end_mm??0};
 }
 const ctl=createDisplayRevision(g.scene,mo,original[c.factory]);for(const[id,h]of Object.entries(mo.hinges))if(!h.parent)ctl.setDoor(id,h.max_deg);
 for(const id of Object.keys(mo.drawers))ctl.setDrawer(id,1);g.scene.updateMatrixWorld(true);
 const hits=[];for(const id of Object.keys(mo.drawers))for(const door of Object.keys(mo.hinges)){const hit=groupCrossing(g.scene.getObjectByName(id),g.scene.getObjectByName(door));if(hit)hits.push({drawer:id,door,...hit});}
 const result={sku:c.sku,closed_bounds:{min:closed.min.toArray(),max:closed.max.toArray()},candidate_full_pose_crossings:hits,proposed_display_revision:Object.fromEntries(Object.entries(mo.hinges).map(([id,h])=>[id,h.display_revision]))};rows.push(result);ctl.dispose();console.log('CANDIDATE',c.sku,hits.length);
}
fs.writeFileSync(path.join(R,'docs/modeling/motion-self-collision-20261208/geometry-v3/candidate-probe.json'),JSON.stringify({scope:'Unpublished candidate display reconstruction; not a source edit, real travel validation or factory kinematics proof',models:rows},null,2)+'\n');
