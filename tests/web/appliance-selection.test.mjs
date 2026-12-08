import test from 'node:test';
import assert from 'node:assert/strict';
import { applianceSelection, hasConfirmedAppliances, mergeApplianceSeeds, plannedApplianceProfile, applianceSeeds } from '../../apps/web/js/applianceentry.js';

const catalog={F:{sku:'F',category:'refrigerator'},D:{sku:'D',category:'dishwasher'},T:{sku:'T',category:'tv'}};

test('이전 화면의 실제 모델은 중복 수량과 TV까지 보존하며 종류만 선택한 상태는 미확정이다',()=>{
  const profile={planned:[{category:'refrigerator',sku:'F'},{category:'refrigerator',sku:'F'},{category:'tv',sku:'T'}]};
  const selection=applianceSelection(profile,{});
  assert.deepEqual(selection.skus,['F','F','T']);assert.equal(hasConfirmedAppliances(selection),true);
  const legacy=applianceSelection({planned:[{category:'refrigerator',sku:'F'},{category:'dishwasher'}]},{});
  assert.deepEqual(legacy.skus,['F']);assert.equal(hasConfirmedAppliances(legacy),false);
  assert.equal(hasConfirmedAppliances(applianceSelection({planned:[]},{})),false);
});

test('옛 설계의 선택 모델은 새 외부 선택 화면의 초안으로 복원하고 확인을 생략하지 않는다',()=>{
  const saved={plan_options:{skus:['F','F','D']}};
  const selection=applianceSelection({planned:[]},saved);
  assert.deepEqual(selection.skus,['F','F','D']);assert.equal(selection.confirmed,false);
  assert.equal(hasConfirmedAppliances({skus:Array(13).fill('F'),confirmed:true}),false);
  assert.equal(hasConfirmedAppliances({skus:[''],confirmed:true}),false);
});

test('제품 상세·기존 편집에서 가져온 가전은 최대 수량으로 합치고 몰래 중복하거나 잘라내지 않는다',()=>{
  const original=['F','F','D'];const seed=['F','T'];
  assert.deepEqual(mergeApplianceSeeds(original,seed),['F','F','D','T']);
  assert.deepEqual(original,['F','F','D']);assert.deepEqual(seed,['F','T']);
  assert.equal(mergeApplianceSeeds(Array(12).fill('F'),['T']).length,13);
  assert.deepEqual(applianceSeeds({rows:{base:[{app:{sku:'F'}},{app:{sku:'F'}}],wall:[]}}),['F','F']);
});

test('모델 선택 저장은 가구원·공간·리모델링 정보를 유지하고 보유 가전 위치를 덮어쓰지 않는다',()=>{
  const profile={people:'4인 이상',planned:[{category:'cooktop'}],remodel:'partial',spaces:{kitchen:{on:true,sink:'keep'}},area_m2:84,owned:[{location:'private'}],extra:'read-only'};
  const before=structuredClone(profile);
  const payload=plannedApplianceProfile(profile,['F','F','D','T'],s=>catalog[s]);
  assert.deepEqual(payload,{people:'4인 이상',remodel:'partial',spaces:profile.spaces,area_m2:84,planned:[{category:'refrigerator',sku:'F'},{category:'refrigerator',sku:'F'},{category:'dishwasher',sku:'D'},{category:'tv',sku:'T'}]});
  assert.deepEqual(profile,before);assert.equal('owned' in payload,false);assert.equal('extra' in payload,false);
});

test('알 수 없는 가전이나 빈 선택을 일부만 저장하는 대신 거부한다',()=>{
  for(const skus of [[],['F','missing'],Array(13).fill('F')])assert.throws(()=>plannedApplianceProfile({},skus,s=>catalog[s]));
});
