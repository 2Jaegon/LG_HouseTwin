import test from 'node:test';
import assert from 'node:assert/strict';
import * as flow from '../../apps/web/js/planflow.js';
import * as area from '../../apps/web/js/kitchenarea.js';
import { requestPlans } from '../../apps/web/js/planclient.js';
import { normalizeSite, siteAnswer, siteHtml } from '../../apps/web/js/kitchensite.js';

const room = { walls: [{ wall_id: 'w1', start: [0, 0], end: [6, 0] }, { wall_id: 'w2', start: [6, 0], end: [6, 5] }], floor: [[0,0],[6,0],[6,5],[0,5]] };
const zones = [
  { zone_id: 'one', name: '작은 주방', purpose: 'kitchen', polygon_m: [[0,0],[2,0],[2,2],[0,2]] },
  { zone_id: 'two', name: '안쪽 주방', purpose: 'kitchen', polygon_m: [[2,0],[6,0],[6,4],[4,4],[4,2],[2,2]] },
];
const h = { room: () => room, nameOf: s => s, wallNo: () => 1, products: () => [{sku:'F', name:'냉장고'}], product: () => null };
const card = (id, status = 'pass', over = {}) => ({ id, layout_ko: id, walls: [], apps: {fridges:[{sku:'F'}]}, unplaced:[], notes:[], checks:[], replaces:[], assessment:{installation:{status,checks:[]}}, ...over });
const response = (candidates = []) => ({ scope:'kitchen', candidates, partial:[], excluded:[], not_placed:[], walls_allowed:['w1'], items:[] });

test('설계 시작은 범위 선택이며 전체 주방에는 시작 벽을 강제하지 않는다', () => {
  const fs = flow.newFlow();
  assert.match(flow.flowHtml(fs, h), /data-pf-scope/);
  assert.doesNotMatch(flow.flowHtml(fs, h), /data-pf-add|data-pf-run/);
  flow.setScope(fs, 'kitchen'); fs.zones = zones; fs.zone = null;
  const html = flow.flowHtml(fs, h);
  assert.match(html, /data-pf-zone="one"/);
  assert.match(html, /data-pf-zone="two"/);
  assert.doesNotMatch(html, /주방을 시작할 벽|벽 고르기|data-pf-add/);
  assert.equal(flow.setWall(fs, 'w1'), false);
});

test('두 영역 중 선택한 한 영역과 오목 다각형을 그대로 유지한다', () => {
  assert.equal(typeof flow.setZone, 'function');
  const fs = flow.newFlow(); flow.setScope(fs, 'kitchen'); fs.zones = zones;
  flow.setZone(fs, zones[1]);
  assert.deepEqual(fs.zone.polygon_m, zones[1].polygon_m);
  assert.equal(fs.wall_id, null);
  assert.equal(flow.planRequest(fs).zone_id, 'two');
  assert.equal('wall_id' in flow.planRequest(fs), false);
  const html = flow.flowHtml(fs, h);
  assert.match(html, /4,000 × 4,000 mm/);
  assert.ok(html.indexOf('data-pf-zone') < html.indexOf('data-pf-add'));
});

test('오목 영역 편집 저장은 경계를 사각형으로 넓히지 않으며 직접 꼭짓점을 편집한다', () => {
  const ed = area.openEdit(room, zones, null, 'two');
  assert.equal(ed.zone_id, 'two');
  assert.equal(typeof area.editPolygon, 'function');
  assert.deepEqual(area.editPolygon(ed), zones[1].polygon_m);
  const html = area.editorHtml(ed, room);
  assert.match(html, /data-ka-vertex="4"/);
  assert.doesNotMatch(html, /data-ka-corner/);
});

test('동일 모델을 두 대 선택하고 한 대만 빼며 요청과 상태가 수량을 보존한다', () => {
  const fs = flow.newFlow(); flow.addSku(fs, 'F'); flow.addSku(fs, 'F');
  assert.deepEqual(fs.skus, ['F','F']);
  assert.deepEqual(flow.productStatus(fs.skus, [{sku:'F'}]).map(x=>x.state), ['loading','none']);
  flow.dropSku(fs, 'F'); assert.deepEqual(fs.skus, ['F']);
});

test('벽 한 면은 벽과 사용 구간을 먼저 선택하고 범위 밖 가전 이동을 요청하지 않는다', () => {
  assert.equal(typeof flow.setWallRange, 'function');
  const fs = flow.newFlow(); flow.setScope(fs, 'wall'); flow.setWall(fs, 'w1');
  assert.equal(flow.planReady(fs), false);
  flow.setWallRange(fs, [200, 4800]); flow.addSku(fs, 'F');
  assert.deepEqual(flow.planRequest(fs), {scope:'wall',wall_id:'w1',wall_range_mm:[200,4800],skus:['F'],display_tall:'prefer',hood_style:'hidden'});
  const req = flow.planRequest(fs); flow.setWallRange(fs, [200,4500]);
  assert.equal(flow.samePlanRequest(fs, req), false);
  assert.equal(flow.setWallRange(fs, [4500,200]), false);
});

