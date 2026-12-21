import test from 'node:test';
import assert from 'node:assert/strict';
import * as flow from '../../apps/web/js/planflow.js';
import {requestPlans} from '../../apps/web/js/planclient.js';
import {mountHomeCombos} from '../../apps/web/js/homecombos.js';

const IDS=['ref_softwhite_display','ref_white_vertical','ref_white_integrated','ref_warmivory_u'];
const REFS=IDS.map((id,i)=>({id,title:`사진 스타일 ${i+1}`,image:`/img/kitchen-references/${id}.png`,summary:'화이트 도어 · 벽돌 패턴 · 목재 바닥 · 하부 간접조명',colors:['화이트','우드'],photo_checked:true,source:'사용자 제공 사진',details:{upper_niche:true,appliance_niche:null,backsplash_pattern:'brick',floor_kind:'wood'}}));
const ZONES=[{zone_id:'one',purpose:'kitchen',polygon_m:[[0,0],[2,0],[2,2],[0,2]]},{zone_id:'two',purpose:'kitchen',polygon_m:[[2,0],[6,0],[6,4],[2,4]]}];
const ROOM={walls:[{wall_id:'w1',start:[0,0],end:[6,0]},{wall_id:'w2',start:[6,0],end:[6,4]}],floor:[[0,0],[6,0],[6,4],[0,4]]};
const pause=()=>new Promise(resolve=>setTimeout(resolve,0));
const deferred=()=>{let resolve;const promise=new Promise(r=>resolve=r);return{promise,resolve};};

test('기본 후보의 빈 API 보고에는 사진 스타일 반영 안내를 표시하지 않는다',async()=>{
  const {referenceResultHtml}=await import('../../apps/web/js/referencegallery.js');
  for(const report of [{},{applied:[],changed:[],excluded:[],unknown:[],furniture:[]}])
    assert.equal(referenceResultHtml(report),'');
});

test('사진 스타일 선택은 SKU 대수·선택 영역·치울 가구를 보존하고 요청/미리보기 버전을 바꾼다',()=>{
  const fs=flow.newFlow({skus:['F','F','D']});flow.setScope(fs,'kitchen');flow.setZone(fs,ZONES[1]);fs.clear=['o1'];
  const old=flow.planRequest(fs);fs.plans={candidates:[]};fs.previewId='old';
  assert.equal(typeof flow.setReference,'function');
  assert.equal(flow.setReference(fs,IDS[0]),true);
  assert.deepEqual(flow.planRequest(fs),{scope:'kitchen',zone_id:'two',skus:['F','F','D'],island_functions:['storage','sink','cooktop','mixed'],island_seating:0,island_shapes:['rectangle','waterfall','l_return','peninsula'],dining_mode:'separate',dining_seats:2,display_tall:'prefer',hood_style:'hidden',clear:['o1'],reference_id:IDS[0]});
  assert.equal(flow.samePlanRequest(fs,old),false);assert.equal(fs.plans,null);assert.equal(fs.previewId,null);
  flow.setReference(fs,null);assert.equal('reference_id' in flow.planRequest(fs),false);
  assert.deepEqual(fs.skus,['F','F','D']);assert.equal(fs.zone.zone_id,'two');assert.deepEqual(fs.clear,['o1']);
});

test('채팅 사진은 현재 영역의 수량·유지 조건과 함께 계산하고 등록 스타일을 고르면 해제한다', async()=>{
  const {selectDesignZone}=await import('../../apps/web/js/areadesign.js');
  const fs=flow.newFlow({skus:['F','F','D']});
  Object.assign(fs,{hauni:true,areaFirst:true,construction:'keep',zone:ZONES[1],scope:'kitchen',
    existing:{old:{sku:'K',mode:'keep'},move:{sku:'C',mode:'move'}},clear:['o1'],
    selected_finishes:{floor:{id:'floor',tone:'#cccccc'}},preserve_finishes:['countertop']});
  const old=flow.planRequest(fs);
  fs.photoDesign={mode:'finish', reference:{referenceId:'photo',materialPreferences:{lower:'#b68b63'}}};
  const req=flow.planRequest(fs);
  for(const field of ['zone_id','skus','reuse_ids','construction','clear','dining_required'])
    assert.deepEqual(req[field],old[field]);
  assert.deepEqual(req.skus,['F','F','D','C']);
  assert.deepEqual(req.reuse_ids,['move']);
  assert.deepEqual(req.area_finishes,fs.selected_finishes);
  assert.deepEqual(req.preserve_finishes,['countertop']);
  assert.equal(req.photo_mode,'finish');
  assert.equal(flow.samePlanRequest(fs,old),false);
  assert.equal(flow.setReference(fs,IDS[0]),true);
  assert.equal(flow.planRequest(fs).reference_id,IDS[0]);
  fs.photoDesign={mode:'layout',reference:{referenceId:'photo'}};
  assert.equal(selectDesignZone(fs,ZONES[0]),true);
  assert.equal(flow.planRequest(fs).reference_analysis,undefined);
});

