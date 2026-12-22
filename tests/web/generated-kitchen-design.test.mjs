import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import * as area from '../../apps/web/js/areadesign.js';
import {newFlow,planRequest,samePlanRequest,flowHtml} from '../../apps/web/js/planflow.js';
import {draftOf,restoreDraft,designStyleHtml} from '../../apps/web/js/designdraft.js';
const zone={zone_id:'k',purpose:'kitchen',name:'주방',polygon_m:[[0,0],[6,0],[6,5],[0,5]]};
const generated={label:'새 올리브 셰이커 조합',rationale:'황동과 올리브를 조합했어요',composition:{lower:'doors',upper:'closed',pantry:'off',display_tall:'off',hood_style:'hidden'},groups:{lower:{finish:{front:'sage_matte',handle:'brass'}}},lighting:{under_cabinet:false,display_internal:false}};
const make=()=>{const s=Object.assign(newFlow(),{hauni:true,areaFirst:true});area.selectDesignZone(s,zone);Object.assign(s,{skus:['F','F','DW'],furniture_review_started:true,furniture_review_step:'finish',generated_design:structuredClone(generated)});return s;};

test('생성 디자인은 마지막 단계 요청·영역별 초안·미리보기 선택에 보존된다',()=>{
 const s=make(),request=planRequest(s);
 assert.deepEqual(request.ai_kitchen.generated_design,generated);
 assert.equal(request.ai_kitchen.profile_id,undefined);
 const saved=draftOf(s),restored=Object.assign(newFlow(),{hauni:true});restoreDraft(restored,saved,{zones:[zone]});
 assert.deepEqual(restored.generated_design,generated);
 restored.generated_design.groups.lower.finish.front='white_matte';
 assert.equal(samePlanRequest(restored,request),false);
 assert.match(designStyleHtml(s,{},'',''),/data-hd-style-preview/);
 const candidate={spec:{zone_id:'k',generated_design:generated}};
 assert.deepEqual(area.candidateDesignSpec(s,candidate).generated_design,generated);
 area.changeDesignFinish(s,['화이트']);assert.equal(s.generated_design,null);
});

test('채팅은 프로필 ID가 없는 생성 응답을 받아 원본 선택을 유지한다',async()=>{
 const s=make();s.generated_design=null;
 const calls=[],env={st:{flow:s,writing:false},closed:false,ctx:{pid:'p',version:()=>7,api:async(path,opts)=>{calls.push(JSON.parse(opts.body));return {status:'ready',zone_id:'k',profile_id:null,label:generated.label,words:['유럽풍'],design_intent:'layout',generated_design:generated};}},
  kitchenStyleActive:()=>true,designRegionToken:area.designRegionToken,guidedKitchen:()=>true,usesFurnitureReview:()=>true,
  flowOff(){},invalidateFlow(){},changeDesignFinish:area.changeDesignFinish,touch(){},showDesignFinishes(){},planReady:()=>true,startFurniturePreview(){}};
 const source=fs.readFileSync(new URL('../../apps/web/js/wallrun.js',import.meta.url),'utf8');
 const a=source.indexOf('  const requestKitchenStyle='),b=source.indexOf('\n  };',a)+5;
 const run=vm.runInNewContext(`(()=>{${source.slice(a,b)};return requestKitchenStyle;})()`,env);
 const result=await run('유럽풍');
 assert.equal(result.status,'ready');assert.equal(calls[0].generate_design,true);
 assert.deepEqual(s.generated_design,generated);assert.equal(s.design_profile_id,null);
 assert.deepEqual(s.skus,['F','F','DW']);assert.equal(s.furniture_review_step,'finish');
});

test('가전 없이 고른 생성 디자인도 가상 SKU를 만들지 않고 배치 요청을 보낸다',()=>{
 const s=make();Object.assign(s,{skus:[],pickMode:'none',no_appliances:true,furniture_review_started:false,furniture_review_step:null});
 const request=planRequest(s);
 assert.deepEqual(request.skus,[]);assert.deepEqual(request.ai_kitchen.generated_design,generated);
 assert.equal(request.furniture_review,true);assert.equal(request.dining_mode,'none');
});

