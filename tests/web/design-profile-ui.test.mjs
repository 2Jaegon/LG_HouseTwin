import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import * as area from '../../apps/web/js/areadesign.js';
import {guidedKitchen} from '../../apps/web/js/hauniguided.js';
import * as picker from '../../apps/web/js/palettepicker.js';
import {newFlow,planRequest,samePlanRequest,flowHtml} from '../../apps/web/js/planflow.js';
import {applyPatch,draftOf,restoreDraft,designPrefsHtml,designStyleHtml,touch} from '../../apps/web/js/designdraft.js';

const kitchen={zone_id:'k',name:'주방',purpose:'kitchen',polygon_m:[[0,0],[6,0],[6,5],[0,5]]};
const other={...kitchen,zone_id:'k2',name:'다른 주방'};
const living={...kitchen,zone_id:'l',name:'거실',purpose:'living'};
const profile={profile_id:'dp_white_wood',label:'화이트와 우드',groups:{lower:{front:'white'},island:{front:'oak'}},scope_constraints:{requires_any_visible_groups:['island']}};
const make=()=>{const s=Object.assign(newFlow(),{hauni:true,areaFirst:true});area.selectDesignZone(s,kitchen);s.finish=['화이트','우드'];return s;};
const source=fs.readFileSync(new URL('../../apps/web/js/wallrun.js',import.meta.url),'utf8');
function actual(name,env){const a=source.indexOf(`  const ${name}=`);assert.ok(a>=0,`${name} runtime handler exists`);const line=source.indexOf('\n',a),b=source.slice(a,line).trim().endsWith(';')?line:source.indexOf('\n  };',a)+5;return vm.runInNewContext(`(()=>{${source.slice(a,b)};return ${name};})()`,env);}
function env(){const calls=[],e={st:{flow:make(),writing:false,busy:false},closed:false,ctx:{pid:'p',api:async(path,opts)=>{calls.push({path,body:JSON.parse(opts.body)});return {zone_id:'k',profiles:[profile]};},saved:r=>calls.push({saved:r}),applied:()=>calls.push({undo:true}),version:()=>7,assembly:()=>({runs:[{}]}),toast(){}},render(){},flowOff(){},showPreview:ss=>calls.push({draw:ss}),touch(){},designProfileRequest:area.designProfileRequest,designProfileKey:area.designProfileKey,chooseDesignProfile:area.chooseDesignProfile,designRegionToken:area.designRegionToken,guidedKitchen, calls};return e;}