test('영역 선택 후 사진 네 개를 고르고 실제 후보 spec을 미리보기·적용에 동일하게 보낸다',async()=>{
  const h=await planner();await h.open();
  for(const id of IDS)assert.ok(h.mount.querySelector(`[data-pf-reference="${id}"]`),id);
  await h.mount.fire('[data-pf-clear="o1"]');await pause();
  await h.mount.fire(`[data-pf-reference="${IDS[0]}"]`);
  await h.mount.fire('[data-pf-run]');await pause();
  const req=h.calls.filter(c=>c.path.endsWith('/plans')&&c.body.skus.length).at(-1).body;
  assert.equal(req.reference_id,IDS[0]);assert.equal(req.zone_id,'two');assert.deepEqual(req.skus,['F','F','D']);assert.deepEqual(req.clear,['o1']);
  await h.mount.fire(`[data-pf-card="${IDS[0]}"]`);await pause();
  await h.mount.fire(`[data-pf-apply="${IDS[0]}"]`);await pause();
  const preview=h.calls.find(c=>c.path.endsWith('/candidates/preview')).body;
  const applied=h.calls.find(c=>c.path.endsWith('/candidates/apply')).body;
  assert.deepEqual(applied,preview);assert.equal(applied.spec.reference_revision,'ref-revision');assert.equal(applied.spec.island_shape,'waterfall');assert.deepEqual(applied.spec.island_size_mm,[2800,1000]);assert.equal(applied.spec.dining_hint_id,'server-reserved');assert.equal(applied.spec.dining_mode,'separate');assert.equal(applied.spec.dining_seats,2);
  assert.deepEqual(applied.spec.requested_skus,['F','F','D']);assert.equal(applied.spec.zone_id,'two');assert.deepEqual(applied.spec.clear_objects,['o1']);assert.equal(h.saved.length,1);
});

test('스타일 변경은 현재 3D 미리보기를 복원하고 이전 스타일의 늦은 배치 응답을 폐기한다',async()=>{
  const h=await planner();await h.open();
  await h.mount.fire(`[data-pf-reference="${IDS[0]}"]`);await h.mount.fire('[data-pf-run]');await pause();
  await h.mount.fire(`[data-pf-card="${IDS[0]}"]`);await pause();assert.equal(h.previews.length,1);
  await h.mount.fire(`[data-pf-reference="${IDS[1]}"]`);assert.equal(h.restores.length,1);assert.doesNotMatch(h.mount.html,/data-pf-apply/);
  const wait=deferred();h.holdPlans=wait;const pending=h.mount.fire('[data-pf-run]');await pause();
  await h.mount.fire(`[data-pf-reference="${IDS[2]}"]`);wait.resolve(h.result({reference_id:IDS[1],skus:['F','F','D'],zone_id:'two'}));await pending;await pause();
  assert.doesNotMatch(h.mount.html,new RegExp(`data-pf-card="${IDS[1]}"`));
  h.holdPlans=null;await h.mount.fire('[data-pf-run]');await pause();assert.ok(h.mount.querySelector(`[data-pf-card="${IDS[2]}"]`));
});

test('스타일 변경 뒤 늦게 도착한 후보 미리보기는 3D를 덮어쓰지 않는다',async()=>{
  const h=await planner();await h.open();await h.mount.fire(`[data-pf-reference="${IDS[0]}"]`);await h.mount.fire('[data-pf-run]');await pause();
  h.holdPreview=deferred();const pending=h.mount.fire(`[data-pf-card="${IDS[0]}"]`);await pause();
  await h.mount.fire(`[data-pf-reference="${IDS[1]}"]`);h.holdPreview.resolve({ok:true,scene_state:{placements:[{sku:'OLD'}]}});await pending;await pause();
  assert.equal(h.previews.length,0);assert.doesNotMatch(h.mount.html,/data-pf-apply/);h.editor.cancel();
});

