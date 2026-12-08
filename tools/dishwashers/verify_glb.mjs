import fs from 'node:fs';import path from 'node:path';import assert from 'node:assert/strict';import {fileURLToPath} from 'node:url';
import * as THREE from '../modeling/viewer/node_modules/three/build/three.module.js';
import {GLTFLoader} from '../modeling/viewer/node_modules/three/examples/jsm/loaders/GLTFLoader.js';
import {createHash} from 'node:crypto';
const ROOT=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..');
const M=path.join(ROOT,'models/lg/dishwashers');const groups=JSON.parse(fs.readFileSync(path.join(M,'shared/geometry-groups.json')));const records=[];
const requested=new Set(process.argv.slice(2));
const near=(a,b,t=1e-5)=>assert(Math.abs(a-b)<t,`${a} != ${b}`);
for(const group of groups)for(const sku of group.skus){
 if(requested.size&&!requested.has(sku))continue;
 const meta=JSON.parse(fs.readFileSync(path.join(M,sku,'metadata/contract.json')));const assets={};
 for(const kind of ['closed','interactive','open']){
  const file=path.join(M,sku,'web',`${sku}-${kind}.glb`),buffer=fs.readFileSync(file);assert.equal(buffer.toString('ascii',0,4),'glTF');assert.equal(buffer.readUInt32LE(8),buffer.length);
  const raw=JSON.parse(buffer.toString('utf8',20,20+buffer.readUInt32LE(12)));assert.equal(raw.asset.version,'2.0');
  const gltf=await new GLTFLoader().parseAsync(buffer.buffer.slice(buffer.byteOffset,buffer.byteOffset+buffer.byteLength),'');const root=gltf.scene;root.updateMatrixWorld(true);
  const box=new THREE.Box3().setFromObject(root),size=box.getSize(new THREE.Vector3()).toArray();let meshes=0,triangles=0;const colors=new Set();
  root.traverse(o=>{assert(o.matrixWorld.determinant()>0,'negative or zero scale '+o.name);if(!o.isMesh)return;meshes++;const pos=o.geometry.attributes.position;for(let n=0;n<pos.array.length;n++)assert(Number.isFinite(pos.array[n]));triangles+=(o.geometry.index?.count??pos.count)/3;if(o.material.name==='finish')colors.add('#'+o.material.color.getHexString());});
  assert(meshes>=10&&triangles>30000);assert(root.getObjectByName('DoorHinge'));for(const k of Object.keys(meta.motion.preview.rack_travel_m))assert(root.getObjectByName('Rack_'+k));
  if(kind!=='open')size.forEach((v,i)=>near(v,[.598,.815,.567][i],.00015));
  if(kind==='interactive'){
   const names=gltf.animations.map(a=>a.name);assert(names.includes('DoorOpen'));assert.equal(names.includes('AutoDry'),meta.motion.auto_open.value);for(const k of Object.keys(meta.motion.preview.rack_travel_m))assert(names.includes('Rack_'+k));
   for(const clip of gltf.animations){
    const clone=root.clone(true),mixer=new THREE.AnimationMixer(clone);const action=mixer.clipAction(clip);action.setLoop(THREE.LoopOnce,1);action.clampWhenFinished=true;action.play();mixer.setTime(clip.duration);clone.updateMatrixWorld(true);
    if(clip.name==='DoorOpen')near(clone.getObjectByName('DoorHinge').rotation.x,Math.PI/2);
    if(clip.name==='AutoDry')near(clone.getObjectByName('DoorHinge').rotation.x,Math.PI/18);
    if(clip.name.startsWith('Rack_'))near(clone.getObjectByName(clip.name).position.z,meta.motion.preview.rack_travel_m[clip.name.slice(5)]);
   }
   const a=root.clone(true),b=root.clone(true);a.getObjectByName('DoorHinge').rotation.x=Math.PI/2;near(b.getObjectByName('DoorHinge').rotation.x,0);
   assert.equal(meta.motion.max_angle_deg.value,null);assert.equal(meta.motion.rack_travel_mm.value,null);
   assert.equal(meta.motion.axis.value,null);assert.equal(meta.motion.auto_angle_deg.value,null);
   for(const [key,envelope] of Object.entries(meta.motion.preview.rack_envelopes_m)){
    const rack=root.getObjectByName('Rack_'+key),bb=new THREE.Box3().setFromObject(rack);
    bb.min.toArray().forEach((v,i)=>assert(v>=envelope.min[i]-.0001,sku+' '+key+' min '+i+' '+v));
    bb.max.toArray().forEach((v,i)=>assert(v<=envelope.max[i]+.0001,sku+' '+key+' max '+i+' '+v));
   }
  }
  assert([...colors].every(c=>c.toLowerCase()===meta.finish.hex_approx.toLowerCase()),sku+' finish '+[...colors]);
  let geometry_fingerprint=null;
  if(kind==='closed'){
    const parts=[];root.traverse(o=>{if(!o.isMesh)return;const pos=o.geometry.attributes.position,points=[];const v=new THREE.Vector3();for(let n=0;n<pos.count;n++){v.fromBufferAttribute(pos,n).applyMatrix4(o.matrixWorld);points.push(v.toArray().map(x=>x.toFixed(6)).join(','));}points.sort();parts.push(createHash('sha256').update(points.join(';')).digest('hex'));});parts.sort();geometry_fingerprint=createHash('sha256').update(parts.join(';')).digest('hex');
  }
  assets[kind]={bytes:buffer.length,sha256:createHash('sha256').update(buffer).digest('hex'),meshes,triangles,size_m:size,clips:gltf.animations.map(a=>a.name),finish_hex:[...colors],node_count:raw.nodes.length,geometry_fingerprint};
 }
 records.push({sku,group:group.id,assets,passed:true});
 console.log('GLB_QA_PASSED',sku);
}
const fingerprints=new Set(records.map(r=>r.assets.closed.geometry_fingerprint));
const report={passed:records.length===(requested.size||21),sku_count:records.length,glb_count:records.length*3,unique_geometry_count:fingerprints.size,fingerprint_method:'closed assembly vertex positions in world coordinates at 1 micrometer precision; ignores material, node names and metadata',engine:'actual Three.js 0.160.0 GLTFLoader',records};fs.writeFileSync(path.join(ROOT,'docs/dishwashers/'+(requested.size?'glb-representative-tests.json':'glb-tests.json')),JSON.stringify(report,null,2));
