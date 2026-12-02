import fs from 'node:fs/promises';import assert from 'node:assert/strict';import {createHash} from 'node:crypto';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const base=new URL('../../../models/lg/refrigerators/G646GBB031.AKOR/',import.meta.url),rows=[];
for(const kind of ['closed','upper-open','lower-open','open','interactive']){
 const bytes=await fs.readFile(new URL('web/G646GBB031-'+kind+'.glb',base)),g=await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),'');
 assert.equal(g.animations.length,kind==='interactive'?16:0);const angles={};
 for(const tier of ['upper','lower'])for(const side of ['left','right']){
  const id='door_'+tier+'_'+side,o=g.scene.getObjectByName(id);assert(o);const v=2*Math.atan2(o.quaternion.y,o.quaternion.w)*180/Math.PI;
  const expected=kind==='open'||kind===tier+'-open'?110:0;assert(Math.abs(v-(side==='left'?-expected:expected))<.0001);angles[id]=v;
 }
 rows.push({kind,sha256:createHash('sha256').update(bytes).digest('hex'),bytes:bytes.length,clips:g.animations.length,exported_door_angles_deg:angles});
}
await fs.writeFile(new URL('qa/asset-pose-check.json',base),JSON.stringify({passed:true,actual_GLTFLoader_parse:true,assets:rows},null,2)+'\n');console.log(JSON.stringify({passed:true,assets:rows.length}));
