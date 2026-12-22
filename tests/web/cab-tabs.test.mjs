// 맞춤장 사이드바: 기능별 위쪽 탭(제품·치수·마감·붙이기)으로 나누고 글은 숫자·판정만 (지예 12-17)
import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.document = {getElementById:()=>null};
globalThis.window = {LGB_API:''};
const kitchen = await import('../../apps/web/js/kitchen.js');

const cab = (kind='fridge') => ({placement_id:'c1', cab:{kind, mode:'new', outer_mm:{w:958,h:2300,d:720}, parts:{side_l:18,side_r:18,upper_h:400,doors:2}, finish:{}}});
const panel = (o={}) => kitchen.cabPanelHtml({x:cab(o.kind), app:null, product:null, kind:{label:'냉장고장'}, finishes:{}, candidates:[], ...o});
const tabs = (html) => [...html.matchAll(/role="tab"[^>]*data-pane-tab="(\w+)"/g)].map((m)=>m[1]);
const shown = (html) => [...html.matchAll(/data-pane="(\w+)"(?![^>]*hidden)/g)].map((m)=>m[1]);

test('가전 장은 제품·치수·안쪽·마감·붙이기 탭, 가전 없는 장은 제품 탭이 없다', () => {
  assert.deepEqual(tabs(panel()), ['product','size','inner','finish','set']);
  assert.deepEqual(tabs(panel({kind:'drawer'})), ['size','inner','finish','set']);
  assert.deepEqual(tabs(panel({kind:'dishwasher'})), ['product','size','finish','set']); // 나눌 칸이 없는 장
});

test('고른 탭 한 장만 보이고, 없는 탭을 고르면 첫 탭', () => {
  assert.deepEqual(shown(panel({page:'finish'})), ['finish']);
  assert.deepEqual(shown(panel({kind:'drawer', page:'product'})), ['size']);
  assert.match(panel({page:'set'}), /data-pane-tab="set"[^>]*aria-selected="true"/);
});

test('붙이기 탭: 서랍장·싱크·하부장·키큰장·오픈장·상부장을 왼쪽·오른쪽에 붙인다', () => {
  const html = panel({page:'set'});
  const kinds = [...html.matchAll(/data-attach="(\w+)"/g)].map((m)=>m[1]);
  for (const k of ['drawer','sink','base','tall','pantry','wall']) assert.ok(kinds.includes(k), k);
  assert.match(html, /data-attach-side="-1"/);
  assert.match(html, /data-attach-side="1"/);
});

test('붙이기 탭: 빌트인 가전 장(냉장고·식기세척기·오븐·세탁·인덕션·후드·일반 가구장)도 따로 묶어 붙인다', () => {
  const html = panel({page:'set'});
  const group = html.match(/<div class="cab-attach built"[^>]*>([\s\S]*?)<\/div>/)?.[1] || '';
  const kinds = [...group.matchAll(/data-attach="(\w+)"/g)].map((m)=>m[1]);
  assert.deepEqual(kinds, ['fridge','dishwasher','oven_tall','appliance_tall','cooktop_base','hood_cab','furniture']);
});

test('탭 누르기와 붙이기 단추가 화면에 알린다', () => {
  const seen = [];
  const el = (data) => ({dataset:data, addEventListener:(_, fn)=>fn(), classList:{toggle(){}}, setAttribute(){}});
  const tab = el({paneTab:'set'});
  const box = {querySelector(sel){ return sel==='[data-attach-side].on' ? {dataset:{attachSide:'1'}} : null; },
    querySelectorAll(sel){ return sel==='[data-pane-tab]' ? [tab] : sel==='[data-attach]' ? [el({attach:'drawer'})] : []; }};
  kitchen.wireCabPanel(box, cab(), {close(){}, patch(){}, appliance(){}, appSku:()=>null, finish(){}, also(){}, page:(p)=>seen.push(['page',p]), attach:(k,s)=>seen.push(['attach',k,s])});
  tab.onclick();
  assert.deepEqual(seen, [['attach','drawer',1],['page','set']]);
});

test('설명 글은 툴팁으로: 제품 줄 아래 작은 설명 줄이 없다', () => {
  const html = kitchen.cabPanelHtml({x:cab(), app:{sku:'G1', placement_id:'a1'}, product:{name:'냉장고'}, kind:{label:'냉장고장'}, finishes:{}, candidates:[{sku:'G1',name:'냉장고',rule:true}], page:'product'});
  assert.doesNotMatch(html, /<small>G1 · LG 공식 설치 기준 있음<\/small>/);
  assert.match(html, /title="[^"]*LG 공식 설치 기준 있음/);
});

// 지예 12-17: 'LG 공식 기준 · 적합' 카드는 접을 수 있게, 제품 탭 맨 밑에
const check = (verdict) => ({verdict, scope:'범위', summary:'요약', axes:[], checks:[], outline:{w:{},h:{},d:{}}, source_url:'', source_title:''});
test('판정 카드는 접고 펴는 칸이고 제품 탭 맨 끝에 있다 (적합이면 접혀 있다)', () => {
  const x = {...cab(), cab_check: check('fit')};
  const html = kitchen.cabPanelHtml({x, app:{sku:'G1', placement_id:'a1'}, product:{name:'냉장고'}, kind:{label:'냉장고장'}, finishes:{}, candidates:[], page:'product',
    report:{hits:[], openDeg:90, stepDeg:5, clear:true}});
  const page = html.match(/data-pane="product"[^>]*>([\s\S]*?)<\/div>\s*<div class="cab-page"/)[1];
  assert.match(page, /<details class="cab-verdict[^"]*"[^>]*>\s*<summary><header>[\s\S]*<\/header><\/summary>[\s\S]*<\/details>\s*$/);
  assert.doesNotMatch(page.match(/<details[^>]*cab-verdict[^>]*>/)[0], /\bopen\b/);
  assert.ok(page.indexOf('cab-door') < page.indexOf('cab-verdict'));
});
test('안 맞는 판정은 펼쳐 둔다', () => {
  const html = kitchen.cabPanelHtml({x:{...cab(), cab_check: check('no_fit')}, app:null, product:null, kind:{label:'냉장고장'}, finishes:{}, candidates:[], page:'product'});
  assert.match(html, /<details open class="cab-verdict/);
});

test('붙이기 탭: 문 없는 오픈 칸(하부·상부·키큰)도 따로 묶어 붙인다', () => {
  const html = panel({page:'set'});
  const group = html.match(/<div class="cab-attach open"[^>]*>([\s\S]*?)<\/div>/)?.[1] || '';
  assert.deepEqual([...group.matchAll(/data-attach="([\w:]+)"/g)].map((m)=>m[1]), ['base:open','wall:open','tall:open']);
});
