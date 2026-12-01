// Exercise the separately exported open GLB, including reset from its baked pose.
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {createB103Controller} from '../../../models/lg/refrigerators/B103S14.AKOR/integration/b103-controller.mjs';
const base=new URL('../../../models/lg/refrigerators/B103S14.AKOR/',import.meta.url);
const read=p=>fs.readFile(new URL(p,base)),sha=b=>createHash('sha256').update(b).digest('hex');
const spec=JSON.parse(await read('metadata/parts-motion.json')),raw=await read('web/B103S14-open.glb');
const g=await new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'');
assert.equal(T.REVISION,'160');assert.equal(g.animations.length,0);
const root=g.scene,door=root.getObjectByName('door_main');
const baked=2*Math.atan2(door.quaternion.y,door.quaternion.w)*180/Math.PI;
assert(Math.abs(baked-150)<.001,'Open file must actually contain the photo pose');
const control=createB103Controller(root,spec);
assert.equal(control.snapshot().door_deg,0);
const size=new T.Box3().setFromObject(root).getSize(new T.Vector3());
assert(size.toArray().every((v,i)=>Math.abs(v-[.463,.820,.482][i])<.001));
root.position.set(2,0,-3);root.rotation.y=Math.PI/2;root.updateMatrix();const placement=root.matrix.clone();
for(let i=0;i<10;i++){
 control.openAll({animate:true});for(let j=0;j<120;j++)control.update(1/60);
 assert.equal(control.snapshot().door_deg,150);
 control.closeAll({animate:true});for(let j=0;j<120;j++)control.update(1/60);
 assert.equal(control.snapshot().door_deg,0);
 root.updateMatrix();assert(root.matrix.equals(placement));
}
control.setDoor(720);assert.equal(control.snapshot().door_deg,160);control.reset();control.dispose();
const report={passed:true,three_revision:160,asset_sha256:sha(raw),baked_photo_pose_deg:baked,controller_resets_baked_pose:true,repeated_open_close:10,root_placement_preserved:true,controller_sha256:sha(await read('integration/b103-controller.mjs')),actual_browser_UI_verified:false};
await fs.writeFile(new URL('qa/open-file-check.json',base),JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify(report));
