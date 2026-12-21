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
test('ray picking ignores hidden light meshes and hidden ancestors',async()=>{
  const {createLightLayer}=await policy(),scene=new THREE.Scene(),layer=createLightLayer(scene,{loadModel:async()=>fakeModel(model('floor1'))});
  await layer.set([{light_id:'floor',model:'floor1',center_xz:[0,0],position_y_mm:0}],catalog);scene.updateMatrixWorld(true);
  const ray=new THREE.Raycaster(new THREE.Vector3(0,0,2),new THREE.Vector3(0,0,-1));assert.equal(layer.pick(ray),'floor');
  layer.group.children[0].visible=false;assert.equal(layer.pick(ray),null);
  layer.group.children[0].visible=true;layer.group.visible=false;assert.equal(layer.pick(ray),null);layer.dispose();
});

class Host{
  scrollTop=88;scrollLeft=0;elements=new Map();html='';
  set innerHTML(value){this.html=value;this.elements.clear();}get innerHTML(){return this.html;}
  querySelectorAll(selector){
    if(!selector.startsWith('['))return [];
    const attr=selector.slice(1,-1).split('=')[0],wanted=selector.match(/="([^"]+)"/)?.[1];
    return [...this.html.matchAll(/<[^/!][^>]*>/g)].filter(m=>new RegExp('(?:^|\\s)'+attr+'(?:="([^"]*)")?(?=\\s|>)').test(m[0])).map(m=>{
      const value=m[0].match(new RegExp(attr+'="([^"]*)"'))?.[1];if(wanted!==undefined&&value!==wanted)return null;
      if(!this.elements.has(m.index)){const dataset={};for(const a of m[0].matchAll(/data-([\w-]+)="([^"]*)"/g))dataset[a[1].replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=a[2];
        this.elements.set(m.index,{dataset,disabled:false,handlers:{},value:m[0].match(/value="([^"]*)"/)?.[1],addEventListener(k,fn){this.handlers[k]=fn;}});}
      return this.elements.get(m.index);
    }).filter(Boolean);
  }
  querySelector(selector){return this.querySelectorAll(selector)[0] || null;}
}
test('refreshContext preserves typed fields and scroll and ignores older mount responses',async()=>{
  const {mountLighting}=await ui(),x=controller(),pending=[];let nextContext=false;
  const api=x.ctx.api;x.ctx.api=(path,opts)=>path.endsWith('/ceiling')&&!opts?.method&&nextContext?new Promise(resolve=>pending.push(resolve)):api(path,opts);
  const handle=mountLighting(x.host,x.ctx);await handle.ready;
  x.host.querySelector('[data-light-model="table1"]').handlers.click();await x.arm([2,2],{});
  const field=x.host.querySelector('[data-light-field="row_deg"]');field.value='15';field.handlers.change();await new Promise(r=>setTimeout(r,0));x.host.scrollTop=730;
  nextContext=true;assert.equal(typeof handle.refreshContext,'function');const old=handle.refreshContext(),fresh=handle.refreshContext();
  pending[1]({base:{mm:2600,confirmed:true,src:'measured'},mounts:{walls:[],supports:[{id:'new-table',kind:'surface',label:'새 식탁'}]}});await fresh;
  assert.match(x.host.innerHTML,/new-table/);assert.equal(x.host.querySelector('[data-light-field="row_deg"]').value,'15');assert.equal(x.host.scrollTop,730);
  pending[0]({mounts:{walls:[],supports:[{id:'old-table',kind:'surface',label:'옛 식탁'}]}});await old;
  assert.doesNotMatch(x.host.innerHTML,/old-table/);handle.dispose();
});

function controller(){
  const host=new Host(),requests=[],info={base:{mm:2600,confirmed:true,src:'measured'},mounts:{walls:[],supports:[{id:'table',kind:'surface',label:'실제 식탁'}]}};
  let committed={ceiling_lights:[]},scene=structuredClone(committed),arm=null,restores=0;
  const ctx={pid:'p',api:async(path,opts)=>{
    const body=opts?.body?JSON.parse(opts.body):null;requests.push({path,body,method:opts?.method});
    if(path.endsWith('/models'))return catalog;
    if(path.endsWith('/ceiling'))return opts?.method==='PUT'?{base:{mm:body.base_mm,src:body.base_source,confirmed:body.base_confirmed},scene_state:scene}:info;
    if(opts?.method==='DELETE')return {applied:true,scene_state:{ceiling_lights:[]}};
    const old=committed.ceiling_lights[0],light={...old,...body,model:body.model||old?.model,light_id:body.dry_run?'preview':'saved',center_xz:body.center_xz||old?.center_xz};
    return {applied:body.dry_run===false,check:{can_place:true,state:'check',issues:[{level:'check',label:'전원 확인 필요'}]},light,scene_state:{ceiling_lights:[light]}};
  },getScene:()=>scene,onScene:r=>{scene=structuredClone(r.scene_state);if(r.applied)committed=structuredClone(scene);},arm:fn=>{arm=fn;},disarm(){arm=null;},restore:()=>{restores++;scene=structuredClone(committed);},toast(){},onSelect(){}};
  return {host,ctx,requests,get arm(){return arm;},get restores(){return restores;},get scene(){return scene;}};
}
test('놓은 조명은 값을 바꾸면 바로 미리보고, 적용·되돌리기·삭제가 된다',async()=>{
  const {mountLighting}=await ui(),x=controller(),handle=mountLighting(x.host,x.ctx);await handle.ready;
  x.host.querySelector('[data-light-model="floor1"]').handlers.click();await x.arm([2,2],{});
  assert.equal(x.requests.at(-1).body.dry_run,false);assert.equal(x.scene.ceiling_lights[0].light_id,'saved');
  const row=x.host.querySelector('[data-light-field="row_deg"]');row.value='20';row.handlers.change();await new Promise(r=>setTimeout(r,0));
  assert.equal(x.requests.at(-1).method,'PATCH');assert.equal(x.requests.at(-1).body.dry_run,true);assert.equal(x.requests.at(-1).body.model,undefined);
  assert.equal(x.scene.ceiling_lights[0].light_id,'preview');
  await x.host.querySelector('[data-light-apply]').handlers.click();assert.equal(x.scene.ceiling_lights[0].light_id,'saved');assert.equal(x.host.querySelector('[data-light-apply]'),null);
  const row2=x.host.querySelector('[data-light-field="row_deg"]');row2.value='40';row2.handlers.change();await new Promise(r=>setTimeout(r,0));
  x.host.querySelector('[data-light-cancel]').handlers.click();assert.equal(x.scene.ceiling_lights[0].light_id,'saved');
  await x.host.querySelector('[data-light-delete]').handlers.click();assert.deepEqual(x.scene.ceiling_lights,[]);
  handle.dispose();assert.ok(x.restores>=2);
});
test('놓은 뒤 판에서 같은 조명을 하나 더 들 수 있다',async()=>{
  const {mountLighting}=await ui(),x=controller(),handle=mountLighting(x.host,x.ctx);await handle.ready;
  x.host.querySelector('[data-light-model="floor1"]').handlers.click();await x.arm([2,2],{});
  assert.ok(x.host.querySelector('[data-light-arm]'),'옮기기');
  const more=x.host.querySelector('[data-light-another]');assert.ok(more,'같은 조명 하나 더 놓기 버튼');
  more.handlers.click();await x.arm([3,1],{});
  const last=x.requests.at(-1);
  assert.equal(last.method,'POST');assert.equal(last.path,'/api/projects/p/ceiling-lights');
  assert.equal(last.body.model,'floor1');assert.deepEqual(last.body.center_xz,[3,1]);assert.equal(last.body.dry_run,false);
  handle.dispose();
});
test('lighting panel only shows the ceiling height and sends the edit to the wall editor',async()=>{
  const {mountLighting}=await ui(),x=controller();let asked=0;x.ctx.editCeiling=()=>{asked++;};
  const handle=mountLighting(x.host,x.ctx);await handle.ready;
  assert.equal(x.host.querySelector('[data-light-ceiling]'),null,'천장 높이 입력 칸은 조명 판에 없다');
  assert.equal(x.host.querySelector('[data-light-ceiling-save]'),null);
  assert.match(x.host.innerHTML,/천장 [\d,]+ mm|천장 높이 모름/);
  x.host.querySelector('[data-light-ceiling-edit]').handlers.click();assert.equal(asked,1);
  assert.equal(x.requests.filter(r=>r.method==='PUT').length,0,'조명 판은 천장을 저장하지 않는다');handle.dispose();
});
test('an in-flight apply keeps its generation when stale model, field and cancel handlers fire',async()=>{
  const {mountLighting}=await ui(),x=controller(),handle=mountLighting(x.host,x.ctx);await handle.ready;
  x.host.querySelector('[data-light-model="floor1"]').handlers.click();await x.arm([2,2],{});
  const row=x.host.querySelector('[data-light-field="row_deg"]');row.value='10';row.handlers.change();await new Promise(r=>setTimeout(r,0));
  const modelClick=x.host.querySelector('[data-light-model="table1"]').handlers.click,input=x.host.querySelector('[data-light-field="row_deg"]'),cancel=x.host.querySelector('[data-light-cancel]').handlers.click;
  const api=x.ctx.api;let finish;x.ctx.api=(path,opts)=>JSON.parse(opts?.body||'{}').dry_run===false?new Promise(r=>{finish=()=>api(path,opts).then(r);}):api(path,opts);
  const applying=x.host.querySelector('[data-light-apply]').handlers.click();
  modelClick();input.value='30';input.handlers.change();cancel();handle.select('some-other-light');
  finish();await applying;assert.equal(x.scene.ceiling_lights[0]?.model,'floor1');assert.equal(x.scene.ceiling_lights[0]?.light_id,'saved');handle.dispose();
});

const pointLights=scene=>{const out=[];scene.traverse(o=>{if(o.isLight)out.push(o);});return out;};
test('lit lights cast real light at each lamp; off lights and empty houses add none',async()=>{
  const {createLightLayer}=await policy(),scene=new THREE.Scene(),m=model('dome3');
  const layer=createLightLayer(scene,{loadModel:async()=>fakeModel(m)});
  await layer.set([],catalog);assert.equal(pointLights(scene).length,0); // 조명 없는 집은 빛 계산을 안 늘린다
  const lamps=Array.from({length:m.lamps},(_,i)=>({anchor_xz:[3+i*.6,2],anchor_y_mm:2600,cord_mm:500}));
  await layer.set([{light_id:'p',model:'dome3',center_xz:[3.6,2],row_rad:0,on:true,lamps}],catalog);
  const pool=pointLights(scene).length,glow=layer.glow();
  assert.equal(glow.length,m.lamps);
  for(const g of glow){assert.ok(g.intensity>0);assert.ok(g.position[1]<2.6 && g.position[1]>(2600-m.fixed_mm-500)/1000-.01);}
  await layer.set([{light_id:'p',model:'dome3',center_xz:[3.6,2],row_rad:0,on:false,lamps}],catalog);
  assert.equal(layer.glow().length,0);
  assert.equal(pointLights(scene).length,pool); // 켜고 끌 때 빛 개수는 그대로 (재질 다시 컴파일 없음)
  layer.dispose();assert.equal(pointLights(scene).length,0);
});
test('with more lit lights than the light pool, the ones nearest the eye shine and the pool size stays fixed',async()=>{
  const {createLightLayer}=await policy(),scene=new THREE.Scene();
  const layer=createLightLayer(scene,{loadModel:async()=>fakeModel(model('downlight1'))});
  const row=Array.from({length:20},(_,i)=>({light_id:'d'+i,model:'downlight1',center_xz:[i,0],position_y_mm:2400}));
  await layer.set(row,catalog);
  const pool=pointLights(scene).length,lit=()=>layer.glow().map(g=>Math.round(g.position[0])).sort((a,b)=>a-b);
  const n=lit().length;assert.ok(n>=8 && n<20,`비추는 매입등 ${n}개`);
  layer.follow([19,1.6,0]);
  assert.deepEqual(lit(),Array.from({length:n},(_,i)=>20-n+i)); // 눈 가까운 쪽부터
  layer.follow([0,1.6,0]);
  assert.deepEqual(lit(),Array.from({length:n},(_,i)=>i));
  assert.equal(pointLights(scene).length,pool);
  layer.dispose();
});
test('recessed downlight shines from just below the ceiling face',async()=>{
  const {createLightLayer}=await policy(),scene=new THREE.Scene();
  const layer=createLightLayer(scene,{loadModel:async()=>fakeModel(model('downlight1'))});
  await layer.set([{light_id:'d',model:'downlight1',center_xz:[1,2],position_y_mm:2400}],catalog);
  const [g]=layer.glow();assert.ok(g.position[1]<2.4 && g.position[1]>2.3);assert.ok(Math.abs(g.position[0]-1)<.06&&Math.abs(g.position[2]-2)<.06);
  layer.dispose();
});
test('소품 탭은 조명 종류를 접기 대신 분류 버튼으로 고른다 (전체 포함)',async()=>{
  const {libraryHtml}=await ui();
  const tiles=html=>(html.match(/data-light-model=/g)||[]).length;
  const pressed=html=>[...html.matchAll(/data-decor-pick="([^"]*)"[^>]*aria-pressed="true"/g)].map(m=>m[1]);
  const all=libraryHtml(catalog,null,{chips:true,place:''});
  assert.doesNotMatch(all,/<details/);assert.equal(tiles(all),15);assert.deepEqual(pressed(all),['']);
  assert.equal((all.match(/data-decor-pick=/g)||[]).length,9);
  for(const label of ['전체','펜던트','바닥 스탠드','커튼','인테리어 소품'])assert.ok(all.includes(`>${label}</button>`),label);
  const floor=libraryHtml(catalog,null,{chips:true,place:'floor'});
  assert.equal(tiles(floor),1);assert.match(floor,/data-light-model="floor1"/);assert.deepEqual(pressed(floor),['floor']);
  const items=libraryHtml(catalog,null,{chips:true,place:'items'});
  assert.equal(tiles(items),0);assert.deepEqual(pressed(items),['items']);
  const curtain=libraryHtml(catalog,null,{chips:true,place:'curtain'});
  assert.equal(tiles(curtain),0);assert.deepEqual(pressed(curtain),['curtain']);
  const plain=libraryHtml(catalog);
  assert.doesNotMatch(plain,/data-decor-pick|<details/);assert.equal(tiles(plain),15);
});

// 조명 놓기 (12-21 지예): 타일을 누르면 조명이 마우스를 따라오고, 누른 자리에 바로 놓인다. 적용 단추를 찾지 않는다
function holder({canPlace=()=>true}={}){
  const x=controller(),toasts=[],ghosts=[];
  const api=x.ctx.api;
  x.ctx.api=async(path,o)=>{const r=await api(path,o);if(r?.check&&!canPlace(JSON.parse(o.body))){return {applied:false,check:{can_place:false,state:'blocked',issues:[{level:'check',label:'전원 확인 필요'},{level:'no',label:'문이 열리는 자리예요'}]},light:r.light,scene_state:structuredClone(x.scene)};}return r;};
  x.ctx.arm=(fn,o)=>{x.armFn=fn;x.opts=o;};x.ctx.disarm=()=>{x.armFn=null;};
  x.ctx.toast=(m,bad)=>toasts.push([m,!!bad]);x.ctx.ghost=l=>ghosts.push(l);x.ctx.ghostMove=()=>{};x.ctx.hint=()=>{};
  x.toasts=toasts;x.ghosts=ghosts;return x;
}
const tick=(ms=0)=>new Promise(r=>setTimeout(r,ms));
test('조명 타일을 누르면 마우스를 따라오고 누른 자리에 바로 놓인다',async()=>{
  const {mountLighting}=await ui(),x=holder(),handle=mountLighting(x.host,x.ctx);await handle.ready;
  x.host.querySelector('[data-light-model="dome1"]').handlers.click();
  assert.equal(typeof x.opts?.hover,'function','따라오기');assert.equal(x.opts.plane_m,2.6,'천장 높이에서 가리킴');assert.match(x.opts.hint,/천장/);
  x.opts.hover([1,1],{});await tick(200);
  assert.equal(x.requests.at(-1).body.dry_run,true);assert.ok(x.ghosts.at(-1),'유령 조명');
  await x.armFn([2,2],{});
  const last=x.requests.at(-1);assert.equal(last.method,'POST');assert.equal(last.body.dry_run,false);assert.deepEqual(last.body.center_xz,[2,2]);
  assert.equal(x.scene.ceiling_lights[0].light_id,'saved');assert.equal(x.armFn,null,'놓으면 손에서 내려놓음');
  assert.match(x.toasts.at(-1)[0],/놓았/);
  handle.dispose();
});
test('못 놓는 자리를 누르면 까닭을 알리고 계속 들고 있다',async()=>{
  const {mountLighting}=await ui(),x=holder({canPlace:b=>b.center_xz[0]>2}),handle=mountLighting(x.host,x.ctx);await handle.ready;
  x.host.querySelector('[data-light-model="floor1"]').handlers.click();
  await x.armFn([1,1],{});
  assert.deepEqual(x.toasts.at(-1),['문이 열리는 자리예요',true]);assert.ok(x.armFn,'계속 듦');assert.deepEqual(x.scene.ceiling_lights,[]);
  await x.armFn([3,1],{});assert.equal(x.scene.ceiling_lights[0].light_id,'saved');
  handle.dispose();
});
test('벽등은 가까운 벽에 붙고, 테이블 램프는 아래 있는 가구 윗면에 놓인다',async()=>{
  const {mountLighting}=await ui(),x=holder(),handle=mountLighting(x.host,x.ctx);
  const api=x.ctx.api;x.ctx.api=async(p,o)=>p.endsWith('/ceiling')&&!o?.method?{base:{mm:2600},mounts:{walls:[{id:'w1',a:[0,0],b:[4,0],inward:[0,1],thickness_m:.2}],supports:[{id:'obj:t1',kind:'surface',c:[2,2],yaw:0,w:1.2,d:.8,label:'식탁'}]}}:api(p,o);
  await handle.ready;await handle.refreshContext();
  x.host.querySelector('[data-light-model="sconce1"]').handlers.click();await x.armFn([1.5,.4],{});
  let b=x.requests.at(-1).body;assert.equal(b.wall_id,'w1');assert.equal(b.height_mm,1600,'벽등 처음 높이');assert.ok(Math.abs(b.center_xz[1]-.1)<1e-9);assert.ok(Math.abs(b.center_xz[0]-1.5)<1e-9);
  x.host.querySelector('[data-light-model="table1"]').handlers.click();await x.armFn([2.3,2.1],{});
  b=x.requests.at(-1).body;assert.equal(b.support_id,'obj:t1');
  handle.dispose();
});
test('3D에서 끌어 옮긴 조명은 놓은 자리에 바로 저장된다',async()=>{
  const {mountLighting}=await ui(),x=holder(),handle=mountLighting(x.host,x.ctx);await handle.ready;
  x.host.querySelector('[data-light-model="floor1"]').handlers.click();await x.armFn([2,2],{});
  assert.equal(handle.moveTo('saved',[3,3]),true);await tick();
  const last=x.requests.at(-1);assert.equal(last.method,'PATCH');assert.equal(last.body.dry_run,false);assert.deepEqual(last.body.center_xz,[3,3]);
  handle.dispose();
});
test('Esc로 내려놓으면 유령이 사라지고 손을 놓는다',async()=>{
  const {mountLighting}=await ui(),x=holder(),handle=mountLighting(x.host,x.ctx);await handle.ready;
  x.host.querySelector('[data-light-model="floor1"]').handlers.click();handle.cancelHold();
  assert.equal(x.armFn,null);assert.equal(x.ghosts.at(-1),null);handle.dispose();
});
test('사이드바 조명 목록에는 긴 설명 글 대신 툴팁',async()=>{
  const {libraryHtml}=await ui();const html=libraryHtml(catalog);
  assert.doesNotMatch(html,/<p class="hint-sm">/);assert.match(html,/title="[^"]*설치 확인 전/);
});
