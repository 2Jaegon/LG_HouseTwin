import test from 'node:test';
import assert from 'node:assert/strict';
import * as flow from '../../apps/web/js/planflow.js';

const zone=id=>({zone_id:id,purpose:'kitchen',polygon_m:[[0,0],[6,0],[6,4],[0,4]]});
const context=(people=null,confirmed=false)=>({house:{area_m2:84,pyeong:25.4,source:'room.floor',confirmed:false},kitchen:{area_m2:12,pyeong:3.6,width_mm:4000,depth_mm:3000,zone_id:'z'},household:{label:people?`${people}인 가구`:'가구원 수 모름',people_count:people,minimum_people:people,confirmed_count:confirmed,source:people?'profile':'unknown'}});
const helpers={nameOf:s=>s,wallNo:()=>1,products:()=>[{sku:'KEEP',name:'내가 고른 모델'},{sku:'REC2',name:'추천 둘'},{sku:'REC1',name:'추천 하나'}],product:s=>({sku:s,name:s})};

test('전체 주방은 별도 식사 공간이 기본이며 4인 이상을 정확한 4명 확인값으로 바꾸지 않는다',()=>{
  const fs=flow.newFlow({skus:['KEEP','KEEP'],people:'4인 이상'});flow.setScope(fs,'kitchen');flow.setZone(fs,zone('z'));
  assert.equal(fs.dining_mode,'separate');assert.equal(fs.dining_seats,4);assert.equal(fs.dining_seats_source,'minimum');
  assert.equal(flow.planRequest(fs).dining_mode,'separate');assert.equal(flow.planRequest(fs).dining_seats,4);
  assert.doesNotMatch(flow.flowHtml(fs,helpers),/4명 확정|정확한 4명/);assert.match(flow.flowHtml(fs,helpers),/4명 이상|4인 이상/);
  const unknown=flow.newFlow();assert.equal(unknown.dining_seats,2);assert.equal(unknown.dining_seats_source,'temporary');
});

test('형태·식사 방식·프레임 유리장·후드 외형 선택은 요청에 유지되고 가전 수량을 바꾸지 않는다',()=>{
  assert.equal(typeof flow.setDining,'function');assert.equal(typeof flow.setIslandShapes,'function');
  const fs=flow.newFlow({skus:['KEEP','KEEP']});flow.setScope(fs,'kitchen');flow.setZone(fs,zone('z'));
  assert.ok(!flow.planRequest(fs).island_shapes.includes('dining_recess'));
  flow.setDining(fs,'island',3);assert.equal(fs.island_seating,3);assert.ok(flow.planRequest(fs).island_shapes.includes('dining_recess'));
  flow.setIslandShapes(fs,['waterfall','dining_recess']);flow.setDining(fs,'separate',3);
  assert.deepEqual(flow.planRequest(fs).island_shapes,['waterfall','dining_recess']);
  assert.equal(flow.planRequest(fs).display_tall,'prefer');assert.equal(flow.planRequest(fs).hood_style,'hidden');
  flow.setFurniturePreferences(fs,{display_tall:'off',hood_style:'chimney'});
  assert.equal(flow.planRequest(fs).hood_style,'chimney');assert.deepEqual(fs.skus,['KEEP','KEEP']);
});

test('추천 API는 공간 문맥만 요청하고 늦은 영역 응답·추천이 선택한 모델과 대수를 바꾸지 않는다',async()=>{
  const rec=await import('../../apps/web/js/kitchenrecommendations.js').catch(()=>({}));assert.equal(typeof rec.loadRecommendations,'function');
  const fs=flow.newFlow({skus:['KEEP','KEEP']});flow.setScope(fs,'kitchen');flow.setZone(fs,zone('first'));
  const pending=[],calls=[];const api=(path,opts)=>{calls.push({path,body:JSON.parse(opts.body)});return new Promise(resolve=>pending.push(resolve));};
  const first=rec.loadRecommendations(fs,api,'p');flow.setZone(fs,zone('second'));const second=rec.loadRecommendations(fs,api,'p');
  pending[1]({planning_context:context(3,true),recommendations:[{sku:'REC1',category:'refrigerator',rank:1,reasons:['3인 가구 용량 비교']}],revision:'new'});await second;
  pending[0]({planning_context:context(1,true),recommendations:[{sku:'OLD',rank:1}],revision:'old'});await first;
  assert.deepEqual(calls.map(c=>c.body),[{scope:'kitchen',zone_id:'first'},{scope:'kitchen',zone_id:'second'}]);
  assert.equal(fs.recommendation_revision,'new');assert.deepEqual(fs.skus,['KEEP','KEEP']);assert.equal(fs.recommendations[0].sku,'REC1');
});

