import fs from 'node:fs';import path from 'node:path';import crypto from 'node:crypto';import {fileURLToPath} from 'node:url';
import * as THREE from '../../viewer/node_modules/three/build/three.module.js';import {GLTFLoader} from '../../viewer/node_modules/three/examples/jsm/loaders/GLTFLoader.js';
import {createKimchiController,conservativeSweep,snapshot,allMeshBoxes} from './kimchi-controller.mjs';
globalThis.ProgressEvent??=class{constructor(type,props={}){this.type=type;Object.assign(this,props);}};
const R=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../../..'),read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
const exterior=process.argv.includes('--exterior'),results=[];
for(const c of read(path.join(R,'docs/modeling/kimchi-20261203/selection.json')).models){
 const m=path.join(R,'models/lg/kimchi-refrigerators',c.sku),p=path.join(m,'web',c.model+(exterior?'-closed.glb':'-interactive.glb')),buffer=fs.readFileSync(p);if(buffer.slice(0,4).toString()!=='glTF')throw Error('Not real GLB');
 const gltf=await new GLTFLoader().parseAsync(buffer.buffer.slice(buffer.byteOffset,buffer.byteOffset+buffer.byteLength),'');gltf.scene.updateMatrixWorld(true);const size=new THREE.Box3().setFromObject(gltf.scene).getSize(new THREE.Vector3()).multiplyScalar(1000),actual=[size.x,size.y,size.z],error=actual.map((v,i)=>Math.abs(v-c.whd_mm[i]));if(Math.max(...error)>1)throw Error(c.sku+' dimension mismatch '+actual);
 const row={sku:c.sku,actual_glb_bytes:buffer.length,asset_sha256:crypto.createHash('sha256').update(buffer).digest('hex'),revision:THREE.REVISION,closed_whd_mm:actual,official_whd_mm:c.whd_mm,dimension_error_mm:error,geometry_scope:'same nominal outer-envelope datum; file check, not physical tolerance',stage:exterior?'closed_exterior_WIP':'motion_revision'};
 if(!exterior){
  const motion=read(path.join(m,'metadata/parts-motion.json')),a=createKimchiController(gltf.scene,gltf.animations,motion),clone=gltf.scene.clone(true),b=createKimchiController(clone,gltf.animations,motion);if(gltf.animations.length!==Object.keys(motion.nodes).length)throw Error('clip mismatch');
  for(const name of Object.keys(motion.nodes)){a.reset();const rest=snapshot(a);a.set(name,99);if(a.values[name]!==1||Object.values(b.values).some(v=>v!==0))throw Error('clone/clamp failed');a.set(name,-99);if(a.values[name]!==0)throw Error('min clamp failed');for(let i=0;i<5;i++)a.set(name,1);a.reset();if(JSON.stringify(rest.transforms)!==JSON.stringify(snapshot(a).transforms))throw Error('reset drift');}
  for(const yaw of [0,Math.PI/2,Math.PI,Math.PI*1.5,Math.PI*2]){a.root.rotation.y=yaw;a.all(1);a.reset();}
  a.root.rotation.y=0;a.reset();
  const meshes=allMeshBoxes(a.root);const shapes=meshes.map(p=>({id:p.node.name,parent:p.node.parent.name,local_aabb_m:[p.box.min.toArray(),p.box.max.toArray()],closed_world_matrix:p.node.matrixWorld.toArray(),accessory:!!p.node.userData.accessory}));
  if(new Set(shapes.map(p=>p.id)).size!==shapes.length)throw Error('Duplicate mesh ID');
  fs.writeFileSync(path.join(m,'metadata/inspection-shapes.json'),JSON.stringify({sku:c.sku,asset_sha256:row.asset_sha256,units:'m',up:'Y',front:'+Z',origin:'floor_center',approximation:'Actual mesh local AABBs, hollow regions over-included; not manufacturer solid or physical tolerance',shapes},null,2)+'\n');
  const poses=[];for(const state of ['closed','open']){a.all(state==='open'?1:0);const bounds={};a.root.traverse(o=>{if(!o.isMesh)return;const v=o.geometry.attributes.position,box=new THREE.Box3();for(let i=0;i<v.count;i++)box.expandByPoint(new THREE.Vector3().fromBufferAttribute(v,i).applyMatrix4(o.matrixWorld));bounds[o.name]=[box.min.toArray(),box.max.toArray()];});poses.push({state,transforms:snapshot(a).transforms,actual_vertex_world_bounds_glb_m:bounds});}
  fs.writeFileSync(path.join(m,'qa/render-poses.json'),JSON.stringify({source_glb:'web/'+c.model+'-interactive.glb',source_sha256:row.asset_sha256,poses},null,2)+'\n');a.reset();
  const sweep=conservativeSweep(a,[{id:'synthetic_front_island',box:new THREE.Box3(new THREE.Vector3(-1,0,c.whd_mm[2]/2000+.45),new THREE.Vector3(1,1.2,c.whd_mm[2]/2000+.7))}]);row.motion={independent_nodes:Object.keys(motion.nodes),serialized_clips:gltf.animations.length,repeated_clamp_reset:true,two_clone_independence:true,root_yaw_reset:true,sweep,physical_installation:'needs_verification'};a.dispose();b.dispose();
 }
 fs.writeFileSync(path.join(m,'qa',exterior?'closed-file-check.json':'regression.json'),JSON.stringify(row,null,2)+'\n');results.push(row);console.log('PASS',c.sku);
}
fs.writeFileSync(path.join(R,'docs/modeling/kimchi-20261203',exterior?'closed-file-checks.json':'regressions.json'),JSON.stringify({models:results,model_count:results.length,physical_accuracy_percent:null},null,2)+'\n');
