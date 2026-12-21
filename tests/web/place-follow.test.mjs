// 배치하기·담은 것 (12-15 지예): 추천 자리에 바로 놓지 않고, PC는 제품이 마우스를 따라오다 누른 자리에 놓인다
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {cartRows} from '../../apps/web/js/cart.js';
import {LIBRARY_TABS,libraryLocation,libraryTabsHtml,catalogDesignEntryHtml} from '../../apps/web/js/catalogsections.js';
const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8');
function constant(name,env){const a=source.indexOf(`  const ${name} =`),b=source.indexOf('\n  };',a);assert.ok(a>0,`${name} 없음`);return vm.runInNewContext(source.slice(a,b+5)+`;${name}`,env);}
const placeEnv=(hover,surface=null,extra={})=>{
  const seen=[];
  const env={seen,globalThis:{matchMedia:()=>({matches:hover})},catalogRequiredSurface:()=>surface,manualDesignZone:null,armedSize:()=>[.6,.8,.6],
    prodOf:()=>null,catalogDraft:{state:()=>null},cancelCatalog:()=>true,toast:m=>seen.push(['toast',m]),
    arm:sku=>seen.push(['arm',sku]),beginCatalogPlacement:(sku,size,opts)=>seen.push(['draft',sku,size,opts?.auto,...(opts?.follow?['follow']:[])]),...extra};
  return env;
};