test('추천 순서·면적 근거를 표시하되 인원 미상일 때 인원수 기반 배지를 붙이지 않는다',()=>{
  const fs=flow.newFlow({skus:['KEEP']});flow.setScope(fs,'kitchen');flow.setZone(fs,zone('z'));
  fs.planning_context=context();fs.recommendations=[{sku:'REC1',rank:1,reasons:['주방 크기를 기준으로 비교']},{sku:'REC2',rank:2,reasons:[]}];
  const html=flow.flowHtml(fs,helpers);
  assert.ok(html.indexOf('data-pf-add="REC1"')<html.indexOf('data-pf-add="REC2"'));assert.ok(html.indexOf('data-pf-add="REC2"')<html.indexOf('data-pf-add="KEEP"'));
  assert.match(html,/25.4평/);assert.match(html,/12\s*㎡/);assert.match(html,/추정/);assert.match(html,/공간 기준 추천/);assert.match(html,/가구원 수 입력 필요/);assert.doesNotMatch(html,/인원수 기반 추천/);
  fs.planning_context=context(3,true);assert.match(flow.flowHtml(fs,helpers),/인원수 기반 추천/);assert.deepEqual(fs.skus,['KEEP']);
});

test('실제 후보의 아일랜드 치수가 없으면 설계 목표라고 명시한다',()=>{
  const fs=flow.newFlow({skus:['KEEP']});flow.setScope(fs,'wall');flow.setWall(fs,'w1');flow.setWallRange(fs,[0,6000]);
  fs.plans={scope:'wall',candidates:[{id:'shape',layout_ko:'아일랜드',walls:[],apps:{fridges:[{sku:'KEEP'}]},notes:[],checks:[],replaces:[],unplaced:[],spec:{island_shape:'waterfall',island_variant:'compact',island_size_mm:[2800,1000]}}],partial:[],excluded:[],not_placed:[]};
  const html=flow.flowHtml(fs,helpers);assert.match(html,/워터폴/);assert.match(html,/컴팩트/);assert.match(html,/설계 목표 2,800 × 1,000 mm/);
});

test('후보 카드는 설계 목표보다 실제 생성한 아일랜드 형상과 치수를 우선 표시한다',()=>{
  const fs=flow.newFlow({skus:['KEEP']});flow.setScope(fs,'wall');flow.setWall(fs,'w1');flow.setWallRange(fs,[0,6000]);
  fs.plans={scope:'wall',candidates:[{id:'shape',layout_ko:'아일랜드',apps:{fridges:[{sku:'KEEP'}]},island:{shape:'waterfall',actual_size_mm:[2700,950]},spec:{island_shape:'rectangle',island_variant:'compact',island_size_mm:[2800,1000]}}],partial:[],excluded:[],not_placed:[]};
  const html=flow.flowHtml(fs,helpers);assert.match(html,/워터폴/);assert.match(html,/컴팩트/);assert.match(html,/생성 치수 2,700 × 950 mm/);assert.doesNotMatch(html,/2,800 × 1,000 mm/);
});

test('집 면적 입력은 변경하지 않았으면 전송하지 않고 빈 값은 명시적인 삭제로 구분한다',async()=>{
  globalThis.document={getElementById:()=>null};globalThis.window={};const home=await import('../../apps/web/js/homeinfo.js');assert.equal(typeof home.homeAreaPatch,'function');
  assert.deepEqual(home.homeAreaPatch(84,false),{});assert.deepEqual(home.homeAreaPatch('',true),{area_m2:null});assert.deepEqual(home.homeAreaPatch('84.5',true),{area_m2:84.5});
  assert.equal(home.homeAreaPatch('-1',true),null);
});

test('레퍼런스 조합도 형태·식사와 가구 외형 선택을 빠뜨리지 않고 복사한다',async()=>{
  const {referenceSelection}=await import('../../apps/web/js/referencegallery.js');
  const fs=flow.newFlow({skus:['KEEP','KEEP']});flow.setScope(fs,'kitchen');flow.setZone(fs,zone('z'));
  flow.setDining(fs,'island',5);flow.setIslandShapes(fs,['waterfall']);
  const request=flow.planRequest(fs),selected=referenceSelection(request);
  for(const key of ['skus','zone_id','island_shapes','island_functions','island_seating','dining_mode','dining_seats','display_tall','hood_style'])assert.deepEqual(selected[key],request[key],key);
  selected.island_shapes.push('rectangle');assert.deepEqual(request.island_shapes,['waterfall']);
});

test('새 형태·식사 옵션은 구형 서버 대체계산에서 조용히 버리지 않는다',async()=>{
  const {requestPlans}=await import('../../apps/web/js/planclient.js');const paths=[];
  const result=await requestPlans(async path=>{paths.push(path);throw Error('연결 실패');},'p',{scope:'wall',wall_id:'w',skus:['KEEP'],dining_mode:'island',dining_seats:3,island_shapes:['waterfall'],display_tall:'prefer',hood_style:'hidden'});
  assert.equal(paths.length,1);assert.equal(result.source,'review');assert.equal(result.adjustments[0].can_apply,false);
});

