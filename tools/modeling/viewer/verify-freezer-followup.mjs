// Recheck both freezer doors in the actual delivery, without inventing a stop angle.
import fs from 'node:fs/promises';import assert from 'node:assert/strict';import {createHash} from 'node:crypto';
import * as THREE from 'three';import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';import {OBB} from 'three/addons/math/OBB.js';
import {createG646Controller} from '../../../models/lg/refrigerators/G646GBB341.AKOR/integration/g646-controller.mjs';
import {doorPose} from '../../../models/lg/refrigerators/G646GBB341.AKOR/integration/g646-kinematics.mjs';
const base=new URL('../../../models/lg/refrigerators/G646GBB341.AKOR/',import.meta.url),read=async p=>fs.readFile(new URL(p,base));
const spec=JSON.parse(await read('metadata/parts-motion.json')),research=JSON.parse(await read('references/installation/followup-20261130.json'));
assert.equal(THREE.REVISION,'160');assert.equal(research.support_listing.manual_count,2);assert.equal(research.decision.lower_official_maximum_deg,null);
const raw=await read('web/G646GBB341-interactive.glb'),gltf=await new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'');
const ids=['door_lower_left','door_lower_right'],rows=[];let panelPairOverlaps=0,angleSamples=0;
const obb=o=>{o.geometry.computeBoundingBox();return new OBB().fromBox3(o.geometry.boundingBox).applyMatrix4(o.matrixWorld);};
for(const id of ids){assert.equal(spec.hinges[id].official_max_deg,null);assert.equal(spec.hinges[id].max_deg,110);assert.equal(spec.hinges[id].numeric_hinge_geometry_official,false);}
for(const yaw of [0,90,180,270]){
 const scene=gltf.scene.clone(true);scene.position.set(1.7,0,-2.8);scene.rotation.y=yaw*Math.PI/180;scene.updateMatrix();const placement=scene.matrix.clone();const c=createG646Controller(scene,spec);
 const panels=ids.map(id=>scene.getObjectByName(spec.hinges[id].baseline.find(n=>n.endsWith('Panel'))));
 for(const closing of [false,true])for(let step=0;step<=110;step++){
  const degrees=closing?110-step:step;
  for(const id of ids){c.setDoor(id,degrees);const node=scene.getObjectByName(id),pose=doorPose(spec.hinges[id],degrees);assert(node.position.distanceTo(new THREE.Vector3(...pose.position))<1e-7);assert(Math.abs(node.rotation.y-pose.yaw)<1e-7);}
  scene.updateMatrixWorld(true);assert(scene.matrix.equals(placement),'Host placement changed');
  if(obb(panels[0]).intersectsOBB(obb(panels[1]),-1e-6))panelPairOverlaps++;
  angleSamples++;
 }
 for(let cycle=0;cycle<50;cycle++)for(const id of ids){assert.equal(c.setDoor(id,720),110);assert.equal(c.setDoor(id,-360),0);assert.equal(c.setDoor(id,NaN),0);assert.equal(c.setDoor(id,Infinity),0);}
 c.openAll({animate:true});for(let frame=0;frame<40;frame++)c.update(1/60);c.closeAll({animate:true});for(let frame=0;frame<40;frame++)c.update(1/60);
 assert(Object.values(c.snapshot().doors).every(v=>v===0));assert.equal(c.snapshot().lowerOfficialMaximum,null);c.dispose();
 rows.push({root_yaw_deg:yaw,open_close_integer_samples:222,repeated_bad_input_cycles:50,passed:true});
}
assert.equal(panelPairOverlaps,0,'Conservative freezer panel envelopes overlap');
const scene=gltf.scene.clone(true),mixer=new THREE.AnimationMixer(scene),clips=[];
for(const id of ids){
 const clip=gltf.animations.find(a=>a.name===id+'_open');assert(clip.tracks.some(t=>t.name.endsWith('.position')));assert(clip.tracks.some(t=>t.name.endsWith('.quaternion')));
 const action=mixer.clipAction(clip);action.setLoop(THREE.LoopOnce,1);action.clampWhenFinished=true;let maxPositionError=0;
 for(const reverse of [false,true])for(let sample=0;sample<=110;sample++){
  const fraction=(reverse?110-sample:sample)/110;action.reset().play();mixer.setTime(clip.duration*fraction);
  const node=scene.getObjectByName(id),q=node.quaternion.clone().normalize(),degrees=Math.abs(2*Math.atan2(q.y,q.w))*180/Math.PI,pose=doorPose(spec.hinges[id],degrees);assert(degrees<=110.0001);maxPositionError=Math.max(maxPositionError,node.position.distanceTo(new THREE.Vector3(...pose.position)));
 }
 assert(maxPositionError<.0001,'Serialized path differs from driver by >0.1mm');mixer.stopAllAction();mixer.uncacheAction(clip);clips.push({door:id,forward_reverse_samples:222,max_position_difference_mm:maxPositionError*1000,passed:true});
}
mixer.uncacheRoot(scene);
const sha=b=>createHash('sha256').update(b).digest('hex');
const report={passed:true,three_revision:THREE.REVISION,asset_sha256:sha(raw),controller_sha256:sha(await read('integration/g646-controller.mjs')),kinematics_sha256:sha(await read('integration/g646-kinematics.mjs')),source_review_sha256:sha(await read('references/installation/followup-20261130.json')),placement_tests:rows,integer_angle_samples:angleSamples,freezer_panel_pair_OBB_overlaps:panelPairOverlaps,serialized_closing_and_opening:clips,official_lower_maximum_deg:null,software_cap_deg:110,geometry_changed:false,scope:'Software/path regressions on actual GLB. OBB is a conservative panel envelope; not factory linkage or installation certification.'};
await fs.writeFile(new URL('qa/freezer-followup.json',base),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));
