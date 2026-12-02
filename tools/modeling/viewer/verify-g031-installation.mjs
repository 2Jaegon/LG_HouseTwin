import fs from 'node:fs/promises';import assert from 'node:assert/strict';
import {assessG031Installation as assess,G031_SKU as sku} from '../../../models/lg/refrigerators/G646GBB031.AKOR/integration/g031-installation.mjs';
const cases=[];
for(const offset of [undefined,-100,0,100])for(const profile of [undefined,'manual_general','fit_max_single'])for(const niche of [undefined,[100,100,100],[919,1869,700],[1200,2100,1000]]){
 const r=assess({sku,profile,cabinet_front_offset_mm:offset,measured_niche_whd_mm:niche,physical_sweep_verified:true,official_hinge_verified:true,collision_free:true});
 assert.equal(r.door_and_drawer_sweep.label,'확인 필요');assert.equal(r.overall.status,'needs_verification');
 assert.equal(r.door_and_drawer_sweep.visualization_collision_used_for_verdict,false);
 cases.push({offset:offset??null,profile:profile??null,niche:niche??null,closed:r.closed_body.status,door:r.door_and_drawer_sweep.status});
}
assert.throws(()=>assess({sku:'G646GBB341.AKOR'}),/Exact/);
const general=assess({sku,profile:'manual_general',measured_general_rear_gap_mm:25,measured_general_left_gap_mm:99,measured_general_right_gap_mm:100,measured_general_top_gap_mm:100});
assert.equal(general.profile.rear.status,'met');assert.equal(general.profile.left.status,'not_met');assert.equal(general.profile.right.status,'met');assert.equal(general.profile.sensor_top.status,'needs_verification');
const q={passed:true,sku,cases:cases.length,scenario_trace:cases,general_spacing_checked:true,no_caller_flag_can_unlock_sweep:true,production_installation_UI_tested:false};
await fs.writeFile(new URL('../../../models/lg/refrigerators/G646GBB031.AKOR/qa/installation-regression.json',import.meta.url),JSON.stringify(q,null,2)+'\n');console.log(JSON.stringify({passed:true,cases:cases.length}));
