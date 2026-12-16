import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {rigParts} from '../../apps/web/js/rigs/parts.js';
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

test('S836 좌우 도면 기준 각도를 사진 임시값·하드웨어 최대각과 구분한다',()=>{
  const spec=JSON.parse(fs.readFileSync(new URL('../../apps/web/models/products/rigs/S836MEE022.json',import.meta.url)));
  const parts=rigParts(spec);
  for(const [id,angle] of [['door_left',143],['door_right',144]]){
    const part=parts.find(p=>p.id===id);
    assert.equal(part.max,angle);
    assert.equal(part.referenceDeg,angle);
    assert.equal(part.official,false);
    assert.equal(spec.hinges[id].evidence.path_verified,false);
    assert.equal(spec.hinges[id].evidence.installation_eligible,false);
  }
});
