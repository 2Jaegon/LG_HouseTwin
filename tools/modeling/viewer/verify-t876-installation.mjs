import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import {assessT876Installation as assess,T876_SKU as sku} from '../../../models/lg/refrigerators/T876MEE1H1.CKOR/integration/t876-installation.mjs';
const base=new URL('../../../models/lg/refrigerators/T876MEE1H1.CKOR/',import.meta.url);
const ledger=JSON.parse(await fs.readFile(new URL('metadata/evidence-ledger.json',base)));
const spec=JSON.parse(await fs.readFile(new URL('metadata/parts-motion.json',base)));
const policy=JSON.parse(await fs.readFile(new URL('metadata/installation-policy.json',base)));
const cases=[];
for(const [offset,position] of [[-100,'behind'],[0,'aligned'],[100,'protruding']]){
  for(const visualization_collision of [true,false,undefined]){
    const result=assess({sku,cabinet_front_offset_mm:offset,visualization_collision,
      factoryVerified:true,approved_hinge_path:{claimed:true},
      measured_niche_whd_mm:[1200,2000,1200],measured_wall_gaps_mm:{left:120,right:120,rear:120,ceiling:120},
      overhead_cabinet_present:true,measured_door_top_to_cabinet_mm:30});
    assert.equal(result.cabinet_front.position,position);
    assert.equal(result.closed_body.status,'met');
    assert.equal(result.door_sweep.status,'needs_verification');
    assert.equal(result.overall.status,'needs_verification');
    assert.equal(result.door_sweep.visualization_collision_used_for_verdict,false);
    assert(Object.values(result.wall_gaps).every(g=>g.status==='met'));
    cases.push({offset,visualization_collision:visualization_collision??null,
      closed_body:result.closed_body.status,door_sweep:result.door_sweep.status,overall:result.overall.status});
  }
}
for(const invalid of [undefined,null,'',NaN,Infinity,-1]){
  const r=assess({sku,measured_wall_gaps_mm:{left:invalid},measured_door_top_to_cabinet_mm:invalid,overhead_cabinet_present:true});
  assert.equal(r.wall_gaps.left.status,'needs_verification');
  assert.equal(r.overhead_cabinet.status,'needs_verification');
  assert.equal(r.closed_body.status,'needs_verification');
}
for(const invalid of [undefined,null,'',NaN,Infinity])assert.equal(assess({sku,cabinet_front_offset_mm:invalid}).cabinet_front.position,'unknown');
assert.throws(()=>assess({sku:'G646GBB341.AKOR'}),/Exact T876/);
assert.throws(()=>assess(),/Exact T876/);
assert.equal(assess({sku,measured_niche_whd_mm:[900,1787,918]}).closed_body.status,'not_met');
assert.equal(assess({sku,measured_wall_gaps_mm:{left:99}}).wall_gaps.left.status,'not_met');
assert.equal(assess({sku,overhead_cabinet_present:true,measured_door_top_to_cabinet_mm:24,sensor_present:false}).overhead_cabinet.status,'not_met');
assert.equal(assess({sku,overhead_cabinet_present:false}).overhead_cabinet.status,'not_applicable');
for(const[id,h]of Object.entries(spec.hinges)){
  assert.equal(h.official_max_deg,id.startsWith('door_upper_')?135:null);
  assert.equal(h.evidence.installation_eligible,false);assert.equal(h.evidence.path_verified,false);
}
assert.deepEqual(spec.nominal_whd_mm,ledger.official_spec.nominal_whd_mm.value);
assert.equal(ledger.related_model_reference[0].applies_to_T876MEE1H1_motion,false);
assert.equal(policy.use_visual_animation_for_installation,false);assert.equal(policy.approved_hinge_path,null);
assert(policy.checked_rules.every(r=>[25,100].includes(r.minimum_mm)));
const result={passed:true,sku,cases,missing_invalid_measurements_stay_pending:true,
  rejected_caller_supplied_verification:true,only_upper_135_official:true,
  related_G_H_not_installation_rules:true,no_G646_rule_transfer:true,
  module_tested:true,production_HouseTwin_connected_or_tested:false};
await fs.writeFile(new URL('qa/installation-regression.json',base),JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify(result));
