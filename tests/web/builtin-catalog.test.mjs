import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import * as entry from '../../apps/web/js/applianceentry.js';
const lib=await import('../../apps/web/js/catalogsections.js').catch(()=>({}));
const fn=name=>{assert.equal(typeof lib[name],'function',name);return lib[name];};
const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8').replace(/\r\n/g,'\n');
const kitchenSource=fs.readFileSync(new URL('../../apps/web/js/kitchen.js',import.meta.url),'utf8').replace(/\r\n/g,'\n');
const kitchenLibHtml=(...args)=>{const start=kitchenSource.indexOf('export function kitchenLibHtml'),end=kitchenSource.indexOf('\n}',start)+2;return vm.runInNewContext('('+kitchenSource.slice(start,end).replace(/^export /,'')+')',{CAB_PREFIX:'decor:cab_',ICON:{},esc:String,cabinetSection:lib.cabinetSection})(...args);};
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const product=(sku,price,color)=>Object.freeze({sku,name:'모델 '+sku,category:'dishwasher',color,price_krw:price,listed:true,sale_status:'ACTIVE',product_dims_mm:{w:600,h:815,d:600}});
const products={A:product('A',100,'베이지'),BLUE:product('BLUE',150,'블루'),B:product('B',200,'화이트'),C:product('C',300,'블랙')};
const options={productOf:s=>products[s],variantsOf:s=>s==='A'||s==='BLUE'?[products.A,products.BLUE]:[products[s]]};
const model=()=>entry.createInlineApplianceSelection({initial:{skus:['A','A','B','C'],confirmed:true},productOf:options.productOf,save:async skus=>({skus,confirmed:!!skus.length})});

test('상단 탭 여섯 개의 순서와 이름이 맞고 기존 주방·수납 진입은 노출하지 않는다',()=>{
  const html=fn('libraryTabsHtml')(),tabs=[...html.matchAll(/data-tab="([^"]+)"[^>]*>([^<]+)<\/button>/g)].map(m=>[m[1],m[2]]);
  assert.deepEqual(tabs,[['all','전체'],['lg','LG 가전'],['furniture','가구'],['builtin','빌트인'],['decor','소품'],['finish','벽지·바닥']]);
  const nav=source.match(/<nav[^>]+id="libTabs"[\s\S]*?<\/nav>/)?.[0];
  assert.match(nav,/libraryTabsHtml\(\)/);assert.doesNotMatch(nav,/data-tab="(?:storage|kitchen)"/);
});
test('기존 저장 탭은 수납→가구의 수납·선반, 주방→빌트인으로 복원한다',()=>{
  const restore=fn('libraryLocation');
  assert.deepEqual(restore({libTab:'storage'}),{tab:'furniture',furnitureGroup:'storage',builtinGroup:'cabinets'});
  assert.equal(restore({libTab:'kitchen'}).tab,'builtin');
  assert.equal(restore({libTab:'finish'}).tab,'finish');assert.equal(restore({libTab:'not-a-tab'}).tab,'lg');
  assert.equal(restore({libTab:'furniture',furnitureGroup:'storage'}).furnitureGroup,'storage');
});
test('빌트인 가전은 공식 출처·확인일과 built_in 설치 방식이 있는 실제 SKU만 해당한다',()=>{
  const yes=fn('isVerifiedBuiltin'),base={sku:'DUE6BGE',install_type:'built_in',source_url:'https://www.lge.co.kr/dishwashers/due6bge',source_checked_at:'2026-12-01'};
  assert.equal(yes(base),true);
  for(const p of [{...base,install_type:'freestanding',category:'microwave'},{...base,sku:'HEI1V9E',install_type:'freestanding',category:'induction'},{...base,install_type:'built_in_look'},{...base,install_type:null},{...base,source_url:null},{...base,source_checked_at:null},{...base,demo_only:true}])assert.equal(yes(p),false);
  assert.equal(yes({...base,source_url:'https://www.lge.com/kr/product/x'}),true);
  assert.equal(yes({...base,source_url:'https://lge.co.kr.example.org/x'}),false);
});
test('가전 전용 장과 거실 붙박이·싱크·팬트리를 분류하되 주방 가구 섹션을 남기지 않는다',()=>{
  const section=fn('cabinetSection');
  for(const kind of ['fridge','dishwasher','oven_tall','cooktop_base','hood_cab','appliance_tall'])assert.equal(section({kind}),'cabinets');
  for(const kind of ['sink','base','pantry','glass_tall','low','low_wall','tvwall','filler'])assert.equal(section({kind}),'furniture');
  assert.equal(section({kind:'sink',host:[]}), 'furniture');assert.equal(section({kind:'oven_tall',host:['oven']}),'cabinets');
  const kinds=['fridge','sink','pantry','tvwall','appliance_tall','filler'].map(kind=>({kind,label:kind,stage:1}));
  const furniture=kitchenLibHtml(kinds,'furniture'),cabinets=kitchenLibHtml(kinds,'cabinets');
  assert.match(furniture,/빌트인 가구/);assert.match(furniture,/decor:cab_sink/);assert.match(furniture,/decor:cab_pantry/);assert.match(furniture,/decor:cab_tvwall/);
  assert.doesNotMatch(furniture,/주방 가구|가전 맞춤장|decor:cab_fridge/);assert.match(cabinets,/decor:cab_fridge/);assert.match(cabinets,/decor:cab_appliance_tall/);assert.doesNotMatch(cabinets,/decor:cab_sink/);
});

