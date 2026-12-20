import test from 'node:test';
import assert from 'node:assert/strict';
import * as draft from '../../apps/web/js/designdraft.js';
import {newFlow,flowHtml,setScope,setWall,setWallRange,invalidateFlow} from '../../apps/web/js/planflow.js';
import {loadRecommendations} from '../../apps/web/js/kitchenrecommendations.js';
import * as area from '../../apps/web/js/areadesign.js';
const kitchen={zone_id:'k',name:'주방',purpose:'kitchen',polygon_m:[[0,0],[5,0],[5,4],[0,4]]};
const living={zone_id:'l',name:'거실',purpose:'living',polygon_m:[[5,0],[10,0],[10,4],[5,4]]};
const beds=[1,2].map(i=>({zone_id:`b${i}`,name:'방',purpose:'bedroom',polygon_m:[[i*5,5],[i*5+4,5],[i*5+4,9],[i*5,9]]}));
const zones=[kitchen,living,...beds];
const fresh=()=>Object.assign(newFlow(),{hauni:true,areaFirst:true,zones,existing:{}});
const h={product:s=>({sku:s,name:s}),nameOf:s=>s,price:()=>null,room:()=>({walls:[]}),wallNo:()=>1,products:()=>[],existing:()=>({target:[],other:[],unverified:[]}),areaFinishes:()=>[]};

