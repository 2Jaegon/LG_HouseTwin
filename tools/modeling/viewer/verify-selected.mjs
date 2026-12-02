import fs from 'node:fs/promises';import assert from 'node:assert/strict';import{createHash}from'node:crypto';import*as T from'three';import{GLTFLoader}from'three/addons/loaders/GLTFLoader.js';
const sku=process.argv[2],model=sku.split('.')[0],base=new URL('../../../models/lg/refrigerators/'+sku+'/',import.meta.url),read=p=>fs.readFile(new URL(p,base)),spec=JSON.parse(await read('metadata/parts-motion.json')),closed=process.argv.includes('--closed'),kind=closed?'closed':'interactive';
const bytes=await read('web/'+model+'-'+kind+'.glb'),g=await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),'');assert.equal(T.REVISION,'160');let count=0;g.scene.updateMatrixWorld(true);g.scene.traverse(n=>{if(n.isMesh)count++;});
const expected=[...Object.entries(spec.retained_original_parts).map(([id,[lo,hi]])=>({id,lo,hi})),...spec.parts];assert.equal(count,expected.length+spec.editable_graphics.length);
for(const p of expected){const o=g.scene.getObjectByName(p.id);assert(o,p.id);const b=new T.Box3().setFromObject(o),v=[...b.min.toArray(),...b.max.toArray()],want=[p.lo[0],p.lo[2],-p.hi[1],p.hi[0],p.hi[2],-p.lo[1]].map(x=>x/1000);assert(Math.max(...v.map((n,i)=>Math.abs(n-want[i])))<.00005,JSON.stringify({id:p.id,v,want}));}
const size=new T.Box3().setFromObject(g.scene).getSize(new T.Vector3()).toArray();assert(size.every((v,i)=>Math.abs(v-spec.nominal_whd_mm[i]/1000)<.001));assert.equal(g.animations.length,spec.clip_count);
const q={passed:true,sku,stage:spec.stage,three_revision:160,asset_sha256:createHash('sha256').update(bytes).digest('hex'),closed_whd_m:size,shared_parts_checked:expected.length,mesh_count:count,clips:g.animations.length,physical_accuracy_percent:null,actual_browser_UI_verified:false};
if(!closed){
 const {createFridgeController}=await import('../../../tools/modeling/viewer/selected-controller.mjs');const a=g.scene.clone(true),b=g.scene.clone(true),c=createFridgeController(a,spec),d=createFridgeController(b,spec);
 for(const[id,h]of Object.entries(spec.hinges)){
  c.reset();for(let i=0;i<10;i++){assert.equal(c.setDoor(id,720),h.max_deg);assert.equal(c.setDoor(id,-360),0);}c.setDoor(id,h.max_deg/2);assert.equal(c.snapshot().doors[id],h.max_deg/2);
 }
 for(const yaw of [0,90,180,270,360]){
  a.position.set(2,0,-3);a.rotation.y=yaw*Math.PI/180;a.updateMatrix();const placement=a.matrix.clone();c.openAll();for(const id of Object.keys(spec.drawers))c.setDrawer(id,1);if(spec.folding_shelf.available)c.setShelf(1);c.closeAll({animate:true});for(let i=0;i<120;i++)c.update(1/60);a.updateMatrix();assert(a.matrix.equals(placement));assert(Object.values(c.snapshot().doors).every(x=>x===0));assert(Object.values(c.snapshot().drawers).every(x=>x===0));
 }
 assert(Object.values(d.snapshot().doors).every(x=>x===0));c.dispose();d.dispose();const mixer=new T.AnimationMixer(g.scene);
 for(const[id,h]of Object.entries(spec.hinges)){
  const clip=g.animations.find(x=>x.name===id+'_open');assert(clip);assert(clip.tracks.some(t=>t.name.endsWith('.quaternion')));if((h.visualization_motion?.inward_mm||0)||(h.visualization_motion?.forward_mm||0))assert(clip.tracks.some(t=>t.name.endsWith('.position')));const action=mixer.clipAction(clip);action.setLoop(T.LoopOnce,1);action.clampWhenFinished=true;action.play();mixer.setTime(clip.duration);const o=g.scene.getObjectByName(id);assert(Math.abs(2*Math.atan2(o.quaternion.y,o.quaternion.w)-h.sign*h.max_deg*Math.PI/180)<.0001);mixer.stopAllAction();mixer.uncacheAction(clip);
 }mixer.uncacheRoot(g.scene);assert(g.animations.every(c=>c.tracks.every(t=>t.times[0]===0)));Object.assign(q,{individual_doors:Object.keys(spec.hinges).length,drawers:Object.keys(spec.drawers).length,bounded_repeated_inputs:true,root_rotation_preserved:true});
}
await fs.writeFile(new URL('qa/'+(closed?'closed-file-check':'motion-regression')+'.json',base),JSON.stringify(q,null,2)+'\n');console.log(JSON.stringify(q));
