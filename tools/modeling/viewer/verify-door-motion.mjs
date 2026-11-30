// Regression against the actual exported GLB, not a mock geometry.
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {applyDoorDegrees} from './door-motion.mjs';
import {doorPose} from '../../../models/lg/refrigerators/G646GBB341.AKOR/integration/g646-kinematics.mjs';

const modelUrl=new URL('../../../models/lg/refrigerators/G646GBB341.AKOR/',import.meta.url);
const spec=JSON.parse(await fs.readFile(new URL('metadata/parts-motion.json',modelUrl),'utf8'));
async function readGLB(name){const b=await fs.readFile(new URL(`web/G646GBB341-${name}.glb`,modelUrl));return new GLTFLoader().parseAsync(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),'');}
const gltf=await readGLB('interactive');
const report={asset:'G646GBB341-interactive.glb',viewer_helper:'door-motion.mjs',degrees_contract:'Absolute, clamped; Blender Z sign preserved on GLB Y',doors:[],static_files:[]};
const sha=async url=>createHash('sha256').update(await fs.readFile(url)).digest('hex');
report.asset_sha256=await sha(new URL('web/G646GBB341-interactive.glb',modelUrl));
report.helper_sha256=await sha(new URL('./door-motion.mjs',import.meta.url));
report.viewer_html_sha256=await sha(new URL('./index.html',import.meta.url));
for(const[id,d]of Object.entries(spec.hinges)){
 const door=gltf.scene.getObjectByName(id),panel=gltf.scene.getObjectByName(d.baseline.find(n=>n.endsWith('Panel')));
 assert(door&&panel,id);assert.equal(d.max_deg,110);assert.equal(d.official_max_deg,id.includes('upper')?110:null);
 for(const [other,desc]of Object.entries(spec.hinges))applyDoorDegrees(gltf.scene.getObjectByName(other),desc,0);
 gltf.scene.updateMatrixWorld(true);
 const center=()=>new THREE.Box3().setFromObject(panel).getCenter(new THREE.Vector3());
 const closed=center();const samples=[];
 for(const requested of [-360,0,27.5,55,82.5,110,126,360,720]){
  const degrees=applyDoorDegrees(door,d,requested);gltf.scene.updateMatrixWorld(true);const c=center();
  const expected=Math.max(0,Math.min(110,requested));assert.equal(degrees,expected);
  if(degrees>0)assert(c.z>closed.z,`${id}: opens into cabinet at ${degrees}deg`);
  const q=new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,1,0),d.sign*degrees*Math.PI/180);
  assert(door.quaternion.angleTo(q)<1e-6,`${id}: wrong sign/axis`);
  samples.push({requested,clamped:degrees,panel_center_glb_m:c.toArray()});
 }
 const end=door.quaternion.clone();for(let i=0;i<100;i++)applyDoorDegrees(door,d,720);
 assert(door.quaternion.angleTo(end)<1e-6,`${id}: rotation accumulated`);
 const child=door.children.find(c=>c.name.includes('gasket'));assert(child,`${id}: gasket not parented`);
 // Serialized animation must agree with the same actual viewer helper.
 const clip=gltf.animations.find(a=>a.name===id+'_open');assert(clip);
 const mixer=new THREE.AnimationMixer(gltf.scene),action=mixer.clipAction(clip);action.setLoop(THREE.LoopOnce,1);action.clampWhenFinished=true;action.play();
 const animation=[];
 for(const fraction of [0,.25,.5,.75,1]){
  mixer.setTime(clip.duration*fraction);gltf.scene.updateMatrixWorld(true);
  const actual=door.quaternion.clone().normalize();const radians=2*Math.atan2(actual.y,actual.w);
  const actualPosition=door.position.clone();
  const degrees=Math.abs(radians*180/Math.PI);assert(degrees<=110.0001);
  if(fraction===1)assert(Math.abs(degrees-110)<.001);
  applyDoorDegrees(door,d,degrees);assert(door.quaternion.angleTo(actual)<1e-5,`${id}: viewer/clip mismatch at ${fraction}: ${radians*180/Math.PI}`);
  assert(door.position.distanceTo(actualPosition)<.0001,`${id}: serialized translation differs from controller`);
  animation.push({fraction,actual_signed_degrees:radians*180/Math.PI,translation_glb_m:actualPosition.toArray()});
 }
 mixer.stopAllAction();mixer.uncacheRoot(gltf.scene);
 report.doors.push({id,official_max_deg:d.official_max_deg,software_cap_deg:110,range_status:d.range_status,samples,animation,repeated_input_count:100,passed:true});
}
const fold=gltf.scene.getObjectByName(spec.mullion.node),foldClip=gltf.animations.find(a=>a.name==='mullion_fold');assert(foldClip);
const foldMixer=new THREE.AnimationMixer(gltf.scene),foldAction=foldMixer.clipAction(foldClip);foldAction.setLoop(THREE.LoopOnce,1);foldAction.clampWhenFinished=true;foldAction.play();
const leftClip=gltf.animations.find(a=>a.name==='door_upper_left_open'),leftAction=foldMixer.clipAction(leftClip);leftAction.setLoop(THREE.LoopOnce,1);leftAction.clampWhenFinished=true;leftAction.play();
report.mullion=[];
for(const fraction of [0,.1,.25,.5,1]){foldMixer.setTime(foldClip.duration*fraction);const angle=Math.abs(gltf.scene.getObjectByName('door_upper_left').rotation.y)*180/Math.PI;const expected=new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,1,0),Math.min(angle/25,1)*spec.mullion.fold_deg*Math.PI/180);assert(fold.quaternion.clone().normalize().angleTo(expected)<1e-5,'Serialized mullion/controller timing differs');assert(Math.abs(fold.position.z+.0035)<.0001,'Mullion closed local anchor changed');report.mullion.push({fraction,left_door_degrees:angle,passed:true});}
foldMixer.stopAllAction();foldMixer.uncacheRoot(gltf.scene);
for(const name of ['closed','open','upper-open']){
 const g=await readGLB(name);
 for(const[id,d]of Object.entries(spec.hinges)){
  const door=g.scene.getObjectByName(id),degrees=name==='open'||name==='upper-open'&&id.includes('upper')?110:0;
  const expected=new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,1,0),d.sign*degrees*Math.PI/180);
  assert(door.quaternion.clone().normalize().angleTo(expected)<1e-5,`${name}: ${id} static pose differs`);
  assert(door.position.distanceTo(new THREE.Vector3(...doorPose(d,degrees).position))<.0001,`${name}: ${id} static translation differs`);
 }
 report.static_files.push({name,passed:true});
}
report.passed=true;report.limitation='Lower 110deg is a provisional software cap. Guide-constrained translation is a virtual two-axis display reconstruction; internal factory linkage dimensions are not published.';
await fs.writeFile(new URL('qa/viewer-door-regression.json',modelUrl),JSON.stringify(report,null,2)+'\n');
console.log(`PASS: ${report.doors.length} actual GLB doors: outward sign, 0..110 clamp, no accumulation, clip parity; ${report.static_files.length} static GLBs.`);
