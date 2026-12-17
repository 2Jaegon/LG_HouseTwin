import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.document = {getElementById:()=>null};
globalThis.window = {LGB_API:''};
const kitchen = await import('../../apps/web/js/kitchen.js');
const pick = await import('../../apps/web/js/cabpick.js');

const item = (sku, install_type, category, dims={w:700, h:1890, d:830}) => ({sku, name:`${category} ${sku}`, category, install_type,
  product_dims_mm:dims, listed:true, sale_status:'ACTIVE'});

test('빌트인 모델이 없는 제품군(세탁기·오븐·TV)은 새 장에도 일반 모델을 넣을 수 있다', () => {
  const list = [item('W1','freestanding','wash_tower'), item('S1','freestanding','styler'), item('T1','freestanding','refrigerator'),
    item('G1','built_in_look','refrigerator')];
  assert.deepEqual(kitchen.cabinetCandidates(list, ['wash_tower','styler'], 'new', new Set()).map(x=>x.sku).sort(), ['S1','W1']);
  assert.deepEqual(kitchen.cabinetCandidates(list, ['refrigerator'], 'new', new Set()).map(x=>x.sku), ['G1']);
});

test('후보에는 크기가 같이 온다 (고르는 창에 보여 준다)', () => {
  const [c] = kitchen.cabinetCandidates([item('W1','freestanding','washer')], ['washer'], 'new', new Set());
  assert.deepEqual(c.dims, {w:700, h:1890, d:830});
});

test('찾기는 이름·모델명에서 띄어쓰기 없이 찾는다', () => {
  const rows = [{sku:'W2520WZNM', name:'트롬 워시타워'}, {sku:'SC5GMR80S', name:'스타일러 오브제'}];
  assert.deepEqual(pick.filterPick(rows, '워시 타워').map(r=>r.sku), ['W2520WZNM']);
  assert.deepEqual(pick.filterPick(rows, 'sc5g').map(r=>r.sku), ['SC5GMR80S']);
  assert.equal(pick.filterPick(rows, '').length, 2);
});

test('고르는 창: 제품마다 고르기 단추, 건너뛰기로 장만 놓기', () => {
  const html = pick.cabPickHtml({label:'가전 키큰장', rows:[{sku:'W1', name:'트롬 워시타워', rule:false, dims:{w:700,h:1890,d:830}}], query:''});
  assert.match(html, /data-pick="W1"/);
  assert.match(html, /700 × 1,890 × 830/);
  assert.match(html, /data-pick-skip/);
  assert.match(html, /건너뛰기/);
  const empty = pick.cabPickHtml({label:'가전 키큰장', rows:[], query:'없는이름'});
  assert.match(empty, /찾는 제품이 없어요/);
  assert.match(empty, /data-pick-skip/);
});

test('고르는 창 글은 이스케이프한다', () => {
  const html = pick.cabPickHtml({label:'<b>', rows:[{sku:'X"1', name:'<img>', rule:true, dims:{}}], query:''});
  assert.doesNotMatch(html, /<img>/);
  assert.match(html, /&lt;b&gt;에 넣을 제품/);
});

const cabX = (extra={}) => ({placement_id:'c1', cab:{kind:'appliance_tall', mode:'new', outer_mm:{w:800,h:2300,d:900}, parts:{side_l:18,side_r:18,back:9,upper_h:400,doors:2}, finish:{}}, ...extra});

test('장 패널: 제품 빼기와 장만 지우기가 따로 있고, 치수 탭에 폭·높이·깊이 숫자 칸이 있다', () => {
  const html = kitchen.cabPanelHtml({x:cabX(), app:{sku:'W1', placement_id:'a1'}, product:{name:'워시타워'}, kind:{label:'가전 키큰장'}, finishes:{}, candidates:[{sku:'W1',name:'워시타워',rule:false}]});
  assert.match(html, /id="cabOut"[^>]*>제품 빼기/);
  assert.match(html, /id="cabOnly"[^>]*>장만 지우기/);
  assert.match(html, /data-cab-page="size"[\s\S]*data-ow[\s\S]*data-oh[\s\S]*data-od/);
  assert.match(html, /id="cabSuggest"[^>]*>이 제품에 맞추기/); // 공식 기준이 없어도 몸체 + 설치 여유로 맞출 수 있다
});

test('빈 장에는 장만 지우기 단추가 없다 (아래 삭제가 장을 지운다)', () => {
  const html = kitchen.cabPanelHtml({x:cabX(), app:null, product:null, kind:{label:'가전 키큰장'}, finishes:{}, candidates:[]});
  assert.doesNotMatch(html, /cabOnly/);
});

test('빈 장에 다른 제품을 고르면 장 크기는 그대로 둔다', () => {
  const calls = [];
  const box = {listeners:{}, querySelector(sel){ return sel==='#cabApp' ? {addEventListener:(_, fn)=>fn({target:{value:'W2'}})} : null; }, querySelectorAll(){ return []; }};
  kitchen.wireCabPanel(box, cabX(), {close(){}, patch(){}, appliance:(sku, resize)=>calls.push([sku, resize]), appSku:()=>null, finish(){}, also(){}, cabOnly(){}});
  assert.deepEqual(calls, [['W2', false]]);
});
