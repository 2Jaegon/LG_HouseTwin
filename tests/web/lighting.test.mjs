import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';
const catalog={models:[...JSON.parse(await readFile(new URL('../../data/lights/pendants.json',import.meta.url))).models.map(m=>({...m,place:'pendant'})),...JSON.parse(await readFile(new URL('../../data/lights/fixtures.json',import.meta.url))).models]};
const model=key=>catalog.models.find(m=>m.key===key);
const policy=()=>import('../../apps/web/js/pendant3d.js');
const ui=()=>import('../../apps/web/js/pendant.js');
function fakeModel(m){
  const root=new THREE.Group();
  for(const [i,ln] of (m.lamp_nodes||[]).entries()){
    const lamp=new THREE.Group();lamp.name=ln.lamp||'single';root.add(lamp);
    const cord=new THREE.Mesh(new THREE.BoxGeometry(.0035,1,.0035),new THREE.MeshStandardMaterial());cord.name=ln.cord;cord.geometry.translate(0,-.5,0);cord.position.y=-m.above_cord_mm/1000;lamp.add(cord);
    const assembly=new THREE.Group();assembly.name=ln.shade_assembly;lamp.add(assembly);
    const shade=new THREE.Mesh(new THREE.BoxGeometry(m.shade.w_mm/1000,m.shade.h_mm/1000,m.shade.d_mm/1000),new THREE.MeshStandardMaterial());shade.name='shade'+i;shade.position.y=-(m.below_cord_mm-m.shade.h_mm/2)/1000;assembly.add(shade);
    const bottom=new THREE.Object3D();bottom.name=ln.bottom;bottom.position.y=-m.below_cord_mm/1000;assembly.add(bottom);
  }
  if(!m.lamp_nodes){const item=new THREE.Mesh(new THREE.BoxGeometry(.1,.1,.1),new THREE.MeshStandardMaterial());item.name='Body';root.add(item);for(const name of m.nodes||[]){if(name==='Body')continue;const part=new THREE.Mesh(new THREE.BoxGeometry(.1,.01,.01),new THREE.MeshStandardMaterial());part.name=name;root.add(part);}}
  return {scene:root};
}
for(const key of ['dome1','dome3','wave1','bell2','saucer1','globe1','pebble6','ribbon2','loop1','linear1'])test(key+' preserves shade geometry and adjusts only cord nodes',async()=>{
  const {createLightLayer}=await policy(),m=model(key),loaded=fakeModel(m),scene=new THREE.Scene();
  // A single pendant's raw GLB scene has the model nodes directly below its root.
  if(!m.lamp_nodes[0].lamp){const single=loaded.scene.children[0];single.removeFromParent();loaded.scene=single;}
  const original=loaded.scene.getObjectByName('shade0').geometry.attributes.position.array.slice();
  const layer=createLightLayer(scene,{loadModel:async()=>loaded,wake(){}});
  const light={light_id:'l',model:key,center_xz:[3,2],row_rad:0,on:true,lamps:Array.from({length:m.lamps},(_,i)=>({anchor_xz:[3+(i-(m.lamps-1)/2)*.65,2],anchor_y_mm:2600,cord_mm:500}))};
  await layer.set([light],catalog);const info=layer.info('l');
  assert.equal(info.lamps.length,m.lamps);for(const lamp of info.lamps){assert.ok(Math.abs(lamp.cord_mm-500)<.02);assert.ok(Math.abs(lamp.shade_bottom_mm-(2600-m.fixed_mm-500))<.02);}
  assert.deepEqual(loaded.scene.getObjectByName('shade0').geometry.attributes.position.array,original);
  layer.dispose();assert.equal(scene.children.length,0);
});
test('under-cabinet stretch changes profile span and end caps without scaling the body root',async()=>{
  const {applyLightPose}=await policy(),m=model('undercab1'),root=fakeModel(m).scene;
  applyLightPose(root,m,{center_xz:[1,2],position_y_mm:1500,length_mm:1200});
  assert.equal(root.scale.x,1);assert.ok(Math.abs(root.getObjectByName('Profile').scale.x-1194/594)<1e-8);
  assert.equal(root.getObjectByName('EndCap_1').position.x,-.5985);assert.equal(root.getObjectByName('EndCap_2').position.x,.5985);
});
test('late 3D loads cannot resurrect a deleted or replaced light',async()=>{
  const {createLightLayer}=await policy(),scene=new THREE.Scene(),m=model('floor1');let finish;
  const layer=createLightLayer(scene,{loadModel:()=>new Promise(r=>finish=r),wake(){}});
  const old=layer.set([{light_id:'old',model:'floor1',center_xz:[1,1],position_y_mm:0}],catalog);
  await layer.set([],catalog);finish(fakeModel(m));await old;assert.deepEqual(layer.info(),[]);layer.dispose();
});
test('library distinguishes all 15 mount types and labels them as unverified planning models',async()=>{
  const {libraryHtml}=await ui();const html=libraryHtml(catalog);
  assert.equal((html.match(/data-light-model=/g)||[]).length,15);
  for(const label of ['펜던트','바닥 스탠드','벽등','테이블 램프','천장 매입등','상부장 하부등'])assert.ok(html.includes(label));
  assert.match(html,/설치 확인 전/);assert.doesNotMatch(html,/설치 완료/);
});
test('placement payload preserves model and explicit dimensions without treating unknown checks as true',async()=>{
  const {placementBody}=await ui();const body=placementBody(model('dome3'),{center_xz:[3,2],bottom_mm:1700,spacing_mm:700,row_deg:15,power:'unknown',support:'no'},true);
  assert.equal(body.model,'dome3');assert.equal(body.spacing_mm,700);assert.equal(body.dry_run,true);
  assert.deepEqual(body.site_checks,{support:false});assert.ok(Math.abs(body.row_rad-Math.PI/12)<1e-9);
});