test('실제 카탈로그의 CMF 색상도 선택 요약과 변경 목록에 표시한다',()=>{
  const p={...products.A,color:undefined,cmf_options:[{color:'네이처 베이지'}]};
  const html=entry.inlineApplianceEntryHtml({skus:['A'],ready:true},s=>s,{mode:'builtin',productOf:()=>p,variantsOf:()=>[p,products.BLUE]});
  assert.match(html,/A · 네이처 베이지/);assert.match(html,/네이처 베이지 · A/);
});
test('공통 선택 A×2+B+C는 4대·700원이며 상품 참조와 미확인 모델 수량도 보존한다',()=>{
  const summarize=fn('selectionSummary'),skus=Object.freeze(['A','A','B','C']),s=summarize(skus,options.productOf);
  assert.equal(s.quantity,4);assert.equal(s.totalKrw,700);assert.equal(s.rows.length,3);assert.equal(s.rows[0].quantity,2);assert.equal(s.rows[0].product,products.A);
  assert.deepEqual(skus,['A','A','B','C']);const unknown=summarize(['MISSING','MISSING','A'],options.productOf);assert.equal(unknown.quantity,3);assert.equal(unknown.rows[0].quantity,2);assert.equal(unknown.totalKrw,null);
});

test('기존 싱크·하부장·후드는 빌트인으로 옮기고 일반·디자인 수납의 원본 분류는 보존한다',()=>{
  const group=fn('decorLibraryGroup');
  for(const sku of ['decor:sink','decor:basecab','decor:island','decor:hood'])assert.equal(group({sku,group:'storage'}),'builtin');
  for(const sku of ['decor:dresser','decor:storage','decor:shelf','decor:tvstand'])assert.equal(group({sku,group:'storage'}),'storage');
  const d=Object.freeze({sku:'decor:f2_storage',group:'storage',v2:{category:'storage'}});assert.equal(group(d),'storage');assert.equal(d.group,'storage');
});
test('직접 설계하기는 빌트인에만 표시하고 LG는 같은 목록으로 이동하는 링크를 쓴다',()=>{
  const st=model().state(),lg=entry.inlineApplianceEntryHtml(st,s=>products[s].name,{...options,mode:'lg'}),builtin=entry.inlineApplianceEntryHtml(st,s=>products[s].name,{...options,mode:'builtin'});
  assert.doesNotMatch(lg,/data-run-new|직접 설계하기|맞춤가구 설계/);assert.match(lg,/data-design-view/);assert.match(lg,/빌트인에서 보기/);
  assert.match(builtin,/선택한 가전 4대/);assert.match(builtin,/data-run-new>직접 설계하기/);assert.match(builtin,/베이지/);assert.match(builtin,/700원/);assert.match(builtin,/data-picked-qty="A"[^>]*value="2"/);
});
test('빈 선택·저장 중·실패 상태는 설계를 잠그고 0대에도 가전 선택 안내를 보여 준다',()=>{
  for(const st of [{skus:[],ready:false},{skus:['A'],ready:false,saving:true},{skus:['A'],ready:false,error:'실패'}]){
    const html=entry.inlineApplianceEntryHtml(st,s=>s,{...options,mode:'builtin'});assert.match(html,/data-run-new disabled/);
  }
  const empty=entry.inlineApplianceEntryHtml({skus:[],ready:false},s=>s,{mode:'builtin'});
  assert.match(empty,/선택한 가전 0대/);assert.match(empty,/설계할 가전 고르기/);assert.match(empty,/data-design-browse/);
});
test('명시적으로 색상 모델을 바꾸면 수량을 보존해 원자적으로 저장하고 양쪽 카드가 같은 수량을 쓴다',async()=>{
  const m=model();assert.equal(typeof m.replaceSku,'function');assert.equal(m.replaceSku('A','BLUE'),true);await tick();
  assert.deepEqual(m.state().skus,['BLUE','BLUE','B','C']);assert.equal(m.state().ready,true);
  assert.equal(fn('selectionSummary')(m.state().skus,options.productOf).totalKrw,800);
  assert.match(entry.inlineApplianceCardHtml(products.BLUE,m.state()),/data-design-qty="BLUE"[^>]*value="2"/);
  m.setQuantity('BLUE',1);await tick();assert.equal(m.state().skus.length,3);
});
test('다른 선택 모델로 치환하면 합쳐진 수량을 유지하고 취소·없는 모델은 선택을 바꾸지 않는다',async()=>{
  const m=model();assert.equal(typeof m.replaceSku,'function');m.beginEdit();m.replaceSku('A','B');assert.deepEqual(m.state().skus,['B','B','B','C']);m.cancel();assert.deepEqual(m.state().skus,['A','A','B','C']);
  assert.equal(m.replaceSku('A','MISSING'),false);assert.deepEqual(m.state().skus,['A','A','B','C']);
});
test('탭 전환과 기존 탭 마이그레이션은 설계를 실행하거나 공통 가전 목록을 고치지 않는다',()=>{
  const m=model(),calls=[],env={libraryLocation:fn('libraryLocation'),libTab:'lg',furnitureGroup:'all',builtinGroup:'cabinets',libAside:{dataset:{}},selectedLightId:null,lightArm:null,lightRealState:null,curtainArm:null,curtains:null,
    document:{querySelectorAll:()=>[]},pid:'test',saveUiState:()=>{},renderDecorLib(){},renderLib(){},renderLibraryGroups(){},markPaintRoom(){},syncCatsMore(){},openLib(){},openRun:()=>calls.push('run'),api:()=>calls.push('write')};
  const begin=source.indexOf('const setLibTab = '),end=source.indexOf('\n  };',begin);
  const set=vm.runInNewContext('('+source.slice(begin+'const setLibTab = '.length,end+4)+')',env);
  for(const tab of ['builtin','furniture','lg','storage','kitchen'])set(tab);
  assert.equal(env.libTab,'builtin');assert.equal(env.furnitureGroup,'storage');assert.deepEqual(calls,[]);assert.deepEqual(m.state().skus,['A','A','B','C']);
});

