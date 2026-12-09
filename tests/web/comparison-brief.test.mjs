import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import * as brief from '../../apps/web/js/comparisonbrief.js';
import { rankedFamilies } from '../../apps/web/js/kitchenrecommendations.js';
import { inlineApplianceCardHtml, plannedApplianceProfile } from '../../apps/web/js/applianceentry.js';

const room={floor:[[0,0],[8,0],[8,6],[0,6]],walls:[]};
const zones=[{zone_id:'a',purpose:'kitchen',name:'주방 A',polygon_m:[[0,0],[3,0],[3,4],[0,4]]},{zone_id:'b',purpose:'kitchen',name:'주방 B',polygon_m:[[4,0],[8,0],[8,5],[4,5]]},{zone_id:'l',purpose:'living',polygon_m:[[0,4],[3,4],[3,6],[0,6]]}];
const profile={people:'4인 이상',people_count:5,area_m2:89,planned:[{category:'refrigerator',sku:'F'},{category:'refrigerator',sku:'F'}],comparison_space:'kitchen',comparison_zone_id:'b'};

test('입력은 정확한 가구원 수 → 한 공간 → 한 영역 순서이며 취소 전 저장하지 않는다',()=>{
  const draft=brief.createComparisonDraft({profile,zones,room});
  assert.equal(draft.state.step,0);assert.equal(draft.setPeople('5.5'),false);assert.equal(draft.setPeople('6'),true);
  draft.next();assert.equal(draft.state.step,1);draft.setSpace('kitchen');draft.next();
  assert.equal(draft.state.step,2);assert.equal(draft.state.zone_id,'b');
  draft.selectZone('a');assert.deepEqual(brief.comparisonPayload(draft.state).polygon_m,zones[0].polygon_m);
  draft.setSpace('living');assert.equal(draft.state.zone_id,null);assert.equal(draft.selectZone('a'),false);
  assert.deepEqual(profile.planned.map(p=>p.sku),['F','F']);assert.equal(profile.people_count,5);assert.equal(zones.length,3);
});

test('비정형 영역 편집·치수는 기존 편집기를 재사용하고 하나의 범위만 반환한다',()=>{
  const concave={zone_id:'c',purpose:'utility',polygon_m:[[0,0],[4,0],[4,2],[2,2],[2,4],[0,4]]};
  const draft=brief.createComparisonDraft({profile:{people_count:3,comparison_space:'utility',comparison_zone_id:'c'},zones:[...zones,concave],room});
  draft.next();draft.next();assert.deepEqual(draft.state.editor.polygon,concave.polygon_m);
  draft.state.editor.polygon[1][0]=3.5;const payload=brief.comparisonPayload(draft.state);
  assert.equal(payload.zone_id,'c');assert.equal(payload.purpose,'utility');assert.equal(payload.polygon_m[1][0],3.5);
  assert.equal(concave.polygon_m[1][0],4);assert.doesNotMatch(brief.comparisonBodyHtml(draft.state,room),/시작 벽|집 전용면적/);
});

test('입력 전에는 제목·입력 버튼만, 완료하면 인원·공간·영역 평수와 편집만 보인다',()=>{
  const initial=brief.comparisonSummaryHtml({},zones);
  assert.match(initial,/공간·가구원 정보에 맞춘 가전 비교/);assert.match(initial,/가구원 수·집 면적 입력/);assert.doesNotMatch(initial,/추정|스캔|확인 필요|집 전용/);
  const done=brief.comparisonSummaryHtml(profile,zones);assert.match(done,/5명/);assert.match(done,/주방/);assert.match(done,/6\.05평/);assert.match(done,/20 m²/);assert.match(done,/>편집</);
  assert.doesNotMatch(done,/가구원 수·집 면적 입력|공식 표기|스캔/);
});

test('가전 선택 저장은 정확 인원·대상 영역·집 면적을 유지하며 추천은 선택 수량을 바꾸지 않는다',()=>{
  const patch=plannedApplianceProfile(profile,['F','F'],()=>({category:'refrigerator'}));
  assert.equal(patch.people_count,5);assert.equal(patch.comparison_space,'kitchen');assert.equal(patch.comparison_zone_id,'b');assert.equal(patch.area_m2,89);
  assert.deepEqual(patch.planned.map(p=>p.sku),['F','F']);
  const state={skus:['F','F'],saving:false,editing:false};
  const html=inlineApplianceCardHtml({sku:'F',listed:true,sale_status:'ACTIVE',product_dims_mm:{w:900,h:1800,d:700}},state,{planning_context:{household:{minimum_people:4}},recommendations:[{sku:'F',reasons:['4인 이상 기준 비교 · 공식 표기 용량 609 L · 스캔 면적·전원·급배수·방열·모델별 설치']} ]});
  assert.match(html,/4명 이상 가구 참고 추천/);assert.doesNotMatch(html,/공식 표기|609 L|스캔 면적/);assert.deepEqual(state.skus,['F','F']);
});

test('추천순은 서버가 계산한 SKU 순위가 관심·기존 배치 추천보다 우선하고 명시적 정렬은 유지된다',()=>{
  const a={family_id:'a',variants:[{sku:'A'}]},b={family_id:'b',variants:[{sku:'B'},{sku:'BB'}]},c={family_id:'c',variants:[{sku:'C'}]};
  assert.deepEqual(rankedFamilies([a,b,c],{recommendations:[{sku:'BB',rank:1},{sku:'C',rank:0}]}),[c,b,a]);
  assert.deepEqual(rankedFamilies([a,b],{recommendations:[{sku:'BB',rank:1}]},'price'),[a,b]);
});

test('실제 목록 핸들러는 짧은 영역 흐름과 선택 영역 추천·설계 재사용을 연결한다',()=>{
  const src=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8');
  assert.match(src,/openComparisonBrief\(/);assert.match(src,/comparisonSummaryHtml\(/);assert.match(src,/rankedFamilies\(/);
  assert.match(src,/comparison_zone_id/);assert.match(src,/comparisonRequest\(/);
  assert.match(src,/initialZone:/);assert.match(src,/markKitchenArea:/);
});
