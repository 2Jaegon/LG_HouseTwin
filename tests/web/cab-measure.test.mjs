// 장 안 가전의 설치 판정: 하우니 '잴 곳 보기'는 장 치수 칸의 '장 안쪽 실측'으로 온다 (지예 12-17)
import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.document = {getElementById:()=>null};
globalThis.window = {LGB_API:''};
const kitchen = await import('../../apps/web/js/kitchen.js');

const cab = (mode='new', measured) => ({placement_id:'c1', cab:{kind:'fridge', mode, outer_mm:{w:958,h:2300,d:720}, parts:{side_l:18,side_r:18,upper_h:400,doors:2}, finish:{}, ...(measured ? {measured_mm:measured} : {})},
  cab_check:{verdict:'unknown', axes:[{label:'폭',verdict:'unknown',need_text:'',have_mm:922,source:'designed'}], checks:[], summary:'', inside_mm:{w:922,h:1900,d:720,source:'designed'}}});
const app = {placement_id:'a1', sku:'G646GBB031', in_cab:'c1', measure:{need:'in_cab', done:false, stage:'measure', cab:'c1'}};
const panel = (x, o={}) => kitchen.cabPanelHtml({x, app, product:null, kind:{label:'냉장고장'}, finishes:{}, candidates:[], page:'size', ...o});

test('새 장 설계에 가전을 넣어도 치수 칸에 장 안쪽 실측 칸이 있다 (설계값은 칸 안 흐린 글씨)', () => {
  const html = panel(cab());
  for (const k of ['mw','mh','md']) assert.match(html, new RegExp(`data-${k} value=""`), k);
  assert.match(html, /placeholder="922"/);
});

test('기존 장으로 바꿀 때 설계 치수를 실측값으로 채우지 않는다', () => {
  const seen = [];
  const btn = {dataset:{mode:'existing'}, addEventListener:(_, fn)=>fn()};
  const box = {querySelector:()=>null, querySelectorAll:(sel)=> sel==='.cab-mode [data-mode]' ? [btn] : []};
  kitchen.wireCabPanel(box, cab(), {close(){}, patch:(b)=>seen.push(b), appliance(){}, appSku:()=>null, finish(){}, also(){}});
  assert.deepEqual(seen, [{mode:'existing', measured_mm:{w:null,h:null,d:null}}]);
});

test('새 장에서 안쪽을 재 넣으면 기존 장 실측으로 바뀐다', () => {
  const seen = [];
  const input = {value:'940', hasAttribute:(a)=>a==='data-mw', addEventListener:(_, fn)=>fn()};
  const box = {querySelector:()=>null, querySelectorAll:(sel)=> sel==='[data-mw],[data-mh],[data-md]' ? [input] : []};
  kitchen.wireCabPanel(box, cab(), {close(){}, patch:(b)=>seen.push(b), appliance(){}, appSku:()=>null, finish(){}, also(){}});
  assert.deepEqual(seen, [{mode:'existing', measured_mm:{w:940}}]);
});
