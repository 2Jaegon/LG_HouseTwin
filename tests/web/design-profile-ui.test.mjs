import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import * as area from '../../apps/web/js/areadesign.js';
import * as picker from '../../apps/web/js/palettepicker.js';
import {newFlow,planRequest,samePlanRequest} from '../../apps/web/js/planflow.js';
import {applyPatch,draftOf,restoreDraft} from '../../apps/web/js/designdraft.js';

const kitchen={zone_id:'k',name:'주방',purpose:'kitchen',polygon_m:[[0,0],[6,0],[6,5],[0,5]]};
const other={...kitchen,zone_id:'k2',name:'다른 주방'};
const living={...kitchen,zone_id:'l',name:'거실',purpose:'living'};
const profile={profile_id:'dp_white_wood',label:'화이트와 우드',groups:{lower:{front:'white'},island:{front:'oak'}},scope_constraints:{requires_any_visible_groups:['island']}};
const make=()=>{const s=Object.assign(newFlow(),{hauni:true,areaFirst:true});area.selectDesignZone(s,kitchen);s.finish=['화이트','우드'];return s;};
const source=fs.readFileSync(new URL('../../apps/web/js/wallrun.js',import.meta.url),'utf8');
function actual(name,env){const a=source.indexOf(`  const ${name}=`);assert.ok(a>=0,`${name} runtime handler exists`);const line=source.indexOf('\n',a),b=source.slice(a,line).trim().endsWith(';')?line:source.indexOf('\n  };',a)+5;return vm.runInNewContext(`(()=>{${source.slice(a,b)};return ${name};})()`,env);}
function env(){const calls=[],e={st:{flow:make(),writing:false,busy:false},closed:false,ctx:{pid:'p',api:async(path,opts)=>{calls.push({path,body:JSON.parse(opts.body)});return {zone_id:'k',profiles:[profile]};},saved:r=>calls.push({saved:r}),applied:()=>calls.push({undo:true}),version:()=>7,assembly:()=>({runs:[{}]}),toast(){}},render(){},flowOff(){},touch(){},designProfileRequest:area.designProfileRequest,designProfileKey:area.designProfileKey,chooseDesignProfile:area.chooseDesignProfile,designRegionToken:area.designRegionToken, calls};return e;}

test('groups-only 프로필은 별도 카드로 표시하고 0/1/3개를 억지로 채우지 않는다',()=>{
 for(const n of [0,1,3]){const profiles=Array.from({length:n},(_,i)=>({...profile,profile_id:`dp_${i}`}));const html=picker.profileCardsHtml(profiles,'dp_0',{panel:[{id:'white',label:'화이트',hex:'#ffffff'},{id:'oak',label:'오크',hex:'#ab8960'}]});assert.equal((html.match(/data-design-profile=/g)||[]).length,n);assert.equal((html.match(/data-pal=/g)||[]).length,0);if(n)assert.match(html,/--sw:#ab8960/);}
});
test('프로필 카드는 사진·출처를 읽거나 노출하지 않고 미준비 프로필도 고를 수 없다',()=>{
 const html=picker.profileCardsHtml([{...profile,label:'<화이트>',photo_id:'private-id',source_url:'https://private.example/',observed:[{text:'private-id'}]},{...profile,profile_id:'dp_blocked',ready_for_preview:false}],null,{});
 assert.match(html,/&lt;화이트&gt;/);assert.doesNotMatch(html,/<img|private-id|private\.example|dp_blocked|판정은 그대로/);assert.match(html,/설치|문 열림/);assert.match(html,/아일랜드/);
});
test('프로필 선택은 원본 대신 초안만 바꾸고 같은 배치안은 유지하며 재검수를 요구한다',()=>{
 const s=make(),plans={candidates:[{candidate_id:'layout1'}]};s.plans=plans;s.previewId='layout1';s.designProfiles=[profile];
 assert.equal(area.chooseDesignProfile(s,profile.profile_id),true);assert.equal(s.design_profile_id,profile.profile_id);assert.equal(s.previewId,null);assert.equal(s.plans,plans);assert.match(s.status,/다시|미리/);
 assert.equal(area.chooseDesignProfile(s,'missing'),false);assert.equal(s.design_profile_id,profile.profile_id);
});
test('영역별 프로필 선택과 이름은 저장·복원되며 거실로 넘겨지지 않는다',()=>{
 const s=make();s.designProfiles=[profile];area.chooseDesignProfile(s,profile.profile_id);area.selectDesignZone(s,living);assert.equal(s.design_profile_id,null);area.selectDesignZone(s,other);s.designProfiles=[{...profile,profile_id:'dp_other'}];area.chooseDesignProfile(s,'dp_other');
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
 const e=env();e.st.flow.design_profile_id=profile.profile_id;e.ctx.api=async(path,opts)=>{e.calls.push({path,body:JSON.parse(opts.body)});return {version:8,scene_state:{kitchen_assembly:{design_profile_id:profile.profile_id}}};};await actual('applyDesignProfile',e)();assert.deepEqual(e.calls[0].body,{profile_id:profile.profile_id,zone_id:'k',expected_version:7});assert.equal(e.calls[0].path,'/api/projects/p/assembly/palette');assert.equal(e.calls.filter(c=>c.undo).length,1);assert.equal(e.calls.filter(c=>c.saved).length,1);assert.equal(e.st.writing,false);
});
test('저장 중 중복 적용은 막고 설치조건 실패에는 원본과 undo를 변경하지 않는다',async()=>{
 const e=env();e.st.flow.design_profile_id=profile.profile_id;const apply=actual('applyDesignProfile',e);e.st.writing=true;await apply();assert.equal(e.calls.length,0);e.st.writing=false;e.ctx.api=async()=>{throw Error('아일랜드가 필요해요');};await apply();assert.equal(e.calls.length,0);assert.match(e.st.flow.designProfileError,/아일랜드/);assert.equal(e.st.flow.design_profile_id,profile.profile_id);assert.equal(e.st.writing,false);
});