test('실제 생성 보고의 반영·변경·생략·현장확인을 보여 주고 요청한 가구를 임의로 성공 처리하지 않는다',async()=>{
  const h=await planner();await h.open();await h.mount.fire(`[data-pf-reference="${IDS[0]}"]`);await h.mount.fire('[data-pf-run]');await pause();
  const card=h.mount.html.match(/<article\b[^>]*data-pf-card[^>]*>([\s\S]*?)<\/article>/)?.[1]||'';
  for(const text of ['화이트 도어 반영','싱크 위 닫힌 수납 유지','유리장 설치 자리 부족','조명 위치 현장 확인'])assert.ok(card.includes(text),text);
  assert.doesNotMatch(card,/유리장 반영 완료|설치 조건 확정/);h.editor.cancel();
});

test('이미지가 없는 기존 참조와 이미지 오류는 동작하는 대체 표시를 제공한다',async()=>{
  const gallery=await import('../../apps/web/js/referencegallery.js').catch(()=>({}));
  assert.equal(typeof gallery.referenceGalleryHtml,'function');assert.equal(typeof gallery.wireReferenceGallery,'function');
  const html=gallery.referenceGalleryHtml({references:[...REFS,{id:'old',title:'기존 스타일'}]},{context:'plan'});
  const mount=new Mount(html);const image=mount.querySelector(`[data-rg-image="${IDS[0]}"]`),fallback={hidden:true};
  image.parentElement={querySelector:()=>fallback};let failed;
  gallery.wireReferenceGallery(mount,{imageFailed:id=>failed=id});
  await image.handlers.error({target:image});assert.equal(image.hidden,true);assert.equal(fallback.hidden,false);assert.equal(failed,IDS[0]);
  assert.ok(mount.querySelector('[data-pf-reference="old"]'));assert.match(html,/사진 준비 중/);assert.match(html,/사진만으로 치수·설치 조건을 확정하지 않아요/);
});

test('별도 레퍼런스 패널도 사진 목록과 선택한 SKU·영역·clear를 적용까지 보존한다',async()=>{
  const h=home();mountHomeCombos(h.box,h.ctx,h.st);
  await h.box.fire(`[data-ref="${IDS[0]}"]`);assert.equal(h.st.refPreview.id,IDS[0]);
  const preview=h.calls.find(c=>c.path.endsWith('/reference/preview')).body;
  assert.deepEqual(preview.skus,['F','F','D']);assert.equal(preview.zone_id,'two');assert.deepEqual(preview.clear,['o1']);
  await h.box.fire('[data-ref-apply]');const apply=h.calls.find(c=>c.path.endsWith('/assembly/reference')).body;
  assert.deepEqual(apply.skus,preview.skus);assert.deepEqual(apply.clear,preview.clear);assert.equal(apply.conditions_revision,'latest');assert.equal(apply.reference_revision,'ref-revision');assert.equal(h.applied.length,1);
});

test('별도 패널의 이전 사진 응답과 취소 후 응답은 새로운 선택을 덮어쓰지 않는다',async()=>{
  const h=home();mountHomeCombos(h.box,h.ctx,h.st);const wait=deferred();h.holdPreview=wait;
  const first=h.box.fire(`[data-ref="${IDS[0]}"]`);await pause();h.holdPreview=null;await h.box.fire(`[data-ref="${IDS[1]}"]`);
  wait.resolve(h.previewResult());await first;assert.equal(h.st.refPreview.id,IDS[1]);assert.equal(h.previews.length,1);
  const later=deferred();h.holdPreview=later;const pending=h.box.fire(`[data-ref="${IDS[2]}"]`);await pause();await h.box.fire('[data-ref-cancel]');later.resolve(h.previewResult());await pending;
  assert.equal(h.st.refPreview,null);assert.equal(h.previews.length,1);
});

