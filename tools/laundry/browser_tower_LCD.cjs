/* Run the real two-door/field harness for one explicitly selected variant. */
const fs=require('node:fs'),path=require('node:path'),Module=require('node:module'),assert=require('node:assert/strict');
const sku=process.env.LAUNDRY_QA_SKU;assert(['WL2521WDUR','WL2521EGZUR','WL2522EGZUR','WA2323EGZNR','WL2521EGNR','WA2525YMP6R','WA2525TTP6R','WA2525UUP6R','WA2525TAP6R','WA2525EGP6R'].includes(sku));
let source=fs.readFileSync(path.join(__dirname,'browser_batch08.cjs'),'utf8');
assert(source.includes("batch-08/editor")&&source.includes('W2421EEAMR')&&source.includes('w2421eeamr'));
source=source.replaceAll('batch-08/editor','batch-11/editor/'+sku).replaceAll('W2421EEAMR',sku).replaceAll('w2421eeamr',sku.toLowerCase());
// Idempotent absolute-pose/state calls may retry only ECONNRESET; assertions
// and HTTP errors still fail. https://playwright.dev/docs/api/class-apirequestcontext
source=source.replaceAll('{data:','{maxRetries:2,data:');
// Local keep-alive resets may also occur on reads while CPU rendering runs.
// maxRetries retries only ECONNRESET; HTTP failures and assertions still fail.
assert(source.includes('page.request.get(url)')&&source.includes('page.request.get(api)'));
source=source.replaceAll('page.request.get(url)','page.request.get(url,{maxRetries:2})').replaceAll('page.request.get(api)','page.request.get(api,{maxRetries:2})');
source=source.replace('{id,status});await page.waitForTimeout(200);};',`{id,status});await page.waitForFunction(()=>document.querySelector('.laundry-controls')?.dataset.motionBusy==='false');assert(await page.locator('[data-field-survey] > details').evaluate(e=>e.open));};`);
source=source.replace(" await reveal('survey_source');",` await reveal('survey_source');const formHandle=await page.locator('[data-field-survey] form').elementHandle();assert((await page.request.patch(api+'/placements/'+t.placement_id,{data:{center_xz:[0,0],yaw_rad:0,snap:false}})).ok());await page.waitForTimeout(2500);assert(await formHandle.evaluate(e=>e.isConnected),'Open field form must survive background version refresh');assert(await page.locator('[name=survey_source]').isVisible());`);
source=source.replace('const closed=await diag();',`const expected=JSON.parse(fs.readFileSync(path.join(R,'models/lg/laundry/${sku}/metadata/contract.json'),'utf8')).finish;const closed=await diag();assert.deepEqual([...new Set(closed.motion.finish_colors)].sort(),[...new Set([expected.hex_approx,expected.upper_hex_approx])].sort());`);
source=source.replace('field_inputs_save_reload_and_move_recheck:true','field_inputs_save_reload_and_move_recheck:true,open_field_form_survives_background_refresh:true,field_panels_stay_open_after_save:true,sku_finish_colors_verified:true');
const old=sku==='WL2521EGNR',washerMax=sku.startsWith('WL')?115:120,locationPage=sku.startsWith('WA2525')?73:sku==='WA2323EGZNR'?65:old?67:71;
source=source.replaceAll("'End',115","'End',"+washerMax).replaceAll('door_angles.washer,115','door_angles.washer,'+washerMax).replace(".source.pdf_page,50",".source.pdf_page,"+locationPage);
source=source.replace("for(const ch of ['water','dryer_water','drain','dryer_drain'])","for(const ch of "+JSON.stringify(old?['water','drain','dryer_drain']:['water','dryer_water','drain','dryer_drain'])+")");
if(old)source=source.replaceAll('[name=cold_branch]','[name=water_connection]').replaceAll('.water.branch_assembly','.water.connection_assembly');
source=source.replace("assert.equal(await page.locator('[name=dryer_mode] option[value=tank]').count(),0);","assert.equal(await page.locator('[name=dryer_mode] option[value=tank]').count(),0);assert.equal(await page.locator('[name=dryer_water_path]').count(),"+(old?0:1)+");assert.equal(await page.locator('[name=cold_branch]').count(),"+(old?0:1)+");assert.equal(await page.locator('[name=water_connection]').count(),"+(old?1:0)+");");
source=source.replace("assert.equal(rows['"+sku+".power.model_configuration'].status,'unknown');","assert.equal(rows['"+sku+".drain.bundle'].status,'pass');assert.equal(rows['"+sku+".power.model_configuration'].status,'unknown');");
source=source.replace('sku_finish_colors_verified:true','sku_finish_colors_verified:true,model_specific_external_water_ui_verified:true,independent_drain_bundle_verified:true');
const runner=new Module(__filename,module);runner.filename=__filename;runner.paths=module.paths;runner._compile(source,__filename);