test('영역·설비 답·아일랜드 기능 변경은 배치안과 기존 미리보기를 무효화한다', () => {
  assert.equal(typeof flow.setSite, 'function');
  const fs = flow.newFlow({skus:['F']}); flow.setScope(fs,'kitchen'); flow.setZone(fs,zones[1]);
  const req = flow.planRequest(fs); fs.plans = response([card('old')]); fs.previewId = 'old';
  const seq = fs.requestSeq;
  flow.setSite(fs, {site_checks:{hood_support:{state:'unknown',origin:'reported'}}});
  assert.equal(fs.plans,null); assert.equal(fs.previewId,null); assert.ok(fs.requestSeq > seq);
  assert.equal(flow.samePlanRequest(fs,req),false);
  flow.setIsland(fs, ['storage','sink'], 2);
  assert.deepEqual(flow.planRequest(fs).island_functions,['storage','sink']);
  assert.equal(flow.planRequest(fs).island_seating,2);
});

test('설치불가·부분안은 전체 적용하지 않고 확인 필요·공사 검토를 구분한다', () => {
  const fs = flow.newFlow({skus:['F']}); flow.setScope(fs,'wall'); flow.setWall(fs,'w1'); flow.setWallRange(fs,[0,6000]);
  fs.plans = {...response([card('blocked','blocked'),card('check','check',{assessment:{installation:{status:'check',checks:[{label:'후드 모델 확인'}]},construction_review:['배기 공사 검토']}})]), scope:'wall',partial:[card('partial','pass',{unplaced:[{sku:'F',why:'500 mm 부족'}]})]};
  fs.previewId = 'blocked';
  let html = flow.flowHtml(fs,h);
  assert.doesNotMatch(html, /data-pf-card="blocked"|data-pf-apply="blocked"/);
  assert.match(html,/설치불가/); assert.match(html,/확인 필요/); assert.match(html,/공사 검토/);
  fs.previewId = 'partial'; html = flow.flowHtml(fs,h);
  assert.doesNotMatch(html,/data-pf-apply="partial"/);
  assert.equal(flow.findPlan(fs,'partial').can_apply,false);
});

test('서버 추천 순서를 유지하고 설치→동선→미관 비교 순서를 표시한다', () => {
  const fs=flow.newFlow({skus:['F']}); flow.setScope(fs,'wall'); flow.setWall(fs,'w1'); flow.setWallRange(fs,[0,6000]);
  fs.plans={...response([card('먼저','pass'),card('나중','check')]),scope:'wall'};
  const html=flow.flowHtml(fs,h);
  assert.ok(html.indexOf('먼저')<html.indexOf('나중'));
  assert.match(html,/설치.*동선.*미관/);
});

test('후보별 서버 동선·미관 수치와 경로 문제 및 설치 이유를 함께 보여 준다',()=>{
  const fs=flow.newFlow({skus:['F']});flow.setScope(fs,'wall');flow.setWall(fs,'w1');flow.setWallRange(fs,[0,6000]);
  fs.plans={...response([card('수납보다 연결 우선','check',{assessment:{
    installation:{status:'check',checks:[{label:'아일랜드 후드',reason:'모델별 높이 범위 확인 필요'}]},
    movement:{entrance_status:'check',unreachable:1,narrow_count:2,length_m:12.35,
      entry_routes:[{label:'fridge',reachable:false,length_m:null,min_width_m:null,path:[]}],
      work_routes:[{label:'sink → prep',reachable:true,length_m:2.4,min_width_m:.86,path:[[0,0],[0,1],[1,1]]}],
      checks:['실제 출입구 위치 확인 필요',{label:'사용 공간',reason:'문 열림 확인 필요'}]},
    aesthetics:{score:81,front_alignment:true,height_alignment:false,materials_known:false,checks:['후드 덕트 마감 확인']}
  }}),card('미관 점수 높은 다음 안','pass',{assessment:{installation:{status:'pass',checks:[]},aesthetics:{score:99,front_alignment:true,height_alignment:true,materials_known:true,checks:[]}}})]),scope:'wall'};
  const html=flow.flowHtml(fs,h);
  for(const text of ['아일랜드 후드','모델별 높이 범위 확인 필요','출입구 확인 필요','연결되지 않은 경로 1개','좁은 경로 2개','12.35 m','냉장고','연결되지 않음','싱크 → 손질대','2.4 m','860 mm','문 열림 확인 필요','미관 점수 81','장 앞선: 정렬됨','장 높이: 어긋남','재질·마감 확인 필요','후드 덕트 마감 확인']) assert.ok(html.includes(text),text);
  assert.ok(html.indexOf('수납보다 연결 우선')<html.indexOf('미관 점수 높은 다음 안'),'서버 후보 순서를 바꾸지 않는다');
});

