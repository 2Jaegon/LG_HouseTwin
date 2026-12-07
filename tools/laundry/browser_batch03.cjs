/* Exact new washer meshes in the actual editor: one documented tuple, one unconfirmed tuple. */
const {createRequire}=require('node:module'),req=createRequire(process.env.PLAYWRIGHT_PACKAGE||'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/playwright/package.json');
const {chromium}=req('playwright'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const R=path.resolve(__dirname,'../..'),OUT=path.join(R,'docs/laundry/expansion-60/batch-03/editor'),BASE=process.env.LAUNDRY_QA_URL||'http://127.0.0.1:4197';fs.mkdirSync(OUT,{recursive:true});
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');let owner;
(async()=>{
 owner=await chromium.launchServer({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
 const browser=await chromium.connect(owner.wsEndpoint()),page=await browser.newPage({viewport:{width:1680,height:1100}}),errors=[];page.on('pageerror',e=>errors.push(String(e)));
 const json=async r=>{assert(r.ok(),r.status()+' '+await r.text());return r.json();},rows=[];
 for(const sku of ['FX23GNGR','FX23WNAR']){
  const pid='local-laundry-r6-'+sku.toLowerCase(),api=BASE+'/api/projects/'+pid;
  const read=async id=>json(await page.request.get(api+'/placements/'+id+'/laundry',{maxRetries:2}));
  const put=async(id,data)=>json(await page.request.put(api+'/placements/'+id+'/laundry',{data,maxRetries:2}));
  let project=await json(await page.request.get(api));const w=project.scene_state.placements.find(x=>x.sku===sku),d=project.scene_state.placements.find(x=>x.sku==='RD20ENER');assert(w&&d);
  for(const p of [w,d])await put(p.placement_id,{mode:'standalone',state:{door_deg:0},site:{}});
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
  if(sku==='FX23GNGR'){
   await page.locator('[data-partner]').selectOption(d.placement_id);await page.waitForFunction(()=>document.querySelector('[data-stack-card]')?.dataset.stackStatus==='confirmed');
   assert((await page.locator('[data-stack-kit]').textContent()).includes('WMKITE'));await page.locator('[data-stack-apply]').click();await page.waitForTimeout(600);await select(w.placement_id,sku);
   let s=await read(w.placement_id);assert.equal(s.group.mode,'stacked');assert.equal(s.group.kit,'WMKITE');assert.equal(s.result.compatibility.status,'confirmed');assert.notEqual(s.result.site.status,'fit');assert.equal((await read(d.placement_id)).state.door_deg,120);await shot('documented-stack-preview');
   s=await read(w.placement_id);const signature=s.result.field_context.group_pose_signature;
   await put(w.placement_id,{site:{space:{height:{value_mm:900,pose_signature:signature,source:'measured',verified:true,evidence_ref:'SYNTHETIC lower washer alone does not fit','datum':'synthetic floor to ceiling','point_ids':['floor','ceiling']}}}});s=await read(w.placement_id);assert.equal(s.result.compatibility.status,'confirmed');assert.equal(s.result.site.status,'no_fit');await page.reload();await select(w.placement_id,sku);await shot('compatible-but-height-insufficient');await put(w.placement_id,{site:{}});
   const extra=(await json(await page.request.post(api+'/placements',{data:{sku:'RD25VSR',center_xz:[1.4,1],yaw_rad:Math.PI/2,snap:false}}))).placement;
   const rejected=await page.request.put(api+'/placements/'+w.placement_id+'/laundry',{maxRetries:2,data:{mode:'stacked',partner_id:extra.placement_id,kit:'WMKITE'}});assert.equal(rejected.status(),422);await json(await page.request.delete(api+'/placements/'+extra.placement_id));
  }else{
   await page.locator('[data-partner]').selectOption(d.placement_id);await page.waitForFunction(()=>document.querySelector('[data-stack-card]')?.dataset.stackStatus==='needs_confirmation');assert(await page.locator('[data-stack-apply]').isDisabled());
   const rejected=await page.request.put(api+'/placements/'+w.placement_id+'/laundry',{maxRetries:2,data:{mode:'stacked',partner_id:d.placement_id,kit:'WMKITE'}});assert.equal(rejected.status(),422);await shot('unknown-stack-blocked');
  }
  await json(await page.request.patch(api+'/placements/'+w.placement_id,{data:{center_xz:[.9,.2],yaw_rad:Math.PI/2,snap:false}}));await page.reload();await select(w.placement_id,sku);
  const restored=await read(w.placement_id);assert.equal(restored.group.mode,sku==='FX23GNGR'?'stacked':'parallel');assert.equal(restored.group.kit,sku==='FX23GNGR'?'WMKITE':null);assert.equal(restored.state.door_deg,12);assert.equal((await read(d.placement_id)).state.door_deg,120);assert.deepEqual(restored.members.find(m=>m.placement_id===w.placement_id).center_xz,[.9,.2]);await shot('restored-editor');
  await put(w.placement_id,{mode:'standalone'});const final=await read(w.placement_id);assert.equal(final.group.kit,null);assert(final.members.every(m=>m.elevation_m===0));assert.equal(final.contract.motion.official_max_angle_deg,null);assert.equal(final.contract.motion.preview.physical_collision_eligible,false);
  rows.push({sku,project_id:pid,asset_sha256:assets,closed,opened,standalone_and_parallel:true,independent_doors:true,unknown_stacking_rejected:true,saved_reload_pose_and_skus:true,documented_stacking_preview_verified:sku==='FX23GNGR',documented_kit:sku==='FX23GNGR'?'WMKITE':null,compatible_but_height_insufficient_verified:sku==='FX23GNGR',site_status:final.result.site.status,physical_installation_approved:false});console.log('FX23_EDITOR_VERIFIED',sku);
 }
 assert.deepEqual(errors,[]);fs.writeFileSync(path.join(OUT,'results.json'),JSON.stringify({passed:true,actual_development_editor:true,isolated_copy:true,synthetic_projects:true,rows,errors,appearance_scoring_is_separate:true,field_installation_approval:false},null,2)+'\n');await owner.kill();
})().catch(async e=>{console.error(e);if(owner)await owner.kill();process.exit(1);});