test('3D 미리보기와 평면도는 스캔 가구의 이동과 방향을 같은 후보에서 읽는다',()=>{
 const room={objects:[
   {object_id:'table',position:[1,.4,2],yaw_rad:0},
   {object_id:'chair',position:[2,.4,2],yaw_rad:Math.PI/2},
 ]};
 const preview=area.previewObjectPoses(room,{
   table:{center_xz:[3,2],yaw_rad:Math.PI/2},
   chair:{center_xz:[2,2],yaw_rad:Math.PI},
 },{});
 assert.deepEqual(preview.offsets,{table:[2,0,Math.PI/2],chair:[0,0,Math.PI/2]});
 assert.deepEqual(preview.room.objects.map(o=>[o.position,o.yaw_rad]),[
   [[3,.4,2],Math.PI/2],
   [[2,.4,2],Math.PI],
 ]);
 assert.equal(room.objects[0].yaw_rad,0);
 assert.equal(area.previewObjectPoses(room,{},{}).room,room);
});
test('첫 화면은 3D 영역 선택을 안내하고 왼쪽에는 영역 수정만 둔다',()=>{
 const html=flowHtml(fresh(),h);
 assert.match(html,/3D 화면에서 꾸밀 영역을 눌러 주세요/);assert.match(html,/data-hd-mark-area>영역 수정/);
 assert.doesNotMatch(html,/data-hd-zone=/);
 assert.doesNotMatch(html,/주방 전체 꾸미기|벽 한 면 꾸미기|넣을 가전을 골라/);
});
test('등록 영역이 없으면 집 전체로 해석하지 않고 영역 수정으로 연결한다',()=>{
 const fs=fresh();fs.zones=[];const html=flowHtml(fs,h);
 assert.match(html,/data-hd-mark-area>영역 수정/);assert.equal(fs.scope,null);assert.equal(fs.zone,undefined);
});
test('영역 전환은 가전·벽·추천·미리보기를 넘기지 않고 돌아오면 그 영역 초안을 복원한다',()=>{
 assert.equal(typeof draft.selectDesignZone,'function');const fs=fresh();
 draft.selectDesignZone(fs,kitchen);fs.skus=['D','D'];fs.finish=['화이트'];fs.wall_id='w1';fs.plans={};fs.previewId='p1';
 const token=draft.designRegionToken(fs);
 draft.selectDesignZone(fs,living);
 assert.deepEqual(fs.skus,[]);assert.equal(fs.wall_id,null);assert.equal(fs.plans,null);assert.equal(fs.previewId,null);assert.deepEqual(fs.finish,[]);
 assert.notEqual(draft.designRegionToken(fs),token);
 draft.selectDesignZone(fs,kitchen);assert.deepEqual(fs.skus,['D','D']);assert.deepEqual(fs.finish,['화이트']);assert.equal(fs.previewId,null);
});
test('같은 이름의 방을 ID·도면 위치로 구별하고 경계에 겹친 클릭은 임의 선택하지 않는다',()=>{
 assert.equal(typeof draft.designZoneAt,'function');
 assert.equal(draft.designZoneAt(zones,[6,6]).zone_id,'b1');assert.equal(draft.designZoneAt(zones,[11,6]).zone_id,'b2');
 assert.equal(draft.designZoneAt([kitchen,{...kitchen,zone_id:'other'}],[2,2]),null);
 assert.equal(draft.designZoneAt(zones,[-1,-1]),null);
});
test('거실·방은 주방 질문·싱크대·배관·구매 가전 필수 없이 실제 연결된 항목만 안내한다',()=>{
 assert.equal(typeof draft.selectDesignZone,'function');
 for(const zone of [living,beds[0]]){
  const fs=fresh();draft.selectDesignZone(fs,zone);
  const html=flowHtml(fs,h)+draft.designPanelHtml(fs,h);
  assert.match(html,/무엇을 바꾸고 싶으세요/);
  assert.doesNotMatch(html,/공사 범위|급배수|싱크대|넣을 가전을 골라|주방 레퍼런스/);
  if(zone.purpose==='bedroom'){assert.match(html,/수동 배치/);assert.doesNotMatch(html,/data-hd-area-preview="tv_storage"/);}
 }
});
test('채팅에 보내는 요약과 저장 초안은 이름 대신 같은 영역 ID를 보존한다',()=>{
 assert.equal(typeof draft.selectDesignZone,'function');const fs=fresh();draft.selectDesignZone(fs,beds[1]);fs.interests=['desk'];
 const summary=draft.designSummary(fs);assert.equal(summary.zone_id,'b2');assert.equal(summary.zone_purpose,'bedroom');assert.equal(summary.area_first,true);
 const restored=fresh();assert.ok(draft.restoreDraft(restored,draft.draftOf(fs),{zones}));
 assert.equal(restored.zone.zone_id,'b2');assert.deepEqual(restored.interests,['desk']);
});
test('영역 전환 전 보낸 채팅 patch는 새 초안의 가전·색상·추천을 바꾸지 않는다',()=>{
 assert.equal(typeof draft.selectDesignZone,'function');const fs=fresh();draft.selectDesignZone(fs,kitchen);
 const token=draft.designRegionToken(fs),rev=fs.draftRev||0;draft.selectDesignZone(fs,living);
 const r=draft.applyPatch(fs,{skus:['D'],finish:['블랙'],recommend:true},rev,{...h,sentRegion:token});
 assert.deepEqual(fs.skus,[]);assert.deepEqual(fs.finish,[]);assert.deepEqual(r.actions,[]);
});
test('옛 벽 한 면 초안은 벽 ID·구간 그대로 복원되고 영역 전체로 확대되지 않는다',()=>{
 const fs=newFlow();setScope(fs,'wall');setWall(fs,'w2');setWallRange(fs,[200,2600]);fs.skus=['D'];
 const saved=draft.draftOf(fs),restored=fresh();draft.restoreDraft(restored,saved,{zones});
 assert.equal(restored.scope,'wall');assert.equal(restored.wall_id,'w2');assert.deepEqual(restored.wall_range_mm,[200,2600]);assert.equal(restored.zone,undefined);
});
test('늦은 주방 추천은 거실로 바꾼 현재 초안을 덮지 않는다',async()=>{
 const fs=fresh();draft.selectDesignZone(fs,kitchen);let resolve;
 const pending=loadRecommendations(fs,()=>new Promise(r=>{resolve=r;}),'p');
 draft.selectDesignZone(fs,living);resolve({recommendations:[{sku:'D'}]});await pending;
 assert.deepEqual(fs.recommendations,[]);assert.equal(fs.recommendationsLoading,false);assert.equal(fs.zone.zone_id,'l');
});
test('필요할 때 고르는 기준 벽은 선택 영역과 실제 길이가 겹쳐야 한다',()=>{
 assert.equal(typeof draft.designWallOverlaps,'function');
 assert.equal(draft.designWallOverlaps(kitchen,{start:[-2,0],end:[7,0]}),true);
 assert.equal(draft.designWallOverlaps(kitchen,{start:[5,4],end:[8,8]}),false);
 assert.equal(draft.designWallOverlaps(kitchen,{start:[6,0],end:[8,0]}),false);
});
test('경계가 모호하다는 채팅 응답은 기존 영역을 해제하고 그 초안은 보관한다',()=>{
 const fs=fresh();draft.selectDesignZone(fs,kitchen);fs.skus=['D'];
 const r=draft.applyPatch(fs,{zone_id:null},fs.draftRev,{...h,zones:()=>zones});
 assert.equal(fs.zone,null);assert.equal(fs.scope,null);assert.deepEqual(fs.skus,[]);assert.ok(r.changed.includes('zone'));
 draft.selectDesignZone(fs,kitchen);assert.deepEqual(fs.skus,['D']);
});
test('가전 없이를 고른 뒤 새 가전을 채팅에서 추가하면 추천·선택 흐름으로 돌아온다',()=>{
 const fs=fresh();draft.selectDesignZone(fs,kitchen);fs.no_appliances=true;fs.pickMode='none';
 draft.applyPatch(fs,{no_appliances:false,categories:['dishwasher'],recommend:true},fs.draftRev,h);
 assert.equal(fs.no_appliances,false);assert.equal(fs.pickMode,'recommend');
});
test('채팅의 기존 가전 유지는 같은 영역의 실제 모델만 현재 자리 유지로 반영한다',()=>{
 const fs=fresh();draft.selectDesignZone(fs,kitchen);
 draft.applyPatch(fs,{keep_existing:true,no_appliances:true},fs.draftRev,{...h,existingList:()=>({target:[{id:'pl1',sku:'D'}],other:[{id:'out',sku:'F'}]})});
 assert.deepEqual(fs.existing,{pl1:{sku:'D',mode:'keep'}});assert.equal(fs.pickMode,'keep');assert.equal(fs.no_appliances,true);
});
test('오른쪽 빠른 선택도 공간에 맞고 주방·거실을 별도 설계로 보내지 않는다',()=>{
 assert.equal(typeof area.areaChatChoices,'function');
 assert.match(area.areaChatChoices({zone_purpose:'kitchen'}).map(x=>x.label).join(' '),/기존 가전 유지/);
 assert.doesNotMatch(area.areaChatChoices({zone_purpose:'living'}).map(x=>x.label).join(' '),/식기|인덕션|공사/);
 assert.match(area.areaChatChoices({zone_purpose:'bedroom'}).map(x=>x.label).join(' '),/침대|책상/);
});
test('설비 문맥 요청 중 영역을 바꿔도 진행·오류 플래그를 다음 영역에 넘기지 않는다',()=>{
 const fs=fresh();draft.selectDesignZone(fs,kitchen);
 Object.assign(fs,{siteLoading:true,contextLoading:true,referencesLoading:true,wallRangeLoading:true,siteError:'old',contextError:'old',needs_wall:true});
 const next={...fs};draft.selectDesignZone(next,living);
 for(const key of ['siteLoading','contextLoading','referencesLoading','wallRangeLoading'])assert.equal(next[key],false,key);
 assert.equal(next.siteError,null);assert.equal(next.contextError,null);assert.equal(next.needs_wall,false);
 draft.selectDesignZone(next,kitchen);assert.equal(next.needs_wall,true);assert.equal(next.siteLoading,false);
});
test('관심 항목 변경·취소는 진행 중인 영역 미리보기의 확인중 상태도 종료한다',()=>{
 const fs=fresh();fs.areaBusy=true;fs.areaError='old';fs.areaPreview={fingerprint:'old'};
 invalidateFlow(fs);assert.equal(fs.areaBusy,false);assert.equal(fs.areaPreview,null);assert.equal(fs.areaError,null);
});
test('채팅의 동명 방 선택은 내부 ID 대신 도면 위치가 다른 이름으로 표시한다',()=>{
 assert.equal(typeof area.designZoneLabel,'function');
 const names=beds.map(z=>area.designZoneLabel(z,zones));assert.notEqual(names[0],names[1]);assert.ok(names.every(n=>n.includes('방')&&n.includes('도면')&&!n.includes('b1')&&!n.includes('b2')));
 assert.equal(area.designZoneLabel(kitchen,zones),'주방');
});
test('옛 벽 한 면을 보존해 열되 사용자가 처음부터를 누르면 새 영역 선택으로 시작한다',()=>{
 const fs=fresh();draft.restoreDraft(fs,{v:1,scope:'wall',wall_id:'w2',wall_range_mm:[200,2600],skus:['D']},{zones});
 assert.equal(fs.scope,'wall');assert.equal(fs.areaFirst,false);
 draft.applyPatch(fs,{reset:true},fs.draftRev||0,h);assert.equal(fs.areaFirst,true);assert.equal(fs.wall_id,null);assert.match(flowHtml(fs,h),/3D 화면에서 꾸밀 영역을 눌러 주세요/);
});