test('알 수 없는 경로 수치와 미관 값은 0점·적합으로 표시하지 않고 문자열을 이스케이프한다',()=>{
  const fs=flow.newFlow({skus:['F']});flow.setScope(fs,'wall');flow.setWall(fs,'w1');flow.setWallRange(fs,[0,6000]);
  fs.plans={...response([card('모름','check',{assessment:{installation:{status:'check',checks:[{reason:'<후드 미상>'}]},movement:{entrance_status:'known',entry_routes:[{label:'<입구>',reachable:true,length_m:null,min_width_m:null}],work_routes:[],checks:[]},aesthetics:{score:null,front_alignment:null,height_alignment:null,materials_known:null,checks:[{message:'<마감 미상>'}]}}})]),scope:'wall'};
  const html=flow.flowHtml(fs,h);
  assert.match(html,/출입구 위치 확인/);assert.match(html,/거리 확인 필요/);assert.match(html,/통로 폭 확인 필요/);
  assert.match(html,/미관 점수 확인 필요/);assert.match(html,/장 앞선: 미확인/);assert.match(html,/장 높이: 미확인/);
  assert.match(html,/&lt;후드 미상&gt;/);assert.match(html,/&lt;입구&gt;/);assert.match(html,/&lt;마감 미상&gt;/);
  assert.doesNotMatch(html,/미관 점수 0|앞선 정렬 0|높이 정렬 0|<입구>|<후드 미상>/);
});

test('설치 조건 40개는 상태 배지와 접힌 상세로 비교하고 모든 조건을 펼쳐 볼 수 있다',()=>{
  const fs=flow.newFlow({skus:['F']});flow.setScope(fs,'wall');flow.setWall(fs,'w1');flow.setWallRange(fs,[0,6000]);
  const checks=Array.from({length:40},(_,i)=>({label:`설치 조건 ${i+1}`,status:i<25?'pass':'check',reason:`상세 근거 ${i+1}`}));
  fs.plans={...response([card('확인할 안','check',{assessment:{installation:{status:'check',checks}}}),card('통과한 안','pass',{assessment:{installation:{status:'pass',checks:checks.map(c=>({...c,status:'pass'}))}}})]),scope:'wall'};
  const html=flow.flowHtml(fs,h),articles=[...html.matchAll(/<article\b[^>]*>([\s\S]*?)<\/article>/g)].map(m=>m[1]);
  assert.equal(articles.length,2);
  for(const [i,content] of articles.entries()){
    const detail=content.match(/<details\b([^>]*)><summary>설치 판정 상세 \(확인 필요 (\d+)개\)<\/summary>([\s\S]*?)<\/details>/);
    assert.ok(detail,'설치 판정 상세가 접을 수 있어야 한다');assert.doesNotMatch(detail[1],/\bopen\b/);
    assert.equal(Number(detail[2]),i===0?15:0);
    for(let n=1;n<=40;n++)assert.ok(detail[3].includes(`상세 근거 ${n}`),`상세 근거 ${n} 보존`);
    const always=content.replace(/<details\b[^>]*>[\s\S]*?<\/details>/g,'');
    assert.doesNotMatch(always,/상세 근거/);assert.match(always,i===0?/확인 필요/:/설치 조건 통과/);
  }
});

test('설치불가는 막힌 핵심 이유를 항상 표시하고 나머지 확인 조건은 접어 둔다',()=>{
  const fs=flow.newFlow({skus:['F']});flow.setScope(fs,'wall');flow.setWall(fs,'w1');flow.setWallRange(fs,[0,6000]);
  fs.plans={...response([card('후드 설치불가','blocked',{assessment:{installation:{status:'blocked',blocked_reasons:['천장 지지 구조 불가'],checks:[{label:'천장',status:'blocked',reason:'천장 지지 구조 불가'},{label:'배기',status:'check',reason:'배기 경로 확인 필요'}]}}})]),scope:'wall'};
  const html=flow.flowHtml(fs,h),content=html.match(/<article\b[^>]*>([\s\S]*?)<\/article>/)[1];
  const always=content.replace(/<details\b[^>]*>[\s\S]*?<\/details>/g,'');
  assert.match(always,/설치불가/);assert.match(always,/천장 지지 구조 불가/);assert.doesNotMatch(always,/배기 경로 확인 필요/);
  assert.match(content,/<details[^>]*><summary>설치 판정 상세 \(확인 필요 1개\)<\/summary>[\s\S]*배기 경로 확인 필요/);
  assert.doesNotMatch(content,/data-pf-card|data-pf-apply/);
});