test('저장한 안에서 사진을 다시 비교해도 식사·형태·가구 선호와 같은 가전 대수를 복원한다',async()=>{
  const refs=await import('../../apps/web/js/referencegallery.js');assert.equal(typeof refs.storedReferenceSelection,'function');
  const asm={spec:{requested_skus:['KEEP','KEEP'],scope:'kitchen',zone_id:'z',clear_objects:['old'],island_shape:'waterfall',dining_mode:'island',dining_seats:5,composition:{display_tall:'off',hood_style:'chimney'}}};
  assert.deepEqual(refs.storedReferenceSelection(asm),{skus:['KEEP','KEEP'],scope:'kitchen',zone_id:'z',clear:['old'],island_shapes:['waterfall'],dining_mode:'island',dining_seats:5,display_tall:'off',hood_style:'chimney'});
  asm.plan_options={skus:['KEEP'],scope:'wall',wall_id:'w',wall_range_mm:[300,4000],clear:[],island_shapes:['rectangle','waterfall'],dining_mode:'none',dining_seats:5,display_tall:'off',hood_style:'chimney'};
  assert.deepEqual(refs.storedReferenceSelection(asm),asm.plan_options);
  assert.deepEqual(refs.storedReferenceSelection(null,{skus:[]}),{skus:[]});
});

test('식사 자리 안내는 임시 예약과 좌석 가정을 구분하여 가구 설치 완료로 말하지 않는다',()=>{
  const fs=flow.newFlow({skus:['KEEP']});flow.setScope(fs,'wall');flow.setWall(fs,'w');flow.setWallRange(fs,[0,6000]);
  fs.plans={scope:'wall',candidates:[{id:'dining',layout_ko:'배치안',apps:{fridges:[{sku:'KEEP'}]},spec:{},dining_reservation:{mode:'separate',seats:4,dimensions_mm:[1400,800],source:'planning_default',confirmed:false}}],partial:[],excluded:[],not_placed:[]};
  const html=flow.flowHtml(fs,helpers);assert.match(html,/별도 식사 자리/);assert.match(html,/4석/);assert.match(html,/임시 예약/);assert.match(html,/1,400 × 800 mm/);assert.doesNotMatch(html,/식탁 설치 완료/);
});

test('벽 구간·설비·가구 정보 변경은 추천을 다시 읽으며 실패·취소·재시도는 선택 모델을 바꾸지 않는다',async()=>{
  const rec=await import('../../apps/web/js/kitchenrecommendations.js');
  const fs=flow.newFlow({skus:['KEEP']});flow.setScope(fs,'wall');flow.setWall(fs,'w');flow.setWallRange(fs,[200,4000]);
  const calls=[],profile={people:'unknown'};let failure=true;
  const api=async(path,opts)=>{calls.push(JSON.parse(opts.body));if(failure)throw Error('<연결 실패>');return {planning_context:context(),recommendations:[{sku:'REC1',label:'선택하지 않은 모델'}]};};
  await rec.loadRecommendations(fs,api,'p',{profile});assert.equal(fs.recommendationsLoading,false);assert.equal(fs.recommendationError,'<연결 실패>');
  assert.match(rec.recommendationsHtml(fs),/&lt;연결 실패&gt;/);await rec.loadRecommendations(fs,api,'p',{profile});assert.equal(calls.length,1,'같은 조건의 자동 재시도 반복 금지');
  failure=false;await rec.loadRecommendations(fs,api,'p',{profile,force:true});assert.equal(calls.length,2);assert.deepEqual(calls[1],{scope:'wall',wall_id:'w',wall_range_mm:[200,4000]});
  flow.setWallRange(fs,[300,3800]);await rec.loadRecommendations(fs,api,'p',{profile});assert.equal(calls.length,3);
  fs.site={hood_power:{state:'unknown'}};await rec.loadRecommendations(fs,api,'p',{profile});assert.equal(calls.length,4);
  profile.people='3인';await rec.loadRecommendations(fs,api,'p',{profile});assert.equal(calls.length,5);assert.deepEqual(fs.skus,['KEEP']);
  const revision=fs.recommendation_revision;await rec.loadRecommendations(fs,async()=>({planning_context:context(1,true),recommendations:[{sku:'OLD'}],revision:'late'}),'p',{profile,force:true,current:()=>false});
  assert.equal(fs.recommendation_revision,revision);assert.notEqual(fs.recommendations[0]?.sku,'OLD');
});

test('가구원 정보는 수정하지 않은 임시 좌석만 갱신하고 사용자가 고른 좌석을 덮어쓰지 않는다',()=>{
  const fs=flow.newFlow();assert.equal(flow.applyHouseholdContext(fs,{}),false);
  assert.equal(flow.applyHouseholdContext(fs,context(3,true)),true);assert.equal(fs.dining_seats,3);assert.equal(fs.dining_seats_source,'profile');
  assert.equal(flow.applyHouseholdContext(fs,context(3,true)),false);flow.setDining(fs,'island',5);
  assert.equal(flow.applyHouseholdContext(fs,context(1,true)),false);assert.equal(fs.dining_seats,5);assert.equal(fs.island_seating,5);
});
