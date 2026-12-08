/* Real HouseTwin editor QA. All test mutations use only the dedicated synthetic project. */
const {createRequire}=require('node:module');const req=createRequire('C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/playwright/package.json');
const {chromium}=req('playwright');const fs=require('node:fs');const path=require('node:path');const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const ROOT=path.resolve(__dirname,'../..'),OUT=path.join(ROOT,'docs/dishwashers/web-qa');fs.mkdirSync(OUT,{recursive:true});
const ORDER=['DUE4BGL1E','DUE1BGL1E','DUE6BGE','DUE6BGL2E','DUE6EWL2E','DEE6BGE','DUE6BGL1E','DUE5BGL1E','DUE6BGL3E','DUE4BGE','DUE1BGLE','DUE5BGL2E','DEE6EWE','DUE5MBL2E','DUB61TBE','DUE6GLE','DUE5BGHE','DUE5BGE','DUE6BGLE','DUE6GLHE','DUE6PFL3E'];
const TARGETS=process.argv.slice(2).filter(x=>ORDER.includes(x));const BASE=process.env.HOUSETWIN_QA_URL||'http://127.0.0.1:4190';const PID='local-dishwasher-qa';const API=`${BASE}/api/projects/${PID}`;
const near=(a,b,t=1e-5)=>assert(Math.abs(a-b)<t,`${a} != ${b}`);
(async()=>{
const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});const context=await browser.newContext({viewport:{width:1600,height:1120}});const page=await context.newPage();const errors=[];const failed=[];page.on('pageerror',e=>errors.push(String(e)));page.on('response',r=>{if(r.status()>=400)failed.push({url:r.url(),status:r.status()});});
const records=[];
async function jsonResponse(response){if(!response.ok())throw new Error(response.status()+' '+await response.text());return response.json();}
async function project(){return jsonResponse(await page.request.get(API));}
async function select(id){await page.locator('button[data-tab="list"]').click();await page.locator(`#pls [data-sel="${id}"]`).click();await page.locator('[data-open]').waitFor({state:'visible',timeout:12000});await page.waitForFunction(()=>{try{return Boolean(JSON.parse(document.querySelector('#integrationDiagnostics')?.textContent).motion)}catch{return false;}});}
async function diag(){return JSON.parse(await page.locator('#integrationDiagnostics').textContent());}
async function waitAngle(angle){await page.waitForFunction(a=>{try{return Math.abs(JSON.parse(document.querySelector('#integrationDiagnostics')?.textContent).motion.door_deg-a)<1e-4}catch{return false;}},angle);return diag();}
async function clickSave(selector){await Promise.all([page.waitForResponse(r=>r.url().endsWith('/dishwasher')&&r.request().method()==='PUT'&&r.status()===200),page.locator(selector).click()]);await page.waitForFunction(()=>document.querySelector('[data-saved]')?.textContent==='이 배치의 상태 저장됨');}
async function shot(sku,name){await page.screenshot({path:path.join(OUT,`${sku}-${name}.png`)});}
try{
for(const sku of TARGETS.length?TARGETS:ORDER){
  const meta=JSON.parse(fs.readFileSync(path.join(ROOT,`models/lg/dishwashers/${sku}/metadata/contract.json`),'utf8'));
  let p=await project();for(const x of p.scene_state.placements)await jsonResponse(await page.request.delete(API+'/placements/'+x.placement_id));
  const a=await jsonResponse(await page.request.post(API+'/placements',{data:{sku,center_xz:[-.5,0],yaw_rad:Math.PI/2,snap:false}}));
  const b=await jsonResponse(await page.request.post(API+'/placements',{data:{sku,center_xz:[.55,.1],yaw_rad:Math.PI/2,snap:false}}));const id=a.placement.placement_id,second=b.placement.placement_id;
  await page.goto(`${BASE}/#/c/${PID}`);await page.reload();await select(id);await page.locator('#focusProduct').click();await page.waitForTimeout(300);
  let d=await waitAngle(0);assert.equal(d.glb.loaded,true);assert(d.dimension_error_mm.every(x=>x<.1));assert(d.motion.finish_colors.every(c=>c.toLowerCase()===meta.finish.hex_approx.toLowerCase()));
  for(const range of await page.locator('[data-rack]').all())assert.equal(await range.isDisabled(),true);
  await shot(sku,'closed');
  await page.locator('[data-door]').focus();await page.locator('[data-door]').press('Home');
  // Set the mid-angle through the actual range input's keyboard events.
  for(let n=0;n<5;n++){
    await page.locator('[data-door]').press('PageUp');
    if(sku===ORDER[0]&&n===2){
      await waitAngle(27);await page.waitForTimeout(2300);
      assert.equal(await page.locator('[data-door]').inputValue(),'27','poll must preserve a focused motion slider');
      assert(await page.locator('[data-door]').evaluate(e=>e===document.activeElement),'poll must preserve slider focus');
    }
  }
  await page.waitForTimeout(200);await waitAngle(45);await shot(sku,'mid');
  await clickSave('[data-open]');d=await waitAngle(90);
  const rackResults={};
  for(const key of Object.keys(meta.motion.preview.rack_travel_m)){
    const range=page.locator(`[data-rack="${key}"]`);assert.equal(await range.isEnabled(),true);await range.focus();await range.press('End');await range.blur();
    await page.waitForFunction(({key,target})=>{try{return Math.abs(JSON.parse(document.querySelector('#integrationDiagnostics').textContent).motion.racks[key]-target)<1e-4}catch{return false;}},{key,target:meta.motion.preview.rack_travel_m[key]});
    rackResults[key]=(await diag()).motion.racks[key];
  }
  await page.locator('#focusProduct').click();await page.locator('[data-open]').focus();await shot(sku,'open-racks');
  await select(second);let independent=await waitAngle(0);assert(Object.values(independent.motion.racks).every(v=>Math.abs(v)<1e-5));await select(id);await waitAngle(90);
  if(meta.motion.auto_open.value){await clickSave('[data-auto]');await waitAngle(10);d=await diag();assert(Object.values(d.motion.racks).every(v=>Math.abs(v)<1e-5));}
  else assert.equal(await page.locator('[data-auto]').count(),0);
  await clickSave('[data-close]');d=await waitAngle(0);assert(Object.values(d.motion.racks).every(v=>Math.abs(v)<1e-5));
  // Save 90°, move and rotate in the editor, then reload from core Service storage.
  await clickSave('[data-open]');await waitAngle(90);
  await page.locator('#placeX').fill('250');
  if(sku===ORDER[0]){await page.waitForTimeout(2300);assert.equal(await page.locator('#placeX').inputValue(),'250','poll must preserve coordinate draft');}
  await page.locator('#placeZ').fill('200');await page.locator('#placeYaw').fill('37');
  const [poseResponse]=await Promise.all([page.waitForResponse(r=>r.url().includes('/placements/'+id)&&r.request().method()==='PATCH'&&r.status()===200),page.locator('#precisePose button[type="submit"]').click()]);
  const poseRequest=poseResponse.request().postDataJSON();near(poseRequest.center_xz[0],.25);near(poseRequest.center_xz[1],.2);near(poseRequest.yaw_rad,37*Math.PI/180);
  const savedNow=(await project()).scene_state.placements.find(p=>p.placement_id===id);near(savedNow.center_xz[0],.25);
  await page.waitForFunction(()=>{try{return Math.abs(JSON.parse(document.querySelector('#integrationDiagnostics').textContent).selected_world.position_m[0]-.25)<1e-5}catch{return false;}});await page.waitForTimeout(300);await page.reload();await select(id);d=await waitAngle(90);
  near(d.selected_world.position_m[0],.25);near(d.selected_world.position_m[2],.2);near(d.selected_world.front[0],Math.cos(37*Math.PI/180));near(d.selected_world.front[2],Math.sin(37*Math.PI/180));
  p=await project();const persisted=p.scene_state.placements.find(x=>x.placement_id===id);near(persisted.dishwasher_state.door_deg,90);near(persisted.center_xz[0],.25);
  const result=await jsonResponse(await page.request.get(API+'/placements/'+id+'/dishwasher'));assert.equal(result.result.sku,sku);assert.notEqual(result.result.verdict,'fit');assert.equal(result.result.domains.motion.verdict,'unknown');
  await page.locator('#focusProduct').click();await shot(sku,'restored');
  const served=await page.request.get(`${BASE}/${meta.asset.file}`);assert(served.ok());const servedHash=createHash('sha256').update(await served.body()).digest('hex');const sourceHash=createHash('sha256').update(fs.readFileSync(path.join(ROOT,'models/lg/dishwashers',sku,'web',sku+'-interactive.glb'))).digest('hex');assert.equal(servedHash,sourceHash);
  records.push({sku,passed:true,final_served_interactive_glb_sha256:servedHash,instance_ids:[id,second],closed_dimensions_mm:d.glb.size_m.map(v=>v*1000),material_hex:d.motion.finish_colors,door_samples_deg:[0,45,90],racks:rank(rackResults),independent_two_instances:true,move_rotate_reload_restore:true,saved_pose:{center_xz:persisted.center_xz,yaw_rad:persisted.yaw_rad},world:d.selected_world,official_rules_result:result.result.verdict,motion_result:result.result.domains.motion.verdict,automatic_drying:meta.motion.auto_open.value?'tested separate 10-degree preview':'correctly absent',screenshots:['closed','mid','open-racks','restored'].map(n=>`${sku}-${n}.png`)});
  fs.writeFileSync(path.join(OUT,'browser-results.json'),JSON.stringify({date:'2026-12-04',actual_housetwin_editor:true,base_url:BASE,synthetic_project:PID,browser:'installed Microsoft Edge / Playwright',completed_skus:records.length,records,errors,failed_requests:failed},null,2));console.log('WEB_QA_PASSED',sku,records.length);
}
assert.equal(errors.length,0,errors.join('\n'));assert.equal(failed.length,0,JSON.stringify(failed));
}catch(error){
  fs.writeFileSync(path.join(OUT,'failure-debug.json'),JSON.stringify({error:String(error),project:await project(),diagnostics:await page.locator('#integrationDiagnostics').textContent().catch(()=>null),inputs:await page.locator('#precisePose input').evaluateAll(es=>es.map(e=>({id:e.id,value:e.value}))).catch(()=>null)},null,2));
  await page.screenshot({path:path.join(OUT,'failure-debug.png')});throw error;
}finally{fs.writeFileSync(path.join(OUT,'browser-run-audit.json'),JSON.stringify({completed:records.length,errors,failed_requests:failed},null,2));await browser.close();}
function rank(v){return v;}
})().catch(e=>{console.error(e);process.exit(1)});
