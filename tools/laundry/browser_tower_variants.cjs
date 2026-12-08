/* Run the real two-door/field harness for one explicitly selected variant. */
const fs=require('node:fs'),path=require('node:path'),Module=require('node:module'),assert=require('node:assert/strict');
const sku=process.env.LAUNDRY_QA_SKU;assert(['W2321EEAM','W2421EGAMR','W2421GEAMR','W2421GGAMR','W2421WAMR'].includes(sku));
let source=fs.readFileSync(path.join(__dirname,'browser_batch08.cjs'),'utf8');
assert(source.includes("batch-08/editor")&&source.includes('W2421EEAMR')&&source.includes('w2421eeamr'));
source=source.replaceAll('batch-08/editor','batch-09/editor/'+sku).replaceAll('W2421EEAMR',sku).replaceAll('w2421eeamr',sku.toLowerCase());
// Idempotent absolute-pose/state calls may retry only ECONNRESET; assertions
// and HTTP errors still fail. https://playwright.dev/docs/api/class-apirequestcontext
source=source.replaceAll('{data:','{maxRetries:2,data:');
source=source.replace('{id,status});await page.waitForTimeout(200);};',`{id,status});await page.waitForFunction(()=>document.querySelector('.laundry-controls')?.dataset.motionBusy==='false');assert(await page.locator('[data-field-survey] > details').evaluate(e=>e.open));};`);
source=source.replace(" await reveal('survey_source');",` await reveal('survey_source');const formHandle=await page.locator('[data-field-survey] form').elementHandle();assert((await page.request.patch(api+'/placements/'+t.placement_id,{data:{center_xz:[0,0],yaw_rad:0,snap:false}})).ok());await page.waitForTimeout(2500);assert(await formHandle.evaluate(e=>e.isConnected),'Open field form must survive background version refresh');assert(await page.locator('[name=survey_source]').isVisible());`);
source=source.replace('const closed=await diag();',`const expected=JSON.parse(fs.readFileSync(path.join(R,'models/lg/laundry/${sku}/metadata/contract.json'),'utf8')).finish;const closed=await diag();assert.deepEqual([...new Set(closed.motion.finish_colors)].sort(),[...new Set([expected.hex_approx,expected.upper_hex_approx])].sort());`);
source=source.replace('field_inputs_save_reload_and_move_recheck:true','field_inputs_save_reload_and_move_recheck:true,open_field_form_survives_background_refresh:true,field_panels_stay_open_after_save:true,sku_finish_colors_verified:true');
const runner=new Module(__filename,module);runner.filename=__filename;runner.paths=module.paths;runner._compile(source,__filename);
