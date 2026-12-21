import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import * as entry from '../../apps/web/js/applianceentry.js';
const wait=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const products={F:{sku:'F',name:'냉장고',category:'refrigerator',listed:true,sale_status:'ACTIVE',product_dims_mm:{w:900,h:1800,d:700}},D:{sku:'D',name:'식세기',category:'dishwasher',listed:true,sale_status:'ACTIVE',product_dims_mm:{w:600,h:815,d:600}}};

test('선택 요약은 대수만 짧게 보여 주고 모델 내역은 접어서 추천 목록 자리를 확보한다',()=>{
  const html=entry.inlineApplianceEntryHtml({skus:['F','F','D'],ready:true},s=>products[s].name);
  assert.match(html,/<details class="design-picked" id="lgPicked"><summary>선택한 가전 3대<\/summary>/);
  assert.doesNotMatch(html,/<h3>|직접 설계하기|아래에서 사용할 가전/);
  assert.doesNotMatch(html,/<details open|모델별 수량을 LG 제품 목록에서 골라 주세요/);
  assert.match(html,/냉장고 2대/);assert.match(html,/식세기 1대/);assert.match(html,/data-design-view/);assert.doesNotMatch(html,/data-run-new/);
});

test('빌트인 설계 칸은 고르기 전엔 선택 안내와 흐린 버튼, 저장이 끝나야 빨간 주 버튼',()=>{
  const empty=entry.inlineApplianceEntryHtml({skus:[],ready:false},s=>s,{mode:'builtin'});
  assert.match(empty,/class="design-row"/);assert.match(empty,/설계할 가전 고르기/);
  assert.match(empty,/class="ghost small" data-run-new disabled/);assert.doesNotMatch(empty,/class="primary/);
  const ready=entry.inlineApplianceEntryHtml({skus:['F'],ready:true},s=>products[s].name,{mode:'builtin'});
  assert.match(ready,/class="primary small" data-run-new>직접 설계하기</);
  const editing=entry.inlineApplianceEntryHtml({skus:['F'],editing:true,ready:false},s=>s);
  assert.match(editing,/data-design-cancel/);assert.match(editing,/class="primary small" data-design-commit/);assert.doesNotMatch(editing,/data-run-new/);
});

test('목록 수량을 직접 고르고 서버가 같은 모델·수량을 저장한 뒤만 설계 버튼을 연다',async()=>{
  assert.equal(typeof entry.createInlineApplianceSelection,'function');const pending=wait(),writes=[];
  const model=entry.createInlineApplianceSelection({initial:{skus:[],confirmed:false},productOf:s=>products[s],save:skus=>{writes.push(skus);return pending.promise;}});
  assert.equal(model.state().ready,false);model.setQuantity('F',2);assert.deepEqual(writes,[['F','F']]);assert.equal(model.state().ready,false);
  assert.match(entry.inlineApplianceEntryHtml(model.state(),s=>s,{mode:'builtin'}),/data-run-new disabled/);assert.match(entry.inlineApplianceCardHtml(products.F,model.state()),/data-design-qty="F"/);
  pending.resolve({skus:['F','F'],confirmed:true});await tick();assert.equal(model.state().ready,true);assert.deepEqual(model.state().skus,['F','F']);
});

test('저장 중 바꾼 수량은 직렬로 최신 값만 확정하며 실패·빈 선택·미확인 모델은 잠근다',async()=>{
  assert.equal(typeof entry.createInlineApplianceSelection,'function');const a=wait(),b=wait(),writes=[];
  const model=entry.createInlineApplianceSelection({initial:{skus:[],confirmed:false},productOf:s=>products[s],save:skus=>{writes.push(skus);return writes.length===1?a.promise:b.promise;}});
  model.setQuantity('F',1);model.setQuantity('F',2);model.setQuantity('D',1);a.resolve({skus:['F'],confirmed:true});await tick();
  assert.equal(model.state().ready,false);assert.deepEqual(writes.at(-1),['F','F','D']);b.reject(Error('저장 실패'));await tick();assert.equal(model.state().ready,false);assert.match(model.state().error,/저장 실패/);
  model.setQuantity('UNKNOWN',1);assert.equal(model.state().ready,false);assert.equal(writes.length,2);
});

test('설계에서 변경하면 같은 목록의 초안만 편집하고 취소는 저장하지 않으며 완료만 저장한다',async()=>{
  assert.equal(typeof entry.createInlineApplianceSelection,'function');const writes=[];
  const model=entry.createInlineApplianceSelection({initial:{skus:['F','F'],confirmed:true},productOf:s=>products[s],save:async skus=>{writes.push(skus);return {skus,confirmed:true};}});
  model.beginEdit();model.setQuantity('F',3);assert.equal(writes.length,0);model.cancel();assert.deepEqual(model.state().skus,['F','F']);assert.equal(model.state().ready,true);
  model.beginEdit();model.setQuantity('D',1);assert.deepEqual(await model.commit(),['F','F','D']);assert.deepEqual(writes,[['F','F','D']]);assert.equal(model.state().editing,false);
});

test('미선택 설계 진입은 별도 picker나 자동 SKU 추가를 실행하지 않는다',async()=>{
  let chosen=0,entered=0;const open=entry.createApplianceEntry({requireSaved:true,getSelection:()=>({skus:[],confirmed:false}),choose:()=>{chosen++;},enter:()=>entered++});
  assert.equal(await open({rows:{base:[{app:{sku:'F'}}]}}),false);assert.equal(chosen,0);assert.equal(entered,0);
});

test('기존 서버 인원·공간 추천을 LG 선택 카드에 표시해도 모델·수량은 자동 변경하지 않는다',()=>{
  const state={skus:[],saving:false,editing:false},recommendation={sku:'F',reasons:['3인 가구 용량 비교']};
  const html=entry.inlineApplianceCardHtml(products.F,state,{recommendations:[recommendation],planning_context:{household:{people_count:3,confirmed_count:true}}});
  assert.match(html,/인원수 기반 추천/);assert.doesNotMatch(html,/3인 가구 용량 비교/);assert.deepEqual(state.skus,[]);
  const unknown=entry.inlineApplianceCardHtml(products.F,state,{recommendations:[recommendation],planning_context:{household:{confirmed_count:false}}});assert.match(unknown,/공간 기준 추천/);assert.doesNotMatch(unknown,/인원수 기반 추천/);
});

test('빈 선택 저장·수량 경계·재시도·이탈 후 응답은 모델을 주입하거나 잠금을 풀지 않는다',async()=>{
  let fail=true;const writes=[];const model=entry.createInlineApplianceSelection({initial:{skus:['F'],confirmed:true},productOf:s=>products[s],save:async skus=>{writes.push(skus);if(fail)throw Error('실패');return {skus,confirmed:!!skus.length};}});
  for(const n of [-1,13,NaN])assert.equal(model.setQuantity('F',n),false);
  model.setQuantity('F',2);await tick();model.sync({skus:['F'],confirmed:true});assert.deepEqual(model.state().skus,['F','F']);assert.equal(model.state().ready,false);
  fail=false;await model.retry();assert.equal(model.state().ready,true);
  model.setQuantity('F',0);await tick();assert.deepEqual(writes.at(-1),[]);assert.equal(model.state().ready,false);
  const pending=wait();let saved=0;const other=entry.createInlineApplianceSelection({initial:{skus:[],confirmed:false},productOf:s=>products[s],save:()=>pending.promise,onSaved:()=>saved++});other.setQuantity('F',1);other.dispose();pending.resolve({skus:['F'],confirmed:true});await tick();assert.equal(saved,0);
});

const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8').replace(/\r\n/g,'\n');
function actualLoad(scope){const begin=source.indexOf('const load = async (force) => {'),end=source.indexOf('\n  };\n  setHint();',begin);assert.ok(begin>=0&&end>begin);return vm.runInNewContext('('+source.slice(begin+'const load = '.length,end+4).trim().replace(/;$/,'')+')',scope);}
for(const key of ['drag','drag3d','runEd','lightRealState','laundryRealState'])test(`조회 대기 중 ${key} 시작 뒤 도착한 실제 load 응답이 미리보기를 덮지 않는다`,async()=>{
  const pending=wait(),old={scene_state:{marker:'preview'}},scope={drag:null,drag3d:null,runEd:null,lightRealState:null,laundryRealState:null,editSeq:0,version:0,studio:{isConnected:true},pid:'p',project:old,room:{},zones:[],ROOMS:{},homeInfo:{},lighting:{refreshContext(){throw Error('이미 대입됨');}},api:path=>path.endsWith('/version')?Promise.resolve({version:1}):pending.promise};
  const task=actualLoad(scope)(true).catch(()=>{});await tick();scope[key]={active:true};pending.resolve({scene_state:{marker:'server'}});await task;assert.equal(scope.project,old);
});

for(const hit of [null,{type:'placement',id:'table'},{type:'object',id:'scanned-table'}])test(`평면 조명 arm은 ${hit?.type||'바닥'} hit를 서버 preview 경로에 먼저 전달하고 drag를 시작하지 않는다`,()=>{
  const begin=source.indexOf('svg.onpointerdown = (e) => {'),end=source.indexOf('\n  svg.onpointermove',begin),calls=[];
  const scope={homeDock:null,mainPreview:null,wallPicking:false,wallMove:null,pv:{toWorld:()=>[1,2]},curtainArm:null,lightArm:(p,h)=>calls.push([p,h]),mode:'move',floorAction:()=>false,project:{scene_state:{placements:[{placement_id:'table',sku:'decor:table',center_xz:[1,2]}]}},multi:new Set(),selPl:null,selObj:null,drag:null,armed:null,groupOf:()=>null,moveSet:()=>[],setTab(){},renderInspector(){},draw(){},svg:{setPointerCapture(){}}};
  const fn=vm.runInNewContext('('+source.slice(begin+'svg.onpointerdown = '.length,end).trim().replace(/;$/,'')+')',scope);
  fn({target:{closest:s=>hit?.type==='placement'&&s==='[data-pl]'?{dataset:{pl:hit.id}}:hit?.type==='object'&&s==='[data-obj]'?{dataset:{obj:hit.id}}:null}});
  assert.equal(calls.length,1);assert.deepEqual(JSON.parse(JSON.stringify(calls[0])),[[1,2],hit||{}]);assert.equal(scope.drag,null);
});
for(const hit of [null,{type:'placement',id:'win'},{type:'object',id:'scanned-table'}])test(`평면 커튼 arm은 ${hit?.type||'바닥'}을 눌러도 직접 넣은 창(data-pl)만 넘기고 조명·끌기로 가지 않는다`,()=>{
  const begin=source.indexOf('svg.onpointerdown = (e) => {'),end=source.indexOf('\n  svg.onpointermove',begin),picked=[],lights=[];
  const scope={homeDock:null,mainPreview:null,wallPicking:false,wallMove:null,pv:{toWorld:()=>[1,2]},curtainArm:(h)=>picked.push(h),lightArm:(p,h)=>lights.push([p,h]),mode:'move',floorAction:()=>false,project:{scene_state:{placements:[]}},multi:new Set(),selPl:null,selObj:null,drag:null,armed:null,groupOf:()=>null,moveSet:()=>[],setTab(){},renderInspector(){},draw(){},svg:{setPointerCapture(){}}};
  const fn=vm.runInNewContext('('+source.slice(begin+'svg.onpointerdown = '.length,end).trim().replace(/;$/,'')+')',scope);
  fn({target:{closest:s=>hit?.type==='placement'&&s==='[data-pl]'?{dataset:{pl:hit.id}}:hit?.type==='object'&&s==='[data-obj]'?{dataset:{obj:hit.id}}:null}});
  assert.deepEqual(JSON.parse(JSON.stringify(picked)),[hit?.type==='placement'?hit:{}]);assert.equal(lights.length,0);assert.equal(scope.drag,null);
});
test('평면도에서 하우니 영역을 누르면 가구 드래그 대신 같은 영역 선택 창구를 호출한다',()=>{
 const begin=source.indexOf('svg.onpointerdown = (e) => {'),end=source.indexOf('\n  svg.onpointermove',begin),picked=[];
 const scope={homeDock:null,mainPreview:null,pv:{toWorld:()=>[6,5]},curtainArm:null,lightArm:null,aimPick:null,runEd:{picking:()=>false,pickZoneAt:p=>{picked.push(p);return true;}},svg:{},floorAction:()=>{throw Error('기존 편집까지 전달됨');}};
 const fn=vm.runInNewContext('('+source.slice(begin+'svg.onpointerdown = '.length,end).trim().replace(/;$/,'')+')',scope);
 fn({target:{closest:()=>null}});assert.deepEqual(JSON.parse(JSON.stringify(picked)),[[6,5]]);
});
test('평면도에서 하우니 포인터로 벽·문·가구를 누르면 그 대상을 포인터에 넘기고 다른 편집으로 가지 않는다',()=>{
 const begin=source.indexOf('svg.onpointerdown = (e) => {'),end=source.indexOf('\n  svg.onpointermove',begin),picked=[];
 let near=null; // 평면도 벽 선 옆을 누른 것: 가까운 벽 (areas.wallNear)
 const scope={homeDock:null,mainPreview:null,pv:{toWorld:()=>[6,5]},curtainArm:null,lightArm:null,room:{openings:[{opening_id:'d1',wall_id:'w2'}],walls:[]},aimPick:(h,p)=>picked.push([h,p]),wallNear:()=>near,
   runEd:{picking:()=>true,pickWall:()=>{throw Error('설계 창까지 전달됨');}},svg:{},floorAction:()=>{throw Error('기존 편집까지 전달됨');}};
 const fn=vm.runInNewContext('('+source.slice(begin+'svg.onpointerdown = '.length,end).trim().replace(/;$/,'')+')',scope);
 const at=(sel,data)=>({target:{closest:s=>s===sel?{dataset:data}:null}});
 fn(at('[data-wall]',{wall:'w1'}));fn(at('[data-op]',{op:'d1'}));fn(at('[data-pl]',{pl:'p1'}));fn({target:{closest:()=>null}});
 near='w9';fn({target:{closest:()=>null}});
 assert.deepEqual(JSON.parse(JSON.stringify(picked)),[[{type:'wall',id:'w1'},[6,5]],[{type:'opening',id:'d1'},[6,5]],[{type:'placement',id:'p1'},[6,5]],[null,[6,5]],[{type:'wall',id:'w9'},[6,5]]]);
});
