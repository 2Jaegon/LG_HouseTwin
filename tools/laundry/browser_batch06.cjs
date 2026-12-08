/* Exact new 770mm FG washer meshes in the actual editor; every unconfirmed stack stays blocked. */
const {createRequire}=require('node:module'),req=createRequire(process.env.PLAYWRIGHT_PACKAGE||'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/playwright/package.json');
const {chromium}=req('playwright'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const R=path.resolve(__dirname,'../..'),OUT=path.join(R,'docs/laundry/expansion-60/batch-06/editor'),BASE=process.env.LAUNDRY_QA_URL||'http://127.0.0.1:4197';fs.mkdirSync(OUT,{recursive:true});
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');let owner;
(async()=>{
 owner=await chromium.launchServer({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
 const browser=await chromium.connect(owner.wsEndpoint()),page=await browser.newPage({viewport:{width:1680,height:1100}}),errors=[];page.on('pageerror',e=>errors.push(String(e)));
 const json=async r=>{assert(r.ok(),r.status()+' '+await r.text());return r.json();},rows=[];
 for(const sku of ['F17NTPR']){
  const pid='local-laundry-r6-'+sku.toLowerCase(),api=BASE+'/api/projects/'+pid;
  const read=async id=>json(await page.request.get(api+'/placements/'+id+'/laundry',{maxRetries:2}));
  const put=async(id,data)=>json(await page.request.put(api+'/placements/'+id+'/laundry',{data,maxRetries:2}));
  let project=await json(await page.request.get(api));const w=project.scene_state.placements.find(x=>x.sku===sku),d=project.scene_state.placements.find(x=>x.sku==='RD20ENER');assert(w&&d);
  for(const p of [w,d])await put(p.placement_id,{mode:'standalone',state:{door_deg:0},site:{}});
  // A repeatable fixture must actually move; the previous QA run may already
  // have saved the eventual target position.
  await json(await page.request.patch(api+'/placements/'+w.placement_id,{data:{center_xz:[0,0],yaw_rad:0,snap:false}}));
  await json(await page.request.patch(api+'/placements/'+d.placement_id,{data:{center_xz:[0,-1.6],yaw_rad:0,snap:false}}));
  const meta=JSON.parse(fs.readFileSync(path.join(R,'models/lg/laundry',sku,'metadata/contract.json'),'utf8')),assets={};
  for(const kind of ['interactive','closed','open']){const response=await page.request.get(BASE+`/models/products/lg-laundry/${sku}-${kind}.glb`);assert(response.ok());assets[kind]=sha(await response.body());assert.equal(assets[kind],sha(fs.readFileSync(path.join(R,'models/lg/laundry',sku,'web',sku+'-'+kind+'.glb'))));}
  async function select(id,expected){await page.locator('button[data-tab=list]').click();await page.locator(`#pls [data-sel="${id}"]`).click();await page.waitForFunction(s=>{const d=document.querySelector('.laundry-controls')?._diagnostics?.();return d?.asset?.loaded&&d?.motion?.sku===s;},expected);}
  async function angle(id,key,value){const e=page.locator(`[data-door="${id}"]`);await e.focus();await e.press(key);await page.waitForFunction(({id,value})=>Number(document.querySelector(`[data-angle="${id}"]`)?.textContent?.replace('°',''))===value,{id,value});await page.waitForTimeout(400);}
  async function shot(name){await page.locator('.laundry-controls [data-camera]').click();await page.waitForTimeout(200);await page.screenshot({path:path.join(OUT,sku+'-'+name+'.png')});}
  const diag=()=>page.locator('.laundry-controls').evaluate(el=>el._diagnostics());
  await page.goto(BASE+'/#/c/'+pid);await select(w.placement_id,sku);const closed=await diag();assert(closed.asset.normalMappedMeshes>=4);assert.deepEqual(closed.motion.finish_colors,[meta.finish.hex_approx]);await shot('closed-editor');
  await angle(w.placement_id,'End',115);const opened=await diag();await shot('open-editor');
  await page.locator('.laundry-controls select[data-mode]').selectOption('parallel');await page.locator('[data-partner]').selectOption(d.placement_id);await page.locator('[data-apply-mode]').click();await page.waitForTimeout(600);await select(w.placement_id,sku);
  await angle(w.placement_id,'Home',0);await angle(w.placement_id,'PageUp',12);await select(d.placement_id,'RD20ENER');await angle(d.placement_id,'End',120);assert.equal((await read(w.placement_id)).state.door_deg,12);await select(w.placement_id,sku);await shot('parallel-independent-doors');

   await page.locator('[data-partner]').selectOption(d.placement_id);await page.waitForFunction(()=>document.querySelector('[data-stack-card]')?.dataset.stackStatus==='needs_confirmation');assert(await page.locator('[data-stack-apply]').isDisabled());
   const rejected=await page.request.put(api+'/placements/'+w.placement_id+'/laundry',{maxRetries:2,data:{mode:'stacked',partner_id:d.placement_id,kit:'WMKITE'}});assert.equal(rejected.status(),422);await shot('unknown-stack-blocked');
  const current=await read(w.placement_id),sig=current.result.field_context.pose_signatures[sku];
  const power={source:'field_confirmed',verified:true,evidence_ref:'SYNTHETIC exception review',datum:'synthetic dedicated outlet fixture',point_ids:['outlet1'],voltage_v:220,grounded:true,dedicated_outlet:false,connection_verified:true,hidden_wiring_confirmed:true,outlet_id:'synthetic1',circuit_id:'syntheticC1'};
  await put(w.placement_id,{site:{products:{[sku]:{observation_pose_signature:sig,power}}}});const pending=(await read(w.placement_id)).result.site.checks.find(x=>x.id===sku+'.power.connection');assert.equal(pending.status,'unknown');assert(pending.official_sources.some(x=>x.pdf_page===5));await put(w.placement_id,{site:{products:{[sku]:{observation_pose_signature:sig,power:{...power,grounded:false,dedicated_outlet:true}}}}});
  const professional=(await read(w.placement_id)).result.site.checks.find(x=>x.id===sku+'.power.connection');assert.equal(professional.status,'unknown');assert(professional.official_sources.some(x=>x.pdf_page===33));await put(w.placement_id,{site:{}});
  const obs={source:'field_confirmed',verified:true,evidence_ref:'SYNTHETIC hose retainer fixture',datum:'synthetic marked rear retainer',point_ids:['retainer1']};
  await put(w.placement_id,{site:{products:{[sku]:{survey_metadata:obs,observation_pose_signature:sig,connections:{drain:{condition:{...obs,rear_retainer_intact:false}}}}}}});
  let ret=(await read(w.placement_id)).result.site.checks.find(x=>x.id===sku+'.drain.rear_retainer');assert.equal(ret.status,'no_fit');assert.equal(ret.source.pdf_page,35);
  await page.reload();await select(w.placement_id,sku);assert.equal(await page.locator('[name=drain_retainer]').inputValue(),'false');
  await page.locator('[name=drain_retainer]').evaluate(el=>{for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;});
  await page.locator('[name=drain_retainer]').selectOption('true');await page.locator('[name=record_current]').check();await page.locator('[data-save-field]').click();
  await page.waitForFunction(s=>document.querySelector('[data-field-check="'+s+'.drain.rear_retainer"]')?.closest('[data-field-status]')?.dataset.fieldStatus==='pass',sku);
  ret=(await read(w.placement_id)).result.site.checks.find(x=>x.id===sku+'.drain.rear_retainer');assert.equal(ret.status,'pass');
  await page.reload();await select(w.placement_id,sku);assert.equal(await page.locator('[name=drain_retainer]').inputValue(),'true');await shot('retainer-field-form');
  await page.locator('[name=wall_rear]').evaluate(el=>{for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;});
  await page.locator('[name=wall_rear]').fill('19.9');await page.locator('[name=record_current]').check();await page.locator('[data-save-field]').click();
  await page.waitForFunction(s=>document.querySelector('[data-field-check="'+s+'.wall.rear"]')?.closest('[data-field-status]')?.dataset.fieldStatus==='no_fit',sku);
  let wall=(await read(w.placement_id)).result.site.checks.find(x=>x.id===sku+'.wall.rear');assert.equal(wall.comparison.required,20);assert.equal(wall.source.pdf_page,32);
  await page.locator('[name=wall_rear]').evaluate(el=>{for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;});await page.locator('[name=wall_rear]').fill('20');await page.locator('[name=record_current]').check();await page.locator('[data-save-field]').click();
  await page.waitForFunction(s=>document.querySelector('[data-field-check="'+s+'.wall.rear"]')?.closest('[data-field-status]')?.dataset.fieldStatus==='pass',sku);await page.reload();await select(w.placement_id,sku);assert.equal(await page.locator('[name=wall_rear]').inputValue(),'20');await shot('rear-gap-boundary-form');

  await json(await page.request.patch(api+'/placements/'+w.placement_id,{data:{center_xz:[.9,.2],yaw_rad:Math.PI/2,snap:false}}));await page.reload();await select(w.placement_id,sku);
  const restored=await read(w.placement_id);assert.equal(restored.result.site.checks.find(x=>x.id===sku+'.drain.rear_retainer').status,'unknown');assert.equal(restored.result.site.checks.find(x=>x.id===sku+'.wall.rear').status,'unknown');assert.equal(restored.group.mode,'parallel');assert.equal(restored.group.kit,null);assert.equal(restored.state.door_deg,12);assert.equal((await read(d.placement_id)).state.door_deg,120);assert.deepEqual(restored.members.find(m=>m.placement_id===w.placement_id).center_xz,[.9,.2]);await shot('restored-editor');
  await put(w.placement_id,{mode:'standalone'});const final=await read(w.placement_id);assert.equal(final.group.kit,null);assert(final.members.every(m=>m.elevation_m===0));assert.equal(final.contract.motion.official_max_angle_deg,null);assert.equal(final.contract.motion.preview.physical_collision_eligible,false);
  rows.push({sku,project_id:pid,asset_sha256:assets,closed,opened,standalone_and_parallel:true,independent_doors:true,unknown_stacking_rejected:true,saved_reload_pose_and_skus:true,documented_stacking_preview_verified:false,documented_kit:null,compatible_but_height_insufficient_verified:false,site_status:final.result.site.status,rear_gap_20mm_ui_boundary_save_reload:true,professional_grounding_alternative_pending:true,rear_retainer_ui_save_reload_and_move_recheck:true,model_specific_power_exception_remains_unverified:true,physical_installation_approved:false});console.log('FG_EDITOR_VERIFIED',sku);
 }
 assert.deepEqual(errors,[]);fs.writeFileSync(path.join(OUT,'results.json'),JSON.stringify({passed:true,actual_development_editor:true,isolated_copy:true,synthetic_projects:true,rows,errors,appearance_scoring_is_separate:true,field_installation_approval:false},null,2)+'\n');await owner.kill();
})().catch(async e=>{console.error(e);if(owner)await owner.kill();process.exit(1);});
