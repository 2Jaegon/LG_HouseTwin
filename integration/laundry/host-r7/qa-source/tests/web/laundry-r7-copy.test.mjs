import test from 'node:test';
import assert from 'node:assert/strict';
import {mountLaundryPanel} from '../../apps/web/js/laundrypanel.js';

async function render(t,category,options={}){
 const placement={placement_id:'selected',sku:category==='dryer'?'RD20ENER':'FX25GAR'};
 const host={innerHTML:'',scrollTop:0,ownerDocument:{activeElement:null},querySelector:()=>null,querySelectorAll:()=>[],contains:()=>false};
 const handle=mountLaundryPanel(host,{pid:'qa',api:async()=>({category,sku:placement.sku,candidates:[],...options}),placements:()=>[placement]},placement);
 t.after(()=>handle.dispose());await new Promise(r=>setImmediate(r));return host.innerHTML;
}

test('dryer official lower choices do not also claim that there is no stacking candidate',async t=>{
 const html=await render(t,'dryer',{lower_candidates:[{lower_sku:'FX25GAR',kit_sku:'WMKITG',compatibility:'confirmed',existing_lower_ids:[]}]});
 assert.match(html,/FX25GAR/);assert.match(html,/WMKITG/);assert.match(html,/공식 조합 호환 확인/);
 assert.doesNotMatch(html,/이 모델의 적층 후보가 없어요/);assert.doesNotMatch(html,/data-lp-target/);assert.doesNotMatch(html,/15 mm/);
});

test('an unstacked washer keeps its genuine empty-candidate message without implying a 15mm layout',async t=>{
 const html=await render(t,'washer');assert.match(html,/이 모델의 적층 후보가 없어요/);assert.doesNotMatch(html,/15 mm/);assert.match(html,/현장 확인/);
});

test('a confirmed current stack retains the explicit estimated 15mm disclaimer',async t=>{
 const html=await render(t,'washer',{current_stack:{placement_id:'upper',sku:'RD20ENER',stack_on:'selected',stack_review:{can_stack:true}}});
 assert.match(html,/15 mm/);assert.match(html,/공식 설치 치수가 아니에요/);assert.match(html,/data-lp-unstack/);
});