test('명시 영역·벽 구간은 구형 서버 대체계산에서 조용히 무시하지 않는다', async () => {
  for(const req of [{scope:'kitchen',zone_id:'two',skus:['F','F']},{scope:'wall',wall_id:'w1',wall_range_mm:[500,2500],skus:['F']}]) {
    const calls=[];
    const r=await requestPlans(async (url)=>{calls.push(url);throw Object.assign(Error('old'),{status:405});},'p',req);
    assert.equal(calls.length,1);
    assert.equal(r.candidates.length,0);
    assert.deepEqual(r.adjustments[0].requested_skus,req.skus);
    assert.ok(r.walls_allowed.every(Boolean));
  }
});

test('전체 주방 적용은 null 벽의 수동편집기를 열지 않고 실제 저장 후 완료한다', async () => {
  globalThis.document={getElementById:()=>null,dispatchEvent(){}}; globalThis.window={};
  const {openRunEditor}=await import('../../apps/web/js/wallrun.js');
  const mount=new FlowMount(), calls=[], saves=[], confirmed=[];
  const c=card('good','pass',{spec:{zone_id:'two',requested_skus:['F']}});
  const scene={placements:[{sku:'F',placement_id:'p1'}]};
  const ctx={pid:'p',room,presets:{presets:[],sources:{}},kinds:{},finishes:{panel:[]},placed:()=>[],runs:()=>[],doors:()=>[],planned:()=>({skus:['F']}),category:()=> 'refrigerator',planProducts:()=>[{sku:'F',name:'냉장고'}],nameOf:s=>s,wallPick(){},restore(){},preview(){},toast(){},saved:r=>saves.push(r),confirmed:r=>confirmed.push(r),api:async(path,opts)=>{
    calls.push({path,body:opts?.body&&JSON.parse(opts.body)});
    if(path.endsWith('/zones'))return zones;
    if(path.endsWith('/context'))return {site_checks:{},hood_mount:'unknown'};
    if(path.endsWith('/plans'))return response(opts&&JSON.parse(opts.body).skus.length?[c]:[]);
    if(path.endsWith('/preview'))return {ok:true,scene_state:scene};
    if(path.endsWith('/apply'))return {ok:true,scene_state:scene};
    throw Error('unexpected '+path);
  }};
  const editor=openRunEditor(mount,ctx);
  await mount.fire('[data-pf-scope="kitchen"]'); await tick();
  await mount.fire('[data-pf-zone="two"]'); await tick();
  await mount.fire('[data-pf-run]'); await tick();
  await mount.fire('[data-pf-card="good"]'); await tick();
  await mount.fire('[data-pf-apply="good"]'); await tick();
  assert.equal(saves.length,1); assert.equal(confirmed.length,1);
  assert.equal(calls.some(c=>c.body?.wall_id===null),false);
  assert.equal(calls.find(c=>c.path.endsWith('/plans')&&c.body.skus.length)?.body.zone_id,'two');
  editor.cancel();
});

test('설비 답은 미상·출처를 보존하고 사용자 변경은 보고값이며 공식 증거로 바뀌지 않는다', () => {
  const s=normalizeSite({wall_options:['extra'],hood_mount:'invalid',hood_model:'<후드>',hood_height_mm:700,hood_height_origin:'scan',site_checks:{hood_support:{state:'ok',origin:'measured',source:'실측'},sink_drain:{state:'bad',origin:'scan'},hood_power:{state:'invalid',origin:'invalid'}}});
  assert.equal(s.wall_options,undefined); assert.equal(s.hood_mount,'unknown');
  assert.deepEqual(s.site_checks.hood_support,{state:'ok',origin:'measured',source:'실측'});
  assert.equal(s.site_checks.sink_drain.state,'bad');assert.equal(s.site_checks.hood_power.state,'unknown');
  const changed=siteAnswer(s,'hood_support','unknown');
  assert.deepEqual(changed.site_checks.hood_support,{state:'unknown',origin:'reported'});
  assert.equal(siteAnswer(s,'not-a-condition','ok'),s);assert.equal(siteAnswer(s,'hood_support','yes'),s);
  const html=siteHtml({site:s,siteDirty:true,siteSaving:true,siteError:'저장 실패'});
  assert.match(html,/&lt;후드&gt;/);assert.match(html,/실측·확인 정보/);assert.match(html,/스캔에서 얻은 정보/);
  assert.match(html,/저장 실패/);assert.match(html,/인덕션 유리 윗면~후드 밑면 높이/);
  assert.match(siteHtml({site:undefined,siteError:'연결 실패'}),/data-pf-site-retry/);
});

