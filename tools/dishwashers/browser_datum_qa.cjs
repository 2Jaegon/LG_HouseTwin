/* A changed cabinet datum must clear confirmation without moving the appliance. */
const {createRequire}=require('node:module'),req=createRequire('C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/playwright/package.json');
const {chromium}=req('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
(async()=>{const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'}),p=await browser.newPage(),base=process.env.HOUSETWIN_TOE_QA_URL||'http://127.0.0.1:4192',api=base+'/api/projects/local-dishwasher-toe-qa',records=[];
const json=async r=>{assert(r.ok(),await r.text());return r.json();};try{
for(const sku of ['DUE4BGL1E','DEE6BGE']){
 const current=await json(await p.request.get(api));for(const pl of current.scene_state.placements)await json(await p.request.delete(api+'/placements/'+pl.placement_id));
 const low=sku==='DEE6BGE',j=await json(await p.request.post(api+'/placements',{data:{sku,center_xz:[0,0],yaw_rad:Math.PI/2,snap:false}})),id=j.placement.placement_id;
 const cab={width_mm:600,height_mm:835,depth_mm:600,front_center_xz:[0,.2835],yaw_rad:Math.PI/2,source:'synthetic_qa'};await json(await p.request.put(api+'/cabinet-opening',{data:cab}));
 await json(await p.request.put(api+'/placements/'+id+'/dishwasher',{data:{site:{work_scope:'furniture',toe:{height_mm:low?95:145,recess_mm:low?75:85,thickness_mm:18,leg_raise_mm:0,product_front_setback_mm:low?75:85,comparison_uncertainty_mm:1,upright:true,spans_opening:true,source:'measured',measurements_confirmed:true,material:'wood'}}}}));
 async function select(){await p.goto(base+'/#/c/local-dishwasher-toe-qa');await p.locator('button[data-tab=list]').click();await p.locator(`#pls [data-sel="${id}"]`).click();await p.locator('[data-open]').waitFor();await p.locator('.dishwasher-controls > details > summary').click();}
 await select();assert.equal(await p.locator('[name=toe_confirm]').isChecked(),true);
 await json(await p.request.put(api+'/cabinet-opening',{data:{...cab,front_center_xz:[0,.3035]}}));await select();assert.equal(await p.locator('[name=toe_confirm]').isChecked(),false);
 const d=await json(await p.request.get(api+'/placements/'+id+'/dishwasher'));assert.equal(d.result.domains.motion.preview.toe.measurement_pose_matches,true);assert.equal(d.result.domains.motion.preview.toe.cabinet_datum_matches,false);assert.equal(d.result.domains.installation.checks.find(c=>c.id==='toe.guide_clearance').status,'unknown');
 records.push({sku,passed:true,product_pose_unchanged:true,cabinet_front_moved_mm:20,confirmation_cleared:true,guide_status:'unknown'});console.log('DATUM_UI_PASSED',sku);
}
fs.writeFileSync(path.resolve(__dirname,'../../docs/dishwashers/web-qa/datum-ui-20261204.json'),JSON.stringify({passed:true,date:'2026-12-04',actual_editor:true,case_count:2,records},null,2));
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1)});
