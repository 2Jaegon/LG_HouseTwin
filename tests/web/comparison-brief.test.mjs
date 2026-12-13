import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import * as brief from '../../apps/web/js/comparisonbrief.js';
import {newFlow,setScope,setZone} from '../../apps/web/js/planflow.js';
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
  const html=inlineApplianceCardHtml({sku:'F',listed:true,sale_status:'ACTIVE',product_dims_mm:{w:900,h:1800,d:700}},state,{planning_context:{household:{minimum_people:4}},recommendations:[{sku:'F',label:'인원수 기반 추천',reasons:['4인 이상 기준 비교 · 공식 표기 용량 609 L · 스캔 면적·전원·급배수·방열·모델별 설치']} ]});
  assert.match(html,/4명 이상 가구 참고 추천/);assert.doesNotMatch(html,/공식 표기|609 L|스캔 면적/);assert.deepEqual(state.skus,['F','F']);
});

test('추천순은 서버가 계산한 SKU 순위가 관심·기존 배치 추천보다 우선하고 명시적 정렬은 유지된다',()=>{
  const a={family_id:'a',variants:[{sku:'A'}]},b={family_id:'b',variants:[{sku:'B'},{sku:'BB'}]},c={family_id:'c',variants:[{sku:'C'}]};
  assert.deepEqual(rankedFamilies([a,b,c],{recommendations:[{sku:'BB',rank:1},{sku:'C',rank:0}]}),[c,b,a]);
  assert.deepEqual(rankedFamilies([a,b],{recommendations:[{sku:'BB',rank:1}]},'price'),[a,b]);
});

