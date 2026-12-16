// PR #250 이후 needs 계약의 준비용 회귀: 이미 고친 두 경로와 남은 네 결함을 구분한다.
import test from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import fs from 'node:fs';
import {pathToFileURL} from 'node:url';

const repo=process.env.HOUSE_TWIN_REPO;
assert.ok(repo,'HOUSE_TWIN_REPO must point to the development checkout');
const moduleAt=name=>import(pathToFileURL(path.join(repo,'apps/web/js',name)).href);
const {newFlow}=await moduleAt('planflow.js');
const {selectDesignZone}=await moduleAt('areadesign.js');
const {applyPatch,draftOf,restoreDraft}=await moduleAt('designdraft.js');
const {recommendationKey,recommendationRequest}=await moduleAt('kitchenrecommendations.js');
const needs=(extra={})=>({wanted:['dishwasher'],owned:[],budget_krw:null,budget_scope:null,sort:null,prefs:{},caps:{},...extra});
function draft(){
 const zone={zone_id:'prep-k',name:'검수 주방',purpose:'kitchen',polygon_m:[[0,0],[5,0],[5,4],[0,4]]};
 const f=Object.assign(newFlow(),{hauni:true,areaFirst:true,zones:[zone]});
 selectDesignZone(f,zone);return f;
}
function patch(f,n){applyPatch(f,{needs:n},f.draftRev,{});}

test('기존 개선 보존: needs 예산 변경은 추천 캐시를 갱신한다',()=>{
 const f=draft();patch(f,needs({budget_krw:800000,budget_scope:'total'}));
 const before=recommendationKey(f,{});
 patch(f,needs({budget_krw:1200000,budget_scope:'total'}));
 assert.notEqual(recommendationKey(f,{}),before);
});
test('기존 개선 보존: 지원 품목 교체는 추천 캐시를 갱신한다',()=>{
 const f=draft();patch(f,needs());const before=recommendationKey(f,{});
 patch(f,needs({wanted:['cooktop']}));
 assert.notEqual(recommendationKey(f,{}),before);
});
test('정수기 조회 조건은 유지하되 선택 수량은 자동 추가하지 않는다',()=>{
 const f=draft();patch(f,needs({wanted:['water_purifier']}));
 assert.deepEqual(f.needs.wanted,['water_purifier']);assert.deepEqual(f.skus,[]);
});
test('유지 품목과 색 선호만 있는 조회도 조건을 버리지 않는다',()=>{
 const f=draft();patch(f,needs({wanted:[],owned:['refrigerator'],prefs:{color:'beige'}}));
 const sent=recommendationRequest(f).needs;
 assert.ok(sent);assert.deepEqual(sent.owned,['refrigerator']);assert.deepEqual(sent.prefs,{color:'beige'});
});
test('기존 벽 초안은 구간과 새 조회 조건을 함께 복원한다',()=>{
 const f=Object.assign(newFlow(),{hauni:true,areaFirst:false,scope:'wall',wall_id:'w1',wall_range_mm:[200,3200]});
 patch(f,needs({budget_krw:900000,budget_scope:'total'}));
 const saved=draftOf(f),again=Object.assign(newFlow(),{hauni:true});restoreDraft(again,saved);
 assert.equal(again.wall_id,'w1');assert.deepEqual(again.wall_range_mm,[200,3200]);assert.deepEqual(again.needs,f.needs);
});
test('현재 needs를 보낸 실제 assist 가정 비교 응답은 원래 예산을 보존한다',()=>{
 const evidence=JSON.parse(fs.readFileSync(new URL('./backend-baseline.json',import.meta.url),'utf8'));
 const row=evidence.api_results.find(r=>r.prompt.includes('비교만 하고 현재 예산은 바꾸지 마.'));
 assert.equal(row.status,200);assert.equal(row.placements_unchanged,true);assert.equal(row.non_home_scene_unchanged,true);
 const f=draft();patch(f,needs({wanted:['cooktop','dishwasher'],budget_krw:800000,budget_scope:'total',sort:'price_asc'}));
 const before=structuredClone(f.needs);
 applyPatch(f,row.response.patch,f.draftRev,{});
 assert.deepEqual(f.needs,before);assert.equal(f.budget_krw,800000);assert.deepEqual(f.skus,[]);
});