test('PC에서 배치하기를 누르면 추천 자리로 가지 않고 제품을 손에 든다 (마우스를 따라온다)',()=>{
  const env=placeEnv(true);constant('startPlace',env)('F873SN55');
  assert.deepEqual(env.seen,[['arm','F873SN55']]);
});
test('휴대폰은 미리보기로 시작하되 추천 자리를 찾지 않는다 (화면 가운데에서 바닥을 눌러 옮긴다)',()=>{
  const env=placeEnv(false);constant('startPlace',env)('F873SN55');
  assert.deepEqual(env.seen,[['draft','F873SN55',null,false]]);
});
test('상판·천장·문 자리처럼 설치면을 골라야 하는 제품도 PC에서는 마우스를 따라온다 (가운데에 미리 놓지 않는다, 12-17 지예)',()=>{
  for(const s of ['countertop','ceiling','opening']){
    const env=placeEnv(true,s);constant('startPlace',env)('decor:cab_counter');
    assert.deepEqual(env.seen,[['draft','decor:cab_counter',null,false,'follow']],s);
  }
  const phone=placeEnv(false,'countertop');constant('startPlace',phone)('BEI3QKBLOE');
  assert.deepEqual(phone.seen,[['draft','BEI3QKBLOE',null,false]],'휴대폰은 그대로 가운데 미리보기');
});
const followDraftEnv=(extra={})=>{
  const order=[],env={order,catalogDraft:{begin(item){order.push(['begin',item.origin]);return {token:1};},state:()=>({token:1,moved:false})},pid:'p_1',manualDesignZone:null,cabKindOf:()=>null,autoPlace(){},
    post:async()=>{throw new Error('auto-spot 부르면 안 됨');},armedSize:()=>[.6,.05,.5],setHint:t=>order.push(['hint',t]),
    viewer:{previewOrigin(){order.push('origin');return {xz:[2,2],point:[2,0,2]};},cancelHold(){},lookAt(){}},
    studio:{dataset:{view:'3d'},isConnected:true},setView(){},Promise,cancelCatalog:()=>true,openingDoors:null,armed:null,selPl:null,selObj:null,multi:null,
    wallPicking:false,wallMove:null,wallDraw:null,mode:null,catalogSurfacePick:null,catalogFollow:false,familyOf:()=>null,catalogRequiredSurface:()=>'countertop',renderInspector(){},toast:m=>order.push(['toast',m]),
    requestAnimationFrame:cb=>cb(),catalogStart:0,Set,lighting:null,curtains:null,FLOOR_PROMPT:'바닥',
    FOLLOW_HINT:vm.runInNewContext('('+source.match(/const FOLLOW_HINT = (\{.*\});/)[1]+')'),...extra};
  return env;
};
test('따라오기로 시작한 상판 제품은 화면 가운데에 미리 나타나지 않고, 상판을 누르라고 한다',async()=>{
  const env=followDraftEnv();
  await constant('beginCatalogPlacement',env)('BEI3QKBLOE',null,{auto:false,follow:true});
  assert.deepEqual(env.order.find(x=>x[0]==='begin'),['begin',null],'가운데 자리(origin) 없이 시작');
  assert.ok(!env.order.includes('origin'));
  assert.equal(vm.runInNewContext('catalogSurfacePick',env),'countertop');
  assert.equal(vm.runInNewContext('catalogFollow',env),true);
  assert.ok(env.order.some(x=>x[0]==='hint'&&/따라와요/.test(x[1])&&/상판/.test(x[1])));
  assert.ok(!env.order.some(x=>x[0]==='toast'),'바닥 안내를 띄우지 않는다');
});
test('따라오는 동안 마우스가 가리키는 상판으로 미리보기가 옮겨 간다',()=>{
  const moves=[],picked={center_xz:[1,2],base_m:.9,surface:{kind:'countertop',id:'pl_1'}};
  const env={catalogFollow:true,catalogSurfacePick:'countertop',catalogDraft:{state:()=>({pose:null})},updateCatalog:p=>moves.push(p),
    viewer:{previewSurfaceAt:(e,k)=>k==='countertop'&&e.clientX>0?picked:null}};
  const follow=constant('followCatalog',env);
  follow({clientX:5,buttons:0});follow({clientX:-1,buttons:0});follow({clientX:5,buttons:1});
  assert.deepEqual(JSON.parse(JSON.stringify(moves)),[picked],'상판 위에서만, 누른 채 끌 때는 안 옮긴다');
  env.catalogFollow=false;follow({clientX:5,buttons:0});
  assert.equal(moves.length,1,'따라오기가 아니면 그대로');
});
test('따라오던 상판 제품은 상판을 누르면 바로 놓이고, 못 놓으면 계속 따라온다',async()=>{
  let confirms=0;const toasts=[];
  const hints=[],env={catalogFollow:true,catalogSurfacePick:null,toast:(m)=>toasts.push(m),clearTimeout(){},catalogCheckTimer:0,setHint:h=>hints.push(h),FOLLOW_HINT:{countertop:'상판을 누르세요'},
    catalogDraft:{confirm:async()=>{confirms++;if(confirms===2)throw new Error('겹쳐요');return {};},state:()=>({sku:'X'})}};
  const drop=constant('dropFollowed',env);
  await drop('countertop');assert.equal(confirms,1);
  await drop('countertop');assert.equal(confirms,2);assert.deepEqual(toasts,['겹쳐요']);
  assert.equal(vm.runInNewContext('catalogSurfacePick',env),'countertop','실패하면 다시 상판을 따라간다');
  assert.deepEqual(hints,['상판을 누르세요'],'안내도 다시 따라오기로');
  const click=source.slice(source.indexOf('if(catalogSurfacePick){'),source.indexOf('}else moveDraftTo('));
  assert.match(click,/if\(picked\)\{updateCatalog\(picked\);catalogSurfacePick=null;if\(catalogFollow\)dropFollowed\(/);
  assert.match(source,/addEventListener\("pointermove", followCatalog\)/);
});
test('휴대폰 벽걸이도 추천 자리로 가지 않는다',()=>{
  const env=placeEnv(false,'wall');constant('startPlace',env)('OLED65C5ENA');
  assert.deepEqual(env.seen,[['draft','OLED65C5ENA',null,false]]);
});
test('영역 설계 중이어도 PC는 손에 든다 (누른 자리에서 영역 검사 미리보기가 열린다)',()=>{
  const env=placeEnv(true,null,{manualDesignZone:{zone_id:'k'}});constant('startPlace',env)('decor:chair');
  assert.deepEqual(env.seen,[['arm','decor:chair']]);
});
test('치수가 없는 제품은 들지 않고 알린다',()=>{
  const env=placeEnv(true,null,{armedSize:()=>null});constant('startPlace',env)('X');
  assert.equal(env.seen.length,1);assert.equal(env.seen[0][0],'toast');
});
test('숨긴 제품은 새 배치로 시작할 수 없다',()=>{
  const env=placeEnv(true,null,{prodOf:()=>({withdrawn:true})});
  constant('startPlace',env)('MLJ39ER');
  assert.deepEqual(env.seen,[['toast','기존 설계에서 유지하는 모델이에요']]);
});
test('미리보기를 고치던 중 배치하기를 누르면 미리보기를 거두고 든다',()=>{
  let cancelled=0;
  const env=placeEnv(true,null,{catalogDraft:{state:()=>({sku:'old'})},cancelCatalog:()=>{cancelled++;return true;}});
  constant('startPlace',env)('F873SN55');
  assert.equal(cancelled,1);assert.deepEqual(env.seen,[['arm','F873SN55']]);
});

test('목록·상세·가구 타일·추천 카드·하우니 넣어 보기·첫 안내의 배치하기는 모두 startPlace로 (12-16 지예: 같은 기능은 다 같게)',()=>{
  assert.match(source,/#lib \[data-place\]"\)\.forEach\(\(b\) => \(b\.onclick = \(e\) => \{ e\.stopPropagation\(\); startPlace\(b\.dataset\.place\)/);
  assert.match(source,/startPlace\(b\.dataset\.decor\)/);
  const pd=source.slice(source.indexOf('if (sized && place) place.onclick'),source.indexOf('const pdCab'));
  assert.match(pd,/startPlace\(sku\)/);
  assert.match(source,/\[data-splace\]"\)\.forEach\(\(b\) => \(b\.onclick = \(\) => \{ startPlace\(b\.dataset\.splace\)/);
  const tries=[...source.matchAll(/\[data-try\]"\)\.forEach\(\(b\) => \(b\.onclick = \(\) => \{([\s\S]*?)\}\)\);/g)].map(m=>m[1]);
  assert.equal(tries.length,2);for(const t of tries)assert.match(t,/startPlace\(sku\)/);
  const tour=source.slice(source.indexOf('const tryIt = guard('),source.indexOf('const runTour ='));
  assert.match(tour,/startPlace\(sku\)/);assert.doesNotMatch(tour,/autoPlace\(/);
});
// 새 단추가 startPlace를 건너뛰고 바로 놓거나 추천 자리로 보내면 여기서 걸린다
test('제품 하나를 바로 놓거나 손에 드는 길은 startPlace 말고는 정해진 곳에만 있다',()=>{
  const lines=source.split('\n').map(l=>l.trim());
  const auto=lines.filter(l=>/(^|[^.\w])autoPlace\(/.test(l)&&!/const autoPlace =/.test(l));
  assert.deepEqual(auto.map(l=>/actAuto/.test(l)?'actAuto':/spot\?\.direct/.test(l)?'direct':l),['direct','actAuto'],'autoPlace는 알맞은 자리에 놓기 단추·후드 direct만');
  const begin=lines.filter(l=>/(^|[^.\w])beginCatalogPlacement\(/.test(l)&&!/const beginCatalogPlacement =/.test(l));
  assert.deepEqual(begin.map(l=>/__lgbOpenPreview/.test(l)?'hook':/manualDesignZone/.test(l)?'zone':/auto:false/.test(l)?'start':l),['hook','zone','start']);
  const armed=lines.filter(l=>/(^|[^.\w])arm\((?!null\)|\)|fn)/.test(l)&&!/const arm =/.test(l));
  assert.deepEqual(armed,['arm(sku);return;']);
});
test('설치면을 골라야 하는 제품은 추천 자리를 찾지 않으면 다음에 누른 설치면에 놓는다',async()=>{
  const env={catalogDraft:{begin(){return {token:1};},state:()=>({token:1,moved:false})},pid:'p_1',manualDesignZone:null,cabKindOf:()=>null,autoPlace(){},
    post:async()=>{throw new Error('auto-spot 부르면 안 됨');},armedSize:()=>[1,1,1],setHint(){},
    viewer:{previewOrigin(){return {xz:[2,2],point:[2,0,2]};},cancelHold(){},lookAt(){}},
    studio:{dataset:{view:'3d'},isConnected:true},setView(){},Promise,cancelCatalog:()=>true,openingDoors:null,armed:null,selPl:null,selObj:null,multi:null,
    wallPicking:false,wallMove:null,wallDraw:null,mode:null,catalogSurfacePick:null,familyOf:()=>null,catalogRequiredSurface:()=>'countertop',renderInspector(){},toast(){},
    requestAnimationFrame:cb=>cb(),catalogStart:0,Set,lighting:null,curtains:null};
  await constant('beginCatalogPlacement',env)('BEI3QKBLOE',null,{auto:false});
  assert.equal(vm.runInNewContext('catalogSurfacePick',env),'countertop');
});

test('추천 자리를 찾지 말라고 하면 auto-spot을 부르지 않고 화면 가운데에서 시작한다',async()=>{
  const order=[],env={catalogDraft:{begin(){order.push('begin');return {token:1};},state:()=>({token:1,moved:false}),suggest(){order.push('suggest');return true;}},pid:'p_1',manualDesignZone:null,cabKindOf:()=>null,autoPlace(){},
    post:async url=>{order.push('post:'+url.split('/').pop());return {found:true,pose:{center_xz:[1,2],yaw_rad:0}};},armedSize:()=>[1,1,1],
    viewer:{previewOrigin(){return {xz:[2,2],point:[2,0,2]};},cancelHold(){},lookAt(){order.push('look');}},
    studio:{dataset:{view:'3d'},isConnected:true},setView(){},Promise,cancelCatalog:()=>true,openingDoors:null,armed:null,selPl:null,selObj:null,multi:null,
    wallPicking:false,wallMove:null,wallDraw:null,mode:null,catalogSurfacePick:null,familyOf:()=>null,catalogRequiredSurface:()=>null,renderInspector(){},toast(){},
    requestAnimationFrame:cb=>cb(),catalogStart:0,Set,lighting:null,curtains:null};
  await constant('beginCatalogPlacement',env)('decor:table',null,{auto:false});
  assert.deepEqual(order,['begin']);
});

test('미리보기 중 바닥을 누르면 그 자리로 옮긴다 (벽 가까우면 붙은 자리·방향으로)',()=>{
  const moves=[],env={updateCatalog:p=>moves.push(p),toast(){},FLOOR_PROMPT:'바닥',snapCatalog:(xz)=>xz[1]<.5?{xz:[xz[0],.3],yaw:Math.PI/2}:null};
  const moveDraftTo=constant('moveDraftTo',env);
  moveDraftTo({pose:{center_xz:[2,2],yaw_rad:0}},{xz:[1,3],point:[1,0,3]});
  moveDraftTo({pose:{center_xz:[2,2],yaw_rad:0}},{xz:[1,.4],point:[1,0,.4]});
  assert.deepEqual(JSON.parse(JSON.stringify(moves)),[{center_xz:[1,3],base_m:0},{center_xz:[1,.3],yaw_rad:Math.PI/2,base_m:0}]);
});
test('설치면이 정해진 미리보기는 바닥을 눌러도 옮기지 않는다',()=>{
  const moves=[],env={updateCatalog:p=>moves.push(p),toast(){},FLOOR_PROMPT:'바닥',snapCatalog:()=>null};
  constant('moveDraftTo',env)({pose:{center_xz:[2,2],yaw_rad:0},requiredSurface:'countertop'},{xz:[1,3],point:[1,0,3]});
  assert.equal(moves.length,0);
});

test('담은 것: 담은 가전마다 몇 대 담았고 몇 대 놓았는지',()=>{
  const rows=cartRows(['A','B','A'],[{sku:'A'},{sku:'C'}]);
  assert.deepEqual(rows,[{sku:'A',want:2,placed:1},{sku:'B',want:1,placed:0}]);
  assert.deepEqual(cartRows([],[{sku:'A'}]),[]);
});
test('담은 것은 탭 줄이 아니라 하우니 입구 옆 단추이고, 다시 열면 그 판으로 돌아온다',()=>{
  assert.deepEqual(LIBRARY_TABS[0],['cart','담은 것']);
  assert.doesNotMatch(libraryTabsHtml(),/data-tab="cart"/);assert.match(catalogDesignEntryHtml(),/data-tab="cart"/);
  assert.match(source,/#libTabs \[data-tab\], #catalogDesignEntry \[data-tab\]"\)\.forEach\(\(b\) => \(b\.onclick/);
  assert.equal(libraryLocation({libTab:'cart'}).tab,'cart');
  assert.equal(libraryLocation({}).tab,'lg');
});
test('담은 것 탭은 꾸미기 판 자리에 목록을 그리고, 놓기는 startPlace로',()=>{
  assert.match(source,/if \(libTab === "cart"\) \{ renderCart\(box\); return; \}/);
  const cart=source.slice(source.indexOf('  const renderCart ='),source.indexOf('\n  };',source.indexOf('  const renderCart =')));
  assert.match(cart,/cartRows\(/);assert.match(cart,/startPlace\(/);assert.match(cart,/하나 더 놓기/);
});
