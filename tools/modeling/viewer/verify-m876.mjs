import fs from 'node:fs/promises';import assert from 'node:assert/strict';import {createHash} from 'node:crypto';import * as T from 'three';import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {createM876Controller} from '../../../models/lg/refrigerators/M876GBB582.AKOR/integration/m876-controller.mjs';
const base=new URL('../../../models/lg/refrigerators/M876GBB582.AKOR/',import.meta.url),read=p=>fs.readFile(new URL(p,base)),spec=JSON.parse(await read('metadata/parts-motion.json'));
const raw=await read('web/M876GBB582-interactive.glb'),g=await new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'');assert.equal(T.REVISION,'160');assert.equal(g.animations.length,16);
assert.equal(g.scene.getObjectByName('door_magic_left').parent.name,'door_upper_left');assert.equal(g.scene.getObjectByName('door_magic_right').parent.name,'door_upper_right');
const a=g.scene.clone(true),b=g.scene.clone(true),c=createM876Controller(a,spec),other=createM876Controller(b,spec);assert.throws(()=>createM876Controller(a,spec),/already bound/);
let meshCount=0;a.traverse(o=>{if(o.isMesh)meshCount++});assert.equal(meshCount,20+spec.parts.length+(spec.blender_only_graphics||[]).length);
const size=new T.Box3().setFromObject(a).getSize(new T.Vector3());assert(Math.abs(size.x-.914)<.001&&Math.abs(size.y-1.86)<.001&&Math.abs(size.z-.918)<.001,JSON.stringify(size));
for(const p of spec.parts){const box=new T.Box3().setFromObject(a.getObjectByName(p.id));const expected=[p.lo[0],p.lo[2],-p.hi[1],p.hi[0],p.hi[2],-p.lo[1]].map(v=>v/1000),actual=[...box.min.toArray(),...box.max.toArray()];assert(Math.max(...actual.map((v,i)=>Math.abs(v-expected[i])))<.00005,'Shared part differs '+p.id);}
for(const side of ['left','right']){c.reset();c.openMagic(side);assert.equal(c.snapshot().doors['door_upper_'+side],0);assert.equal(c.snapshot().doors['door_magic_'+side],100);const pane=a.getObjectByName('door_magic_'+side),before=pane.getWorldPosition(new T.Vector3());c.setDoor('door_upper_'+side,55);const after=pane.getWorldPosition(new T.Vector3());assert(before.distanceTo(after)>.005,'Outer hinge does not follow main door');assert.equal(c.snapshot().doors['door_magic_'+side],100);}
c.reset();a.position.set(2,0,-3);a.rotation.y=Math.PI/2;a.updateMatrix();const placement=a.matrix.clone();
for(let repeat=0;repeat<50;repeat++)for(const[id,d]of Object.entries(spec.hinges)){assert.equal(c.setDoor(id,720),d.max_deg);assert.equal(c.setDoor(id,-360),0);}
c.openAll({animate:true});for(let f=0;f<50;f++)c.update(1/60);for(const id of Object.keys(spec.drawers)){c.setDrawer(id,1);assert.equal(c.snapshot().drawers[id],1);}
c.closeAll({animate:true});for(let f=0;f<50;f++)c.update(1/60);assert(Object.values(c.snapshot().doors).every(v=>v===0));assert(Object.values(c.snapshot().drawers).every(v=>v===0));a.updateMatrix();assert(a.matrix.equals(placement));assert(Object.values(other.snapshot().doors).every(v=>v===0));
c.setKnockOn(true);assert.equal(other.snapshot().knockOn,false);c.reset();c.dispose();other.dispose();
const clipRows=[];const mixer=new T.AnimationMixer(g.scene);
for(const[id,d]of Object.entries(spec.hinges)){
 const n=g.scene.getObjectByName(id),clip=g.animations.find(x=>x.name===id+'_open');assert(clip);const action=mixer.clipAction(clip);action.setLoop(T.LoopOnce,1);action.clampWhenFinished=true;action.play();
 for(const fraction of [0,.5,1]){mixer.setTime(clip.duration*fraction);const q=n.quaternion.clone().normalize(),degrees=2*Math.atan2(q.y,q.w)*180/Math.PI;assert(Math.abs(degrees)<=d.max_deg+.001);if(fraction===1)assert(Math.abs(degrees-d.sign*d.max_deg)<.001);}
 mixer.stopAllAction();mixer.uncacheAction(clip);clipRows.push({door:id,official_max_deg:d.official_max_deg,software_cap_deg:d.max_deg,passed:true});
}
mixer.uncacheRoot(g.scene);
// Body-only front rays must hit the rear wall rather than a blocked front mass.
const body=g.scene.getObjectByName('BodyCase');g.scene.updateMatrixWorld(true);const rays=[];
for(const[x,y]of [[0,1.5],[-.2,.4],[.2,.4]]){const ray=new T.Raycaster(new T.Vector3(x,y,1),new T.Vector3(0,0,-1));const hits=ray.intersectObject(body,false);assert(hits.length&&hits[0].point.z<-.35);rays.push({x,y,first_body_z_m:hits[0].point.z,passed:true});}
const sha=x=>createHash('sha256').update(x).digest('hex');const report={passed:true,three_revision:T.REVISION,asset_sha256:sha(raw),controller_sha256:sha(await read('integration/m876-controller.mjs')),mesh_count:meshCount,animation_clips:16,shared_parts_checked:spec.parts.length,closed_whd_m:size.toArray(),nested_outer_doors_verified:true,independent_instances:true,root_yaw_preserved:true,drawers_tested:9,door_clip_tests:clipRows,hollow_body_rays:rays,visual_scores_assigned:false,limits:['Lower/outer limits are software caps, not official stops','Fixed pivots are reconstructed, not factory hinge measurements','Physical material matching and manufacture tolerances are not certified by this runtime test']};
await fs.writeFile(new URL('qa/motion-regression.json',base),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));