test('가전 없는 생성안의 채팅 미리보기는 직접 배치 토스트 대신 생성 경로로 간다',()=>{
 const source=fs.readFileSync(new URL('../../apps/web/js/wallrun.js',import.meta.url),'utf8');
 for(const [name,next] of [['applyPatch','applyResponse'],['applyResponse','planningRequest']]){
  const state=make();Object.assign(state,{skus:[],pickMode:'none',no_appliances:true,furniture_review_started:false});
  let previewed=0;
  const result={changed:[],actions:['preview']};
  const env={st:{flow:state,writing:false},closed:false,flowH:{},flowOff(){},render(){},
   applyPatch:()=>result,applyCatalogResponse:()=>result,guidedKitchen:()=>true,planSkus:()=>[],planReady:()=>true,
   usesFurnitureReview:()=>false,previewStyle:()=>previewed++,ctx:{toast:()=>assert.fail('생성안을 무시한 수동 배치 안내')}};
  const a=source.indexOf(`    ${name}:`),b=source.indexOf(`\n    ${next}:`,a);
  const arrow=source.slice(a,b).trim().replace(new RegExp(`^${name}:\\s*`),'').replace(/,\s*$/,'');
  const run=vm.runInNewContext(`(${arrow})`,env);
  run(name==='applyPatch'?{}:{intent:'preview',patch:{}},0);
  assert.equal(previewed,1,name);
 }
});

test('되돌리기는 현재 영역의 생성 디자인과 미리보기 상태도 복원한다',()=>{
 const state=make();state.plans={candidates:[{id:'old'}]};state.previewId='old';state.areaPreview={};
 const restored={...structuredClone(generated),label:'되돌린 디자인'};
 const source=fs.readFileSync(new URL('../../apps/web/js/wallrun.js',import.meta.url),'utf8');
 const line=source.split('\n').find(line=>line.trim().startsWith('assemblyRestored:'));
 const arrow=line.trim().replace(/^assemblyRestored:/,'').replace(/,$/,'');
 const env={st:{flow:state},flowOff(){},ctx:{saved(){}},showPreview(){},designProfileForZone:area.designProfileForZone,
  invalidateFlow:s=>{s.plans=null;s.previewId=null;s.areaPreview=null;},render(){}};
 const run=vm.runInNewContext(`(${arrow})`,env);
 const scene={kitchen_assembly:{generated_designs_by_zone:{k:restored}}};run({scene_state:scene});
 assert.equal(state.generated_design.label,'되돌린 디자인');assert.equal(state.design_profile_id,null);
 assert.equal(state.plans,null);assert.equal(state.previewId,null);assert.equal(state.areaPreview,null);
 restored.label='외부 변경';assert.equal(state.generated_design.label,'되돌린 디자인');
 run({scene_state:{kitchen_assembly:{}}});assert.equal(state.generated_design,null);
});


test('가전 없는 생성 배치안도 후보를 확인하고 적용할 수 있다',()=>{
 const s=make();Object.assign(s,{zone,scope:'kitchen',skus:[],pickMode:'none',no_appliances:true,furniture_review_started:false});
 s.plans={scope:'kitchen',walls_allowed:['w1'],items:[],candidates:[{id:'generated',layout_ko:'생성 주방',walls:[],apps:{fridges:[]},unplaced:[],notes:[],checks:[],replaces:[],assessment:{installation:{status:'pass',checks:[]}}}],partial:[],excluded:[],not_placed:[]};
 s.previewId='generated';
 const html=flowHtml(s,{products:()=>[],product:()=>null,nameOf:x=>x,wallNo:()=>1});
 assert.match(html,/data-pf-apply="generated"/);
 s.kitchen_finish_only=true;
 assert.doesNotMatch(flowHtml(s,{products:()=>[],product:()=>null}),/data-pf-apply/);
});
