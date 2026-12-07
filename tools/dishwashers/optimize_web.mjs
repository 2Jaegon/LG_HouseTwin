// Keep the editable Blender parts; batch only rigid GLB siblings with one material.
import fs from 'node:fs';import path from 'node:path';import assert from 'node:assert/strict';import {fileURLToPath} from 'node:url';import {createHash} from 'node:crypto';
import * as THREE from '../modeling/viewer/node_modules/three/build/three.module.js';
import {GLTFLoader} from '../modeling/viewer/node_modules/three/examples/jsm/loaders/GLTFLoader.js';
import {GLTFExporter} from '../modeling/viewer/node_modules/three/examples/jsm/exporters/GLTFExporter.js';
import {mergeGeometries} from '../modeling/viewer/node_modules/three/examples/jsm/utils/BufferGeometryUtils.js';
globalThis.FileReader=class{readAsArrayBuffer(blob){blob.arrayBuffer().then(v=>{this.result=v;this.onloadend?.();});}readAsDataURL(blob){blob.arrayBuffer().then(v=>{this.result='data:'+blob.type+';base64,'+Buffer.from(v).toString('base64');this.onloadend?.();});}};
const R=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..'),M=path.join(R,'models/lg/dishwashers');const wanted=new Set(process.argv.slice(2));
const hash=b=>createHash('sha256').update(b).digest('hex');const records=[];
const parse=b=>new GLTFLoader().parseAsync(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),'');
function stats(root){root.updateMatrixWorld(true);let meshes=0,vertices=0,triangles=0;root.traverse(o=>{if(o.isMesh){meshes++;vertices+=o.geometry.attributes.position.count;triangles+=(o.geometry.index?.count??o.geometry.attributes.position.count)/3;}});return{meshes,vertices,triangles,bounds:new THREE.Box3().setFromObject(root).getSize(new THREE.Vector3()).toArray()};}
for(const group of JSON.parse(fs.readFileSync(path.join(M,'shared/geometry-groups.json'))))for(const sku of group.skus){
 if(wanted.size&&!wanted.has(sku))continue;
 for(const kind of ['closed','interactive','open']){
  const file=path.join(M,sku,'web',`${sku}-${kind}.glb`),input=fs.readFileSync(file),g=await parse(input),root=g.scene,before=stats(root);
  const scene=new THREE.Scene();scene.name='Dishwasher';scene.userData={...root.userData};assert(root.matrix.equals(new THREE.Matrix4()));
  scene.add(...root.children.slice());scene.updateMatrixWorld(true);let maxError=0;
  const parents=[];scene.traverse(o=>{if(!o.isMesh)parents.push(o);});
  for(const parent of parents){
   const batches=new Map();for(const o of parent.children){if(!o.isMesh)continue;assert(!o.isSkinnedMesh&&!Array.isArray(o.material));assert(!Object.keys(o.geometry.morphAttributes).length);
    const key=o.material.uuid+'|'+Object.keys(o.geometry.attributes).sort().join(',');if(!batches.has(key))batches.set(key,[]);batches.get(key).push(o);
   }
   let n=0;for(const members of batches.values()){
    const geos=members.map(o=>{o.updateMatrix();const geo=o.geometry.clone().applyMatrix4(o.matrix),a=o.geometry.attributes.position,b=geo.attributes.position;
     for(let i=0;i<a.count;i++){const v=new THREE.Vector3().fromBufferAttribute(a,i).applyMatrix4(o.matrixWorld),w=new THREE.Vector3().fromBufferAttribute(b,i).applyMatrix4(parent.matrixWorld);maxError=Math.max(maxError,v.distanceTo(w));}return geo;});
    const geo=mergeGeometries(geos,false);assert(geo,'incompatible geometry attributes');const mesh=new THREE.Mesh(geo,members[0].material);mesh.name=`Batch_${parent.name||'Root'}_${n++}`;
    mesh.userData={evidence:'visualization_estimate',source_parts:members.flatMap(o=>o.userData.source_parts??[o.name])};
    parent.remove(...members);parent.add(mesh);
   }
  }
  assert(maxError<1e-7,'world-space vertex drift '+maxError);const batched=stats(scene);assert.equal(batched.vertices,before.vertices);assert.equal(batched.triangles,before.triangles);assert(batched.meshes<60);
  const prior=scene.userData.web_optimization;scene.userData.web_optimization={revision:'rigid-material-batches-v1',source_sha256:prior?.source_sha256??hash(input),original_meshes:prior?.original_meshes??before.meshes,web_meshes:batched.meshes,editable_parts_preserved_in_blend:true};
  const output=Buffer.from(await new GLTFExporter().parseAsync(scene,{binary:true,onlyVisible:false,animations:g.animations,trs:true})),check=await parse(output),after=stats(check.scene);
  assert.equal(after.vertices,before.vertices);assert.equal(after.triangles,before.triangles);assert.deepEqual(check.animations.map(a=>a.name).sort(),g.animations.map(a=>a.name).sort());
  before.bounds.forEach((v,i)=>assert(Math.abs(v-after.bounds[i])<1e-6));
  // Reload every serialized position and normal, not just the outer dimensions.
  scene.traverse(o=>{if(!o.isMesh)return;const other=check.scene.getObjectByName(o.name);assert(other?.isMesh,o.name);
   for(const key of ['position','normal']){const a=o.geometry.attributes[key]?.array,b=other.geometry.attributes[key]?.array;assert(a&&b&&a.length===b.length,key);for(let i=0;i<a.length;i++)assert(Math.abs(a[i]-b[i])<1e-7,key+' roundtrip');}
  });
  const backup=path.join(R,'tmp/dishwasher-pre-optimized',`${sku}-${kind}.glb`);fs.mkdirSync(path.dirname(backup),{recursive:true});if(!fs.existsSync(backup))fs.writeFileSync(backup,input);
  fs.writeFileSync(file+'.tmp',output);fs.renameSync(file+'.tmp',file);
  records.push({sku,kind,source_sha256:scene.userData.web_optimization.source_sha256,sha256:hash(output),original_meshes:scene.userData.web_optimization.original_meshes,web_meshes:after.meshes,triangles:after.triangles,vertices:after.vertices,max_world_vertex_error_m:maxError,all_serialized_positions_and_normals_checked:true,clips:check.animations.map(a=>a.name),passed:true});
 }
 console.log('OPTIMIZED_AND_RELOADED',sku);
}
const report={passed:records.length===(wanted.size||21)*3,glb_count:records.length,editable_source_modified:false,geometry_decimated:false,material_and_assembly_batches_only:true,records};
fs.writeFileSync(path.join(R,'docs/dishwashers',wanted.size?'optimization-representative-tests.json':'optimization-tests.json'),JSON.stringify(report,null,2));
