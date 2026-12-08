import fs from 'node:fs';import path from 'node:path';import{fileURLToPath,pathToFileURL}from'node:url';import assert from'node:assert/strict';import crypto from'node:crypto';
const R=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..'),vendor=path.join(R,'tools/ovens/vendor/three');
const THREE=await import(pathToFileURL(path.join(vendor,'build/three.module.js'))),{GLTFLoader}=await import(pathToFileURL(path.join(vendor,'examples/jsm/loaders/GLTFLoader.js')));globalThis.ProgressEvent=class{};
const rows=[];
for(const sku of ['MZ385EBTAD','MZ941CLCATD']){
 const f=path.join(R,'models/lg/ovens',sku,'web',sku+'.glb'),b=fs.readFileSync(f);assert.equal(b.readUInt32LE(0),0x46546c67);const n=b.readUInt32LE(12),j=JSON.parse(b.subarray(20,20+n)),bin=b.subarray(28+n);assert(j.images.length>=2&&j.images.every(i=>i.bufferView!==undefined));
 assert(j.animations.some(a=>a.name==='OvenDoorOpen'));assert(j.animations.some(a=>a.name==='WarmingDrawerOpen'));
 j.buffers[0].uri='data:application/octet-stream;base64,'+bin.toString('base64');j.images=[];j.textures=[];for(const m of j.materials){delete m.pbrMetallicRoughness?.baseColorTexture;delete m.emissiveTexture;delete m.normalTexture;delete m.occlusionTexture;}
 const gltf=await new GLTFLoader().parseAsync(JSON.stringify(j),''),root=gltf.scene,door=root.getObjectByName('OvenDoorHinge'),drawer=root.getObjectByName('WarmerDrawer');assert(door&&drawer);root.updateMatrixWorld(true);
 const contract=JSON.parse(fs.readFileSync(path.join(R,'models/lg/ovens',sku,'metadata/contract.json'),'utf8'));
 for(const key of ['official_pivot_mm','official_max_deg','official_axis_translation_mm','official_front_projection_mm'])assert.equal(contract.door[key].value,null);
 assert.equal(contract.warmer.official_travel_mm.value,null);for(let i=0;i<3;i++)assert(Math.abs(door.position.toArray()[i]*1000-contract.motion.pivot_web_mm[i])<.01);
 const rest=drawer.position.clone(),doorRest=door.rotation.clone(),closed=new THREE.Box3().setFromObject(root).getSize(new THREE.Vector3()).toArray();let vertices=0;
 root.traverse(o=>{if(o.isMesh){vertices+=o.geometry.attributes.position.count;assert(o.geometry.attributes.position.array.every(Number.isFinite));}});
 const mixer=new THREE.AnimationMixer(root),dc=gltf.animations.find(a=>a.name==='OvenDoorOpen'),wc=gltf.animations.find(a=>a.name==='WarmingDrawerOpen');
 const wm=wc.tracks.find(t=>t.name.endsWith('.position')),dm=dc.tracks.find(t=>t.name.endsWith('.quaternion'));
 mixer.clipAction(wc).play();mixer.setTime((wm.times[0]+wm.times[wm.times.length-1])/2);root.updateMatrixWorld(true);assert(Math.abs(drawer.position.z-rest.z-.1)<.002,JSON.stringify({sku,at:drawer.position.toArray(),rest:rest.toArray(),times:Array.from(wm.times)}));assert(Math.abs(door.rotation.x-doorRest.x)<.002);mixer.stopAllAction();mixer.setTime(0);
 mixer.clipAction(dc).play();mixer.setTime((dm.times[0]+dm.times[dm.times.length-1])/2);assert(Math.abs(door.rotation.x-Math.PI/4)<.002);assert(drawer.position.distanceTo(rest)<.002);mixer.stopAllAction();
 rows.push({sku,passed:true,vertices,closed_bounds_m:closed,embedded_textures:true,independent_drawer_midpoint_100mm:true,door_midpoint45deg:true,preview_pivot_matches_contract:true,official_mechanism_still_unverified:true,sha256:crypto.createHash('sha256').update(b).digest('hex')});
}
fs.writeFileSync(path.join(R,'docs/ovens-b2b/glb-tests.json'),JSON.stringify({passed:true,records:rows},null,2));console.log('B2B_GLB_TESTS_PASSED',rows.length);
