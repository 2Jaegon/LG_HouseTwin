import fs from 'node:fs/promises';import assert from 'node:assert/strict';
import {assessD646Installation as assess,D646_SKU as sku} from '../../../models/lg/refrigerators/D646GBB041.CKOR/integration/d646-installation.mjs';
const cases=[];
for(const [offset,position] of [[-100,'behind'],[0,'aligned'],[100,'protruding']])for(const visualization_collision of [true,false,undefined]){
 const r=assess({sku,cabinet_front_offset_mm:offset,visualization_collision,factoryVerified:true,fullSweepVerified:true,measured_niche_whd_mm:[1200,2000,1000]});
 assert.equal(r.cabinet_front.position,position);assert.equal(r.closed_body.status,'met');assert.equal(r.door_and_drawer_sweep.status,'needs_verification');assert.equal(r.overall.status,'needs_verification');
 cases.push({offset,visualization_collision:visualization_collision??null,closed_body:r.closed_body.status,sweep:r.door_and_drawer_sweep.status});
}
for(const missing of [undefined,null,'',NaN,Infinity,-1]){
 const r=assess({sku,profile:'manual_general',measured_general_rear_gap_mm:missing});assert.equal(r.profile.rear.status,'needs_verification');assert.equal(r.closed_body.status,'needs_verification');
}
const single={sku,profile:'fit_max_single',measured_niche_whd_mm:[919,1869,700],rear_handles_removed:true,FM_KIT1_installed:true,level_and_datum_verified:true,measured_door_face_left_gap_mm:4,measured_door_face_right_gap_mm:4,measured_guide_top_gap_mm:9,measured_guide_rear_gap_mm:2};
const r=assess(single);assert.equal(r.profile.niche.status,'met');assert.equal(r.profile.rear.status,'met');assert.equal(r.closed_body.status,'not_met');assert.equal(r.overall.status,'needs_verification');
assert.equal(assess({...single,rear_handles_removed:undefined}).profile.conditions.rear_handles_removed.status,'needs_verification');
assert.equal(assess({...single,FM_KIT1_installed:false}).profile.conditions.FM_KIT1_installed.status,'not_met');
assert.equal(assess({...single,measured_door_face_left_gap_mm:3.9}).profile.side_left.status,'not_met');
assert.equal(assess({sku,profile:'manual_general',measured_general_rear_gap_mm:2}).profile.rear.status,'not_met');
assert.throws(()=>assess({sku:'T876MEE1H1.CKOR'}),/Exact D646/);
const result={passed:true,sku,cases,missing_data_stays_pending:true,caller_claimed_verification_ignored:true,
 profile_datums_separate:true,manual25_not_added_to_fit700:true,minimum_kit_conditions_separate:true,
 production_HouseTwin_connected_or_tested:false};
await fs.writeFile(new URL('../../../models/lg/refrigerators/D646GBB041.CKOR/qa/installation-regression.json',import.meta.url),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