test('기본 구성으로 돌아와도 현재 사진 미리보기를 복원하고 같은 가전·영역·유지 조건으로 계산한다',async()=>{
  const h=await planner();await h.open();await h.mount.fire('[data-pf-clear="o1"]');await pause();
  await h.mount.fire(`[data-pf-reference="${IDS[0]}"]`);await h.mount.fire('[data-pf-run]');await pause();
  await h.mount.fire(`[data-pf-card="${IDS[0]}"]`);await pause();await h.mount.fire('[data-pf-reference=""]');
  assert.equal(h.restores.length,1);await h.mount.fire('[data-pf-run]');await pause();
  const req=h.calls.filter(c=>c.path.endsWith('/plans')&&c.body.skus.length).at(-1).body;
  assert.equal('reference_id' in req,false);assert.equal(req.zone_id,'two');assert.deepEqual(req.skus,['F','F','D']);assert.deepEqual(req.clear,['o1']);h.editor.cancel();
});

test('별도 패널의 미리보기 뒤 선택 영역이 바뀌면 예전 사진 안을 적용 요청하지 않는다',async()=>{
  const h=home();let context={zone_id:'two',skus:['F','F','D'],clear:['o1']};h.ctx.referenceContext=()=>context;
  mountHomeCombos(h.box,h.ctx,h.st);await h.box.fire(`[data-ref="${IDS[0]}"]`);
  context={...context,zone_id:'one'};await h.box.fire('[data-ref-apply]');
  assert.equal(h.applied.length,0);assert.equal(h.calls.some(c=>c.path.endsWith('/assembly/reference')),false);assert.equal(h.st.refPreview,null);
});

test('예전 추천 계산이 진행 중이거나 실패해도 사진 선택은 독립적으로 동작한다',async()=>{
  for(const state of [{busy:true},{error:'추천 계산 연결 실패'}]){
    const h=home();Object.assign(h.st,state);mountHomeCombos(h.box,h.ctx,h.st);
    await h.box.fire(`[data-ref="${IDS[0]}"]`);
    assert.equal(h.st.refPreview.id,IDS[0]);assert.equal(h.previews.length,1);assert.equal(h.st.error,null);
  }
});

test('사진을 고른 요청은 구형 서버 대체계산으로 스타일을 조용히 버리지 않는다',async()=>{
  const calls=[];const r=await requestPlans(async path=>{calls.push(path);throw Object.assign(Error('old'),{status:405});},'p',{scope:'wall',wall_id:'w1',skus:['F'],reference_id:IDS[0]});
  assert.equal(calls.length,1);assert.equal(r.candidates.length,0);assert.equal(r.adjustments[0].can_apply,false);
});

