// Fit the visible endpoint envelope to the exact G646 installation plan.
// These virtual-axis dimensions are derived, never factory hinge measurements.
import fs from 'node:fs/promises';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const base=new URL('../../../models/lg/refrigerators/G646GBB341.AKOR/',import.meta.url);
const spec=JSON.parse(await fs.readFile(new URL('metadata/parts-motion.json',base),'utf8'));
const bytes=await fs.readFile(new URL('web/G646GBB341-closed.glb',base));
const g=await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),'');g.scene.updateMatrixWorld(true);
const result={revision:'g646-guide-path-v1',basis:'G646_03.png:110deg,135mm side projection,442mm projection from rear door line,66mm thickness',engineering_linkage_claim:false,profile_scope:'G646 only; not a generic built-in or freestanding profile',by_door:{}};
for(const[id,d]of Object.entries(spec.hinges)){
 const node=g.scene.getObjectByName(id);const box=new THREE.Box3();for(const name of d.baseline)box.union(new THREE.Box3().setFromObject(g.scene.getObjectByName(name)));
 const left=d.sign<0;const origin=node.position.clone();const q=new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,1,0),d.sign*110*Math.PI/180);
 const corners=[];for(const x of [box.min.x,box.max.x])for(const z of [box.min.z,box.max.z])corners.push(new THREE.Vector3(x,origin.y,z).sub(origin).applyQuaternion(q).add(origin));
 const rawSide=(left?box.min.x-Math.min(...corners.map(v=>v.x)):Math.max(...corners.map(v=>v.x))-box.max.x)*1000;
 const rawForward=(Math.max(...corners.map(v=>v.z))-box.min.z)*1000;
 const inward=rawSide-135,forward=442-rawForward;
 const thickness=(box.max.z-box.min.z)*1000;
 if(!(inward>thickness&&forward>0))throw new Error('Unexpected source panel dimensions');
 result.by_door[id]={type:'guide_constrained_virtual_two_axis',closed_position_glb_m:origin.toArray(),panel_width_mm:(box.max.x-box.min.x)*1000,panel_thickness_mm:thickness,guide_angle_deg:110,target_side_projection_mm:135,target_forward_from_rear_mm:442,inward_end_mm:inward,forward_end_mm:forward,virtual_arc_coeff_mm:[(inward+forward)/2,(inward-forward)/2],numerical_parameters_status:'Derived from source panel bounds and published plan endpoint; intermediate angle law is reconstructed',official_technology_scope:id.includes('upper')?'Exact-model Zero Clearance hinge and upper limit confirmed; numerical axis geometry not published':'G646 installation-envelope reconstruction only; lower hinge geometry and official maximum not independently confirmed'};
}
await fs.writeFile(new URL('metadata/hinge-motion.json',base),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
