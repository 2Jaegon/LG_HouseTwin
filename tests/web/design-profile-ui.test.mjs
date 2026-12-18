import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import * as area from '../../apps/web/js/areadesign.js';
import * as picker from '../../apps/web/js/palettepicker.js';
import {newFlow,planRequest,samePlanRequest,flowHtml} from '../../apps/web/js/planflow.js';
import {applyPatch,draftOf,restoreDraft,designPrefsHtml,touch} from '../../apps/web/js/designdraft.js';

const kitchen={zone_id:'k',name:'주방',purpose:'kitchen',polygon_m:[[0,0],[6,0],[6,5],[0,5]]};
const other={...kitchen,zone_id:'k2',name:'다른 주방'};
const living={...kitchen,zone_id:'l',name:'거실',purpose:'living'};
const profile={profile_id:'dp_white_wood',label:'화이트와 우드',groups:{lower:{front:'white'},island:{front:'oak'}},scope_constraints:{requires_any_visible_groups:['island']}};
const make=()=>{const s=Object.assign(newFlow(),{hauni:true,areaFirst:true});area.selectDesignZone(s,kitchen);s.finish=['화이트','우드'];return s;};
const source=fs.readFileSync(new URL('../../apps/web/js/wallrun.js',import.meta.url),'utf8');
function actual(name,env){const a=source.indexOf(`  const ${name}=`);assert.ok(a>=0,`${name} runtime handler exists`);const line=source.indexOf('\n',a),b=source.slice(a,line).trim().endsWith(';')?line:source.indexOf('\n  };',a)+5;return vm.runInNewContext(`(()=>{${source.slice(a,b)};return ${name};})()`,env);}
function env(){const calls=[],e={st:{flow:make(),writing:false,busy:false},closed:false,ctx:{pid:'p',api:async(path,opts)=>{calls.push({path,body:JSON.parse(opts.body)});return {zone_id:'k',profiles:[profile]};},saved:r=>calls.push({saved:r}),applied:()=>calls.push({undo:true}),version:()=>7,assembly:()=>({runs:[{}]}),toast(){}},render(){},flowOff(){},showPreview:ss=>calls.push({draw:ss}),touch(){},designProfileRequest:area.designProfileRequest,designProfileKey:area.designProfileKey,chooseDesignProfile:area.chooseDesignProfile,designRegionToken:area.designRegionToken, calls};return e;}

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
 assert.equal(area.chooseDesignProfile(s,profile.profile_id),true);assert.equal(s.design_profile_id,profile.profile_id);assert.equal(s.previewId,null);assert.equal(s.plans,plans);assert.match(s.designProfileNote,/다시|미리/);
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
test('명시적 프로필 적용은 영역·최신 버전을 보내고 한 번의 기존 undo 기록만 만든다',async()=>{
 const e=env();e.st.flow.design_profile_id=profile.profile_id;e.st.flow.status='다시 미리 봐 주세요';const seq=e.st.flow.requestSeq;e.ctx.api=async(path,opts)=>{e.calls.push({path,body:JSON.parse(opts.body)});return {version:8,scene_state:{kitchen_assembly:{zone_id:'k',design_profile_id:profile.profile_id}}};};await actual('applyDesignProfile',e)();assert.deepEqual(e.calls[0].body,{profile_id:profile.profile_id,zone_id:'k',expected_version:7});assert.equal(e.calls[0].path,'/api/projects/p/assembly/palette');assert.equal(e.calls.filter(c=>c.undo).length,1);assert.equal(e.calls.filter(c=>c.saved).length,1);assert.equal(e.calls.filter(c=>c.draw).length,1);assert.equal(e.st.writing,false);assert.equal(e.st.flow.status,null);assert.ok(e.st.flow.requestSeq>seq);
});
test('저장 중 중복 적용은 막고 설치조건 실패에는 원본과 undo를 변경하지 않는다',async()=>{
 const e=env();e.st.flow.design_profile_id=profile.profile_id;const apply=actual('applyDesignProfile',e);e.st.writing=true;await apply();assert.equal(e.calls.length,0);e.st.writing=false;e.ctx.api=async()=>{throw Error('아일랜드가 필요해요');};await apply();assert.equal(e.calls.length,0);assert.match(e.st.flow.designProfileError,/아일랜드/);assert.equal(e.st.flow.design_profile_id,profile.profile_id);assert.equal(e.st.writing,false);
});
test('가전 없이 꾸미는 주방도 채팅과 같은 finish 칩·프로필 카드를 제공한다',()=>{
 const s=make();s.no_appliances=true;const html=flowHtml(s,{areaFinishes:()=>[],designApps:()=>'',designPrefs:()=>designPrefsHtml(s)+'<section data-panel-section="design-profiles">PROFILE</section>'});
 assert.match(html,/data-hd-finish/);assert.match(html,/design-profiles/);assert.doesNotMatch(html,/data-hd-construction|data-pf-run/);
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
test('현재 장이 없는 추천도 확인 필요 안내를 보여 주되 프로필을 자동 적용하지 않는다',async()=>{
 const e=env();e.ctx.api=async()=>({zone_id:'k',scope_status:'check',profiles:[profile],notes:['아직 장이 없어요. 배치안에서 확인해 주세요']});await actual('loadDesignProfiles',e)();e.esc=s=>String(s).replace(/</g,'&lt;');e.profileCardsHtml=picker.profileCardsHtml;const html=actual('designProfilesHtml',e)(e.st.flow);assert.match(html,/아직 장이 없어요/);assert.equal(e.st.flow.design_profile_id,null);assert.equal(e.calls.length,0);e.st.flow.design_profile_id=profile.profile_id;assert.doesNotMatch(actual('designProfilesHtml',e)(e.st.flow),/data-hd-profile-apply/);await actual('applyDesignProfile',e)();assert.equal(e.calls.length,0);
 e.st.flow.designProfilesScopeStatus='checked';assert.match(actual('designProfilesHtml',e)(e.st.flow),/data-hd-profile-apply/);
});
test('API가 기존 scene_state와 함께 내부 적용 실패를 돌려줘도 저장·undo를 기록하지 않는다',async()=>{
 const e=env();e.st.flow.design_profile_id=profile.profile_id;e.ctx.api=async()=>({scene_state:{old:true},assembly_result:{ok:false,notes:['장과 통로를 다시 확인해 주세요']}});await actual('applyDesignProfile',e)();assert.equal(e.calls.length,0);assert.match(e.st.flow.designProfileError,/통로/);assert.equal(e.st.flow.design_profile_id,profile.profile_id);
});


test('selecting a profile can render and save the active appliance flow without treating guidance as SKU statuses',()=>{const e=env();e.st.flow.designProfiles=[profile];e.touch=touch;e.esc=s=>String(s);e.profileCardsHtml=picker.profileCardsHtml;let rendered='',saved;e.render=()=>{rendered=flowHtml(e.st.flow,{nameOf:s=>s,products:()=>[],designApps:()=>'',designPrefs:()=>actual('designProfilesHtml',e)(e.st.flow)});saved=draftOf(e.st.flow);};assert.doesNotThrow(()=>actual('selectDesignProfile',e)(profile.profile_id));assert.match(rendered,/data-design-profile="dp_white_wood" aria-pressed="true"/);assert.equal(saved.regions.k.design_profile_id,profile.profile_id);assert.equal(e.st.flow.status,null);assert.match(e.st.flow.designProfileNote,/다시|미리/);});



test('채팅의 마감 전용 요청은 배치안을 다시 실행하지 않고 구성 탭을 연다',()=>{
 const s=make(), plans=s.plans={candidates:[{id:'old'}]};s.skus=['FRIDGE'];
 const r=applyPatch(s,{finish:['모던'],finish_only:true,preview:true},s.draftRev);
 assert.deepEqual(r.actions,['finishes']);
 assert.deepEqual(s.skus,['FRIDGE']);assert.equal(s.plans,plans);
 assert.deepEqual(s.finish,['모던']);
});