test('groups-only 프로필은 별도 카드로 표시하고 0/1/3개를 억지로 채우지 않는다',()=>{
 for(const n of [0,1,3]){const profiles=Array.from({length:n},(_,i)=>({...profile,profile_id:`dp_${i}`}));const html=picker.profileCardsHtml(profiles,'dp_0',{panel:[{id:'white',label:'화이트',hex:'#ffffff'},{id:'oak',label:'오크',hex:'#ab8960'}]});assert.equal((html.match(/data-design-profile=/g)||[]).length,n);assert.equal((html.match(/data-pal=/g)||[]).length,0);if(n)assert.match(html,/--sw:#ab8960/);}
});
test('프로필 카드는 사진·출처를 읽거나 노출하지 않고 미준비 프로필도 고를 수 없다',()=>{
 const html=picker.profileCardsHtml([{...profile,label:'<화이트>',photo_id:'private-id',source_url:'https://private.example/',observed:[{text:'private-id'}]},{...profile,profile_id:'dp_blocked',ready_for_preview:false}],null,{});
 assert.match(html,/&lt;화이트&gt;/);assert.doesNotMatch(html,/<img|private-id|private\.example|dp_blocked|판정은 그대로/);assert.match(html,/설치|문 열림/);assert.match(html,/아일랜드/);
 const withSwatches=picker.profileCardsHtml([profile],null,{panel:[{id:'white',label:'화이트',hex:'#ffffff'},{id:'oak',label:'오크',hex:'#ab8960'}]});assert.match(withSwatches,/<small>하부장<\/small>/);assert.match(withSwatches,/<small>아일랜드<\/small>/);
});
test('프로필 선택은 원본 대신 초안만 바꾸고 같은 배치안은 유지하며 재검수를 요구한다',()=>{
 const s=make(),plans={candidates:[{candidate_id:'layout1'}]};s.plans=plans;s.previewId='layout1';s.designProfiles=[profile];
 assert.equal(area.chooseDesignProfile(s,profile.profile_id),true);assert.equal(s.design_profile_id,profile.profile_id);assert.equal(s.previewId,null);assert.equal(s.plans,plans);assert.equal(s.areaPreview,null);
 assert.equal(area.chooseDesignProfile(s,'missing'),false);assert.equal(s.design_profile_id,profile.profile_id);
});
test('영역별 프로필 선택과 이름은 저장·복원되며 거실로 넘겨지지 않는다',()=>{
 const s=make();s.designProfiles=[profile];area.chooseDesignProfile(s,profile.profile_id);area.selectDesignZone(s,living);assert.equal(s.design_profile_id,null);area.selectDesignZone(s,other);area.changeDesignFinish(s,['화이트']);s.designProfiles=[{...profile,profile_id:'dp_other'}];area.chooseDesignProfile(s,'dp_other');
 const saved=draftOf(s),restored=Object.assign(newFlow(),{hauni:true});restoreDraft(restored,saved,{zones:[kitchen,other,living]});assert.equal(restored.design_profile_id,'dp_other');area.selectDesignZone(restored,kitchen);assert.equal(restored.design_profile_id,profile.profile_id);assert.equal(restored.design_profile_label,profile.label);
});
test('채팅과 직접 마감 변경은 같은 낱말을 쓰고 이전 프로필·미리보기만 무효화한다',()=>{
 const s=make();s.designProfiles=[profile];area.chooseDesignProfile(s,profile.profile_id);s.previewId='layout1';const plans=s.plans={candidates:[]};
 applyPatch(s,{finish:['베이지']},0);assert.deepEqual(s.finish,['베이지']);assert.equal(s.design_profile_id,null);assert.equal(s.previewId,null);assert.equal(s.plans,plans);
 area.changeDesignFinish(s,['화이트','우드']);assert.deepEqual(area.designProfileRequest(s),{zone_id:'k',words:['화이트','우드']});
 area.selectDesignZone(s,living);assert.equal(area.designProfileRequest(s),null);
});
test('선택 프로필은 후보 spec에만 들어가고 늦은 배치 미리보기의 컨텍스트를 무효화한다',()=>{
 const s=make(),req=planRequest(s);s.design_profile_id=profile.profile_id;
 assert.equal(samePlanRequest(s,req),false);assert.equal(Object.hasOwn(planRequest(s),'design_profile_id'),false);
 assert.equal(area.candidateDesignSpec(s,{spec:{zone_id:'k'}}).design_profile_id,profile.profile_id);
 assert.throws(()=>area.candidateDesignSpec(s,{spec:{zone_id:'other'}}),/영역/);
 const legacy={areaFirst:false,scope:'wall',design_profile_id:profile.profile_id};assert.deepEqual(area.candidateDesignSpec(legacy,{spec:{wall_id:'w'}}),{wall_id:'w'});
});
test('검토가 끝난 주방 미리보기만 LLM에 현재 마감과 사진을 보낸다',()=>{
 const s=make(), image='data:image/jpeg;base64,cGhvdG8=';
 Object.assign(s,{skus:['FRIDGE','COOK','DW'],furniture_review_started:true,furniture_review_step:'construction',
   construction:'utilities',clear:['chair'],design_profile_id:profile.profile_id});
 assert.equal(planRequest(s).ai_kitchen,undefined);
 s.furniture_review_step='finish';
 let req=planRequest(s);
 assert.deepEqual(req.ai_kitchen,{profile_id:profile.profile_id,words:['화이트','우드']});
 assert.deepEqual(req.skus,['FRIDGE','COOK','DW']);
 assert.deepEqual(req.clear,['chair']);
 assert.equal(req.construction,'utilities');
 s.aiKitchenStyle={prompt:'아일랜드에 쿡탑을 넣어 줘',image,reference_analysis:{summary:'오프화이트 상판'}};
 assert.equal(samePlanRequest(s,req),false);
 req=planRequest(s);
 assert.deepEqual(req.ai_kitchen,{profile_id:profile.profile_id,words:['화이트','우드'],...s.aiKitchenStyle});
 assert.doesNotMatch(JSON.stringify(draftOf(s)),/base64|오프화이트 상판/);
 assert.equal(area.candidateDesignSpec(s,{spec:{zone_id:'k',design_profile_id:'validated-profile'}}).design_profile_id,'validated-profile');
 s.designProfiles=[{...profile,profile_id:'other'}];s.plans={candidates:[{id:'before'}]};
 assert.equal(area.chooseDesignProfile(s,'other'),true);assert.equal(s.plans,null);
 assert.deepEqual(planRequest(s).ai_kitchen,{profile_id:'other',words:['화이트','우드']});
 s.photoDesign={mode:'layout',reference:{},preview:'plans'};
 assert.equal(planRequest(s).ai_kitchen,undefined);
});
test('마감 단계 채팅은 전용 경로를 쓰고, 사진으로 고르면 배치 미리보기를 시작한다',async()=>{
 const e=env(),s=e.st.flow,image='data:image/jpeg;base64,cGhvdG8=';
 Object.assign(e,{kitchenStyleActive:()=>true,invalidateFlow:s=>{s.plans=null;},changeDesignFinish:area.changeDesignFinish,
   usesFurnitureReview:()=>true,planReady:()=>true,startFurniturePreview:()=>e.calls.push('preview'),showDesignFinishes:()=>e.calls.push('manual')});
 e.ctx.api=async(path,opts)=>{e.calls.push({path,body:JSON.parse(opts.body)});return {
   profile_id:profile.profile_id,label:profile.label,words:['베이지'],reference_analysis:{summary:'무광 베이지'},
 };};
 s.skus=['FRIDGE','COOK','DW'];s.clear=['chair'];
 const style=actual('requestKitchenStyle',e);
 const text=await style('모던한 베이지');
 assert.equal(text.status,'ready');
 assert.deepEqual(e.calls[0],{path:'/api/projects/p/assembly/ai-style',body:{zone_id:'k',prompt:'모던한 베이지',generate_design:true}});
 assert.equal(e.calls[1],'manual');
 await style('이런 느낌으로 해줘',image);
 assert.equal(e.calls[2].body.image,image);
 assert.equal(e.calls[3],'preview');
 assert.deepEqual(s.skus,['FRIDGE','COOK','DW']);assert.deepEqual(s.clear,['chair']);
 assert.equal(s.design_profile_id,profile.profile_id);assert.equal(s.aiKitchenStyle.image,image);
});
test('채팅 답을 기다리던 중 수동으로 마감을 고르면 늦게 온 모델 선택을 버린다',async()=>{
 const e=env(),s=e.st.flow;let reply;
 Object.assign(e,{kitchenStyleActive:()=>true,invalidateFlow(){},changeDesignFinish:area.changeDesignFinish,
   startFurniturePreview:()=>assert.fail('오래된 답은 미리보기를 시작하지 않음'),showDesignFinishes(){}});
 e.ctx.api=()=>new Promise(resolve=>{reply=resolve;});
 const pending=actual('requestKitchenStyle',e)('베이지');
 area.changeDesignFinish(s,['화이트']);s.designProfiles=[profile];area.chooseDesignProfile(s,profile.profile_id);
 reply({profile_id:'other',words:['베이지']});
 assert.equal((await pending).status,'stale');
 assert.equal(s.design_profile_id,profile.profile_id);
});
test('사진의 분위기만 바꿀 때는 가전과 치울 가구 초안을 보존하고 마감만 요청한다',async()=>{
 const e=env(),s=e.st.flow,image='data:image/jpeg;base64,cGhvdG8=';
 Object.assign(s,{skus:['FRIDGE','COOK','DW'],clear:['chair'],furniture_review_started:true,furniture_review_step:'finish',construction:'utilities'});
 Object.assign(e,{kitchenStyleActive:()=>true,invalidateFlow:s=>{s.plans=null;},changeDesignFinish:area.changeDesignFinish,
   startFurniturePreview:()=>assert.fail('마감만 바꿀 때는 배치하지 않음'),showDesignFinishes() {}});
 e.areaRequest=actual('areaRequest',e);e.previewArea=actual('previewArea',e);
 e.ctx.api=async(path,opts)=>{
  e.calls.push({path,body:JSON.parse(opts.body)});
  return path.endsWith('/ai-style')
    ? {profile_id:profile.profile_id,label:profile.label,words:['베이지'],design_intent:'finish_only',
        reference_analysis:{design_intent:'finish_only',base_front_id:'cream',base_top_id:'white-stone',island_front_id:'oak',island_top_id:'ivory'}}
    : {ok:true,scene_state:{placements:[{placement_id:'existing'}]}};
 };
 const result=await actual('requestKitchenStyle',e)('가전이랑 가구는 그대로 두고 마감만 이 사진처럼',image);
 assert.equal(result.design_intent,'finish_only');assert.equal(result.preview,true);
 assert.deepEqual(s.skus,['FRIDGE','COOK','DW']);assert.deepEqual(s.clear,['chair']);
 assert.deepEqual(e.calls[1],{path:'/api/projects/p/design/area/preview',body:{zone_id:'k',action:'finishes',
   design_profile_id:profile.profile_id,base_front_id:'cream',base_top_id:'white-stone',island_front_id:'oak',island_top_id:'ivory'}});
 assert.equal(planRequest(s).ai_kitchen,undefined);
 assert.doesNotMatch(JSON.stringify(draftOf(s)),/base64/);
 const restored=Object.assign(newFlow(),{hauni:true});restoreDraft(restored,draftOf(s),{zones:[kitchen,other]});
 assert.equal(restored.kitchen_finish_only,true);
 area.changeDesignFinish(restored,['화이트']);
 assert.equal(restored.kitchen_finish_only,true);
 assert.equal(restored.kitchen_photo_finishes,null);
 area.selectDesignZone(restored,other);
 assert.equal(restored.kitchen_finish_only,false);
});
test('마감 전용 미리보기 실패는 배치를 시작하지 않고 적용할 장 안내를 표시한다',async()=>{
 const e=env(),s=e.st.flow;
 Object.assign(s,{kitchen_finish_only:true,furniture_review_started:true,furniture_review_step:'finish',skus:['FRIDGE']});
 Object.assign(e,{usesFurnitureReview:()=>true,startFurniturePreview:()=>assert.fail('새 배치 시작 금지')});
 e.areaRequest=actual('areaRequest',e);e.previewArea=actual('previewArea',e);
 s.design_profile_id=profile.profile_id;
 e.ctx.api=async()=>{throw Error('선택한 영역 안에 마감을 적용할 빌트인 장이 없어요');};
 await actual('previewStyle',e)();
 assert.match(s.areaError,/적용할 빌트인 장이 없어요/);
 assert.equal(s.areaPreview,null);
 const html=flowHtml(s,{areaFinishes:()=>[],designApps:()=>'',designPrefs:()=>'',designStyle:()=>''});
 assert.doesNotMatch(html,/data-hd-start-preview|배치안을 볼 수 있어요/);
});
test('배치까지 바꾸라는 다음 요청은 앞서 첨부한 사진과 같은 가전으로 배치를 시작한다',async()=>{
 const e=env(),s=e.st.flow,image='data:image/jpeg;base64,cGhvdG8=';
 const brief={design_intent:'layout',shape:'island',sink:'island',cooktop:'wall',island_front_id:'oak'};
 Object.assign(s,{kitchen_finish_only:true,aiKitchenStyle:{image},furniture_review_started:true,furniture_review_step:'finish',skus:['FRIDGE','COOK','DW']});
 Object.assign(e,{kitchenStyleActive:()=>true,invalidateFlow:s=>{s.plans=null;},changeDesignFinish:area.changeDesignFinish,
   usesFurnitureReview:()=>true,planReady:()=>true,startFurniturePreview:()=>e.calls.push('layout')});
 e.ctx.api=async(path,opts)=>{
  e.calls.push({path,body:JSON.parse(opts.body)});
  return {profile_id:profile.profile_id,design_intent:'layout',reference_analysis:brief};
 };
 assert.equal((await actual('requestKitchenStyle',e)('배치까지 사진처럼 다시 해 줘')).preview,true);
 assert.equal(e.calls[0].body.image,image);
 assert.equal(e.calls[1],'layout');
 assert.equal(s.kitchen_finish_only,false);
 assert.deepEqual(planRequest(s).skus,['FRIDGE','COOK','DW']);
 assert.deepEqual(planRequest(s).ai_kitchen.reference_analysis,brief);
});
test('프로필 요청은 선택 영역과 finish 낱말을 보내고 선택·원본 저장을 자동 실행하지 않는다',async()=>{
 const e=env();await actual('loadDesignProfiles',e)();assert.equal(e.calls.length,1);assert.equal(e.calls[0].path,'/api/projects/p/design-profiles');assert.deepEqual(e.calls[0].body,{zone_id:'k',words:['화이트','우드']});assert.equal(e.st.flow.designProfiles.length,1);assert.equal(e.st.flow.design_profile_id,null);
 await actual('loadDesignProfiles',e)();assert.equal(e.calls.length,1);
});
test('영역 또는 낱말 변경 뒤 늦게 온 프로필 응답은 버린다',async()=>{
 for(const mutate of [s=>area.selectDesignZone(s,other),s=>area.changeDesignFinish(s,['블랙'])]){const e=env();let resolve;e.ctx.api=()=>new Promise(r=>resolve=r);const p=actual('loadDesignProfiles',e)();mutate(e.st.flow);resolve({zone_id:'k',profiles:[profile]});await p;assert.equal(e.st.flow.designProfiles?.length||0,0);}
});
test('같은 영역의 이전 flow 객체에서 온 응답도 새 초안에 반영하지 않는다',async()=>{
 const e=env();let resolve;e.ctx.api=()=>new Promise(r=>resolve=r);const p=actual('loadDesignProfiles',e)();e.st.flow=make();resolve({zone_id:'k',profiles:[profile]});await p;assert.equal(e.st.flow.designProfiles?.length||0,0);
});
test('프로필 목록 오류는 저장된 선택을 지우거나 다른 프로필로 바꾸지 않는다',async()=>{
 const e=env();e.st.flow.design_profile_id='dp_saved';e.ctx.api=async()=>{throw Error('잠시 후 다시 시도');};await actual('loadDesignProfiles',e)();assert.equal(e.st.flow.design_profile_id,'dp_saved');assert.match(e.st.flow.designProfilesError,/다시/);assert.equal(e.calls.length,0);
});
test('장 마감과 직접 고른 바닥을 같은 미리보기 요청에 담는다',async()=>{
 const e=env(),s=e.st.flow;s.design_profile_id=profile.profile_id;s.selected_finishes={floor:{id:'floor',tone:'#EEEEEE'}};
 e.areaRequest=actual('areaRequest',e); e.ctx.api=async(path,opts)=>{e.calls.push({path,body:JSON.parse(opts.body)});return {ok:true,scene_state:{}};};
 await actual('previewArea',e)('finishes');
 assert.deepEqual(e.calls[0].body,{zone_id:'k',action:'finishes',design_profile_id:profile.profile_id,finishes:s.selected_finishes});
 assert.equal(e.calls[0].path,'/api/projects/p/design/area/preview');
 assert.equal(e.calls.filter(c=>c.saved||c.undo).length,0);
});
test('미리보기 승인 뒤 한 번만 저장하고 기존 Undo에 함께 기록한다',async()=>{
 const e=env(),s=e.st.flow;s.design_profile_id=profile.profile_id;
 s.areaPreview={fingerprint:'FP'};s.areaRequest={zone_id:'k',action:'finishes',design_profile_id:profile.profile_id};
 const apply=actual('applyArea',e);e.close=()=>{throw Error('색·마감 탭을 닫으면 안 됩니다');};
 e.st.writing=true;await apply();assert.equal(e.calls.length,0);
 e.st.writing=false;e.ctx.api=async(path,opts)=>{e.calls.push({path,body:JSON.parse(opts.body)});return {ok:true,scene_state:{}};};
 await apply();await apply();
 assert.deepEqual(e.calls[0].body,{...s.areaRequest,expected_fingerprint:'FP'});
 assert.equal(e.calls[0].path,'/api/projects/p/design/area/apply');
 assert.equal(e.calls.filter(c=>c.undo).length,1);assert.equal(e.calls.filter(c=>c.saved).length,1);
 assert.equal(e.st.hdTab,'wish');assert.equal(e.st.writing,false);
});
test('가전 없이 꾸미는 주방도 채팅과 같은 finish 칩·프로필 카드를 제공한다',()=>{
 const s=make();s.no_appliances=true;const html=flowHtml(s,{areaFinishes:()=>[],designApps:()=>'',designPrefs:()=>designPrefsHtml(s),designStyle:ref=>designStyleHtml(s,{},'<div data-hd-style-profiles>PROFILE</div>',ref)});
 assert.match(html,/data-hd-finish/);assert.match(html,/data-hd-style-profiles/);assert.doesNotMatch(html,/data-hd-construction|data-pf-run/);
});
test('열린 하우니 패널의 되돌리기는 기존 전역 assembly undo를 한 번 호출한다',async()=>{
 const e=env();let calls=0;e.ctx.assemblyTravel=async redo=>{assert.equal(redo,false);calls++;return true;};
 await actual('travelDesignProfile',e)(false);assert.equal(calls,1);assert.equal(e.st.writing,false);
 e.st.writing=true;await actual('travelDesignProfile',e)(false);assert.equal(calls,1);
});
test('낱말을 A→B→A로 되돌려도 첫 A 응답이 최신 A 카드를 덮지 않는다',async()=>{
 const e=env(),responses=[];e.ctx.api=()=>new Promise(r=>responses.push(r));const load=actual('loadDesignProfiles',e),first=load();area.changeDesignFinish(e.st.flow,['블랙']);const middle=load();area.changeDesignFinish(e.st.flow,['화이트','우드']);const latest=load();
 responses[2]({zone_id:'k',profiles:[{...profile,label:'최신 조합'}]});await latest;responses[0]({zone_id:'k',profiles:[{...profile,label:'이전 조합'}]});responses[1]({zone_id:'k',profiles:[]});await Promise.all([first,middle]);assert.equal(e.st.flow.designProfiles[0].label,'최신 조합');
});
test('프로필을 직접 고른 뒤 늦게 도착한 채팅 마감 patch는 선택을 지우지 않는다',()=>{
 const e=env();e.st.flow.designProfiles=[profile];e.touch=touch;const rev=e.st.flow.draftRev;actual('selectDesignProfile',e)(profile.profile_id);const r=applyPatch(e.st.flow,{finish:['블랙']},rev);assert.ok(r.kept.includes('finish'));assert.equal(e.st.flow.design_profile_id,profile.profile_id);
});
test('프로필 목록의 다른 영역 응답은 카드로 보여 주지 않고 기존 선택도 바꾸지 않는다',async()=>{
 const e=env();e.st.flow.design_profile_id='dp_saved';e.ctx.api=async()=>({zone_id:'other',profiles:[profile]});await actual('loadDesignProfiles',e)();assert.equal(e.st.flow.design_profile_id,'dp_saved');assert.equal(e.st.flow.designProfiles.length,0);assert.ok(e.st.flow.designProfilesError);
});
test('전역 assembly undo 분기는 편집기 내부 undo를 재귀 호출하지 않고 실패 시 기록을 유지한다',async()=>{
 const root=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8'),a=root.indexOf('  const travel = (from, to, msg, fromAssemblyEditor='),b=root.indexOf('\n  const undo = travel',a);assert.ok(a>=0&&b>a);
 const from=[{kind:'asmUndo'}],to=[];let calls=0,delegate=0;const e={guard:f=>f,runEd:{undo(){delegate++;},redo(){}},undoStack:from,syncUndo(){},viewer:{cancelHold(){}},selBad:null,selAsk:null,dropNudge(){},applyStep:async()=>{calls++;return null;},toast(){},setHint(){},refresh:async()=>{},UNDO_MAX:30};
 const travel=vm.runInNewContext(`(()=>{${root.slice(a,b)};return travel;})()`,e);await travel(from,to,'undo',true)();assert.equal(calls,1);assert.equal(delegate,0);assert.equal(from.length,1);assert.equal(to.length,0);
 e.applyStep=async()=>({kind:'asmRedo'});await travel(from,to,'undo',true)();assert.equal(from.length,0);assert.equal(to.length,1);
});
test('영역별 서버 프로필 복원은 전역 마지막 프로필보다 현재 영역 맵을 우선한다',()=>{
 const assembly={zone_id:'legacy-zone',design_profile_zone_id:'other',design_profile_id:'dp_other',design_profiles_by_zone:{k:profile.profile_id}};
 assert.equal(area.designProfileForZone(assembly,'k'),profile.profile_id);assert.equal(area.designProfileForZone(assembly,'other'),'dp_other');assert.equal(area.designProfileForZone(assembly,'legacy-zone'),null);assert.equal(area.designProfileForZone(assembly,null),null);
});
test('현재 장이 없으면 새 배치를 강제하지 않고 준비된 후보에서만 마감을 미리 본다',async()=>{
 const e=env(),s=e.st.flow;s.designProfilesScopeStatus='check';s.design_profile_id=profile.profile_id;
 e.previewArea=()=>{throw Error('놓인 장이 없는 경우 기존 장 미리보기 요청은 보낼 수 없어요');};
 e.flowPreview=id=>e.calls.push(id);let reloads=0;e.loadDesignProfiles=async()=>{reloads++;};
 const preview=actual('previewStyle',e);
 await preview();assert.equal(e.calls.length,0);assert.equal(reloads,1);assert.match(s.designProfileNote,/먼저 배치안/);
 s.plans={candidates:[{id:'first'},{id:'selected'}]};s.finishPlanId='selected';
 await preview();assert.deepEqual(e.calls,['selected']);
});
test('프로필을 받은 뒤에 장을 놓았으면 다시 확인하고 장 마감까지 미리 본다',async()=>{
 const e=env(),s=e.st.flow;s.designProfilesScopeStatus='check';s.design_profile_id=profile.profile_id;s.designProfilesKey='old';
 const areas=[];e.previewArea=a=>areas.push(a);e.flowPreview=id=>e.calls.push(id);
 e.loadDesignProfiles=async()=>{assert.equal(s.designProfilesKey,null);s.designProfilesScopeStatus='checked';};
 await actual('previewStyle',e)();
 assert.deepEqual(areas,['finishes']);assert.equal(s.designProfileNote??null,null);
});
test('프로필 카드를 선택하면 선택한 부위를 스타일 영역에 보여 주고 원본은 저장하지 않는다',()=>{
 const e=env(),s=e.st.flow;s.designProfiles=[profile];e.touch=touch;e.esc=String;
 e.profileCardsHtml=picker.profileCardsHtml;e.profilePartsHtml=picker.profilePartsHtml;
 e.ctx.finishes={panel:[{id:'white',label:'무광 화이트'},{id:'oak',label:'라이트 오크'}]};
 e.render=()=>{};
 actual('selectDesignProfile',e)(profile.profile_id);
 const panel=actual('designProfilesHtml',e)(s);
 assert.match(panel,/장 문짝 · 무광 화이트 · 라이트 오크/);
 assert.match(panel,/상판 · 현재 마감/);
 const currentGroups=picker.profilePartsHtml(profile,e.ctx.finishes,[],['lower']);
 assert.match(currentGroups,/장 문짝 · 무광 화이트/);
 assert.doesNotMatch(currentGroups,/라이트 오크/);
 assert.match(panel,/data-design-profile="dp_white_wood" aria-pressed="true"/);
 assert.equal(draftOf(s).regions.k.design_profile_id,profile.profile_id);
 assert.equal(e.calls.length,0);
});
test('채팅의 마감 전용 요청은 배치안을 다시 실행하지 않고 구성 탭을 연다',()=>{
 const s=make(), plans=s.plans={candidates:[{id:'old'}]};s.skus=['FRIDGE'];
 const r=applyPatch(s,{finish:['모던'],finish_only:true,preview:true},s.draftRev);
 assert.deepEqual(r.actions,['finishes']);
 assert.deepEqual(s.skus,['FRIDGE']);assert.equal(s.plans,plans);
 assert.deepEqual(s.finish,['모던']);
});


test('curated style gallery displays the rendered finish sample and its tags', async () => {
 const { profileCardsHtml } = await import('../../apps/web/js/palettepicker.js');
 const rendered = profileCardsHtml([{
   profile_id:'dp_apt_navy_white_u', label:'네이비 하부장 · 웜화이트 상부장',
   style_tags:['모던','다크'], tags:['blue','white','stone_look'],
   groups:{ lower:{front:'navy_matte'} },
 }], 'dp_apt_navy_white_u', {panel:[{id:'navy_matte',label:'네이비 무광',hex:'#2F3D52',kind:'matte'}]});
 assert.match(rendered, /dp_apt_navy_white_u\.webp/);
 assert.match(rendered, /3D 마감 견본/);
 assert.match(rendered, /class="dp-tags"/);
 assert.match(rendered, /<span>네이비<\/span>/);
 assert.match(rendered, /aria-pressed="true"/);
});
test('장이 없어도 고른 벽지·바닥은 마감 미리보기에 보이고 장 마감은 빼고 요청한다',async()=>{
 const e=env(),s=e.st.flow;s.designProfilesScopeStatus='check';s.design_profile_id=profile.profile_id;
 s.selected_finishes={wall:{id:'paper',tone:'#C0704F'}};
 const areas=[];e.previewArea=a=>areas.push(a);e.flowPreview=id=>e.calls.push(id);e.loadDesignProfiles=async()=>{};
 await actual('previewStyle',e)();
 assert.deepEqual(areas,['finishes']);assert.match(s.designProfileNote,/먼저 배치안/);
 e.guidedKitchen=()=>true;
 const req=actual('areaRequest',e)(s);
 assert.equal(req.design_profile_id,undefined);assert.deepEqual(req.finishes,s.selected_finishes);
 s.designProfilesScopeStatus='checked';
 assert.equal(actual('areaRequest',e)(s).design_profile_id,profile.profile_id);
});