test('기준 벽은 공간 탭에서 항상 빠지고 특정 벽 요청이 있을 때만 내 설계와 채팅에 표시된다',()=>{
 const fs=fresh();draft.selectDesignZone(fs,kitchen);
 const space=()=>area.areaChoiceHtml(fs);
 const panel=()=>draft.designPanelHtml(fs,h);
 assert.doesNotMatch(space(),/기준 벽|data-hd-wall-pick/);
 assert.doesNotMatch(panel(),/data-hd-wall-pick/);
 assert.equal(area.areaChatChoices(draft.designSummary(fs)).some(c=>c.action==='base-wall'),false);
 fs.needs_wall=true;
 assert.doesNotMatch(space(),/기준 벽|data-hd-wall-pick/);
 assert.match(panel(),/data-hd-wall-pick/);
 assert.match(area.areaChatQuestion(draft.designSummary(fs)),/벽/);
 assert.equal(area.areaChatChoices(draft.designSummary(fs))[0].action,'base-wall');
 fs.needs_wall=false;fs.walls=['w7'];
 assert.doesNotMatch(panel(),/data-hd-wall-pick/);
 assert.doesNotMatch(space(),/기준 벽|data-hd-wall-pick/);
});

test('벽 한 면을 선택하면 기존 벽과 구간 흐름을 사용한다',()=>{
 const fs=newFlow();
 setScope(fs,'wall');
 assert.match(flowHtml(fs,h),/3D에서 꾸밀 벽을 눌러 주세요/);
 setWall(fs,'w1');setWallRange(fs,[200,2500]);
 assert.match(flowHtml(fs,h),/aria-label="벽 구간 시작"/);
 assert.equal(fs.wall_id,'w1');
 assert.deepEqual(fs.wall_range_mm,[200,2500]);
});
