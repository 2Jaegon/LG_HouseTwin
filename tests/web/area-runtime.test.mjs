import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {designRegionToken,selectDesignZone} from '../../apps/web/js/areadesign.js';
import {guidedKitchen} from '../../apps/web/js/hauniguided.js';
import {newFlow} from '../../apps/web/js/planflow.js';
const source=fs.readFileSync(new URL('../../apps/web/js/wallrun.js',import.meta.url),'utf8');
const kitchen={zone_id:'k',name:'주방',purpose:'kitchen',polygon_m:[[0,0],[4,0],[4,4],[0,4]]};
const living={zone_id:'l',name:'거실',purpose:'living',polygon_m:[[4,0],[8,0],[8,4],[4,4]]};
function actual(name,env){const a=source.indexOf(`  const ${name}=`),line=source.indexOf('\n',a),b=source.slice(a,line).trim().endsWith(';')?line:source.indexOf('\n  };',a)+5;assert.ok(a>=0&&b>a);return vm.runInNewContext(`(()=>{${source.slice(a,b)};return ${name};})()`,env);}
function env(){const state=Object.assign(newFlow(),{hauni:true,areaFirst:true});selectDesignZone(state,kitchen);const shown=[],calls=[];return {st:{flow:state,writing:false},closed:false,ctx:{pid:'p',api:async(path,opts)=>{calls.push({path,body:JSON.parse(opts.body)});return {ok:true,scene_state:{marker:'preview'},zone_id:'k',fingerprint:'FP',installation_status:'check'};},saved:r=>calls.push({saved:r}),applied:()=>calls.push({undo:true}),toast(){}},render(){},flowOff(){},designRegionToken,guidedKitchen,showPreview:s=>shown.push(s),shown,calls,close(){}};}
test('영역 미리보기는 선택 ID·마감만 보내고 확인 전 원본 저장을 부르지 않는다',async()=>{
 const e=env();e.st.flow.selected_finishes={wall:{id:'W',tone:'#FFFFFF'}};e.areaRequest=actual('areaRequest',e);
 await actual('previewArea',e)('finishes');
 assert.equal(e.st.hdTab,'preview');assert.equal(e.calls.length,1);assert.equal(e.calls[0].body.zone_id,'k');assert.equal(e.calls[0].body.action,'finishes');assert.equal(e.st.flow.areaPreview.fingerprint,'FP');assert.equal(e.shown.length,1);
});
test('미리보기 도중 영역이 바뀌면 응답 장면을 표시하지 않는다',async()=>{
 const e=env();let resolve;e.ctx.api=()=>new Promise(r=>{resolve=r;});e.areaRequest=actual('areaRequest',e);
 const pending=actual('previewArea',e)('finishes');selectDesignZone(e.st.flow,living);
 resolve({ok:true,fingerprint:'old',scene_state:{marker:'old kitchen'}});await pending;
 assert.equal(e.shown.length,0);assert.equal(e.st.flow.areaPreview,null);assert.equal(e.st.flow.zone.zone_id,'l');
});
test('적용은 미리보기 지문을 보내며 미리보기 없는 호출은 저장하지 않는다',async()=>{
 const e=env(),apply=actual('applyArea',e);await apply();assert.equal(e.calls.length,0);
 e.st.flow.areaRequest={zone_id:'k',action:'finishes'};e.st.flow.areaPreview={fingerprint:'FP'};
 await apply();assert.equal(e.calls[0].body.expected_fingerprint,'FP');assert.ok(e.calls.some(c=>c.undo));assert.ok(e.calls.some(c=>c.saved));
});
test('서버가 바뀐 조건으로 적용을 거절하면 저장 완료·되돌리기 기록을 만들지 않는다',async()=>{
 const e=env();let restored=0;e.flowOff=()=>restored++;e.st.flow.areaRequest={zone_id:'k',action:'finishes'};e.st.flow.areaPreview={fingerprint:'FP'};e.ctx.api=async()=>({ok:false,issues:[{label:'영역이 바뀌었어요'}]});
 await actual('applyArea',e)();assert.equal(e.calls.length,0);assert.equal(restored,1);assert.match(e.st.flow.areaError,/영역/);
});
test('설계 적용을 저장 중이면 늦은 채팅 patch가 영역·초안을 바꾸지 않는다',()=>{
 const e=env();e.st.writing=true;e.flowOff=()=>{throw Error('저장 중 초안 변경이 실행됨');};
 const a=source.indexOf('    applyPatch: (patch, sentRev, sentRegion) => {'),b=source.indexOf('    planningRequest:',a);
 const fn=vm.runInNewContext(`({${source.slice(a,b)}}).applyPatch`,e);
 const r=fn({zone_id:'l'},0,designRegionToken(e.st.flow));assert.ok(r.kept.includes('saving'));assert.equal(e.st.flow.zone.zone_id,'k');
});
test('the 3D room reflects preview floor materials and restores them on cancel',()=>{
 const code=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8');
 const start=code.indexOf('  const setRunScene = ');
 const end=code.indexOf('\n  };',start)+5;
 assert.ok(start>=0&&end>start);
 const base={placements:[],room_floors:{},room_finishes:{}};
 const room={placements:[],room_floors:{k:{id:'stone',tone:'#E0DFD0'}},room_finishes:{}};
 const updates=[];
 const project={scene_state:base};
 const env={project,pid:'project',viewer:{setFinishes:f=>updates.push(f),load:()=>{}},
   finishSet:()=>project.scene_state.room_floors,apiUrl:path=>path};
 const set=vm.runInNewContext(`(()=>{${code.slice(start,end)};return setRunScene;})()`,env);
 set(room);
 assert.equal(project.scene_state,room);
 assert.deepEqual(updates,[room.room_floors]);
 set({...room,placements:[{sku:'FRIDGE'}]});
 assert.equal(updates.length,1);
 set(base);
 assert.equal(project.scene_state,base);
 assert.deepEqual(updates,[room.room_floors,{}]);
});