async function planner(){
  globalThis.document={getElementById:()=>null,dispatchEvent(){}};globalThis.window={};
  const {openRunEditor}=await import('../../apps/web/js/wallrun.js');
  const h={mount:new Mount(),calls:[],saved:[],previews:[],restores:[],holdPlans:null,holdPreview:null};
  h.result=req=>({scope:'kitchen',walls_allowed:['w1','w2'],walls_auto:['w1','w2'],items:[{id:'o1',label:'수납장'}],not_placed:[],partial:[],excluded:[],candidates:req.skus.length?[{id:req.reference_id||'default',layout:'straight',layout_ko:'일자형',walls:[],apps:{fridges:[{sku:'F'},{sku:'F'}],dishwasher:{sku:'D'}},unplaced:[],replaces:[],notes:[],checks:[],spec:{layout:'straight',walls:[],scope:'kitchen',zone_id:req.zone_id,requested_skus:req.skus,clear_objects:req.clear||[],reference_id:req.reference_id,reference_revision:'ref-revision',conditions_revision:'latest',island_shape:'waterfall',island_variant:'compact',island_size_mm:[2800,1000],dining_hint_id:'server-reserved',dining_mode:req.dining_mode,dining_seats:req.dining_seats,planning_options:{island_shapes:req.island_shapes}},reference:REFS.find(r=>r.id===req.reference_id),reference_result:req.reference_id?{applied:['화이트 도어 반영'],changed:['싱크 위 닫힌 수납 유지'],excluded:['유리장 설치 자리 부족'],unknown:['조명 위치 현장 확인']}:undefined,furniture:[{label:'닫힌 상부장',count:2}]}]:[]});
  const ctx={pid:'p',room:ROOM,presets:{presets:[],sources:{}},kinds:{},finishes:{panel:[]},placed:()=>[],runs:()=>[],doors:()=>[],planned:()=>({skus:['F','F','D']}),category:()=> 'refrigerator',planProducts:()=>[{sku:'F',name:'냉장고'}],nameOf:s=>s,wallPick(){},markKitchenArea(){},restore:()=>h.restores.push(true),preview:ss=>h.previews.push(ss),toast(){},saved:r=>h.saved.push(r),confirmed(){},api:async(path,opts)=>{
    const body=opts?.body&&JSON.parse(opts.body);h.calls.push({path,body});
    if(path==='/api/references')return{references:REFS};if(path.endsWith('/zones'))return ZONES;if(path.endsWith('/context'))return{site_checks:{}};
    if(path.endsWith('/plans'))return body.skus.length&&h.holdPlans?h.holdPlans.promise:h.result(body);
    if(path.endsWith('/candidates/preview'))return h.holdPreview?h.holdPreview.promise:{ok:true,scene_state:{placements:[{sku:'F'},{sku:'F'},{sku:'D'}]}};
    if(path.endsWith('/candidates/apply'))return{ok:true,scene_state:{placements:[{sku:'F'},{sku:'F'},{sku:'D'}]}};
    throw Error(path);
  }};
  h.editor=openRunEditor(h.mount,ctx);h.open=async()=>{assert.equal(h.mount.querySelector('[data-pf-reference]'),null);await h.mount.fire('[data-pf-scope="kitchen"]');await pause();await h.mount.fire('[data-pf-zone="two"]');await pause();await pause();};return h;
}
function home(){
  const h={box:new HomeBox(),st:{list:[],refs:REFS,previewId:null,refPreview:null},calls:[],previews:[],applied:[],holdPreview:null};
  h.previewResult=()=>({ok:true,conditions_revision:'latest',reference_revision:'ref-revision',zone_id:'two',layout_ko:'일자형',report:{applied:['화이트 반영'],changed:[],excluded:[]},scene_state:{placements:[]}});
  h.ctx={pid:'p',referenceContext:()=>({zone_id:'two',skus:['F','F','D'],clear:['o1']}),restore(){},toast(){},preview:ss=>h.previews.push(ss),applied:r=>h.applied.push(r),api:async(path,opts)=>{const body=opts?.body&&JSON.parse(opts.body);h.calls.push({path,body});if(path==='/api/references')return{references:REFS};if(path.endsWith('/preview'))return h.holdPreview?h.holdPreview.promise:h.previewResult();return{ok:true};}};return h;
}
class Mount{
  hidden=false;dataset={};classList={toggle(){}};elements=new Map();
  constructor(html=''){this.innerHTML=html;}
  set innerHTML(v){this.html=v;this.elements.clear();}get innerHTML(){return this.html;}
  querySelectorAll(selector){return this.tags(selector);}querySelector(selector){return this.tags(selector)[0]||null;}
  tags(selector){if(!selector.startsWith('[')&&!selector.startsWith('#'))return[];const attr=selector.startsWith('#')?'id':selector.slice(1,-1).split('=')[0],wanted=selector.startsWith('#')?selector.slice(1):selector.match(/="([^"]*)"/)?.[1];
    return [...this.html.matchAll(/<[^/!][^>]*>/g)].filter(m=>new RegExp('(?:^|\\s)'+attr+'(?:="([^"]*)")?(?=\\s|>)').test(m[0])).map(m=>{const value=m[0].match(new RegExp(attr+'="([^"]*)"'))?.[1];if(wanted!==undefined&&value!==wanted)return null;const key=m.index;if(!this.elements.has(key)){const dataset={};for(const a of m[0].matchAll(/data-([\w-]+)="([^"]*)"/g))dataset[a[1].replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=a[2];this.elements.set(key,{dataset,handlers:{},hidden:/\shidden(?=\s|>)/.test(m[0]),disabled:/\sdisabled(?=\s|>)/.test(m[0]),value:m[0].match(/value="([^"]*)"/)?.[1],addEventListener(t,fn){this.handlers[t]=fn;},closest(){return null;}});}return this.elements.get(key);}).filter(Boolean);}
  async fire(selector,type='click'){const el=this.querySelector(selector);assert.ok(el,selector);assert.equal(el.disabled,false,selector+' enabled');return el.handlers[type]?.({target:el,preventDefault(){},stopPropagation(){}});}
}
class HomeBox{isConnected=true;root=null;querySelector(s){return s==='.hc'?this.root:null;}insertAdjacentHTML(_,html){this.setHtml(html);}setHtml(html){this.root=new Mount(html);Object.defineProperty(this.root,'outerHTML',{set:v=>this.setHtml(v)});}async fire(s){return this.root.fire(s);}}