test('선택 두 대 중 한 대만 있는 후보는 unplaced 표시를 빠뜨려도 적용하지 않는다',()=>{
  const fs=flow.newFlow({skus:['F','F']});flow.setScope(fs,'wall');flow.setWall(fs,'w1');flow.setWallRange(fs,[0,6000]);
  fs.plans={...response([card('missing')]),scope:'wall'};fs.previewId='missing';
  assert.equal(flow.findPlan(fs,'missing').can_apply,false);
  assert.doesNotMatch(flow.flowHtml(fs,h),/data-pf-apply/);
});

test('닫은 뒤 도착한 영역 응답은 편집기를 다시 열지 않는다', async()=>{
  const {mount,editor,ready}=await setupPlanner({zonesPending:true});
  await mount.fire('[data-pf-scope="kitchen"]');
  editor.cancel(); ready.zones(zones); await tick();
  assert.equal(mount.hidden,true); assert.equal(mount.innerHTML,'');
});

test('배치안 흐름의 닫기 버튼도 실제 편집기를 닫는다',async()=>{
  const {mount}=await setupPlanner();
  await mount.fire('#reCancel'); assert.equal(mount.hidden,true);
});

test('이전 미리보기 응답은 새 영역 선택 뒤 무시하고 stale 적용은 저장하지 않는다',async()=>{
  const {mount,requests,saves,previews,ready}=await setupPlanner({previewPending:true,applyStale:true});
  await mount.fire('[data-pf-scope="kitchen"]');await tick();
  await mount.fire('[data-pf-zone="two"]');await tick();
  await mount.fire('[data-pf-run]');await tick();
  const pending=mount.fire('[data-pf-card="good"]');
  await mount.fire('[data-pf-zone="one"]');await tick();
  ready.preview({ok:true,scene_state:{placements:[{sku:'F'}]}});await pending;await tick();
  assert.equal(previews.length,0);assert.doesNotMatch(mount.innerHTML,/data-pf-apply/);
  await mount.fire('[data-pf-run]');await tick();
  const next=mount.fire('[data-pf-card="good"]');ready.preview({ok:true,scene_state:{placements:[{sku:'F'}]}});await next;await tick();
  await mount.fire('[data-pf-apply="good"]');await tick();
  assert.equal(saves.length,0);assert.match(mount.innerHTML,/최신 조건/);assert.doesNotMatch(mount.innerHTML,/data-pf-apply/);
  assert.equal(requests.filter(r=>r.path.endsWith('/apply')).length,1);
});

test('천장 정면도는 공통 부재의 분리된 통풍 공간을 통판으로 덮지 않는다',async()=>{
  const view=await import('../../apps/web/js/wallrun.js');
  assert.equal(typeof view.ceilingFinishSvg,'function');
  const mod={s0:100,s1:900,y0:0,top_fill_mm:300,ceiling_finish:{ceiling:{confirmed:true},parts:[{box:[-400,2200,-300,-250,2500,300]},{box:[250,2200,-300,400,2500,300]}]}};
  const svg=view.ceilingFinishSvg(mod,'#eee',2400,2500);
  assert.equal((svg.match(/class="el-fill"/g)||[]).length,2);
  assert.match(svg,/x="100" y="-2500" width="150" height="300"/);
  assert.match(svg,/x="750" y="-2500" width="150" height="300"/);
  assert.doesNotMatch(svg,/width="800"/);
  assert.equal(view.ceilingFinishSvg({...mod,ceiling_finish:{parts:[]}},'#eee',2400,2500),'');
});

