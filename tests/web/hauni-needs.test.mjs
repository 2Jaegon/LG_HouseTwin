// 하우니 대화로 말한 가전 조건(needs)이 추천 요청·왼쪽 품목 순서·카드와 같은 것을 쓰는지
import test from 'node:test';
import assert from 'node:assert/strict';
import * as draft from '../../apps/web/js/designdraft.js';
import {newFlow} from '../../apps/web/js/planflow.js';
import {selectDesignZone} from '../../apps/web/js/areadesign.js';
import {householdText,recommendationKey,recommendationRequest,loadRecommendations} from '../../apps/web/js/kitchenrecommendations.js';

const kitchen={zone_id:'k',purpose:'kitchen',name:'주방',polygon_m:[[0,0],[5,0],[5,4],[0,4]]};
function fresh(){const f=Object.assign(newFlow(),{hauni:true,areaFirst:true,zones:[kitchen]});selectDesignZone(f,kitchen);return f;}
const P={R1:{sku:'R1',name:'냉장고 하나',category:'refrigerator'},R2:{sku:'R2',name:'냉장고 둘',category:'refrigerator'},
  C1:{sku:'C1',name:'인덕션 3구',category:'cooktop'},D1:{sku:'D1',name:'식기세척기 12인용',category:'dishwasher'},K1:{sku:'K1',name:'김치톡톡',category:'kimchi_refrigerator'}};
const h={category:s=>P[s]?.category,nameOf:s=>P[s]?.name||s,info:s=>P[s],price:s=>({R1:1000000,C1:1144000,D1:710000,K1:1390000})[s]??null,existingList:()=>({target:[],other:[],unverified:[]})};
const needs={wanted:['refrigerator','cooktop','dishwasher'],owned:[],budget_krw:null,budget_scope:null,sort:null,prefs:{}};
const response={planning_context:{household:{people_count:2,minimum_people:2,label:'2인',confirmed_count:true}},
  recommendations:[{sku:'R1',category:'refrigerator',rank:1,reasons:['용량 333 L (공식 표기) · 2인 가구 비교 범위 300–500 L 안','빌트인 핏']},
    {sku:'R2',category:'refrigerator',rank:2,reasons:['용량 650 L (공식 표기)']},
    {sku:'C1',category:'cooktop',rank:1,reasons:['3구 (모델명 표기)']},{sku:'D1',category:'dishwasher',rank:1,reasons:['12인용 (공식 표기)']},
    {sku:'K1',category:'kimchi_refrigerator',rank:1,reasons:['용량 320 L (공식 표기)']}],
  groups:[{category:'refrigerator',requested:true,skus:['R1','R2'],empty:null},{category:'cooktop',requested:true,skus:['C1'],empty:null},
    {category:'dishwasher',requested:true,skus:['D1'],empty:null},{category:'kimchi_refrigerator',requested:false,skus:['K1'],empty:null}]};

test('대화가 보낸 needs는 품목 목록을 합치지 않고 바꾸며, 그 순서를 그대로 쓴다',()=>{
  const f=fresh();f.wanted=['kimchi_refrigerator'];
  const r=draft.applyPatch(f,{needs,categories:needs.wanted},f.draftRev,h);
  assert.ok(r.changed.includes('needs'));assert.deepEqual(f.wanted,needs.wanted);assert.deepEqual(f.needs.wanted,needs.wanted);
  draft.applyPatch(f,{needs:{...needs,wanted:['cooktop','dishwasher'],owned:['refrigerator']}},f.draftRev,h);
  assert.deepEqual(f.wanted,['cooktop','dishwasher']);
  assert.deepEqual(draft.designSummary(f).needs.wanted,['cooktop','dishwasher']);
});

test('대화 답이 늦게 와도 그 사이 왼쪽에서 바꾼 품목 조건은 덮지 않는다',()=>{
  const f=fresh();const sent=f.draftRev;draft.touch(f,'needs');f.needs={...needs,wanted:['dishwasher']};
  const r=draft.applyPatch(f,{needs},sent,h);assert.ok(r.kept.includes('needs'));assert.deepEqual(f.needs.wanted,['dishwasher']);
});

test('추천 요청과 다시 읽기 기준에 같은 needs가 들어간다',()=>{
  const f=fresh();f.scope='kitchen';const before=recommendationKey(f,{people_count:2});
  f.needs=needs;assert.deepEqual(recommendationRequest(f).needs,{...needs,caps:{}});assert.notEqual(recommendationKey(f,{people_count:2}),before);
});

test('요청한 품목별 1순위를 말한 순서대로 위에 모으고 미요청 품목은 다른 가전 보기에 접는다',async()=>{
  const f=fresh();f.pickMode='recommend';f.needs=needs;f.wanted=needs.wanted;
  await loadRecommendations(f,async()=>response,'p');
  const html=draft.designAppsHtml(f,h);
  const top=html.slice(html.indexOf('data-hd-top'),html.indexOf('data-hd-more'));
  const at=s=>top.indexOf(`data-hd-detail="${s}"`);
  assert.ok(at('R1')>=0&&at('R1')<at('C1')&&at('C1')<at('D1'),'냉장고 → 인덕션 → 식기세척기 1순위');
  assert.equal(at('K1'),-1,'김치냉장고는 1순위 줄에 없다');assert.equal(at('R2'),-1,'두 번째 냉장고는 더 보기로');
  assert.match(html,/<details[^>]*data-hd-more="refrigerator"[\s\S]*R2/);
  assert.match(html,/<details[^>]*data-hd-others[\s\S]*다른 가전 보기[\s\S]*K1/);
  assert.match(top,/333 L/);assert.match(top,/3구/);assert.match(top,/12인용/);
  const chips=[...html.matchAll(/data-hd-category="([a-z_]+)"/g)].map(m=>m[1]);assert.deepEqual(chips.slice(0,3),needs.wanted);
});

test('후보가 없는 요청 품목은 그 자리에 이유와 조정할 조건을 보인다',async()=>{
  const f=fresh();f.pickMode='recommend';f.needs={...needs,wanted:['cooktop']};
  await loadRecommendations(f,async()=>({...response,groups:[{category:'cooktop',requested:true,skus:[],empty:{why:'예산 10만 원 안의 인덕션 모델이 없어요 (가장 낮은 모델 159,000원)',adjust:['예산을 16만 원 이상으로 올려 보세요']}}]}),'p');
  const html=draft.designAppsHtml(f,h);assert.match(html,/예산 10만 원 안의 인덕션 모델이 없어요/);assert.match(html,/16만 원 이상/);
});

test('추천 기준에는 실제 가구원 수가 보인다',()=>{
  assert.equal(householdText({people_count:4,minimum_people:4,label:'4인 이상',confirmed_count:true}),'가구원 수 4명');
  assert.equal(householdText({label:'unknown',confirmed_count:false}),'가구원 수 모름');
});

test('품목 하나에 건 예산(caps)도 패널 상태·추천 요청·하우니 요약에 그대로 간다',()=>{
  const f=fresh();const caps={dishwasher:500000};
  draft.applyPatch(f,{needs:{...needs,caps}},f.draftRev,h);
  assert.deepEqual(f.needs.caps,caps);assert.deepEqual(recommendationRequest(f).needs.caps,caps);assert.deepEqual(draft.designSummary(f).needs.caps,caps);
});