test('대표 레퍼런스는 대표 표시가 붙고 서버 순서를 그대로 쓴다', async () => {
  const {referenceGalleryHtml} = await import('../../apps/web/js/referencegallery.js');
  const refs = [
    {id: 'ref_k01_marble_island', title: 'K1', image: '/img/kitchen-references/ref_k01_marble_island.png', featured: 1},
    {id: 'ref_k07_warmwhite_l', title: 'K7', image: null, featured: 2},
    {id: 'ref_k02_greige_wenge', title: 'K2', image: '/img/kitchen-references/ref_k02_greige_wenge.png', featured: null},
  ];
  const h = referenceGalleryHtml({references: refs});
  const order = [...h.matchAll(/data-rg-select="([^"]*)"/g)].map(m => m[1]);
  assert.deepEqual(order, ['', 'ref_k01_marble_island', 'ref_k07_warmwhite_l', 'ref_k02_greige_wenge']);
  assert.equal((h.match(/class="rg-badge"/g) || []).length, 2);
  const k2 = h.slice(h.indexOf('data-rg-select="ref_k02_greige_wenge"'));
  assert.doesNotMatch(k2.slice(0, k2.indexOf('</button>')), /rg-badge/);
});

test('3D 미리보기 중에도 사진 스타일 선택 조건은 미리보기 전 장면 기준이다 (미리보기가 적용을 막지 않게)', async () => {
  const {homeReferenceContext} = await import('../../apps/web/js/referencegallery.js');
  const real = {kitchen_assembly: null};
  const preview = {kitchen_assembly: {spec: {scope: 'kitchen', zone_id: 'z_001', requested_skus: ['F'], walls: [{wall_id: 'w3'}]}, plan_options: {}}};
  const before = homeReferenceContext({scene: real, plannedSkus: ['F', 'D']});
  const during = homeReferenceContext({scene: preview, homeReal: real, plannedSkus: ['F', 'D']});
  assert.deepEqual(during, before);
  assert.deepEqual(before, {skus: ['F', 'D']});
  const active = {scope: 'wall', wall_id: 'w1', skus: ['F']};
  assert.deepEqual(homeReferenceContext({active, scene: preview, homeReal: real, plannedSkus: []}), active);
  assert.equal(homeReferenceContext({scene: preview, plannedSkus: []}).zone_id, 'z_001'); // 미리보기가 아니면 저장된 설계안 조건
});

test('맞춤장 지우기는 고른 장을 서버에 보낸 뒤에 선택을 푼다 (먼저 풀면 아무것도 안 지워짐)', async () => {
  globalThis.document ??= {getElementById: () => null}; globalThis.window ??= {};
  const {deleteSelectedCab} = await import('../../apps/web/js/wallrun.js');
  const st = {sel: {type: 'mod', uid: 'u1'}};
  const sent = [];
  deleteSelectedCab(st, (action, extra) => sent.push({action, extra, sel: st.sel}), 'gap');
  assert.deepEqual(sent, [{action: 'delete', extra: {mode: 'gap'}, sel: {type: 'mod', uid: 'u1'}}]);
  assert.equal(st.sel, null);
});

test('a reviewed reference without a distributable photo shows its colour swatches', async () => {
  const { referenceGalleryHtml } = await import('../../apps/web/js/referencegallery.js');
  const html = referenceGalleryHtml({
    references: [{
      id: 'ref_apt_test', title: '웜화이트 11자', photo_checked: true,
      colors: ['#e5e0d5', '#f0ebe2', 'url(https://invalid.example/x)'],
      evidence: ['맞은편에 냉장고장이 보여요'],
    }],
    reference_id: 'ref_apt_test',
  });
  assert.match(html, /class="rg-swatches"/);
  assert.match(html, /background:#e5e0d5/);
  assert.match(html, /맞은편에 냉장고장이 보여요/);
  assert.doesNotMatch(html, /사진 준비 중|background:url/);
});
