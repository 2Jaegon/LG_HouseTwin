// Conservative OBB screen against actual GLB mesh envelopes; not a physical
// compound-hinge certification. Gasket contact and shared panel edges excluded.
import fs from 'node:fs/promises';
import * as THREE from 'three';
import {OBB} from 'three/addons/math/OBB.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {createG646Controller} from '../../../models/lg/refrigerators/G646GBB341.AKOR/integration/g646-controller.mjs';
const base=new URL('../../../models/lg/refrigerators/G646GBB341.AKOR/',import.meta.url);
const spec=JSON.parse(await fs.readFile(new URL('metadata/parts-motion.json',base),'utf8'));
const raw=await fs.readFile(new URL('web/G646GBB341-interactive.glb',base));const g=await new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'');
const c=createG646Controller(g.scene,spec);
const stationary=spec.parts.filter(p=>!p.parent&&(/wall|back|ceiling|floor|flange|shelf_.*glass/.test(p.id))).map(p=>g.scene.getObjectByName(p.id)).filter(Boolean);
const obb=o=>{o.geometry.computeBoundingBox();return new OBB().fromBox3(o.geometry.boundingBox).applyMatrix4(o.matrixWorld);};
const collisions=[],samples=[];
for(const id of Object.keys(spec.hinges)){
 c.reset();let tested=0;
 const basket=spec.parts.filter(p=>p.parent===id&&p.id.startsWith('basket_')).map(p=>g.scene.getObjectByName(p.id));
 // Lower doors contain no baskets: their motion is covered by clip/sign tests.
 if(!basket.length)continue;
 for(let deg=0;deg<=110;deg+=5){c.setDoor(id,deg);g.scene.updateMatrixWorld(true);
  for(const bin of basket)for(const fixed of stationary){tested++;if(obb(bin).intersectsOBB(obb(fixed),-1e-6))collisions.push({door:id,degrees:deg,moving:bin.name,fixed:fixed.name});}
 }
 samples.push({door:id,angle_step_deg:5,range:[0,110],envelope_pairs:tested});
}
c.dispose();
const report={method:'Actual GLB oriented mesh bounding boxes, 5-degree angular samples',samples,intersections:collisions,passed:collisions.length===0,limits:['Conservative envelope screen; rounded corners can yield false positives','Tests door baskets against fixed liner and shelf glass only','Not all moving pairs, drawer extension or continuous swept volumes','Single-axis display hinge; actual compound Zero Clearance translation unknown']};
await fs.writeFile(new URL('qa/kinematic-clearance.json',base),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify({passed:report.passed,intersections:collisions.length,samples}));