async function setupPlanner({zonesPending=false,previewPending=false,applyStale=false,modelPending=false,candidates=1,recommendationsPending=false}={}) {
  globalThis.document={getElementById:()=>null,dispatchEvent(){}};globalThis.window={};
  const {openRunEditor}=await import('../../apps/web/js/wallrun.js');
  const mount=new FlowMount(),requests=[],saves=[],previews=[],ready={},marks=[];
  const c=card('good','pass',{spec:{zone_id:'two',requested_skus:['F'],conditions_revision:'server-hash'}});
  const scene={placements:[{sku:'F',placement_id:'p1'}]};
  const ctx={pid:'p',room,presets:{presets:[],sources:{}},kinds:{},finishes:{panel:[]},placed:()=>[],runs:()=>[],doors:()=>[],planned:()=>({skus:['F']}),category:()=> 'refrigerator',planProducts:()=>[{sku:'F',name:'냉장고'}],nameOf:s=>s,wallPick(){},restore(){},preview:r=>previews.push(r),toast(){},saved:r=>saves.push(r),confirmed(){},api:async(path,opts)=>{
    const body=opts?.body&&JSON.parse(opts.body);requests.push({path,body});
    if(path.endsWith('/zones'))return zonesPending?new Promise(resolve=>{ready.zones=resolve;}):zones;
    if(path.endsWith('/context'))return {site_checks:{},hood_mount:'unknown',wall_options:[{wall_id:'w1',length_mm:6000,ranges_mm:[[0,6000]]}]};
    if(path.endsWith('/recommendations'))return recommendationsPending?new Promise(resolve=>{ready.recommendations=resolve;}):{planning_context:{},recommendations:[],revision:'recommendation-version'};
    if(path.endsWith('/plans'))return response(body.skus.length?[c,...(candidates>1?[{...c,id:'next'}]:[])]:[]);
    if(path.endsWith('/preview'))return previewPending?new Promise(resolve=>{ready.preview=resolve;}):{ok:true,scene_state:scene};
    if(path.endsWith('/apply'))return applyStale?{ok:false,issues:[{code:'planning_stale',label:'최신 조건으로 다시 만들어 주세요'}]}:{ok:true,scene_state:scene};
    throw Error('unexpected '+path);
  }};
  ctx.markKitchenArea=poly=>marks.push(poly ? structuredClone(poly) : null);
  if(modelPending)ctx.modelShown=()=>new Promise(resolve=>{ready.model=resolve;});
  const editor=openRunEditor(mount,ctx);return {mount,editor,requests,saves,previews,ready,marks};
}

test('3D는 선택한 한 영역·편집 초안·취소 복귀·범위 전환·닫기를 따른다',async()=>{
  const {mount,editor,marks}=await setupPlanner();
  await mount.fire('[data-pf-scope="kitchen"]'); await tick();
  await mount.fire('[data-pf-zone="two"]'); await tick();
  assert.deepEqual(marks.at(-1),zones[1].polygon_m);
  await mount.fire('[data-ka-new]');
  assert.deepEqual(marks.at(-1),[[0,0],[6,0],[6,5],[0,5]]);
  await mount.fire('[data-pf-scope="wall"]');
  assert.equal(marks.at(-1),null);
  await mount.fire('[data-pf-scope="kitchen"]'); await tick();
  await mount.fire('[data-pf-zone="two"]'); await tick();
  editor.cancel(); assert.equal(marks.at(-1),null);
});

test('오른쪽 숫자 편집과 취소가 저장 요청 없이 왼쪽 3D에 즉시 반영된다',async()=>{
  const {mount,editor,marks,requests}=await setupPlanner();
  const controls=new Map();
  const input={dataset:{kaDim:'d'},value:'3000',addEventListener(t,fn){this[t]=fn;}};
  const svg={handlers:{},addEventListener(t,fn){this.handlers[t]=fn;},setPointerCapture(){},getScreenCTM(){return {inverse(){return {};}};}}; const g={innerHTML:''};
  const root={querySelector:s=>s==='[data-ka-svg]'?svg:s==='[data-ka-g]'?g:controls.get(s)||null,
    querySelectorAll:s=>s==='[data-ka-dim]'?[input]:[]};
  for(const s of ['[data-ka-cancel]','[data-ka-ok]'])controls.set(s,{addEventListener(t,fn){this[t]=fn;}});
  const original=mount.querySelector.bind(mount);
  mount.querySelector=s=>s==='.ka'&&mount.innerHTML.includes('class="ka"')?root:original(s);
  await mount.fire('[data-pf-scope="kitchen"]'); await tick();
  await mount.fire('[data-pf-zone="one"]'); await tick();
  await mount.fire('[data-ka-open]');
  input.input(); assert.deepEqual(marks.at(-1),[[0,0],[2,0],[2,3],[0,3]]);
  // 숫자에 커서가 남아 있어도 SVG 모서리를 끌면 숫자와 3D 모두 같은 치수여야 한다.
  const originalPoint=globalThis.DOMPoint;
  globalThis.DOMPoint=class {constructor(x,y){this.x=x;this.y=y;}matrixTransform(){return this;}};
  document.activeElement=input;
  try {
    svg.handlers.pointerdown({pointerId:1,clientX:2000,clientY:3000,preventDefault(){},target:{closest:s=>s==='[data-ka-corner]'?{dataset:{kaCorner:'se'}}:null}});
    svg.handlers.pointermove({pointerId:1,clientX:2000,clientY:3500});
    assert.deepEqual(marks.at(-1),[[0,0],[2,0],[2,3.5],[0,3.5]]);
    assert.equal(input.value,3500);
  } finally {globalThis.DOMPoint=originalPoint;document.activeElement=null;}
  controls.get('[data-ka-cancel]').click();
  assert.deepEqual(marks.at(-1),zones[0].polygon_m);
  assert.equal(requests.some(r=>r.body?.polygon_m),false);
  editor.cancel();
});

