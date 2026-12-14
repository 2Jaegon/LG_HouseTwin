import test from 'node:test';
import assert from 'node:assert/strict';
import * as draft from '../../apps/web/js/designdraft.js';
import {newFlow} from '../../apps/web/js/planflow.js';
import {areaChatQuestion,areaChatChoices,selectDesignZone} from '../../apps/web/js/areadesign.js';
import {loadRecommendations} from '../../apps/web/js/kitchenrecommendations.js';
const kitchen={zone_id:'k',purpose:'kitchen',name:'kitchen',polygon_m:[[0,0],[5,0],[5,4],[0,4]]};
const living={...kitchen,zone_id:'l',purpose:'living',name:'거실'};
function fresh(){const f=Object.assign(newFlow(),{hauni:true,areaFirst:true,zones:[kitchen,living],existing:{old:{sku:'OLD',mode:'keep'}}});selectDesignZone(f,kitchen);f.existing={old:{sku:'OLD',mode:'keep'}};return f;}
const products={D:{sku:'D',name:'식기세척기 D',category:'dishwasher',product_dims_mm:{w:600,h:815,d:600}},R:{sku:'R',name:'냉장고 R',category:'refrigerator',product_dims_mm:{w:900,h:1800,d:700}}};
const h={category:s=>products[s]?.category,nameOf:s=>products[s]?.name||s,info:s=>products[s],price:()=>null,existingList:()=>({target:[],other:[],unverified:[]})};

test('추천 단계는 공유 요약·채팅에 남으며 이전 질문 대신 추천 열기 버튼을 보인다',()=>{
 const f=fresh();draft.applyPatch(f,{recommend:true,no_appliances:false},f.draftRev,h);
 const s=draft.designSummary(f);assert.equal(s.appliance_mode,'recommend');assert.equal(s.zone_id,'k');assert.equal(s.zone_name,'주방');
 assert.doesNotMatch(areaChatQuestion(s),/어떤 가전을 쓰실래요/);assert.ok(areaChatChoices(s).some(c=>c.action==='appliances'));
});
test('명시적 추가만 공유 선택을 바꾸며 기존 유지 가전은 보존한다',()=>{
 assert.equal(typeof draft.addDesignSku,'function');const f=fresh();f.no_appliances=true;f.pickMode='keep';
 const before=JSON.stringify(f.existing);f.detail='D';draft.designPanelHtml(f,h);assert.deepEqual(f.skus,[]);
 assert.equal(draft.addDesignSku(f,'D'),true);assert.equal(draft.addDesignSku(f,'R'),true);assert.deepEqual(f.skus,['D','R']);assert.equal(f.no_appliances,false);assert.equal(JSON.stringify(f.existing),before);assert.deepEqual(draft.designSummary(f).skus,['D','R']);
});
test('식기세척기를 요청하면 이전에 본 냉장고보다 먼저 표시한다',()=>{
 const f=fresh();f.pickMode='recommend';f.wanted=['refrigerator','dishwasher'];f.cat='dishwasher';f.recommendations=[{sku:'R'},{sku:'D'}];
 const html=draft.designAppsHtml(f,h);assert.ok(html.indexOf('data-hd-rec-category="dishwasher"')>=0);assert.ok(html.indexOf('data-hd-rec-category="dishwasher"')<html.indexOf('data-hd-rec-category="refrigerator"'));assert.match(html,/이번 설계에 추가/);
});
test('요청 실패·빈 추천·로딩은 구분하고 선택을 지우지 않는다',async()=>{
 const f=fresh();f.pickMode='recommend';f.skus=['R'];await loadRecommendations(f,async()=>{throw Error('연결 실패');},'p');
 const error=draft.designAppsHtml(f,h);assert.match(error,/연결 실패/);assert.match(error,/data-pf-recommendations-retry/);assert.doesNotMatch(error,/추천할 모델을 찾지 못/);assert.match(error,/카탈로그에서 직접 고르기/);assert.deepEqual(f.skus,['R']);
 await loadRecommendations(f,async()=>({recommendations:[],planning_context:{}}),'p',{force:true});const empty=draft.designAppsHtml(f,h);assert.match(empty,/추천할 모델을 찾지 못/);assert.doesNotMatch(empty,/연결 실패/);assert.match(empty,/카탈로그에서 직접 고르기/);
 f.recommendationsLoading=true;assert.doesNotMatch(draft.designAppsHtml(f,h),/추천할 모델을 찾지 못/);
});
test('같은 요청과 중복 추천 행은 선택 가전·추천 목록을 중복시키지 않는다',async()=>{
 const f=fresh();f.skus=['R'];let calls=0;const api=async()=>{calls++;return {recommendations:[{sku:'D',rank:1},{sku:'D',rank:1}]};};
 await loadRecommendations(f,api,'p');await loadRecommendations(f,api,'p');assert.equal(calls,1);assert.deepEqual(f.recommendations.map(r=>r.sku),['D']);assert.deepEqual(f.skus,['R']);
});
test('이전 영역의 늦은 결과는 새 영역이나 기존 선택을 덮지 않는다',async()=>{
 const f=fresh();let done;const pending=loadRecommendations(f,()=>new Promise(r=>{done=r;}),'p');selectDesignZone(f,living);done({recommendations:[{sku:'D'}]});await pending;assert.equal(f.zone.zone_id,'l');assert.deepEqual(f.recommendations,[]);assert.deepEqual(f.skus,[]);
});
