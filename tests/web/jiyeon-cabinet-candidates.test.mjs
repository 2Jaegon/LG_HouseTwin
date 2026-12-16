import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.document = {getElementById:()=>null};
globalThis.window = {LGB_API:''};
const kitchen = await import('../../apps/web/js/kitchen.js');

const item = (sku, install_type, category='refrigerator') => ({sku, name:sku, category, install_type,
  product_dims_mm:{w:914}, listed:true, sale_status:'ACTIVE'});
const products = [item('T873MEE111','freestanding'), item('G646GBB031','built_in_look'),
  item('WD520MH','freestanding','water_purifier')];

test('기존 냉장고장은 일반 냉장고를 선택할 수 있다', () => {
  assert.equal(typeof kitchen.cabinetCandidates, 'function');
  const result = kitchen.cabinetCandidates(products, ['refrigerator'], 'existing', new Set());
  assert.deepEqual(result.map(x=>x.sku), ['G646GBB031','T873MEE111']);
});

test('새 장의 빌트인 필터와 다른 품목은 유지한다', () => {
  assert.equal(typeof kitchen.cabinetCandidates, 'function');
  assert.deepEqual(kitchen.cabinetCandidates(products, ['refrigerator'], 'new', new Set()).map(x=>x.sku), ['G646GBB031']);
});

test('숨김·단종·치수 미확인 모델을 새로 노출하지 않는다', () => {
  assert.equal(typeof kitchen.cabinetCandidates, 'function');
  const hidden = {...products[0], listed:false};
  assert.deepEqual(kitchen.cabinetCandidates([hidden], ['refrigerator'], 'existing', new Set()), []);
});