const generate = async mount => {
  await mount.fire('[data-pf-scope="kitchen"]'); await tick();
  await mount.fire('[data-pf-zone="two"]'); await tick();
  await mount.fire('[data-pf-run]'); await tick();
};
test('미리보기 응답·모델 로딩 갱신에도 사용자가 현재 보던 배치안 위치를 유지한다',async()=>{
  const {mount,editor,ready}=await setupPlanner({previewPending:true,modelPending:true,candidates:2});
  await generate(mount);
  mount.querySelector('.pfl').scrollTop=1650;
  const pending=mount.fire('[data-pf-card="good"]');
  mount.querySelector('.pfl').scrollTop=1700; // 응답을 기다리는 동안 계속 내린 위치
  const before=mount.querySelector('[data-pf-card="good"]').getBoundingClientRect().top;
  ready.preview({ok:true,scene_state:{placements:[{sku:'F'}]}}); await pending; await tick();
  assert.equal(mount.querySelector('[data-pf-card="good"]').getBoundingClientRect().top,before);
  assert.equal(mount.querySelector('.pfl').scrollTop,1880,'상태 안내가 위에 추가돼도 보고 있던 카드가 움직이지 않는다');
  mount.querySelector('.pfl').scrollTop=1940;
  ready.model('ok'); await tick();
  assert.equal(mount.querySelector('.pfl').scrollTop,1940,'늦은 모델 완료가 최신 스크롤 위치를 덮지 않는다');
  editor.cancel();
});

test('다음 배치안 선택과 미리보기 끄기도 목록을 맨 위로 되돌리지 않는다',async()=>{
  const {mount,editor}=await setupPlanner({candidates:2}); await generate(mount);
  mount.querySelector('.pfl').scrollTop=1700;
  await mount.fire('[data-pf-card="good"]'); await tick();
  mount.querySelector('.pfl').scrollTop=2420;
  const before=mount.querySelector('[data-pf-card="next"]').getBoundingClientRect().top;
  await mount.fire('[data-pf-card="next"]'); await tick();
  assert.equal(mount.querySelector('[data-pf-card="next"]').getBoundingClientRect().top,before);
  assert.ok(mount.querySelector('[data-pf-apply="next"]'));
  await mount.fire('[data-pf-off]');
  assert.equal(mount.querySelector('[data-pf-card="next"]').getBoundingClientRect().top,before);
  assert.equal(mount.querySelector('.pfl').scrollTop,2240,'위의 상태 안내를 없앤 만큼만 보정한다');
  editor.cancel();
});

test('미리보기 뒤에도 펼쳐 놓은 설치·동선 상세를 유지해 카드 높이가 갑자기 줄지 않는다',async()=>{
  const {mount,editor}=await setupPlanner(); await generate(mount);
  mount.querySelector('.pfl').scrollTop=1700;
  mount.querySelector('[data-pf-card="good"]').querySelectorAll('details')[1].open=true;
  await mount.fire('[data-pf-card="good"]'); await tick();
  assert.equal(mount.querySelector('[data-pf-card="good"]').querySelectorAll('details')[1].open,true);
  editor.cancel();
});

test('형태·식사·후드·유리장과 가전 수량 이벤트가 패널 위치를 보존한 채 실제 요청에 연결된다',async()=>{
  const {mount,editor,requests}=await setupPlanner();
  await mount.fire('[data-pf-scope="kitchen"]');await tick();await mount.fire('[data-pf-zone="two"]');await tick();
  mount.querySelector('.pfl').scrollTop=480;
  await mount.fire('[data-pf-dining-mode="island"]');assert.equal(mount.querySelector('.pfl').scrollTop,480);
  await mount.fire('[data-pf-dining-seats]','change','5');assert.equal(mount.querySelector('.pfl').scrollTop,480);
  await mount.fire('[data-pf-hood-style]','change','chimney');assert.equal(mount.querySelector('.pfl').scrollTop,480);
  const glass=mount.querySelector('[data-pf-display-tall]');glass.checked=false;await mount.fire('[data-pf-display-tall]','change');
  for(const shape of ['rectangle','l_return','dining_recess','peninsula']){mount.querySelector(`[data-pf-shape="${shape}"]`).checked=false;await mount.fire(`[data-pf-shape="${shape}"]`,'change');}
  await mount.fire('[data-pf-add="F"]');assert.equal(mount.querySelector('.pfl').scrollTop,480);
  await mount.fire('[data-pf-run]');await tick();
  const req=requests.filter(r=>r.path.endsWith('/plans')&&r.body.skus.length).at(-1).body;
  assert.deepEqual(req.skus,['F','F']);assert.equal(req.zone_id,'two');assert.equal(req.dining_mode,'island');assert.equal(req.dining_seats,5);assert.equal(req.island_seating,5);
  assert.deepEqual(req.island_shapes,['waterfall']);assert.equal(req.display_tall,'off');assert.equal(req.hood_style,'chimney');
  editor.cancel();
});

