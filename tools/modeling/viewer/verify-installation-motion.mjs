// Actual exported geometry, rather than a hand-drawn door box.
import fs from 'node:fs/promises';import assert from 'node:assert/strict';import {createHash} from 'node:crypto';
import * as THREE from 'three';import {OBB} from 'three/addons/math/OBB.js';import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {createG646Controller} from '../../../models/lg/refrigerators/G646GBB341.AKOR/integration/g646-controller.mjs';
const base=new URL('../../../models/lg/refrigerators/G646GBB341.AKOR/',import.meta.url);
const spec=JSON.parse(await fs.readFile(new URL('metadata/parts-motion.json',base),'utf8'));const raw=await fs.readFile(new URL('web/G646GBB341-interactive.glb',base));
const g=await new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'');const c=createG646Controller(g.scene,spec);
const box=(names)=>{const b=new THREE.Box3();for(const name of names)b.union(new THREE.Box3().setFromObject(g.scene.getObjectByName(name)));return b;};
const obb=o=>{o.geometry.computeBoundingBox();return new OBB().fromBox3(o.geometry.boundingBox).applyMatrix4(o.matrixWorld);};
const fixed=spec.parts.filter(p=>!p.parent&&/wall|flange/.test(p.id)).map(p=>g.scene.getObjectByName(p.id));const results=[],intersections=[];
for(const[id,d]of Object.entries(spec.hinges)){
 c.reset();g.scene.updateMatrixWorld(true);const closed=box(d.baseline),left=d.sign<0;let maxEarly=0;
 for(let deg=0;deg<=110;deg++){
  c.setDoor(id,deg);g.scene.updateMatrixWorld(true);const b=box(d.baseline);const side=(left?closed.min.x-b.min.x:b.max.x-closed.max.x)*1000;
  if(deg<=90)maxEarly=Math.max(maxEarly,side);
  for(const name of d.baseline)for(const wall of fixed){const mesh=g.scene.getObjectByName(name);if(mesh.isMesh&&obb(mesh).intersectsOBB(obb(wall),-1e-6))intersections.push({door:id,deg,moving:name,fixed:wall.name});}
 }
 const open=box(d.baseline);results.push({door:id,maximum_side_projection_0_to_90_mm:maxEarly,side_projection_110_mm:(left?closed.min.x-open.min.x:open.max.x-closed.max.x)*1000,forward_from_rear_line_110_mm:(open.max.z-closed.min.z)*1000,lower_official_maximum:d.official_max_deg});
}
c.dispose();
assert.equal(intersections.length,0,'Door overlaps source cabinet jamb');
for(const row of results){assert(row.maximum_side_projection_0_to_90_mm<.1,'Outward motion before 90 degrees');assert(Math.abs(row.side_projection_110_mm-135)<.5,'G646 guide side projection');assert(Math.abs(row.forward_from_rear_line_110_mm-442)<.1,'G646 guide forward projection');}
const report={asset_sha256:createHash('sha256').update(raw).digest('hex'),results,source_jamb_envelope_intersections:intersections,limits:['Mesh OBB overlap is conservative, especially for hollow original door frames','Derived display-path geometry is not manufacturer linkage data','Lower actual maximum remains unconfirmed'],passed:intersections.length===0};
await fs.writeFile(new URL('qa/installation-motion.json',base),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify({...report,source_jamb_envelope_intersections:intersections.slice(0,12),intersection_count:intersections.length}));