test('카탈로그 가족·혜택 요청을 기다리는 중에도 탭을 선택하고 준비 뒤 선택한 탭을 그린다',()=>{
  const init=source.match(/let renderLib\s*=\s*\(\)\s*=>\s*\{\s*\};/);
  assert.ok(init,'비동기 카탈로그 로딩 전에 안전한 목록 렌더러를 둔다');
  assert.ok(source.indexOf(init[0])<source.indexOf('const setLibTab = '));
  assert.ok(source.includes('catalogViewReady?')||source.includes('catalogViewReady ?'),'선택 요약도 가족 데이터 준비 후 변형을 읽는다');
  const begin=source.indexOf('const setLibTab = '),end=source.indexOf('\n  };',begin),calls=[];
  const env={libraryLocation:fn('libraryLocation'),libTab:'lg',furnitureGroup:'all',builtinGroup:'cabinets',libAside:{dataset:{}},selectedLightId:null,lightArm:null,lightRealState:null,curtainArm:null,curtains:null,document:{querySelectorAll:()=>[]},pid:'test',saveUiState(){},renderDecorLib(){},markPaintRoom(){},syncCatsMore(){},openLib(){}};
  vm.runInNewContext(init[0]+'\n'+source.slice(begin,end+5)+'\nsetLibTab("builtin");renderLib=()=>calls.push(libTab);renderLib();',{...env,calls});
  assert.deepEqual(calls,['builtin']);
});