test('늦은 추천 응답·공간 재조회는 현재 스크롤과 사용자가 고른 대수를 덮어쓰지 않는다',async()=>{
  const {mount,editor,ready,requests}=await setupPlanner({recommendationsPending:true});
  await mount.fire('[data-pf-scope="kitchen"]');await tick();await mount.fire('[data-pf-zone="two"]');await tick();
  mount.querySelector('.pfl').scrollTop=520;await mount.fire('[data-pf-add="F"]');await mount.fire('[data-pf-dining-mode="island"]');
  ready.recommendations({planning_context:{household:{label:'4인 이상',minimum_people:4,confirmed_count:false}},recommendations:[{sku:'OTHER',rank:1,label:'다른 모델',reasons:['공간 검토']}],revision:'new'});await tick();
  assert.equal(mount.querySelector('.pfl').scrollTop,520);assert.deepEqual(editor.planningRequest().skus,['F','F']);assert.equal(editor.planningRequest().dining_seats,4);assert.equal(editor.planningRequest().island_seating,4);
  editor.refreshPlanningContext();await tick();assert.equal(mount.querySelector('.pfl').scrollTop,520);
  assert.equal(requests.filter(r=>r.path.endsWith('/recommendations')).length,2);editor.cancel();
});

const tick=()=>new Promise(resolve=>setTimeout(resolve,0));
class FlowMount {
  hidden=false;dataset={};classList={toggle(){}};elements=new Map();
  set innerHTML(v){this.html=v;this.elements.clear();this.pfl=v.includes('class="pfl"')?{scrollTop:0,getBoundingClientRect:()=>({top:100,bottom:700}),querySelectorAll:s=>this.tags(s)}:null;} get innerHTML(){return this.html;}
  querySelectorAll(selector){return this.tags(selector);}
  querySelector(selector){return selector==='.pfl'?this.pfl:this.tags(selector)[0]||null;}
  tags(selector){
    if(!selector.startsWith('[')&&!selector.startsWith('#'))return [];
    const attr=selector.startsWith('#')?'id':selector.slice(1,-1).split('=')[0];
    const wanted=selector.startsWith('#')?selector.slice(1):selector.match(/="([^"]+)"/)?.[1];
    return [...(this.html||'').matchAll(/<[^/!][^>]*>/g)].filter(m=>new RegExp('(?:^|\\s)'+attr+'(?:="([^"]*)")?(?=\\s|>)').test(m[0])).map(m=>{
      const value=m[0].match(new RegExp(attr+'="([^"]*)"'))?.[1];
      if(wanted!==undefined&&value!==wanted)return null;
      const key=m.index; if(!this.elements.has(key)){
        const dataset={}; for(const a of m[0].matchAll(/data-([\w-]+)="([^"]*)"/g))dataset[a[1].replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=a[2];
        const el={dataset,handlers:{},disabled:/\sdisabled(?=\s|>)/.test(m[0]),value:m[0].match(/value="([^"]*)"/)?.[1],addEventListener(type,fn){this.handlers[type]=fn;},closest(){return null;}};
        if(dataset.pfCard){
          const details=[{open:false},{open:false},{open:false}];
          el.querySelectorAll=s=>s==='details'?details:[];
          el.getBoundingClientRect=()=>{const i=this.tags('[data-pf-card]').indexOf(el),top=100+1600+i*600+(this.html.includes('class="pfl-st"')?180:0)-this.pfl.scrollTop;return {top,bottom:top+500};};
        }
        this.elements.set(key,el);
      }return this.elements.get(key);
    }).filter(Boolean);
  }
  async fire(selector,type='click',value){const el=this.querySelector(selector);assert.ok(el,selector);assert.equal(el.disabled,false,selector+' enabled');return el.handlers[type]?.({target:value===undefined?el:{value},preventDefault(){}});}
}
