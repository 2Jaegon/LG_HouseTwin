import test from 'node:test';
import assert from 'node:assert/strict';
import {priceScale} from '../../apps/web/js/options.js';

test('첨부 초대형 TV가 추가돼도 일반 가격 눈금과 이상의 열린 끝을 유지한다',()=>{
  const prices=[...Array(18).fill(2_000_000),14_000_000,29_000_000];
  const copy=[...prices],s=priceScale(prices);
  assert.equal(s.hi,12_000_000);
  assert.equal(s.open,true);
  assert.deepEqual(prices,copy);
  assert.ok(prices.filter(p=>p<=s.hi).length/prices.length>=.9);
});

test('고가 제품만 따로 보거나 일반 가격을 볼 때 실제 가격을 유지한다',()=>{
  assert.deepEqual(priceScale([450_000,1_050_000,2_200_000]),{lo:450_000,hi:2_200_000,step:50_000,open:false});
  const s=priceScale([29_000_000,31_000_000]);
  assert.equal(s.lo,29_000_000);assert.equal(s.hi,31_000_000);assert.equal(s.open,false);
});