test('기존 비교 영역·추천 상태를 보존하고 카탈로그 상단 진입은 하우니 카드로 교체한다',()=>{
  const src=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8');
  assert.match(src,/openComparisonBrief\(/);assert.match(src,/catalogDesignEntryHtml\(/);assert.match(src,/rankedFamilies\(/);
  assert.doesNotMatch(src,/comparisonSummaryHtml\(/); // 카탈로그 상단은 공통 하우니 카드로 대체
  assert.match(src,/comparison_zone_id/);assert.match(src,/comparisonRequest\(/);
  assert.match(src,/initialZone:/);assert.match(src,/markKitchenArea:/);
});

// 실제 DOM 이벤트 등록을 실행한다. SVG 좌표·끌기는 기존 kitchenarea.test에서 검증한다.
function fakeDocument(){
  const doc={activeElement:{focus(){doc.restored=true;}},restored:false,body:{append(box){doc.box=box;}}};
  doc.createElement=()=>({nodes:[],listeners:{},removed:false,setAttribute(){},remove(){this.removed=true;},addEventListener(k,fn){this.listeners[k]=fn;},
    set innerHTML(html){this.html=html;this.nodes=[...html.matchAll(/<(button|input)\b([^>]*)>/g)].map(([,tag,attrs])=>{
      const dataset=Object.fromEntries([...attrs.matchAll(/data-([\w-]+)(?:="([^"]*)")?/g)].map(([,key,value])=>[key.replace(/-([a-z])/g,(_,c)=>c.toUpperCase()),value||'']));
      return {tag,dataset,attrs,value:attrs.match(/\bvalue="([^"]*)"/)?.[1]||'',disabled:/\bdisabled\b/.test(attrs),listeners:{},addEventListener(k,fn){this.listeners[k]=fn;},focus(){doc.activeElement=this;},async click(){if(!this.disabled)return this.listeners.click?.({target:this});},input(value){this.value=value;this.listeners.input?.({target:this});}};
    });},
    querySelectorAll(selector){if(selector.startsWith('button:'))return this.nodes.filter(n=>!n.disabled);const match=selector.match(/^\[data-([\w-]+)\]$/);return match?this.nodes.filter(n=>Object.hasOwn(n.dataset,match[1].replace(/-([a-z])/g,(_,c)=>c.toUpperCase()))):[];},querySelector(selector){return this.querySelectorAll(selector)[0]||null;}});
  return doc;
}
const flush=()=>new Promise(resolve=>setImmediate(resolve));
test('입력한 정확 인원은 추천 응답 전에도 식사 자리 기본값에 반영하고 기존 모델 수량을 유지한다',()=>{
  const st=newFlow({people:'4인 이상',people_count:6,skus:['F','F']});
  assert.equal(st.dining_seats,6);assert.equal(st.dining_seats_source,'profile');assert.deepEqual(st.skus,['F','F']);
  const coarse=newFlow({people:'4인 이상'});assert.equal(coarse.dining_seats,4);assert.equal(coarse.dining_seats_source,'minimum');
  assert.equal(newFlow({people:'unknown',people_count:null}).dining_seats_source,'temporary');
});
test('저장 중 화면 정리는 창을 강제로 제거하고 늦은 성공·실패가 이전 화면을 다시 그리지 않는다',async()=>{
  for(const fail of [false,true]){
    const document=fakeDocument(),done=[],marks=[];let resolve,reject;
    const controller=brief.openComparisonBrief({profile,zones,room,document,markKitchenArea:p=>marks.push(p),save:()=>new Promise((a,b)=>{resolve=a;reject=b;}),onDone:r=>done.push(r)});
    const q=s=>document.box.querySelector(s);
    await q('[data-comparison-next]').click();await q('[data-comparison-next]').click();
    const saving=q('[data-ka-ok]').click();await flush();
    controller.close();assert.equal(document.box.removed,false,'사용자 취소는 저장 중 차단');
    assert.equal(typeof controller.dispose,'function');controller.dispose();
    const html=document.box.html;assert.equal(document.box.removed,true);assert.equal(marks.at(-1),null);
    if(fail)reject(Error('늦은 오류'));else resolve({ok:true});
    await saving;assert.equal(document.box.html,html);assert.deepEqual(done,[]);
  }
  const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8');
  assert.match(source,/cleanup\.push\([^\n]*comparisonDialog\?\.dispose\(\)/);
});
test('실제 세 단계 클릭 핸들러는 저장 전까지 가전·영역을 보존하고 확정 뒤 같은 페이지로 닫는다',async()=>{
  const document=fakeDocument(),marks=[],writes=[],done=[];let release;
  const controller=brief.openComparisonBrief({profile:{},zones,room,document,markKitchenArea:p=>marks.push(p),save:p=>{writes.push(p);return new Promise(resolve=>release=resolve);},onDone:r=>done.push(r)});
  const q=s=>document.box.querySelector(s);
  await q('[data-comparison-next]').click();assert.match(document.box.html,/가구원 수를 입력/);assert.equal(controller.state.step,0);
  q('[data-comparison-people]').input('5.5');await q('[data-comparison-next]').click();assert.equal(controller.state.step,0);
  q('[data-comparison-people]').input('6');await q('[data-comparison-next]').click();assert.equal(controller.state.step,1);
  await q('[data-comparison-next]').click();assert.match(document.box.html,/공간을 골라/);
  await document.box.querySelectorAll('[data-comparison-space]').find(n=>n.dataset.comparisonSpace==='living').click();
  await q('[data-comparison-next]').click();await q('[data-comparison-zone]').click();
  assert.equal(writes.length,0);assert.deepEqual(marks.at(-1),zones[2].polygon_m);
  const task=q('[data-ka-ok]').click();await flush();assert.equal(writes.length,1);assert.equal(writes[0].people_count,6);assert.equal(writes[0].zone_id,'l');
  document.box.listeners.keydown({key:'Escape',preventDefault(){}});assert.equal(document.box.removed,false);
  release({ok:true});await task;assert.equal(document.box.removed,true);assert.deepEqual(done,[{ok:true}]);assert.equal(marks.at(-1),null);assert.equal(document.restored,true);
});

test('영역 새로 그리기·뒤로가기·취소는 저장하지 않고 저장 실패는 같은 초안을 재시도한다',async()=>{
  const document=fakeDocument();let saves=0,closed=0;const draft=brief.openComparisonBrief({profile,zones,room,document,onClose:()=>closed++,save:async()=>{saves++;throw Error('연결 오류');}});
  const q=s=>document.box.querySelector(s);
  await q('[data-comparison-next]').click();await q('[data-comparison-next]').click();
  await q('[data-comparison-new]').click();assert.equal(draft.state.zone_id,null);
  await q('[data-comparison-prev]').click();await q('[data-comparison-prev]').click();assert.equal(draft.state.step,0);
  await q('[data-comparison-next]').click();await q('[data-comparison-next]').click();
  await q('[data-ka-ok]').click();assert.equal(saves,1);assert.match(document.box.html,/연결 오류/);assert.equal(document.box.removed,false);
  await q('[data-ka-ok]').click();assert.equal(saves,2);
  document.box.listeners.keydown({key:'Escape',preventDefault(){}});assert.equal(closed,1);assert.equal(document.box.removed,true);assert.equal(profile.comparison_zone_id,'b');
});

test('선택한 영역 추천 request는 주방/일반 공간을 구분하고 다른 영역을 합치지 않는다',()=>{
  assert.deepEqual(brief.comparisonRequest(profile,zones),{scope:'kitchen',zone_id:'b'});
  assert.deepEqual(brief.comparisonRequest({comparison_space:'living',comparison_zone_id:'l'},zones),{scope:'space',space:'living',zone_id:'l'});
  assert.deepEqual(brief.comparisonRequest({comparison_space:'living',comparison_zone_id:'a'},zones),{before_area:true});
  const d=brief.createComparisonDraft({profile:{},zones,room});assert.equal(d.setSpace('nope'),false);assert.equal(d.next(),false);assert.throws(()=>brief.comparisonPayload(d.state));
  for(const value of ['','0','13','-1','abc'])assert.equal(d.setPeople(value),false);
});

test('실제 설계 생성 핸들러는 이미 선택한 주방 영역을 그대로 복제하고 시작 벽을 요구하지 않는다',()=>{
  const source=fs.readFileSync(new URL('../../apps/web/js/wallrun.js',import.meta.url),'utf8').replace(/\r\n/g,'\n');
  const start=source.indexOf('const newSelectedFlow = '),end=source.indexOf('\n  };',start);
  const create=vm.runInNewContext('('+source.slice(start+'const newSelectedFlow = '.length,end+4).trim().replace(/;$/,'')+')',{newFlow,setScope,setZone,ctx:{planned:()=>({skus:['F','F']}),initialZone:()=>zones[1]},externalAppliances:true,selectedSkus:['F','F']});
  const flow=create();assert.equal(flow.scope,'kitchen');assert.equal(flow.wall_id,null);assert.equal(flow.zone.zone_id,'b');assert.deepEqual([...flow.skus],['F','F']);
  flow.zone.polygon_m[0][0]=99;assert.equal(zones[1].polygon_m[0][0],4);
});

test('실제 저장 핸들러는 프로필 실패 시 영역을 복원하고 선택 모델을 전송하지 않는다',async()=>{
  const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8').replace(/\r\n/g,'\n');
  const start=source.indexOf('function openComparison(){'),end=source.indexOf('\n  function renderDesignEntry()',start);
  for(const existing of [true,false]){
    let options;const calls=[],scope={comparisonDialog:null,homeInfo:{profile},room,zones,studio:{querySelector:()=>({})},capturePanelState:()=>({}),restorePanelState(){},comparisonSummaryHtml:brief.comparisonSummaryHtml,PURPOSE:brief.COMPARISON_SPACES,viewer:{markKitchenArea(){}},openComparisonBrief:opts=>{options=opts;return {};},post:async(path,body)=>{calls.push(['POST',path,body]);return {zone_id:'new',...body};},put:async(path,body)=>{calls.push(['PUT',path,body]);throw Error('프로필 저장 실패');},api:async(path,opt)=>{calls.push([opt.method,path,opt.body&&JSON.parse(opt.body)]);return {...zones[0],polygon_m:[[0,0],[2,0],[2,2],[0,2]]};},pid:'p'};
    vm.runInNewContext('('+source.slice(start,end)+')',scope)();
    await assert.rejects(()=>options.save({people_count:6,people:'4인 이상',purpose:'kitchen',zone_id:existing?'a':null,polygon_m:[[0,0],[2,0],[2,2],[0,2]]}),/프로필 저장 실패/);
    const update=calls.find(c=>c[0]==='PUT')[2];assert.deepEqual(Object.keys(update).sort(),['comparison_space','comparison_zone_id','people','people_count']);
    assert.equal(calls.at(-1)[0],existing?'PATCH':'DELETE');if(existing)assert.deepEqual(calls.at(-1)[2].polygon_m,zones[0].polygon_m);
  }
});

test("방·세탁실 영역도 침실·다용도실 비교 공간으로 고를 수 있다", async () => {
  const { comparisonZone, comparisonRequest } = await import("../../apps/web/js/comparisonbrief.js");
  const z = { zone_id: "z9", purpose: "room", polygon_m: [[0, 0], [3, 0], [3, 3]] };
  assert.equal(comparisonZone({ comparison_zone_id: "z9", comparison_space: "bedroom" }, [z]), z);
  assert.deepEqual(comparisonRequest({ comparison_zone_id: "z9", comparison_space: "bedroom" }, [z]), { scope: "space", space: "bedroom", zone_id: "z9" });
});
