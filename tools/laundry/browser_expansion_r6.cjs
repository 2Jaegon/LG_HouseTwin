/* Actual development editor and rendered GLBs; synthetic rooms do not approve installation. */
const {createRequire}=require('node:module');
const req=createRequire(process.env.PLAYWRIGHT_PACKAGE||'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/playwright/package.json');
const {chromium}=req('playwright'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const R=path.resolve(__dirname,'../..'),OUT=path.join(R,process.env.LAUNDRY_QA_OUTPUT||'docs/laundry/expansion-60/batch-01/editor');fs.mkdirSync(OUT,{recursive:true});
const BASE=process.env.LAUNDRY_QA_URL||'http://127.0.0.1:4197',SKUS=process.env.LAUNDRY_QA_SKUS?JSON.parse(process.env.LAUNDRY_QA_SKUS):['RD20KNTR','RD21ESER','RD20WSQR','RD20VNR'];
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
let browser,browserServer;
(async()=>{
 browserServer=await chromium.launchServer({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
 browser=await chromium.connect(browserServer.wsEndpoint());
 const page=await browser.newPage({viewport:{width:1680,height:1100}}),errors=[];page.on('pageerror',e=>errors.push(String(e)));
 const json=async r=>{assert(r.ok(),r.status()+' '+await r.text());return r.json();};const rows=[];
 for(const sku of SKUS){
  const pid='local-laundry-r6-'+sku.toLowerCase(),api=BASE+'/api/projects/'+pid;
  const read=async id=>json(await page.request.get(api+'/placements/'+id+'/laundry'));
  const put=async(id,data)=>json(await page.request.put(api+'/placements/'+id+'/laundry',{data,maxRetries:2}));
  let project=await json(await page.request.get(api));const d=project.scene_state.placements.find(p=>p.sku===sku),w=project.scene_state.placements.find(p=>p.sku==='FX25GAR');assert(d&&w);
  for(const p of [w,d])await put(p.placement_id,{mode:'standalone',state:{door_deg:0},site:{}});
  const meta=JSON.parse(fs.readFileSync(path.join(R,'models/lg/laundry',sku,'metadata/contract.json'),'utf8')),assets={};
  for(const kind of ['interactive','closed','open']){
   const served=await page.request.get(BASE+`/models/products/lg-laundry/${sku}-${kind}.glb`);assert(served.ok());
   assets[kind]=sha(await served.body());assert.equal(assets[kind],sha(fs.readFileSync(path.join(R,'models/lg/laundry',sku,'web',`${sku}-${kind}.glb`))));
  }
  async function select(id,expected){
   await page.locator('button[data-tab=list]').click();await page.locator(`#pls [data-sel="${id}"]`).click();
   await page.locator('.laundry-controls [data-camera]').waitFor();
   await page.waitForFunction(s=>{const d=document.querySelector('.laundry-controls')?._diagnostics?.();return d?.asset?.loaded&&d?.motion?.sku===s;},expected);
  }
  const diag=()=>page.locator('.laundry-controls').evaluate(el=>el._diagnostics());
  async function shot(name){await page.locator('[data-camera]').click();await page.waitForTimeout(250);await page.screenshot({path:path.join(OUT,sku+'-'+name+'.png')});}
  async function angle(id,key,expected){const el=page.locator(`[data-door="${id}"]`);await el.focus();await el.press(key);await page.waitForFunction(({id,expected})=>Number(document.querySelector(`[data-angle="${id}"]`)?.textContent?.replace('°',''))===expected,{id,expected});await page.waitForTimeout(500);}
  await page.goto(BASE+'/#/c/'+pid);await select(d.placement_id,sku);
  if(sku.startsWith('RD25')){
   const cover=page.locator('[name="access_service_cover_method"]');await cover.waitFor({state:'attached'});
   await cover.evaluate(el=>{for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;});
   await cover.waitFor();await cover.locator('xpath=ancestor::details[1]').screenshot({path:path.join(OUT,sku+'-service-cover-field.png')});
  }
  let closed=await diag();assert(closed.asset.normalMappedMeshes>=4);assert.deepEqual(closed.motion.finish_colors,[meta.finish.hex_approx]);assert.equal(closed.motion.door_deg,0);await shot('closed-editor');
  assert((await page.locator('[data-stack-verdict]').textContent()).includes('호환 확인 필요'));assert(await page.locator('[data-stack-apply]').isDisabled());
  await angle(d.placement_id,'End',120);await shot('open-editor');let opened=await diag();assert(Math.abs(opened.motion.door_deg-120)<.01);
  await page.locator('.laundry-controls select[data-mode]').selectOption('parallel');await page.locator('[data-partner]').selectOption(w.placement_id);await page.locator('[data-apply-mode]').click();await page.waitForTimeout(800);await select(d.placement_id,sku);
  assert.equal((await read(d.placement_id)).group.mode,'parallel');
  await angle(d.placement_id,'Home',0);await angle(d.placement_id,'PageUp',12); // step=1, native range PageUp is 10% of120.
  await select(w.placement_id,'FX25GAR');await angle(w.placement_id,'End',115);assert.equal((await read(d.placement_id)).state.door_deg,12);
  await select(d.placement_id,sku);await shot('parallel-independent-doors');
  const rejected=await page.request.put(api+'/placements/'+w.placement_id+'/laundry',{maxRetries:2,data:{mode:'stacked',partner_id:d.placement_id,kit:'WMKITG'}});assert.equal(rejected.status(),422);
  let data=await read(d.placement_id);assert.notEqual(data.result.site.status,'fit');assert.equal(data.contract.motion.official_max_angle_deg,null);assert.equal(data.contract.motion.preview.physical_collision_eligible,false);
  const steam=!!meta.installation?.steam_supply;
  await page.locator('[name="access_drawer_method"]').waitFor({state:'attached'});
  if(steam)await page.locator('[name="steam_mode"]').waitFor({state:'attached'});
  else assert.equal(await page.locator('[name="steam_mode"]').count(),0);
  if(steam){
   await page.locator('[name="access_steam_fill_tank_method"]').waitFor({state:'attached'});
   await put(d.placement_id,{site:{products:{[sku]:{steam_water_mode:{mode:'external_hose'}}}}});data=await read(d.placement_id);
   assert.equal(data.result.site.checks.find(c=>c.id===sku+'.water.route').status,'unknown');
   assert.equal(data.result.site.checks.find(c=>c.id===sku+'.drain.route').status,'unknown');
  }
  await json(await page.request.patch(api+'/placements/'+d.placement_id,{data:{center_xz:[.9,.2],yaw_rad:Math.PI/2,snap:false}}));
  await page.reload();await select(d.placement_id,sku);const restored=await read(d.placement_id);assert.equal(restored.group.mode,'parallel');assert.equal(restored.group.kit,null);assert.equal(restored.state.door_deg,12);assert.equal((await read(w.placement_id)).state.door_deg,115);
  assert.deepEqual(restored.members.find(m=>m.placement_id===d.placement_id).center_xz,[.9,.2]);await shot('restored-editor');
  await put(d.placement_id,{mode:'standalone'});data=await read(d.placement_id);assert.equal(data.group.kit,null);assert(data.members.every(m=>m.elevation_m===0));
  rows.push({sku,project_id:pid,asset_sha256:assets,closed,opened,standalone_and_parallel:true,independent_doors:true,unknown_stacking_rejected:true,saved_reload_pose_and_skus:true,steam_supply_specific:steam,site_status:data.result.site.status,physical_installation_approved:false});
  console.log('R6_EDITOR_VERIFIED',sku);
 }
 assert.deepEqual(errors,[]);fs.writeFileSync(path.join(OUT,'results.json'),JSON.stringify({passed:true,actual_development_editor:true,isolated_copy:true,synthetic_projects:true,rows,errors,appearance_scoring_is_separate:true,field_installation_approval:false},null,2));await browserServer.kill();
})().catch(async e=>{console.error(e);if(browserServer)await browserServer.kill();process.exit(1);});
