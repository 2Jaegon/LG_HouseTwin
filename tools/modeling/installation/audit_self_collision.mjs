import fs from 'node:fs';import path from 'node:path';import {fileURLToPath,pathToFileURL} from 'node:url';import crypto from 'node:crypto';
import '../kimchi/viewer/node-image-metadata.mjs';import {GLTFLoader} from '../viewer/node_modules/three/examples/jsm/loaders/GLTFLoader.js';
import {attachRig} from './rig-adapter.mjs';import {groupCrossing} from './self-collision.mjs';
globalThis.ProgressEvent??=class{constructor(t,p={}){Object.assign(this,p)}};
const R=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../..'),D=path.join(R,'docs/modeling/motion-self-collision-20261208'),registry=JSON.parse(fs.readFileSync(path.join(R,'docs/modeling/installation-20261204/registry.json'))),rows=[];
fs.mkdirSync(D,{recursive:true});const selected=process.argv.slice(2);
for(const row of registry.models.filter(r=>!selected.length||selected.includes(r.model))){
 const bytes=fs.readFileSync(path.join(R,row.model_path,row.asset));if(crypto.createHash('sha256').update(bytes).digest('hex')!==row.asset_sha256)throw Error('Asset mismatch');
 const gltf=await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),''),mo=JSON.parse(fs.readFileSync(path.join(R,row.model_path,'metadata/parts-motion.json'))),module=await import(pathToFileURL(path.join(R,row.controller))),rig=attachRig(gltf.scene,gltf.animations,mo,module,row),doors=rig.controls.filter(c=>c.kind==='rotation'),drawers=rig.controls.filter(c=>c.kind==='translation'),kimchi=row.category==='kimchi-refrigerators';
 function rawDoors(){for(const d of doors.filter(d=>!d.parent)){if(kimchi)rig.native.set(d.id,1);else if(mo.hinges)rig.native.setDoor(d.id,d.max);else rig.native.setDoor(d.max);}rig.root.updateMatrixWorld(true);}
 function rawPull(id){const p=mo.drawers?.[id]?.parent;if(p&&mo.drawers[p])rawPull(p);if(kimchi)rig.native.set(id,1);else rig.native.setDrawer(id,1);}
 function crossings(){rig.root.updateMatrixWorld(true);const out=[];for(const d of drawers)for(const door of doors){const hit=groupCrossing(rig.root.getObjectByName(d.id),rig.root.getObjectByName(door.id));if(hit)out.push({drawer:d.id,door:door.id,...hit});}return out;}
 // Diagnostic-only bypass recreates the previously delivered simultaneous pose.
 rawDoors();for(const d of drawers)rawPull(d.id);const before=crossings();rig.reset();rawDoors();const rest=crossings();rig.reset();
 const started=performance.now();rig.all(1);const elapsed=performance.now()-started,after=crossings(),safety=structuredClone(rig.motionSafety),accepted={...rig.values};
 if(after.length)throw Error('Guarded crossings remain '+row.sku+' '+JSON.stringify(after[0]));
 const data={sku:row.sku,asset_sha256:row.asset_sha256,raw_full_extension_crossings:before,open_doors_closed_drawers_crossings:rest,guarded_crossings:after,accepted_fractions:accepted,motion_safety:safety,first_guarded_all_open_ms:elapsed,scope:'Rendered triangle surface crossings; continuous linear drawer movement tested by SAT guard. Fixed open-door pose; current source/runtime motion matches active metadata. Earlier source and GLB versions preserved. Not real hinge geometry or official drawer travel.',physical_installation:'needs_verification'};
 rows.push(data);fs.writeFileSync(path.join(D,'audit.json'),JSON.stringify({model_count:rows.length,models:rows,raw_affected_models:rows.filter(r=>r.raw_full_extension_crossings.length).length,guarded_affected_models:rows.filter(r=>r.guarded_crossings.length).length,previous_GLB_versions_preserved:true,real_installation_approved:false},null,2)+'\n');
 console.log('AUDIT',row.sku,'raw',before.length,'rest',rest.length,'guarded',after.length,'limited',Object.keys(safety.by_control).length,'ms',Math.round(elapsed));rig.dispose();
}
