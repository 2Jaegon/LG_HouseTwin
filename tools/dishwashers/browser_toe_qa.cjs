/* Actual HouseTwin form + service checks, isolated synthetic project only. */
const {createRequire}=require('node:module');const req=createRequire('C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/playwright/package.json');
const {chromium}=req('playwright');const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const BASE=process.env.HOUSETWIN_TOE_QA_URL||'http://127.0.0.1:4192',PID='local-dishwasher-toe-qa',API=BASE+'/api/projects/'+PID;
const OUT=path.resolve(__dirname,'../../docs/dishwashers/web-qa/toe-20261204');fs.mkdirSync(OUT,{recursive:true});
const card=(r,id)=>Object.values(r.domains).flatMap(d=>d.checks).find(c=>c.id===id);
(async()=>{
const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'}),page=await browser.newPage({viewport:{width:1600,height:1120}});const errors=[],failed=[],records=[];
page.on('pageerror',e=>errors.push(String(e)));page.on('response',r=>{if(r.status()>=400)failed.push({url:r.url(),status:r.status()});});
const json=async r=>{assert(r.ok(),r.status()+' '+await r.text());return r.json();};
const project=()=>page.request.get(API).then(json);
async function select(id){await page.locator('button[data-tab="list"]').click();await page.locator(`#pls [data-sel="${id}"]`).click();await page.locator('[data-open]').waitFor();}
async function form(){const f=page.locator('[data-site]');if(!await f.isVisible())await page.locator('.dishwasher-controls > details > summary').click();return f;}
async function showCheck(id){const c=page.locator(`[data-check-id="${id}"]`),d=c.locator('xpath=..');if(await d.getAttribute('open')===null)await d.locator(':scope > summary').click();if(await c.getAttribute('open')===null)await c.locator(':scope > summary').click();await c.scrollIntoViewIfNeeded();return c;}
try{
for(const sku of ['DUE4BGL1E','DUE6BGL1E','DEE6BGE']){
 const low=sku==='DEE6BGE';for(const p of (await project()).scene_state.placements)await json(await page.request.delete(API+'/placements/'+p.placement_id));
 const first=await json(await page.request.post(API+'/placements',{data:{sku,center_xz:[0,0],yaw_rad:Math.PI/2,snap:false}}));const id=first.placement.placement_id;
 const second=await json(await page.request.post(API+'/placements',{data:{sku,center_xz:[1.1,0],yaw_rad:Math.PI/2,snap:false}}));
 await json(await page.request.put(API+'/cabinet-opening',{data:{width_mm:600,height_mm:835,depth_mm:600,front_center_xz:[0,.2835],yaw_rad:Math.PI/2,source:'user_input'}}));
 await page.goto(BASE+'/#/c/'+PID);await select(id);await page.locator('#focusProduct').click();
 async function runCase(name,{height=low?95:145,depth=low?75:85,lift=0,error=1,h=835,material='wood',upright='yes',confirm=true,source='measured'}={},expected='pass',extra={}){
  let f=await form();await f.locator('[name=work_scope]').selectOption('furniture');for(const [k,v]of Object.entries({width0:600,width1:600,height0:h,height1:h,depth0:600,depth1:600,toe_height:height,toe_recess:depth,toe_thickness:18,leg_raise:lift,toe_product_setback:depth,toe_uncertainty:error}))await f.locator(`[name="${k}"]`).fill(v==null?'':String(v));
  await f.locator('[name="measureSource"]').selectOption(source);await f.locator('[name="sampling"]').check();
  for(const k of ['level','plumb','obstructions','fix_left','fix_right','fix_left_panel_sound','fix_right_panel_sound','fix_countertop_fixed','toe_span'])await f.locator(`[name="${k}"]`).selectOption('yes');
  await f.locator('[name="toe_upright"]').selectOption(upright);await f.locator('[name="toe_material"]').selectOption(material);await f.locator('[name="toe_confirm"]').setChecked(confirm);
  for(const k of ['freezing','occupied','oven_gas'])await f.locator(`[name="${k}"]`).selectOption('no');await f.locator('[name="use"]').selectOption('household');await f.locator('[name="induction"]').selectOption('none');await f.locator('[name="special"]').selectOption('none');
  await Promise.all([page.waitForResponse(r=>r.url().endsWith('/dishwasher')&&r.request().method()==='PUT'&&r.status()===200),f.locator('button[type="submit"]').click()]);
  const data=await json(await page.request.get(API+'/placements/'+id+'/dishwasher')),r=data.result;assert.equal(card(r,'toe.guide_clearance').status,expected,name);
  for(const [key,value]of Object.entries(extra))assert.equal(card(r,key).status,value,name+' '+key);
  for(const key of ['axis','max_angle_deg','rack_travel_mm','auto_angle_deg'])assert.equal(data.contract.motion[key].value,null);
  assert.notEqual(r.verdict,'fit');assert.equal(r.domains.motion.preview.official_motion_verified,false);
  const c=await showCheck('toe.guide_clearance');assert.equal(await c.locator(':scope > summary .badge').textContent(),{pass:'공간 적합',conditional:'추가 작업 필요',unknown:'확인 필요'}[expected]);
  const shot=`${sku}-${name}.png`;await page.screenshot({path:path.join(OUT,shot)});
  records.push({sku,case:name,passed:true,expected,guide:card(r,'toe.guide_clearance'),toe_checks:r.domains.installation.checks.filter(c=>c.id.startsWith('toe.')),actual_motion:card(r,'motion.toe'),input:data.site.toe,overall:r.verdict,official_axis:data.contract.motion.axis.value,preview_offset_m:r.domains.motion.preview.preview_vertical_offset_m,screenshot:shot});
  return data;
 }
 await runCase('cut',{depth:65},'conditional');await runCase('clear',{},'pass');
 await runCase('boundary',{depth:70,height:low?95:135,error:0},'unknown');
 await runCase('missing-error',{error:null},'unknown');
 if(low){const raised=await runCase('raised20',{height:115,lift:20},'pass',{'toe.raise_clearance':'pass'});assert.equal(raised.result.domains.motion.preview.preview_vertical_offset_m,.02);
  await runCase('raised834',{height:115,lift:20,h:834},'pass',{'toe.raise_clearance':'no_fit'});
  await runCase('raised-limit',{height:120,lift:20},'unknown');
 }else if(sku==='DUE6BGL1E'){
  await runCase('aluminium',{depth:65,material:'aluminium'},'conditional',{'toe.fabrication':'conditional'});
  await runCase('tilted',{upright:'no'},'unknown',{'toe.upright':'conditional'});
  await runCase('drawing',{source:'drawing'},'unknown');
 }
 const clear=await runCase('before-move',{},'pass');
 const independent=await json(await page.request.get(API+'/placements/'+second.placement.placement_id+'/dishwasher'));assert.equal(card(independent.result,'toe.guide_clearance').status,'unknown');assert(!independent.site.toe?.measurements_confirmed);
 // Exercise the actual model and saved pose, then ensure old measurement approval expires.
 await page.locator('[data-open]').click();await page.waitForFunction(()=>JSON.parse(document.querySelector('#integrationDiagnostics').textContent).motion.door_deg===90);
 await page.locator('[data-door]').focus();await page.locator('[data-door]').press('Home');for(let i=0;i<5;i++)await page.locator('[data-door]').press('PageUp');await page.waitForFunction(()=>JSON.parse(document.querySelector('#integrationDiagnostics').textContent).motion.door_deg===45);
 await page.locator('[data-close]').click();await page.waitForFunction(()=>JSON.parse(document.querySelector('#integrationDiagnostics').textContent).motion.door_deg===0);
 await page.locator('#placeX').fill('10');await page.locator('#placeZ').fill('0');await page.locator('#placeYaw').fill('37');
 await Promise.all([page.waitForResponse(r=>r.url().includes('/placements/'+id)&&r.request().method()==='PATCH'&&r.status()===200),page.locator('#precisePose button[type="submit"]').click()]);
 await page.reload();await select(id);const moved=await json(await page.request.get(API+'/placements/'+id+'/dishwasher'));assert.equal(card(moved.result,'toe.guide_clearance').status,'unknown');assert.equal(moved.result.domains.motion.preview.toe.measurement_pose_matches,false);
 const f=await form();assert.equal(await f.locator('[name="toe_confirm"]').isChecked(),false);await showCheck('toe.guide_clearance');await page.screenshot({path:path.join(OUT,sku+'-moved.png')});
 records.push({sku,case:'move-rotate-reload',passed:true,expected:'unknown',guide:card(moved.result,'toe.guide_clearance'),measurement_confirmation_cleared_in_ui:true,two_instances_independent:true,door_samples_deg:[0,45,90],saved_pose:(await project()).scene_state.placements.find(p=>p.placement_id===id),screenshot:sku+'-moved.png'});
 console.log('TOE_WEB_QA_PASSED',sku,records.length);
}
assert.equal(errors.length,0,errors.join('\n'));assert.equal(failed.length,0,JSON.stringify(failed));
fs.writeFileSync(path.join(OUT,'results.json'),JSON.stringify({passed:true,date:'2026-12-04',actual_editor:true,base_url:BASE,project:PID,sku_count:3,toe_types_mm:[150,100],case_count:records.length,actual_hinge_verified:false,records,errors,failed_requests:failed},null,2));
}catch(e){await page.screenshot({path:path.join(OUT,'failure.png')});fs.writeFileSync(path.join(OUT,'failure.json'),JSON.stringify({error:String(e),completed_cases:records.length,errors,failed},null,2));throw e;}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
