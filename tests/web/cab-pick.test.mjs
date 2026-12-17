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

test('고르는 판: 제품마다 사진과 고르기 단추, 건너뛰기로 장만 놓기', () => {
  const html = pick.cabPickHtml({label:'가전 키큰장', rows:[{sku:'W1', name:'트롬 워시타워', rule:false, dims:{w:700,h:1890,d:830}, thumb:'img/products/W1.webp', hex:'#eeeeee'}], query:''});
  assert.match(html, /data-pick="W1"/);
  assert.match(html, /<img src="img\/products\/W1\.webp"/);
  assert.match(html, /700 × 1,890 × 830/);
  assert.match(html, /data-pick-skip/);
  assert.match(html, /건너뛰기/);
  assert.doesNotMatch(html, /<dialog/);
  const empty = pick.cabPickHtml({label:'가전 키큰장', rows:[], query:'없는이름'});
  assert.match(empty, /찾는 제품이 없어요/);
  assert.match(empty, /data-pick-skip/);
});

test('사진이 없는 제품은 색 칸에 종류 이름', () => {
  const html = pick.pickListHtml([{sku:'R1', name:'냉장고', rule:true, dims:{}, hex:'#d8d4cc', cat:'냉장고'}], '');
  assert.doesNotMatch(html, /<img/);
  assert.match(html, /background:#d8d4cc/);
  assert.match(html, /<span>냉장고<\/span>/);
});

test('공식 설치 기준이 있는 제품과 없는 제품을 나눠 보여 준다', () => {
  const html = pick.pickListHtml([{sku:'A', name:'가', rule:true, dims:{}}, {sku:'B', name:'나', rule:false, dims:{}}], '');
  assert.ok(html.indexOf('LG 공식 설치 기준') < html.indexOf('data-pick="A"'));
  assert.ok(html.indexOf('data-pick="A"') < html.indexOf('외형만 비교') && html.indexOf('외형만 비교') < html.indexOf('data-pick="B"'));
});

test('지금 넣은 제품은 다시 못 고르고 표시만 한다', () => {
  const html = pick.pickListHtml([{sku:'A', name:'가', rule:true, dims:{}}], '', 'A');
  assert.match(html, /data-pick="A"[^>]*disabled/);
  assert.match(html, /지금 넣은 제품/);
});

test('고르는 판 글은 이스케이프한다', () => {
  const html = pick.cabPickHtml({label:'<b>', rows:[{sku:'X"1', name:'<img>', rule:true, dims:{}, thumb:'"><script>'}], query:''});
  assert.doesNotMatch(html, /<img>|<script>/);
  assert.match(html, /&lt;b&gt;에 넣을 제품/);
});

test('찾기 칸에 치면 맞지 않는 제품은 숨기고, 다 숨으면 없다는 글', () => {
  const li = (q) => ({dataset:{q}, hidden:false});
  const items = [li('트롬워시타워w1'), li('스타일러s1')], empty = {hidden:true};
  let onInput, onClick, picked = [];
  const root = {querySelector:(s) => s === '.cp-findbox' ? {addEventListener:(_, fn) => (onInput = fn)} : s === '.cp-none' ? empty : s === '.cp-body' ? {addEventListener:(_, fn) => (onClick = fn)} : null,
    querySelectorAll:() => items};
  pick.wirePickList(root, (sku) => picked.push(sku));
  onInput({target:{value:'워시 타워'}});
  assert.deepEqual(items.map((x) => x.hidden), [false, true]);
  onInput({target:{value:'없음'}});
  assert.equal(empty.hidden, false);
  onClick({target:{closest:() => ({dataset:{pick:'W1'}, disabled:false})}});
  onClick({target:{closest:() => ({dataset:{pick:'S1'}, disabled:true})}});
  assert.deepEqual(picked, ['W1']);
});

const cabX = (extra={}) => ({placement_id:'c1', cab:{kind:'appliance_tall', mode:'new', outer_mm:{w:800,h:2300,d:900}, parts:{side_l:18,side_r:18,back:9,upper_h:400,doors:2}, finish:{}}, ...extra});

test('장 패널: 제품 빼기와 장만 지우기가 따로 있고, 치수 탭에 폭·높이·깊이 숫자 칸이 있다', () => {
  const html = kitchen.cabPanelHtml({x:cabX(), app:{sku:'W1', placement_id:'a1'}, product:{name:'워시타워'}, kind:{label:'가전 키큰장'}, finishes:{}, candidates:[{sku:'W1',name:'워시타워',rule:false}]});
  assert.match(html, /id="cabOut"[^>]*>제품 빼기/);
  assert.match(html, /id="cabOnly"[^>]*>장만 지우기/);
  assert.match(html, /data-pane="size"[\s\S]*data-ow[\s\S]*data-oh[\s\S]*data-od/);
  assert.match(html, /id="cabSuggest"[^>]*>이 제품에 맞추기/); // 공식 기준이 없어도 몸체 + 설치 여유로 맞출 수 있다
});

test('빈 장에는 장만 지우기 단추가 없다 (아래 삭제가 장을 지운다)', () => {
  const html = kitchen.cabPanelHtml({x:cabX(), app:null, product:null, kind:{label:'가전 키큰장'}, finishes:{}, candidates:[]});
  assert.doesNotMatch(html, /cabOnly/);
});

test('제품 탭은 고르는 칸 대신 사진 목록이다', () => {
  const html = kitchen.cabPanelHtml({x:cabX(), app:{sku:'W1', placement_id:'a1'}, product:{name:'워시타워'}, kind:{label:'가전 키큰장', host:['wash_tower']}, finishes:{},
    candidates:[{sku:'W1',name:'워시타워',rule:false, thumb:'img/products/W1.webp'}, {sku:'W2',name:'워시타워2',rule:false}]});
  assert.doesNotMatch(html, /<select id="cabApp"/);
  assert.match(html, /class="cab-apps/);
  assert.match(html, /data-pick="W2"/);
  assert.match(html, /data-pick="W1"[^>]*disabled/);
});

test('새 장에 다른 제품을 고르면 그 설치 규격대로 장을 다시 잡고, 기존 장(실측)은 그대로 둔다', () => {
  const calls = [];
  const body = (sel) => sel==='.cab-apps .cp-body' || sel==='.cp-body' ? {addEventListener:(_, fn)=>fn({target:{closest:()=>({dataset:{pick:'W2'}, disabled:false})}})} : null;
  const apps = {querySelector:body, querySelectorAll:()=>[]};
  const box = {listeners:{}, querySelector(sel){ return sel==='.cab-apps' ? apps : null; }, querySelectorAll(){ return []; }};
  const on = {close(){}, patch(){}, appliance:(sku, resize)=>calls.push([sku, resize]), appSku:()=>null, finish(){}, also(){}, cabOnly(){}};
  kitchen.wireCabPanel(box, cabX(), on);
  const old = cabX(); old.cab = {...old.cab, mode:'existing'};
  kitchen.wireCabPanel(box, old, on);
  assert.deepEqual(calls, [['W2', true], ['W2', false]]);
});

test('빌트인 설계 판: 이미 놓은 가전 연결 줄을 맨 위 묶음으로, 고르면 따로 정한 값', () => {
  const html = pick.pickListHtml([{sku:'R1', name:'놓은 냉장고', pick:'id:pl_3', group:'이미 놓은 가전 연결', dims:{}}, {sku:'R2', name:'새 냉장고', rule:true, dims:{}}], '', 'sku:R2');
  assert.ok(html.indexOf('이미 놓은 가전 연결') < html.indexOf('data-pick="id:pl_3"'));
  assert.ok(html.indexOf('data-pick="id:pl_3"') < html.indexOf('LG 공식 설치 기준'));
  assert.match(html, /data-pick="R2"/);
  const cur = pick.pickListHtml([{sku:'R2', name:'새 냉장고', rule:true, dims:{}, pick:'sku:R2'}], '', 'sku:R2');
  assert.match(cur, /data-pick="sku:R2"[^>]*disabled/);
});
