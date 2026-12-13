import test from 'node:test';
import assert from 'node:assert/strict';
import * as flow from '../../apps/web/js/planflow.js';

const products=[{sku:'F',name:'선택 냉장고'},{sku:'D',name:'선택 식기세척기'}];
const helpers={nameOf:s=>s,wallNo:()=>1,products:()=>products,product:s=>products.find(p=>p.sku===s)};
const ready=()=>{const fs=flow.newFlow({skus:['F','F','D'],externalAppliances:true});flow.setScope(fs,'wall');flow.setWall(fs,'w1');flow.setWallRange(fs,[0,4000]);return fs;};

test('외부에서 확정한 모델과 수량은 설계 안에서 요약과 변경만 보인다',()=>{
  const fs=ready(),html=flow.flowHtml(fs,helpers);
  assert.match(html,/data-pf-change-appliances/);
  assert.match(html,/선택한 가전 3개/);
  assert.match(html,/F.*2대/s);
  assert.doesNotMatch(html,/data-pf-add|data-pf-drop|data-pf-cat|id="pfQ"|data-pf-existing/);
  assert.deepEqual(flow.planRequest(fs).skus,['F','F','D']);
});

test('외부 가전이 없으면 범위나 수동 설계로 선택 단계를 우회하지 못한다',()=>{
  const fs=flow.newFlow({externalAppliances:true}),html=flow.flowHtml(fs,helpers);
  assert.match(html,/가전.*먼저|먼저.*가전/);
  assert.match(html,/data-pf-change-appliances/);
  assert.doesNotMatch(html,/data-pf-scope|data-pf-manual|data-pf-run/);
});

test('외부 모델 변경은 중복 수량을 보존하고 영역·범위·취향을 유지하며 이전 결과만 무효화한다',()=>{
  const fs=ready();
  fs.zone={zone_id:'chosen',polygon_m:[[0,0],[4,0],[4,3],[0,3]]};
  fs.site={hood_support:{state:'unknown'}};fs.clear=['old'];fs.dining_mode='island';fs.island_shapes=['waterfall'];
  fs.plans={candidates:[{id:'old'}]};fs.previewId='old';fs.busy=true;
  const before={zone:structuredClone(fs.zone),range:[...fs.wall_range_mm],site:structuredClone(fs.site),seq:fs.requestSeq};
  assert.equal(typeof flow.replaceAppliances,'function');
  const picked=['D','D','F'];
  assert.equal(flow.replaceAppliances(fs,picked),true);picked.push('D');
  assert.deepEqual(fs.skus,['D','D','F']);assert.equal(fs.plans,null);assert.equal(fs.previewId,null);assert.equal(fs.busy,false);
  assert.ok(fs.requestSeq>before.seq);assert.deepEqual(fs.zone,before.zone);assert.deepEqual(fs.wall_range_mm,before.range);
  assert.deepEqual(fs.site,before.site);assert.deepEqual(fs.clear,['old']);assert.equal(fs.dining_mode,'island');assert.deepEqual(fs.island_shapes,['waterfall']);
  assert.equal(flow.replaceAppliances(fs,Array(13).fill('F')),false);assert.deepEqual(fs.skus,['D','D','F']);
  assert.equal(flow.replaceAppliances(fs,[]),false);assert.deepEqual(fs.skus,['D','D','F']);
});

test('가전 확정 뒤에는 조건을 요약하고 식사 방식만 먼저 보이며 취향은 선택 사항으로 묶는다',()=>{
  const fs=ready();flow.setScope(fs,'kitchen');
  fs.zones=[{zone_id:'z',purpose:'kitchen',polygon_m:[[0,0],[8,0],[8,6],[0,6]]}];flow.setZone(fs,fs.zones[0]);
  fs.area={auto:['w1','w2'],allowed:['w1','w2'],items:[]};
  const html=flow.flowHtml(fs,helpers);
  assert.match(html,/data-pf-conditions-summary/);assert.match(html,/실제 벽 2면/);
  assert.match(html,/<summary>세부 취향 조정[^<]*<\/summary>/);
  assert.match(html,/식사는 어디서 하나요/);
  assert.ok(html.indexOf('식사는 어디서 하나요')<html.indexOf('<summary>세부 취향 조정'));
  assert.doesNotMatch(html,/\d\. 배치안/);assert.match(html,/<h4>배치안 보고 적용하기/);
  // 단계 번호는 CSS 카운터(redesign.css)가 매긴다: 번호 붙는 단계 중 배치안은 네 번째
  const steps=[...html.matchAll(/<section class="pfl-step([^"]*)" data-panel-section="([^"]+)"/g)].filter(m=>!/pfl-unnumbered|pfl-manual-pick/.test(m[1])).map(m=>m[2]);assert.equal(steps.indexOf("results")+1,4);
});
