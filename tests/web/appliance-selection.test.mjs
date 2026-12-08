import test from 'node:test';
import assert from 'node:assert/strict';
import { applianceSelection, hasConfirmedAppliances, mergeApplianceSeeds, plannedApplianceProfile, applianceSeeds } from '../../apps/web/js/applianceentry.js';
import * as entry from '../../apps/web/js/applianceentry.js';

const catalog={F:{sku:'F',category:'refrigerator'},D:{sku:'D',category:'dishwasher'},T:{sku:'T',category:'tv'}};

test('초기화 실패·화면 이탈은 준비 대기 중인 설계 진입을 취소한다',async()=>{
  let reads=0,entered=0;
  const run=entry.createApplianceEntry({prepare:async()=>false,getSelection:()=>{reads++;return {skus:['F'],confirmed:true};},choose:()=>assert.fail('선택을 열면 안 된다'),enter:()=>entered++});
  assert.equal(await run(),false);assert.equal(reads,0);assert.equal(entered,0);
});

test('새로고침 직후 진입은 저장된 가전 읽기를 기다리고 중복 선택 화면을 열지 않는다',async()=>{
  let selection={skus:[],confirmed:false},chosen=0,entered=0;
  const run=entry.createApplianceEntry({prepare:async()=>{await Promise.resolve();selection={skus:['F','F'],confirmed:true};},getSelection:()=>selection,choose:()=>{chosen++;return null;},enter:()=>{entered++;}});
  assert.equal(await run(),true);
  assert.equal(chosen,0);assert.equal(entered,1);
});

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

test('모든 편집 진입은 선택이 끝나기 전까지 현재 편집기를 건드리지 않는다',async()=>{
  assert.equal(typeof entry.createApplianceEntry,'function');
  for(const start of [{},{run:{rows:{base:[]}}},{wall_id:'w1',rows:{base:[{app:{sku:'T'}}]}}]){
    let selection={skus:[],confirmed:false},resolve,entered=0,asked=0;
    const open=entry.createApplianceEntry({getSelection:()=>selection,choose:()=>{asked++;return new Promise(r=>resolve=r);},enter:()=>{entered++;}});
    const pending=open(start);assert.equal(asked,1);assert.equal(entered,0);
    selection={skus:['F','F','T'],confirmed:true};resolve(selection.skus);
    assert.equal(await pending,true);assert.equal(entered,1);
  }
});

test('선택 취소와 저장 실패는 편집 진입 없이 종료하고 중복 클릭은 한 번만 처리한다',async()=>{
  assert.equal(typeof entry.createApplianceEntry,'function');
  let selection={skus:[],confirmed:false},resolve,entered=0,asked=0;
  const open=entry.createApplianceEntry({getSelection:()=>selection,choose:()=>{asked++;return new Promise(r=>resolve=r);},enter:()=>entered++});
  const a=open(),b=open();assert.equal(asked,1);resolve(null);
  assert.equal(await a,false);assert.equal(await b,false);assert.equal(entered,0);
  const failure=entry.createApplianceEntry({getSelection:()=>selection,choose:async()=>['F'],enter:()=>entered++});
  assert.equal(await failure(),false);assert.equal(entered,0,'저장 후 확정 상태가 아니면 진입하지 않는다');
});

test('확정한 제품의 기존 세트는 바로 열고 새 제품 상세에서는 추가 모델을 먼저 확인한다',async()=>{
  assert.equal(typeof entry.createApplianceEntry,'function');
  let selection={skus:['F','F'],confirmed:true},asked=0,entered=0,seed;
  const open=entry.createApplianceEntry({getSelection:()=>selection,choose:async initial=>{asked++;seed=initial.skus;selection={skus:seed,confirmed:true};return seed;},enter:()=>entered++});
  assert.equal(await open({rows:{base:[{app:{sku:'F'}}]}}),true);assert.equal(asked,0);
  assert.equal(await open({rows:{base:[{app:{sku:'T'}}]}}),true);
  assert.deepEqual(seed,['F','F','T']);assert.equal(asked,1);assert.equal(entered,2);
});

test('저장 응답의 순서가 달라도 같은 모델·수량이면 설계로 연결한다',async()=>{
  let selection={skus:[],confirmed:false},entered=0;
  const open=entry.createApplianceEntry({getSelection:()=>selection,choose:async()=>{selection={skus:['F','F','D'],confirmed:true};return ['F','D','F'];},enter:()=>entered++});
  assert.equal(await open(),true);assert.equal(entered,1);
});

test('서버에 실제 저장된 모델·수량이 다르면 확정 상태로 표시하지 않는다',()=>{
  assert.equal(typeof entry.confirmedApplianceSelection,'function');
  const home={profile:{planned:[{category:'refrigerator',sku:'F'},{category:'refrigerator',sku:'F'},{category:'dishwasher',sku:'D'}]}};
  assert.deepEqual(entry.confirmedApplianceSelection(home,['F','D','F']).skus,['F','D','F']);
  assert.throws(()=>entry.confirmedApplianceSelection(home,['F','D']));
});

test('여러 임시 가구행은 첫 가전만 놓지 않고 전체 선택의 배치안으로 연결한다',()=>{
  assert.equal(typeof entry.planningEntryStart,'function');
  const start={wall_id:'w1',room:'kitchen',rows:{base:[{app:{sku:'F'}},{app:{sku:'D'}}],wall:[]}};
  const before=structuredClone(start),next=entry.planningEntryStart(start);
  assert.equal(next.rows,undefined);assert.equal(next.wall_id,undefined);assert.equal(next.room,'kitchen');
  assert.deepEqual(start,before);
  const saved={run:{run_id:'saved',rows:start.rows}};
  assert.equal(entry.planningEntryStart(saved),saved);
});
