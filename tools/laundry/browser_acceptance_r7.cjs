// Actual local 8010 editor acceptance. Every mutation is confined to the newly seeded QA project.
// Run only after the parent confirms that the final host payload is installed.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {createRequire}=require('node:module');
const ROOT=path.resolve(__dirname,'../..'),OUT=path.join(ROOT,'docs/laundry/rear-r7/editor');
const BASE='http://localhost:8010',ORIGINS=new Set([BASE,'http://127.0.0.1:8010']);
const marker=JSON.parse(fs.readFileSync(process.env.LAUNDRY_R7_QA_MARKER||path.join(ROOT,'tmp/host-r7/actual-8010-qa-private.json'),'utf8'));
assert(marker.new_synthetic_project===true&&Array.isArray(marker.items)&&marker.items.length===56);
assert(/^p_\d+$/.test(marker.project_id)&&!['p_001','p_002'].includes(marker.project_id));
assert.equal(new Set(marker.items.map(x=>x.sku)).size,56);assert.equal(new Set(marker.items.map(x=>x.placement_id)).size,56);
const PID=marker.project_id,privateUrl=new URL(marker.customer_url);
assert(ORIGINS.has(privateUrl.origin));assert(privateUrl.hash.startsWith('#/c/'+PID+'?'));
const token=new URLSearchParams(privateUrl.hash.split('?')[1]||'').get('t');assert(token);
const safe=value=>String(value).replaceAll(token,'[redacted]').replace(/([?&]t=)[^&#\s"']+/g,'$1[redacted]');
const hash=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const write=(name,value)=>{const text=safe(JSON.stringify(value,null,2))+'\n';assert(!text.includes(token));fs.writeFileSync(path.join(OUT,name),text);};
const req=createRequire(process.env.PLAYWRIGHT_PACKAGE||'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/playwright/package.json');
const {chromium}=req('playwright');
const API=BASE+'/api/projects/'+PID,QA_URL=BASE+'/#/c/'+PID+'?t='+encodeURIComponent(token);
const skuItems=new Map(marker.items.map(x=>[x.sku,x]));
const categories=new Map(marker.items.map(x=>[x.sku,JSON.parse(fs.readFileSync(path.join(ROOT,'models/lg/laundry',x.sku,'metadata/contract.json'),'utf8')).category]));
const ids=()=>marker.items.map(x=>x.placement_id);
const closeEnough=(a,b,eps=1e-5)=>Math.abs(a-b)<=eps;
const summary={passed:false,run_started_at_utc:new Date().toISOString(),actual_editor_origin:BASE,project_id:PID,new_synthetic_project:true,original_projects_accessed:false,
  verified_model_skus:0,verified_actual_controllers:0,physical_installation_approved:false,operational_deployment:false,
  real_purchase_performed:false,models:[],official_stacks:[],negative_cases:[],cold_context_runs:[],other_appliances:[],errors:[]};
let activePage,browser;
const manifestFile=path.join(ROOT,'integration/laundry/host-r7/manifest.json');
const HOST_SOURCES=['js/laundrypanel.js','js/rigs/laundry.js','js/viewer.js','js/remodel.js','js/guide.js','sw.js'];
const HOST_ROOT=path.resolve(process.env.LAUNDRY_R7_HOST_ROOT||'C:/Users/aicam/Documents/Codex/2026-12-07/https-github-com-2jaegon-lg-housetwin-2/work/LG_HouseTwin');
let expectedExtraCount=0;
fs.mkdirSync(OUT,{recursive:true});
function checkpoint(stage){
  write(stage.startsWith('motion')?'checkpoint-motion.json':'checkpoint-cases.json',{
    passed:false,stage_passed:true,final_acceptance_complete:false,stage,actual_editor_origin:BASE,project_id:PID,
    new_synthetic_project:true,manifest_sha256:hash(fs.readFileSync(manifestFile)),source_host_hashes:summary.source_host_hashes,installed_host_file_hashes:summary.installed_host_file_hashes,
    source_and_actual_host_assets:summary.models.map(model=>({sku:model.sku,source_canonical_sha256:model.source_canonical_sha256,host_asset:model.host_asset,host_http_sha256:model.host_http_sha256})),
    motion_complete:summary.motion_complete===true,summary
  });
}
function fingerprintInstalledHost(){
  const manifest=JSON.parse(fs.readFileSync(manifestFile,'utf8')),files={};
  for(const [name,rule] of Object.entries(manifest.files)){
    const target=path.resolve(HOST_ROOT,name),relative=path.relative(HOST_ROOT,target);assert(relative&&!relative.startsWith('..')&&!path.isAbsolute(relative));
    const actual=hash(fs.readFileSync(target));assert.equal(actual,rule.after_sha256,'Installed host file '+name);files[name]=actual;
  }
  return files;
}
function expectedHostSource(filename){
  const payload=path.join(ROOT,'integration/laundry/host-r7/payload/apps/web',filename);
  return fs.readFileSync(fs.existsSync(payload)?payload:path.join(HOST_ROOT,'apps/web',filename));
}

function guardedUrl(suffix=''){
  assert(typeof suffix==='string'&&(suffix===''||suffix.startsWith('/'))&&!suffix.includes('..')&&!suffix.includes('?'));
  const url=new URL(API+suffix);assert(ORIGINS.has(url.origin));
  assert(url.pathname==='/api/projects/'+PID||url.pathname.startsWith('/api/projects/'+PID+'/'));
  assert.equal(url.pathname.match(/^\/api\/projects\/([^/]+)/)[1],PID);return url.href;
}
async function projectRequest(context,suffix='',method='GET',data){
  const response=await context.request.fetch(guardedUrl(suffix),{method,data,headers:{'X-Share-Token':token},timeout:90000});
  assert(response.ok(),safe(method+' '+suffix+' HTTP '+response.status()+' '+(await response.text()).slice(0,500)));
  return response.json();
}
async function staticGet(context,pathname){
  assert(/^\/(?:models\/products\/|js\/|sw\.js$|api\/catalog(?:\?|$))/.test(pathname));
  const url=new URL(pathname,BASE);assert(ORIGINS.has(url.origin));assert(!url.pathname.includes('/api/projects/'));
  const response=await context.request.get(url.href,{timeout:90000});assert(response.ok(),'Static HTTP '+response.status()+' '+url.pathname);return response;
}
async function newContext(){
  const context=await browser.newContext({viewport:{width:1700,height:1150},serviceWorkers:'allow'});
  await context.addInitScript(()=>localStorage.setItem('lgb.tour.v1','1'));
  const blocked=[];
  await context.route('**/*',route=>{
    const request=route.request(),url=new URL(request.url()),pid=url.pathname.match(/^\/api\/projects\/([^/]+)/)?.[1];
    if(!ORIGINS.has(url.origin)||(pid&&decodeURIComponent(pid)!==PID)||(!['GET','HEAD','OPTIONS'].includes(request.method())&&!pid)){
      blocked.push({origin:url.origin,path:url.pathname,method:request.method()});return route.abort('blockedbyclient');
    }
    return route.continue();
  });
  return {context,blocked};
}
async function openPage(context,expectedCount){
  const page=await context.newPage();activePage=page;page.setDefaultTimeout(30000);
  const errors=[],assets=new Map(),pending=[],doorEvents=[],benefitEvents=[];page.__doorEvents=doorEvents;page.__benefitEvents=benefitEvents;const doorRequestMap=new WeakMap();
  page.on('pageerror',error=>errors.push(safe(error.stack||error.message)));
  page.on('request',request=>{
    const pathname=new URL(request.url()).pathname;if(!pathname.endsWith('/laundry-doors')||request.method()!=='PUT')return;
    const event={placement_id:pathname.split('/').at(-2),method:'PUT',requested_state:request.postDataJSON()?.state,started_ms:Date.now(),completed:false};
    doorEvents.push(event);doorRequestMap.set(request,event);console.log('DOOR_API',request.method(),pathname,request.postData()||'');
  });
  page.on('response',response=>{
    if(new URL(response.url()).pathname==='/api/projects/'+PID+'/benefits/estimate'&&response.request().method()==='POST'){
      pending.push(response.json().then(body=>benefitEvents.push({requested_models:response.request().postDataJSON()?.models??null,http_status:response.status(),per_model_skus:(body.per_model||[]).map(row=>row.sku),catalog_total_price:body.catalog_total_price,available:body.available,fallback_used:body.fallback_used})).catch(error=>errors.push(safe(error.message))));
    }
    const event=doorRequestMap.get(response.request());if(event){
      pending.push(response.json().then(body=>Object.assign(event,{completed:true,http_status:response.status(),elapsed_ms:Date.now()-event.started_ms,saved_state:body.state,preview_only:body.preview_only,physical_collision_eligible:body.physical_collision_eligible})).catch(error=>Object.assign(event,{completed:true,response_error:safe(error.message)})));
    }
    const url=new URL(response.url());if(!ORIGINS.has(url.origin)||!/^\/models\/products\/[^/]+\.glb$/.test(url.pathname))return;
    pending.push(response.body().then(bytes=>assets.set(path.posix.basename(url.pathname),{sha256:hash(bytes),bytes:bytes.length})).catch(error=>errors.push(safe(error.message))));
  });
  console.log('R7 cold page opening');await page.goto(QA_URL,{waitUntil:'domcontentloaded'});
  await page.waitForFunction(n=>window.__lgbScene?.().length===n,expectedCount,{timeout:120000});
  await page.evaluate(id=>{const p=window.__lgbScene().find(p=>p.placement_id===id);if(p)window.__lgbCam?.({pos:[p.center_xz[0]+2.3,2.8,p.center_xz[1]+3.2],target:[p.center_xz[0],.85,p.center_xz[1]]});},marker.items[0].placement_id);
  for(const item of marker.items)await page.waitForFunction(id=>!!window.__lgbDoors?.(id)?.parts?.length,item.placement_id,{timeout:90000});console.log('R7 all56 controllers ready');
  await Promise.all(pending);await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));return {page,errors,assets,pending};
}
async function waitUi(page,id,sku,expectedDoors){
  await page.evaluate(id=>window.__lgbSelect(id),id);
  await page.locator('[data-laundry-panel]').waitFor({timeout:30000});
  await page.waitForFunction(({sku,n})=>{
    const inputs=[...document.querySelectorAll('[data-laundry-door-input]')];
    return inputs.length===n&&inputs.some(input=>(input.getAttribute('aria-label')||'').startsWith(sku+' '));
  },{sku,n:expectedDoors},{timeout:30000});
  await page.waitForFunction(()=>{const panel=document.querySelector('[data-laundry-panel]');return panel&&!panel.textContent.includes('공식 호환 조합을 확인하는 중');},null,{timeout:45000});
  await focusProduct(page,id);
}
async function focusProduct(page,id){
  await page.evaluate(id=>{
    const p=window.__lgbScene().find(p=>p.placement_id===id),part=window.__lgbDoors(id)?.parts.find(p=>p.kind==='door'),node=part&&window.__lgbDoorNode(id,part.id);if(!p||!node)return;
    const a=node.body.yaw,f=[Math.sin(a),Math.cos(a)],r=[Math.cos(a),-Math.sin(a)],h=p.size_m[1],base=p.base_m||0;
    window.__lgbCam({pos:[p.center_xz[0]+f[0]*2.9+r[0]*1.2,base+h*.7+1.2,p.center_xz[1]+f[1]*2.9+r[1]*1.2],target:[p.center_xz[0],base+h*.52,p.center_xz[1]]});
  },id);
}
async function setDoor(page,id,sku,part,value){
  const door=await page.evaluate(({id,part})=>window.__lgbDoors(id).parts.find(p=>p.id===part),{id,part});assert(door);
  const input=page.getByRole('slider',{name:sku+' '+door.label+' 각도',exact:true});await input.waitFor();console.log('SET_DOOR_UI',sku,part,value);
  const current=await page.evaluate(({id,part})=>window.__lgbDoors(id).state[part],{id,part});
  if(closeEnough(current,value)&&closeEnough(Number(await input.inputValue()),value)){
    const stored=await projectRequest(page.context(),'/placements/'+id+'/laundry-doors');
    if(closeEnough(stored.state[part],value))return stored;
  }
  const requestPath='/api/projects/'+PID+'/placements/'+id+'/laundry-doors';
  const response=page.waitForResponse(r=>{
    if(new URL(r.url()).pathname!==requestPath||r.request().method()!=='PUT')return false;
    try{return closeEnough(r.request().postDataJSON()?.state?.[part],value);}catch{return false;}
  },{timeout:180000});response.catch(()=>{});
  const event=await page.evaluate(async({label,value,id,part})=>{
    const deadline=Date.now()+45000;
    while(Date.now()<deadline){
      const el=[...document.querySelectorAll('[data-laundry-door-input]')].find(el=>el.getAttribute('aria-label')===label);
      if(el?.isConnected){el.focus();el.value=String(value);el.dispatchEvent(new Event('input',{bubbles:true}));
        if(Math.abs((window.__lgbDoors(id)?.state?.[part]??-999)-value)<.001)return {connected:el.isConnected,value:el.value,actual_controller_updated:true};
      }
      await new Promise(resolve=>setTimeout(resolve,25));
    }
    throw new Error('Fresh individual UI did not update actual controller '+label);
  },{label:sku+' '+door.label+' 각도',value,id,part});assert(event&&closeEnough(Number(event.value),value));
  const saved=await response;assert(saved.ok(),sku+' door save '+saved.status());const body=await saved.json();
  assert(closeEnough(body.state[part],value));assert.equal(body.preview_only,true);assert.equal(body.physical_collision_eligible,false);
  await page.waitForFunction(({id,part,value})=>{
    const doors=window.__lgbDoors(id),node=window.__lgbDoorNode(id,part);
    return node&&Math.abs((doors?.state?.[part]??-999)-value)<.001&&Math.abs(node.rot[1]+value*Math.PI/180)<.008;
  },{id,part,value},{timeout:20000});
  return body;
}
async function screenshot(page,name,item){
  if(item){
    const group=await page.evaluate(id=>window.__lgbScene().filter(x=>x.placement_id===id||x.stack_on===id),item.placement_id),p=group.find(x=>x.placement_id===item.placement_id);
    const node=await page.evaluate(id=>window.__lgbDoorNode(id,window.__lgbDoors(id).parts.find(p=>p.kind==='door').id),item.placement_id);
    const a=node.body.yaw,front=[Math.sin(a),Math.cos(a)],right=[Math.cos(a),-Math.sin(a)],base=Math.min(...group.map(row=>row.base_m||0)),h=Math.max(...group.map(row=>(row.base_m||0)+row.size_m[1]))-base;
    const distance=h>1.5?4.5:2.9,side=h>1.5?1.0:1.2;
    await page.evaluate(c=>window.__lgbCam(c),{pos:[p.center_xz[0]+front[0]*distance+right[0]*side,base+h*.7+1.2,p.center_xz[1]+front[1]*distance+right[1]*side],target:[p.center_xz[0],base+h*.52,p.center_xz[1]]});
  }
  await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
  await page.screenshot({path:path.join(OUT,name+'.png')});
}
async function responseFor(page,suffix,action,method='POST',predicate=()=>true){
  const target=new URL(guardedUrl(suffix)).pathname;
  const response=page.waitForResponse(r=>new URL(r.url()).pathname===target&&r.request().method()===method&&predicate(r.request().postDataJSON()),{timeout:180000});response.catch(()=>{});
  await action();const result=await response;assert(result.ok(),method+' '+suffix+' '+result.status());return result.json();
}
async function waitRestoredMotion(page,context,models){
  const saved=(await projectRequest(context)).scene_state;
  const expected=models.map(model=>({id:model.placement_id,sku:model.sku,state:Object.fromEntries(model.parts.map(part=>[part.id,saved.placements.find(row=>row.placement_id===model.placement_id)?.laundry_door_state?.[part.id]??0]))}));
  await page.waitForFunction(expected=>expected.every(item=>Object.entries(item.state).every(([part,value])=>{
    const controller=window.__lgbDoors?.(item.id),node=window.__lgbDoorNode?.(item.id,part);return controller&&node&&Math.abs((controller.state[part]??-999)-value)<.001&&Math.abs(node.rot[1]+value*Math.PI/180)<.008;
  })),expected,{timeout:90000});
  return expected.map(item=>({sku:item.sku,server_state:item.state,actual_controller_and_node_restored:true}));
}
async function inspectInstallation(page,plan){
  return page.evaluate(async plan=>{
    const out=[];
    for(const item of plan){
      window.__lgbSelect(item.id);const deadline=Date.now()+30000;
      while(![...document.querySelectorAll('[data-laundry-door-input]')].some(el=>(el.getAttribute('aria-label')||'').startsWith(item.sku+' '))){if(Date.now()>deadline)throw new Error('Inspector not ready '+item.sku);await new Promise(resolve=>setTimeout(resolve,20));}
      const inspector=document.querySelector('#insp'),card=inspector?.querySelector('.fit-card'),heading=card?.querySelector('h3')?.textContent||'',cardText=card?.textContent||'';
      if(!card||card.classList.contains('v-fit')||/설치 가능합니다/.test(heading))throw new Error('Unverified field conditions incorrectly shown fit '+item.sku);
      if(!/확인|점검|정보|부적합|어려워/.test(cardText))throw new Error('Missing installation pending reason '+item.sku);
      const badge=document.querySelector('#fitBadge'),badgeText=badge&&!badge.hidden?badge.textContent||'':'';
      if(/설치가? 가능합니다|배치가? 가능합니다/.test(badgeText))throw new Error('Unverified field conditions incorrectly shown fit in scene badge '+item.sku);
      const warnings=[...inspector.querySelectorAll('.dims-basis .warn')].map(el=>el.textContent);
      if(warnings.length)throw new Error('Open-door range confused with closed dimension '+item.sku+' '+warnings.join(' '));
      const open=item.parts.some(part=>part.value>0),text=inspector.textContent||'',rangeLabel=/개폐.{0,15}범위|문.{0,15}열림.{0,15}범위|문.{0,8}열림.{0,8}포함/.test(text);
      if(open&&!rangeLabel)throw new Error('Open-door range label missing '+item.sku);
      out.push({sku:item.sku,header:heading,status_class:card.className,scene_badge:badgeText,unverified_field_not_fit:true,no_false_closed_dimension_warning:true,open_range_label:open?rangeLabel:null});
    }
    return out;
  },plan);
}
async function batchDoorPhase(page,context,models,phase,valueOf){
  const before=(await projectRequest(context)).scene_state,firstEvent=page.__doorEvents.length;
  const plan=models.map(model=>({id:model.placement_id,sku:model.sku,parts:model.parts.map((part,index)=>({id:part.id,label:part.label,value:valueOf(part,index,model),saved_before:before.placements.find(row=>row.placement_id===model.placement_id)?.laundry_door_state?.[part.id]??0}))}));
  const ui=await page.evaluate(async plan=>{
    const completed=[];
    for(const item of plan){
      window.__lgbSelect(item.id);
      const deadline=Date.now()+30000;
      const lookup=part=>[...document.querySelectorAll('[data-laundry-door-input]')].find(el=>el.getAttribute('aria-label')===item.sku+' '+part.label+' 각도');
      while(!item.parts.every(part=>lookup(part))){if(Date.now()>deadline)throw new Error('Individual door UI missing for '+item.sku);await new Promise(resolve=>setTimeout(resolve,20));}
      const p=window.__lgbScene().find(p=>p.placement_id===item.id),n=window.__lgbDoorNode(item.id,item.parts[0].id),a=n.body.yaw,f=[Math.sin(a),Math.cos(a)],r=[Math.cos(a),-Math.sin(a)],h=p.size_m[1],base=p.base_m||0;
      window.__lgbCam({pos:[p.center_xz[0]+f[0]*2.9+r[0]*1.2,base+h*.7+1.2,p.center_xz[1]+f[1]*2.9+r[1]*1.2],target:[p.center_xz[0],base+h*.52,p.center_xz[1]]});
      const changed=[];
      for(const part of item.parts){
        const input=lookup(part);if(!input?.isConnected)throw new Error('Fresh range missing for '+item.sku);
        if(Math.abs(Number(input.value)-part.value)>.001||Math.abs((window.__lgbDoors(item.id).state[part.id]??-999)-part.value)>.001||Math.abs(part.saved_before-part.value)>.001){input.focus();input.value=String(part.value);input.dispatchEvent(new Event('input',{bubbles:true}));changed.push(part.id);}
        const state=window.__lgbDoors(item.id).state;if(Math.abs(state[part.id]-part.value)>.001)throw new Error('UI did not change actual controller '+item.sku+' '+part.id);
      }
      completed.push({sku:item.sku,changed_parts:changed});
    }
    return completed;
  },plan);
  await page.waitForFunction(plan=>plan.every(item=>item.parts.every(part=>{
    const n=window.__lgbDoorNode(item.id,part.id);return n&&Math.abs(n.rot[1]+part.value*Math.PI/180)<.008;
  })),plan,{timeout:90000});
  const expectedWrites=ui.reduce((count,item)=>count+item.changed_parts.length,0),queueDeadline=Date.now()+Math.max(180000,expectedWrites*6000+90000);
  let writes=[];
  while(Date.now()<queueDeadline){
    writes=page.__doorEvents.slice(firstEvent);if(writes.length>=expectedWrites&&writes.every(event=>event.completed))break;
    await new Promise(resolve=>setTimeout(resolve,1000));
  }
  const queueRecord={phase,expected_ui_writes:expectedWrites,observed_http_writes:writes.length,writes,deadline_ms:Math.max(180000,expectedWrites*6000+90000)};
  write('door-queue-'+phase+'.json',queueRecord);
  assert.equal(writes.length,expectedWrites,'All individual UI input events must enqueue a PUT '+phase);
  assert(writes.every(event=>event.completed&&event.http_status===200&&!event.response_error),'Every queued PUT must complete successfully '+phase);
  for(const event of writes){assert.deepEqual(event.saved_state,event.requested_state);assert.equal(event.preview_only,true);assert.equal(event.physical_collision_eligible,false);}
  const state=(await projectRequest(context)).scene_state;
  const mismatches=plan.flatMap(item=>item.parts.filter(part=>!closeEnough(state.placements.find(p=>p.placement_id===item.id)?.laundry_door_state?.[part.id]??0,part.value)).map(part=>({sku:item.sku,part:part.id,expected:part.value,actual:state.placements.find(p=>p.placement_id===item.id)?.laundry_door_state?.[part.id]??0})));
  write('server-states-'+phase+'.json',{phase,all_models_verified:models.length,mismatches,physical_installation_approved:false});
  assert.deepEqual(mismatches,[],'Stored door states after successful UI save queue '+phase);
  const inspectorChecks=await inspectInstallation(page,plan);
  const nodes=await page.evaluate(plan=>plan.map(item=>({sku:item.sku,states:Object.fromEntries(item.parts.map(part=>[part.id,{value:window.__lgbDoors(item.id).state[part.id],rotation_y:window.__lgbDoorNode(item.id,part.id).rot[1]}]))})),plan);
  for(const model of models){
    const result=summary.models.find(row=>row.sku===model.sku),actual=nodes.find(row=>row.sku===model.sku),stored=state.placements.find(row=>row.placement_id===model.placement_id);
    assert.notEqual(stored.verdict,'fit','Unverified laundry field API verdict '+model.sku);
    (result.angle_phases??={})[phase]={actual_controller_states:actual.states,server_state:Object.fromEntries(model.parts.map(part=>[part.id,stored.laundry_door_state?.[part.id]??0])),api_installation_verdict:stored.verdict,api_laundry_reasons:(stored.reasons||[]).filter(reason=>reason.code?.startsWith('laundry')),ui_changed_parts:ui.find(row=>row.sku===model.sku).changed_parts,inspector:inspectorChecks.find(row=>row.sku===model.sku)};
    result.server_state=Object.fromEntries(model.parts.map(part=>[part.id,stored.laundry_door_state?.[part.id]??0]));
  }
  console.log('R7 actual UI angle phase',phase,models.length+' models','controller rotations + server state verified');
  summary.completed_angle_phases=[...new Set([...(summary.completed_angle_phases||[]),phase])];checkpoint('motion-'+phase);
}
function sameSkuIds(state){
  for(const item of marker.items)assert.equal(state.placements.find(x=>x.placement_id===item.placement_id)?.sku,item.sku,'Preserve '+item.sku);
  assert.equal(state.placements.length,56+expectedExtraCount);
}
async function verifyPurchaseTotals(page,context){
  const products=await (await staticGet(context,'/api/catalog')).json(),catalog=new Map(products.map(product=>[product.sku,product]));
  const state=(await projectRequest(context)).scene_state,rg=catalog.get('RG20GN');assert.equal(rg.options.purchase_eligible,'false');
  const expected=state.placements.reduce((sum,row)=>{const product=catalog.get(row.sku);return product&&![false,'false',0,'0'].includes(product.options?.purchase_eligible)&&typeof product.price_krw==='number'?sum+product.price_krw:sum;},0);
  const expectedExcluded=state.placements.filter(row=>[false,'false',0,'0'].includes(catalog.get(row.sku)?.options?.purchase_eligible)).length;assert.equal(expectedExcluded,1);
  const excludedPattern=new RegExp('구매\\s*제외\\s*'+expectedExcluded+'개');
  const parseWon=value=>Number(String(value).replace(/[^0-9]/g,''));
  if(await page.getByRole('button',{name:'선택 풀기',exact:true}).count())await page.getByRole('button',{name:'선택 풀기',exact:true}).click();
  const floating=parseWon(await page.locator('#orderTotal > b').innerText()),floatingText=await page.locator('#orderTotal').innerText();assert(excludedPattern.test(floatingText),'Floating summary must name the purchase-excluded count');
  await screenshot(page,'information-only-RG20GN-summary-total');
  await page.locator('#orderBtn').click();
  const rgLine=page.locator('.order-list>li').filter({hasText:'RG20GN'});assert.equal(await rgLine.count(),1);assert.equal(await rgLine.locator('a').count(),0);assert.equal(await rgLine.locator('.order-price').count(),0);assert((await rgLine.innerText()).includes('정보 전용'));
  const sheet=parseWon(await page.locator('.order-all > b').innerText()),excludedHint=await page.locator('#orderSheet > p.hint-sm').filter({hasText:excludedPattern}).innerText();assert(excludedPattern.test(excludedHint));
  assert.equal(await page.locator('a[href*="kx25ga20enr"]').filter({hasText:/구매/}).count(),0);
  await rgLine.scrollIntoViewIfNeeded();await screenshot(page,'information-only-RG20GN-no-unit-purchase');
  const report={host_manifest_sha256:hash(fs.readFileSync(manifestFile)),test_input_synthetic:true,placements:state.placements.length,expected_eligible_catalog_total_krw:expected,floating_summary_total_krw:floating,order_sheet_total_krw:sheet,expected_purchase_excluded_count:expectedExcluded,floating_excluded_count_label:floatingText,order_sheet_excluded_count_label:excludedHint,RG20GN_catalog_price_krw:rg.price_krw,RG20GN_purchase_eligible:false,RG20GN_unit_link_and_price_excluded:true,KX25GA20ENR_set_purchase_CTA_absent:true,actual_purchase_performed:false,passed:floating===expected&&sheet===expected};
  write('purchase-total-results.json',report);await page.locator('#orderClose').click();assert.equal(floating,expected,'Information-only SKU must be excluded from floating aggregate');assert.equal(sheet,expected,'Order sheet must use the same eligible total');
  return {RG20GN_information_only_unit_link_and_price_excluded:true,KX25GA20ENR_no_set_purchase_CTA_in_this_host:true,all_purchase_total_surfaces_consistent:true,purchase_excluded_count:expectedExcluded,purchase_excluded_count_visible_in_both_surfaces:true,expected_eligible_total_krw:expected,floating_total_krw:floating,order_sheet_total_krw:sheet,set_purchase_demo_not_implemented_or_claimed_here:true,no_actual_order_or_external_buy_navigation:true};
}
async function verifyBenefitExclusion(page,context,expectedTotal){
  const report={host_manifest_sha256:hash(fs.readFileSync(manifestFile)),test_input_synthetic:true,actual_purchase_performed:false,cases:[],passed:false};
  for(const [name,models] of [['default_all_placements',null],['explicit_RG20GN_and_FG24EN',['RG20GN','FG24EN']],['explicit_information_only_RG20GN',['RG20GN']]]){
    const answer=await projectRequest(context,'/benefits/estimate','POST',{models,preferred_card_issuer:null,include_affiliate_cards:false}),skus=(answer.per_model||[]).map(row=>row.sku);
    assert(!skus.includes('RG20GN'),'Information-only SKU must never enter benefits price/model inputs');
    if(models===null){assert.equal(skus.length,57);assert.equal(answer.catalog_total_price,expectedTotal);}
    else if(models.length===1){assert.deepEqual(skus,[]);assert.equal(answer.catalog_total_price,0);}
    else{assert.deepEqual(skus,['FG24EN']);assert.equal(answer.catalog_total_price,1900000);}
    report.cases.push({case:name,requested_models:models,returned_per_model_skus:skus,catalog_total_price:answer.catalog_total_price,available:answer.available,fallback_used:answer.fallback_used,actual_discount_or_checkout_verified:false});
  }
  const deadline=Date.now()+30000;
  while(Date.now()<deadline&&!page.__benefitEvents.some(event=>event.requested_models===null))await new Promise(resolve=>setTimeout(resolve,100));
  const actualBrowser=page.__benefitEvents.filter(event=>event.requested_models===null);assert(actualBrowser.length,'Actual browser >20 models:null benefits path must be observed');
  for(const event of actualBrowser){assert.equal(event.http_status,200);assert(!event.per_model_skus.includes('RG20GN'));assert.equal(event.catalog_total_price,expectedTotal);}
  report.actual_browser_default_events=actualBrowser;report.passed=true;report.scope='Model/price input exclusion only; missing external benefit configuration is not a verified live discount.';
  write('benefit-eligibility-results.json',report);return {file:'docs/laundry/rear-r7/editor/benefit-eligibility-results.json',sha256:hash(fs.readFileSync(path.join(OUT,'benefit-eligibility-results.json'))),passed:true,RG20GN_excluded_from_default_and_explicit_inputs:true};
}
async function checkHeightBoundaries(context){
  const room=await projectRequest(context,'/room'),before=(await projectRequest(context)).scene_state;
  assert.equal(before.house_scale??1,1,'Synthetic height test requires unchanged house scale');
  assert.equal(room.walls.length,4);assert(room.walls.every(wall=>wall.measured==null),'Never overwrite an existing measurement');
  const poseRows=state=>state.placements.map(row=>({id:row.placement_id,sku:row.sku,center_xz:row.center_xz,yaw_rad:row.yaw_rad,base_m:row.base_m??0,size_m:row.size_m,laundry_door_state:row.laundry_door_state??null})).sort((a,b)=>a.id.localeCompare(b.id));
  const topology=value=>({walls:value.walls.map(wall=>({wall_id:wall.wall_id,start:wall.start,end:wall.end,thickness_m:wall.thickness_m,scanned:wall.scanned})),floor:value.floor,floors:value.floors});
  const baseline=poseRows(before),lower=skuItems.get('FX25GAR'),upper=skuItems.get('RD20ENER');
  const report={host_manifest_sha256:summary.host_manifest_sha256,test_input_synthetic:true,actual_measurement:false,original_measurements_all_null:true,house_scale_before:1,cases:[],physical_installation_approved:false,restored:false,passed:false};
  try{
    for(const height of [1800,1970,1980,1990,1995,2000,2030,900]){
      for(const wall of room.walls)await projectRequest(context,'/walls/'+encodeURIComponent(wall.wall_id)+'/measured','PUT',{height_m:height/1000,by:'customer'});
      const input=await projectRequest(context,'/room');assert(input.walls.every(wall=>closeEnough(wall.measured?.height_m,height/1000)));
      const review=await projectRequest(context,'/laundry-stacks','POST',{lower_id:lower.placement_id,upper_id:upper.placement_id,kit_sku:'WMKITG',dry_run:true});
      const expected=height===900?'blocked':'check';
      const compared=(review.scene_state?.placements||[]).filter(row=>[lower.placement_id,upper.placement_id].includes(row.placement_id)).flatMap(row=>(row.reasons||[]).filter(reason=>['ceiling_low','ceiling_tight'].includes(reason.code)).map(reason=>({sku:row.sku,code:reason.code,reference_wall_id:reason.ref,source:reason.source??null,label:reason.label})));
      const inputWalls=input.walls.map(wall=>({wall_id:wall.wall_id,returned_measured_height_mm:wall.measured.height_m*1000,returned_by:wall.measured.by,test_input_synthetic:true,actual_measurement:false}));
      report.cases.push({available_height_mm:height,returned_wall_measurements:inputWalls,returned_height_comparisons:compared,expected_status:expected,actual_status:review.review.status,ok:review.ok,compatibility:review.review.compatibility,checks:review.review.checks,installation_height_verified:review.review.mounting?.installed_height_mm??null,test_input_synthetic:true,actual_measurement:false});
      if(height!==900)assert(compared.some(reason=>closeEnough(reason.source?.available_height_mm??-1,height)),'Actual evaluation must report the supplied ceiling height '+height);
      write('height-boundary-results.json',report);
      assert.equal(review.review.compatibility,'confirmed');assert.equal(review.review.status,expected,'Unknown kit offsets must not become a measured installation limit '+height);
      assert.equal(review.ok,height!==900);if(height!==900){assert(review.preview&&!review.applied);assert.equal(review.stack.physical_dimensions_verified,false);assert.equal(review.review.mounting.installed_height_mm,null);}
      assert.deepEqual(poseRows((await projectRequest(context)).scene_state),baseline,'Dry-run height review must not persist geometry');
    }
  }finally{
    const restoreErrors=[];
    for(const wall of room.walls){try{await projectRequest(context,'/walls/'+encodeURIComponent(wall.wall_id)+'/measured','DELETE');}catch(error){restoreErrors.push(safe(error.message));}}
    const afterRoom=await projectRequest(context,'/room'),after=(await projectRequest(context)).scene_state;
    assert.deepEqual(restoreErrors,[],'All synthetic wall heights must be restored');assert(afterRoom.walls.every(wall=>wall.measured==null));assert.equal(after.house_scale??1,1);
    assert.deepEqual(poseRows(after),baseline);assert.deepEqual(topology(afterRoom),topology(room));sameSkuIds(after);
    report.restored=true;report.restored_measurements_all_null=true;report.restored_all56_ids_skus_poses_and_door_states=true;report.wall_geometry_unchanged=true;write('height-boundary-results.json',report);
  }
  report.passed=true;write('height-boundary-results.json',report);summary.actual_height_boundary_checks={host_manifest_sha256:summary.host_manifest_sha256,file:'docs/laundry/rear-r7/editor/height-boundary-results.json',sha256:hash(fs.readFileSync(path.join(OUT,'height-boundary-results.json'))),cases:8,test_input_synthetic:true,restored:true};
  checkpoint('cases-current-height-boundaries');console.log('R7 actual height boundaries verified: 7 unknown heights check, 900mm lower-unit impossible blocked, all synthetic heights restored');
}
async function checkPlanarBoundary(context){
  const poseRows=state=>state.placements.map(row=>({id:row.placement_id,sku:row.sku,center_xz:row.center_xz,yaw_rad:row.yaw_rad,base_m:row.base_m??0,size_m:row.size_m,laundry_door_state:row.laundry_door_state??null})).sort((a,b)=>a.id.localeCompare(b.id));
  const before=(await projectRequest(context)).scene_state,lower=skuItems.get('FX25GAR'),original=before.placements.find(row=>row.placement_id===lower.placement_id);
  assert(!original.stack_on&&!before.placements.some(row=>row.stack_on===original.placement_id));
  const record={host_manifest_sha256:summary.host_manifest_sha256,test_input_synthetic:true,actual_measurement:false,baseline_poses:poseRows(before),requested_center_xz:[-100,-100],physical_installation_approved:false,passed:false,restored:false};
  write('planar-boundary-results.json',record);
  try{
    const answer=await projectRequest(context,'/placements/'+lower.placement_id,'PATCH',{center_xz:record.requested_center_xz,yaw_rad:original.yaw_rad,snap:false,slot:false,check:'off'});
    const moved=(await projectRequest(context)).scene_state,actual=moved.placements.find(row=>row.placement_id===lower.placement_id);
    record.blocked=answer.blocked;record.actual_corrected_center_xz=actual.center_xz;record.inside_correction_may_be_saved=true;
    assert.equal(answer.blocked?.kind,'boundary');assert.notDeepEqual(actual.center_xz,record.requested_center_xz);sameSkuIds(moved);
    record.outside_requested_position_not_accepted=true;
  }finally{
    await projectRequest(context,'/placements/'+lower.placement_id,'PATCH',{center_xz:original.center_xz,yaw_rad:original.yaw_rad,snap:false,slot:false,check:'off'});
    assert.deepEqual(poseRows((await projectRequest(context)).scene_state),poseRows(before));assert((await projectRequest(context,'/room')).walls.every(wall=>wall.measured==null));
    record.restored=true;record.all56_ids_skus_poses_and_door_states_restored=true;write('planar-boundary-results.json',record);
  }
  record.passed=true;write('planar-boundary-results.json',record);summary.current_version_clear_planar_violation={blocked:true,kind:'boundary',outside_requested_position_not_accepted:true,inside_correction_may_be_saved:true,restored:true,file:'docs/laundry/rear-r7/editor/planar-boundary-results.json',sha256:hash(fs.readFileSync(path.join(OUT,'planar-boundary-results.json')))};
  checkpoint('cases-current-planar-boundary-restored');
}
async function run(){
  summary.host_manifest_sha256=hash(fs.readFileSync(manifestFile));
  write('results.json',{...summary,status:'actual_editor_acceptance_in_progress'});
  browser=await chromium.launch({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
  const {context,blocked}=await newContext();
  try{
    let original=await projectRequest(context);
    const initialExtras=original.scene_state.placements.filter(row=>!ids().includes(row.placement_id));
    assert(initialExtras.length<=2&&initialExtras.every(row=>['G646MEE021','DUE6BGE'].includes(row.sku)));expectedExtraCount=initialExtras.length;sameSkuIds(original.scene_state);
    // Re-running this test only resets previous test-created stack links in this synthetic project.
    for(const upper of original.scene_state.placements.filter(p=>p.stack_on)){
      const result=await projectRequest(context,'/placements/'+upper.placement_id+'/laundry-unstack','POST',{dry_run:false});assert(result.ok&&result.applied);
    }
    const index=await (await staticGet(context,'/models/products/index.json')).json();
    const conversion=JSON.parse(fs.readFileSync(path.join(ROOT,'integration/laundry/host-r7/asset-conversion.json'),'utf8'));
    const conversionRows=new Map(conversion.records.map(row=>[row.sku,row]));
    summary.installed_host_file_hashes=fingerprintInstalledHost();
    summary.source_host_hashes={};
    for(const filename of HOST_SOURCES){
      const data=await (await staticGet(context,'/'+filename)).body();
      const h=hash(data);assert.equal(h,hash(expectedHostSource(filename)));summary.source_host_hashes[filename]=h;
    }
    let resumed=null;
    if(process.env.LAUNDRY_R7_RESUME==='1'){
      for(const filename of ['checkpoint-cases.json','checkpoint-motion.json']){
        const file=path.join(OUT,filename);if(!fs.existsSync(file))continue;const prior=JSON.parse(fs.readFileSync(file,'utf8'));
        if(prior.project_id!==PID||!prior.new_synthetic_project||!prior.motion_complete||prior.manifest_sha256!==hash(fs.readFileSync(manifestFile)))continue;
        if(JSON.stringify(prior.source_host_hashes)!==JSON.stringify(summary.source_host_hashes))continue;
        if(JSON.stringify(prior.installed_host_file_hashes)!==JSON.stringify(summary.installed_host_file_hashes))continue;
        if(prior.summary.models?.length!==56||!prior.source_and_actual_host_assets?.every(row=>hash(fs.readFileSync(path.join(ROOT,'models/lg/laundry',row.sku,'web',row.sku+'-interactive.glb')))===row.source_canonical_sha256))continue;
        resumed=prior;break;
      }
      if(resumed){const hashes=summary.source_host_hashes;Object.assign(summary,resumed.summary,{passed:false,errors:[],cold_context_runs:[],source_host_hashes:hashes,resumed_verified_motion_checkpoint:true});console.log('R7 resumed exact-source/56-asset-verified motion checkpoint');}
    }
    if(!resumed&&process.env.LAUNDRY_R7_MOTION_EQUIVALENCE){
      const receiptPath=path.resolve(process.env.LAUNDRY_R7_MOTION_EQUIVALENCE),receipt=JSON.parse(fs.readFileSync(receiptPath,'utf8'));
      const prior=JSON.parse(fs.readFileSync(path.join(OUT,'v217-evidence/checkpoint-motion.json'),'utf8'));
      assert(receipt.passed===true&&receipt.motion_only_reuse_approved===true&&receipt.physical_installation_approved===false);
      assert.equal(receipt.from_host_manifest_sha256,prior.manifest_sha256);assert.equal(receipt.to_host_manifest_sha256,summary.host_manifest_sha256);
      assert(prior.motion_complete&&prior.summary.models.length===56);
      assert.deepEqual(receipt.changed_service_methods,['_laundry_cap']);assert.equal(receipt.sw_only_cache_version_literal_changed,true);
      const oldFiles=prior.installed_host_file_hashes,newFiles=summary.installed_host_file_hashes;
      assert.deepEqual(Object.keys(oldFiles).sort(),Object.keys(newFiles).sort());
      const changed=Object.keys(newFiles).filter(name=>newFiles[name]!==oldFiles[name]).sort();
      assert.deepEqual(changed,['apps/web/sw.js','services/core/core/service_laundry.py']);
      for(const [name,h] of Object.entries(receipt.runtime_motion_files)){assert.equal(hash(fs.readFileSync(path.join(HOST_ROOT,'apps/web',name))),h);}
      assert(Object.keys(receipt.runtime_motion_files).length>=7);
      for(const name of HOST_SOURCES.filter(name=>name!=='sw.js'))assert.equal(summary.source_host_hashes[name],prior.source_host_hashes[name]);
      for(const [name,h] of Object.entries(receipt.current_changed_file_hashes))assert.equal(newFiles[name],h);
      assert.equal(Object.keys(receipt.current_changed_file_hashes).length,2);
      for(const row of receipt.canonical_and_actual_host_assets){
        assert.equal(hash(fs.readFileSync(path.join(ROOT,'models/lg/laundry',row.sku,'web',row.sku+'-interactive.glb'))),row.canonical_sha256);
        assert.equal(hash(fs.readFileSync(path.join(HOST_ROOT,'apps/web/models/products',row.host_asset))),row.host_sha256);
        const old=prior.summary.models.find(model=>model.sku===row.sku);assert.equal(old.source_canonical_sha256,row.canonical_sha256);assert.equal(old.host_http_sha256,row.host_sha256);
      }
      assert.equal(receipt.canonical_and_actual_host_assets.length,56);
      resumed=prior;
      const current={host_manifest_sha256:summary.host_manifest_sha256,source_host_hashes:summary.source_host_hashes,installed_host_file_hashes:summary.installed_host_file_hashes,run_started_at_utc:summary.run_started_at_utc};
      Object.assign(summary,prior.summary,current,{passed:false,errors:[],cold_context_runs:[],official_stacks:[],negative_cases:[],other_appliances:[],
        motion_component_equivalence_verified:true,motion_only_reused_from_manifest_sha256:prior.manifest_sha256,motion_equivalence_receipt:{file:path.relative(ROOT,receiptPath).replaceAll('\\','/'),sha256:hash(fs.readFileSync(receiptPath))},
        current_version_installation_checks_reused:false,current_version_stack_cases_reused:false});
      delete summary.purchase_scope;delete summary.ui_pending_and_candidate_labels;
      for(const model of summary.models){model.angle_phases_source_host_manifest_sha256=prior.manifest_sha256;model.angle_phases_reused_only_after_component_equivalence=true;}
      console.log('R7 reused historical v217 angle phases only after explicit unchanged-component equivalence; current-version site/stack/cold checks required');
    }
    const expectedCount=(await projectRequest(context)).scene_state.placements.length;
    const loaded=await openPage(context,expectedCount),{page,errors,assets,pending}=loaded;
    summary.cold_context_runs.push({run:1,controllers_loaded:56,errors});
    const motionModels=[];
    for(const item of marker.items){
      const model=index.models[item.sku];assert(model,'Host index '+item.sku);
      const asset=assets.get(model.file);assert(asset,'Browser HTTP asset '+item.sku);assert.equal(asset.sha256,model.asset_sha256);
      const canonical=path.join(ROOT,'models/lg/laundry',item.sku,'web',item.sku+'-interactive.glb'),sourceHash=hash(fs.readFileSync(canonical)),converted=conversionRows.get(item.sku);
      if(converted){assert.equal(converted.canonical_sha256,sourceHash);assert.equal(converted.host_sha256,asset.sha256);}
      const doors=await page.evaluate(id=>window.__lgbDoors(id),item.placement_id),parts=doors.parts.filter(p=>p.kind==='door'),tower=categories.get(item.sku)==='wash_tower';
      assert.equal(parts.length,tower?2:1);assert(parts.every(p=>p.official===false));
      if(tower)assert.deepEqual(parts.map(part=>part.id).sort(),['DoorHingeDryer','DoorHingeWasher']);
      motionModels.push({...item,parts,category:categories.get(item.sku)});
      if(resumed){const prior=summary.models.find(row=>row.sku===item.sku);assert.equal(prior.host_http_sha256,asset.sha256);assert.equal(prior.source_canonical_sha256,sourceHash);continue;}
      summary.models.push({sku:item.sku,category:categories.get(item.sku),host_asset:model.file,host_http_sha256:asset.sha256,source_canonical_sha256:sourceHash,
        actual_controller_verified:true,independent_ui_doors:parts.length,door_checks:parts.map(part=>({part:part.id,closed:0,mid:Math.round(part.max/2),full:part.max,official_maximum:false,actual_interference_approved:false})),physical_collision_eligible:false});
    }
    summary.initial_server_restore=await waitRestoredMotion(page,context,motionModels);
    if(summary.motion_component_equivalence_verified){
      const plan=await page.evaluate(items=>items.map(item=>({id:item.placement_id,sku:item.sku,parts:window.__lgbDoors(item.placement_id).parts.filter(part=>part.kind==='door').map(part=>({id:part.id,value:window.__lgbDoors(item.placement_id).state[part.id]}))})),marker.items);
      const inspector=await inspectInstallation(page,plan),api=(await projectRequest(context)).scene_state;
      for(const model of motionModels){const row=api.placements.find(row=>row.placement_id===model.placement_id);assert.notEqual(row.verdict,'fit');assert(row.reasons.some(reason=>reason.code==='laundry_site_unknown'));}
      summary.current_version_all56_ui_and_api_site_checks={host_manifest_sha256:summary.host_manifest_sha256,models:56,actual_restored_hinges:76,inspector,site_unknown_retained:true,closed_and_open_dimensions_separated:true};
      summary.current_version_all20_independent_door_states_restored=true;
    }
    if(!resumed){
    await batchDoorPhase(page,context,motionModels,'closed',()=>0);
    await batchDoorPhase(page,context,motionModels,'mid',part=>Math.round(part.max/2));
    await batchDoorPhase(page,context,motionModels,'full',part=>part.max);
    for(const sku of ['FG24EN','F17NTPR','RD20ENER','RH10VTA']){const item=skuItems.get(sku);await waitUi(page,item.placement_id,sku,1);await screenshot(page,sku+'-current-editor-open',item);}
    await batchDoorPhase(page,context,motionModels,'closed_after_full',()=>0);
    const towers=motionModels.filter(model=>model.category==='wash_tower');
    await batchDoorPhase(page,context,towers,'independent_washer_mid_dryer_closed',part=>part.id==='DoorHingeWasher'?Math.round(part.max/2):0);
    await batchDoorPhase(page,context,towers,'independent_dryer_full_washer_unchanged',part=>part.id==='DoorHingeWasher'?Math.round(part.max/2):part.max);
    {const item=skuItems.get('W2421EEAMR');await waitUi(page,item.placement_id,item.sku,2);await screenshot(page,'W2421EEAMR-two-independent-doors',item);}
    }
    summary.verified_model_skus=56;summary.verified_actual_controllers=56;
    // First execution reloads all56; resumed exact-source checkpoints are rechecked through the new cold context's76 nodes versus all56 server states above.
    if(!resumed){
    await page.reload({waitUntil:'domcontentloaded'});
    for(const item of marker.items){
      await page.waitForFunction(id=>!!window.__lgbDoors?.(id),item.placement_id,{timeout:90000});
      const model=summary.models.find(r=>r.sku===item.sku),stored=await projectRequest(context,'/placements/'+item.placement_id+'/laundry-doors');
      if(!resumed)assert.deepEqual(stored.state,model.server_state);
      await page.waitForFunction(({id,state})=>Object.entries(state).every(([part,value])=>Math.abs((window.__lgbDoors?.(id)?.state?.[part]??-999)-value)<.001),{id:item.placement_id,state:stored.state});
      model.save_reload_restored=true;
    }
    }else{
      assert.equal(summary.initial_server_restore.length,56);assert(summary.initial_server_restore.every(row=>row.actual_controller_and_node_restored));
      summary.current_fresh_context_all56_saved_hinge_restore_verified=true;
    }
    summary.all20_one_body_independent_doors_saved_and_reloaded=true;summary.independence_phase_execution_manifest_sha256=summary.motion_only_reused_from_manifest_sha256||summary.host_manifest_sha256;
    summary.motion_complete=true;checkpoint('motion-all56-save-reload-complete');
    if(process.env.LAUNDRY_R7_HEIGHT_BOUNDARIES==='1'){
      if(summary.actual_height_boundary_checks?.host_manifest_sha256!==summary.host_manifest_sha256)await checkHeightBoundaries(context);
      else{assert.equal(hash(fs.readFileSync(path.join(OUT,'height-boundary-results.json'))),summary.actual_height_boundary_checks.sha256);const prior=JSON.parse(fs.readFileSync(path.join(OUT,'height-boundary-results.json'),'utf8'));assert(prior.passed&&prior.restored&&prior.host_manifest_sha256===summary.host_manifest_sha256);}
      if(!summary.current_version_clear_planar_violation?.restored)await checkPlanarBoundary(context);
    }
    const stacks=[['FX25GAR','RD20ENER','WMKITG'],['FX25EAR','RD20ENER','WMKITE'],['FX23GNGR','RD20ENER','WMKITE'],['FG24EN','RG20GN','WMKITE1']];
    for(const [lowerSku,upperSku,kit] of stacks){
      if(summary.official_stacks.some(row=>row.lower===lowerSku&&row.upper===upperSku&&row.kit===kit))continue;
      const lower=skuItems.get(lowerSku),upper=skuItems.get(upperSku),before=(await projectRequest(context)).scene_state;
      const options=await projectRequest(context,'/placements/'+lower.placement_id+'/laundry'),choice=options.candidates.findIndex(c=>c.upper_sku===upperSku);assert(choice>=0);
      assert.equal(options.candidates[choice].kit_sku,kit);assert.equal(options.candidates[choice].compatibility,'confirmed');
      await waitUi(page,lower.placement_id,lowerSku,1);
      assert.equal(await page.locator('[data-laundry-panel] > p.hint-sm').filter({hasText:/직렬 미리보기의 제품 사이\s*15\s*mm/}).count(),0,'No standalone estimated kit gap before preview');
      await page.locator('[data-lp-candidate="'+choice+'"]').click();
      await page.locator('[data-lp-target]').selectOption('id:'+upper.placement_id);
      const preview=await responseFor(page,'/laundry-stacks',()=>page.locator('[data-lp-preview]').click());
      assert(preview.ok&&preview.preview&&!preview.applied);assert.equal(preview.review.status,'check');assert.deepEqual((await projectRequest(context)).scene_state.placements,before.placements);
      await page.waitForFunction(()=>[...document.querySelectorAll('[data-laundry-panel] > p.hint-sm')].some(el=>/직렬 미리보기의 제품 사이\s*15\s*mm/.test(el.textContent||'')));
      assert(/공식 설치 치수가 아니/.test(await page.locator('[data-laundry-panel]').innerText()),'Preview gap must be explicitly unverified');
      const applied=await responseFor(page,'/laundry-stacks',()=>page.locator('[data-lp-apply]').click());
      assert(applied.ok&&applied.applied);assert.equal(applied.stack.kit_sku,kit);assert.equal(applied.review.status,'check');assert.equal(applied.stack.physical_dimensions_verified,false);
      assert.equal(applied.review.mounting.installed_height_mm,null);sameSkuIds(applied.scene_state);
      await waitUi(page,lower.placement_id,lowerSku,2);
      await setDoor(page,lower.placement_id,lowerSku,'DoorHinge',40);await setDoor(page,upper.placement_id,upperSku,'DoorHinge',80);
      assert.equal((await projectRequest(context,'/placements/'+lower.placement_id+'/laundry-doors')).state.DoorHinge,40);
      assert.equal((await projectRequest(context,'/placements/'+upper.placement_id+'/laundry-doors')).state.DoorHinge,80);
      await screenshot(page,lowerSku+'-'+upperSku+'-official-stack',lower);
      await page.reload({waitUntil:'domcontentloaded'});await page.waitForFunction(id=>window.__lgbBounds?.(id)?.y0>.99,upper.placement_id,{timeout:90000});
      let saved=(await projectRequest(context)).scene_state;const low=saved.placements.find(p=>p.placement_id===lower.placement_id),up=saved.placements.find(p=>p.placement_id===upper.placement_id);
      assert.equal(up.stack_on,lower.placement_id);assert.equal(up.stack_kit,kit);assert.deepEqual(up.center_xz,low.center_xz);assert.equal(up.laundry_door_state.DoorHinge,80);assert.equal(low.laundry_door_state.DoorHinge,40);
      const nextCenter=[low.center_xz[0]+.12,low.center_xz[1]+.1],nextYaw=low.yaw_rad+.08;
      const moved=await projectRequest(context,'/placements/'+lower.placement_id,'PATCH',{center_xz:nextCenter,yaw_rad:nextYaw,snap:false,slot:false,check:'path'});
      assert(!moved.blocked,'Stack move must be a clear actual path');
      saved=(await projectRequest(context)).scene_state;const movedLow=saved.placements.find(p=>p.placement_id===lower.placement_id),movedUp=saved.placements.find(p=>p.placement_id===upper.placement_id);
      assert.deepEqual(movedUp.center_xz,movedLow.center_xz);assert(closeEnough(movedUp.yaw_rad,movedLow.yaw_rad));assert(closeEnough(movedLow.yaw_rad,nextYaw));
      await page.waitForFunction(({id,at})=>window.__lgbScene().find(p=>p.placement_id===id)?.center_xz.every((v,i)=>Math.abs(v-at[i])<1e-5),{id:upper.placement_id,at:movedUp.center_xz});
      await waitUi(page,lower.placement_id,lowerSku,2);
      const unstacked=await responseFor(page,'/placements/'+upper.placement_id+'/laundry-unstack',()=>page.locator('[data-lp-unstack]').click(),'POST',body=>body?.dry_run===false);
      assert(unstacked.ok&&unstacked.applied);sameSkuIds(unstacked.scene_state);const flat=unstacked.scene_state.placements.find(p=>p.placement_id===upper.placement_id);
      assert.equal(flat.base_m,0);for(const key of ['stack_on','stack_kit','stack_review','on'])assert(!flat[key]);
      summary.official_stacks.push({lower:lowerSku,upper:upperSku,kit,existing_ids_reused:true,automatic_new_sku_additions:0,independent_doors:true,
        save_reload_restored:true,actual_3d_upper_elevated:true,group_move_and_rotation:true,unstack_same_ids_skus_and_cleared_kit:true,site_status:'check',installed_height_mm:null,physical_installation_approved:false});
      console.log('R7 official stack verified',lowerSku,upperSku,kit);
      checkpoint('cases-official-'+lowerSku+'-'+upperSku);
    }
    // Negative requests must never mutate even this disposable test project.
    const fg=skuItems.get('FG24EN'),rd=skuItems.get('RD20ENER'),fx=skuItems.get('FX25GAR'),tower=marker.items.find(x=>categories.get(x.sku)==='wash_tower');
    for(const [name,body,compatibility] of [
      ['unknown_FG24EN_RD20ENER',{lower_id:fg.placement_id,upper_id:rd.placement_id,kit_sku:'WMKITE1'},'unknown'],
      ['wrong_kit_not_declared_incompatible',{lower_id:fx.placement_id,upper_id:rd.placement_id,kit_sku:'WMKITE'},'confirmed'],
      ['required_kit_missing',{lower_id:fx.placement_id,upper_id:rd.placement_id},'confirmed'],
      ['one_body_cannot_be_used_as_lower_unit',{lower_id:tower.placement_id,upper_id:rd.placement_id,kit_sku:'WMKITG'},'incompatible'],
      ['reversed_dryer_below_washer_blocked',{lower_id:rd.placement_id,upper_id:fx.placement_id,kit_sku:'WMKITG'},'incompatible']]){
      if(summary.negative_cases.some(row=>row.case===name))continue;
      const before=(await projectRequest(context)).scene_state,answer=await projectRequest(context,'/laundry-stacks','POST',{...body,dry_run:false});
      assert.equal(answer.ok,false);assert.equal(answer.review.compatibility,compatibility);assert.deepEqual((await projectRequest(context)).scene_state,before);
      if(!['one_body_cannot_be_used_as_lower_unit','reversed_dryer_below_washer_blocked'].includes(name))assert.equal(answer.review.status,'check');else assert.equal(answer.review.status,'blocked');
      summary.negative_cases.push({case:name,compatibility:answer.review.compatibility,status:answer.review.status,not_saved:true});
      checkpoint('cases-negative-'+name);
    }
    await waitUi(page,rd.placement_id,'RD20ENER',1);
    const dryerPanel=await page.locator('[data-laundry-panel]').innerText();assert(/아래에 둘 세탁기|아래.*세탁기/.test(dryerPanel));
    assert(!dryerPanel.includes('이 모델의 적층 후보가 없어요'),'Official dryer lower candidates must not be contradicted');
    assert.equal(await page.locator('[data-laundry-panel] > p.hint-sm').filter({hasText:/직렬 미리보기의 제품 사이\s*15\s*mm/}).count(),0,'No standalone estimated kit gap outside an active preview');
    summary.ui_pending_and_candidate_labels={dryer_official_lower_candidates_not_contradicted:true,no_default_15mm_installation_claim:true,preview_gap_explicitly_unverified:true};
    const options=await projectRequest(context,'/placements/'+fg.placement_id+'/laundry'),unknownIndex=options.candidates.findIndex(c=>c.upper_sku==='RD20ENER');
    await waitUi(page,fg.placement_id,'FG24EN',1);assert(unknownIndex>=0);assert(await page.locator('[data-lp-candidate="'+unknownIndex+'"]').isDisabled());
    await screenshot(page,'unknown-cross-pair-explicitly-pending',fg);
    await waitUi(page,tower.placement_id,tower.sku,2);assert.equal(await page.locator('[data-lp-preview]').count(),0);assert((await page.locator('[data-laundry-panel]').innerText()).includes('일체형 워시타워'));
    summary.purchase_scope=await verifyPurchaseTotals(page,context);checkpoint('cases-purchase-total-consistency');
    // Add two explicitly synthetic preservation examples only; this never opens the user's existing homes.
    const extraSkus=[['G646MEE021',[26,20]],['DUE6BGE',[28,20]]];
    for(const [sku,center] of extraSkus){
      let existing=(await projectRequest(context)).scene_state.placements.find(x=>x.sku===sku);
      if(!existing){const added=await projectRequest(context,'/placements','POST',{sku,center_xz:center,yaw_rad:Math.PI/2,snap:false,slot:false});existing=added.placement;assert(existing?.placement_id);}
      expectedExtraCount=(await projectRequest(context)).scene_state.placements.length-56;
      const model=index.models[sku];assert(model);const body=await (await staticGet(context,'/models/products/'+model.file)).body();
      summary.other_appliances.push({sku,placement_id:existing.placement_id,host_asset:model.file,sha256:hash(body),existing_source_files_changed:false});
    }
    await page.reload({waitUntil:'domcontentloaded'});
    for(const item of summary.other_appliances){
      await page.waitForFunction(id=>window.__lgbDoors?.(id)?.parts.length,item.placement_id,{timeout:90000});await page.evaluate(id=>window.__lgbSelect(id),item.placement_id);await focusProduct(page,item.placement_id);
      await page.locator('#actDoor').click();const panel=page.locator('.dooring #doorPanel');await panel.waitFor();
      await panel.locator('#doorOpen').click();await page.waitForFunction(id=>window.__lgbDoors(id).parts.filter(p=>p.kind==='door').every(p=>window.__lgbDoors(id).state[p.id]>0),item.placement_id);
      const states=await page.evaluate(id=>window.__lgbDoors(id),item.placement_id);item.actual_door_controller_opened=states.parts.filter(p=>p.kind==='door').length;
      if(await panel.locator('#doorClose').count())await panel.locator('#doorClose').click();else await panel.locator('#doorOpen').click();
      await page.waitForFunction(id=>Object.values(window.__lgbDoors(id).state).every(v=>v===0),item.placement_id);item.closed_after_open=true;
      const unchanged=await (await staticGet(context,'/models/products/'+item.host_asset)).body();assert.equal(hash(unchanged),item.sha256);item.http_source_hash_unchanged_after_controls=true;
      await screenshot(page,item.sku+'-existing-appliance-controller');if(await page.locator('#dpDone').count())await page.locator('#dpDone').click();
    }
    sameSkuIds((await projectRequest(context)).scene_state);assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);
    summary.cold_context_runs[0].loaded_actual_model_asset_count=56;summary.cold_context_runs[0].passed=true;
    await Promise.all(pending);
    for(const filename of HOST_SOURCES){
      const data=await (await staticGet(context,'/'+filename)).body();
      const h=hash(data);assert.equal(h,hash(expectedHostSource(filename)));assert.equal(summary.source_host_hashes[filename],h);
    }
    assert.deepEqual(fingerprintInstalledHost(),summary.installed_host_file_hashes);
  }catch(error){await pageFailure(activePage);throw error;}finally{await context.close();}
  for(let run=2;run<=3;run++){
    const {context,blocked}=await newContext();
    try{const loaded=await openPage(context,58);assert.deepEqual(loaded.errors,[]);assert.deepEqual(blocked,[]);summary.cold_context_runs.push({run,controllers_loaded:56,errors:[],passed:true});console.log('R7 cold context',run,'56 controllers, errors0');}
    finally{await context.close();}
  }
  assert.equal(hash(fs.readFileSync(manifestFile)),summary.host_manifest_sha256,'Host manifest must remain frozen during acceptance');
  if(summary.motion_component_equivalence_verified)assert.equal(hash(fs.readFileSync(path.join(ROOT,summary.motion_equivalence_receipt.file))),summary.motion_equivalence_receipt.sha256);
  summary.errors=[];summary.run_completed_at_utc=new Date().toISOString();summary.passed=true;summary.actual_editor_coverage='56 actual laundry models with individual UI door operations, all20 one-body independent door persistence, four documented stack combinations, negative actual pair requests, and two separate existing-appliance examples.';
  if(summary.motion_component_equivalence_verified)summary.actual_editor_coverage='Current final manifest: 56 exact actual-editor assets/controllers and76 saved hinge states restored; all56 site/closed-open-dimension UI checks, four official stack combinations, actual negative cases, and three cold contexts. Full0-mid-full angle phase evidence remains explicitly from v217 and is reused only through the hashed unchanged-component receipt.';
  summary.explicit_limits=['Official exclusion and Bluetooth-only fixture pairs lack modeled SKUs in this catalog, so their distinction is code-test evidence, not fabricated actual-model editor coverage.','All door angles are visual estimates and never physical collision clearance.','Rear profile is schematic; exact pressing depth, material, RGB colour and connector coordinates remain unknown.','Kit offsets, completed installation height, supply/drain paths, power, hidden wiring and floor support remain unapproved.','Three cold browser contexts checked actual engine initialization; no user project other than the new synthetic marker project was requested.'];
  write('results.json',summary);console.log('ACTUAL_8010_R7_ACCEPTANCE_PASSED 56 models, 4 official stacks, 3 cold contexts');
}
async function runPriceOnlyAcceptance(){
  const receiptFile=path.resolve(process.env.LAUNDRY_R7_PRICE_ONLY_EQUIVALENCE),receipt=JSON.parse(fs.readFileSync(receiptFile,'utf8'));
  const baseFile=path.join(OUT,'v218-evidence/results-before-purchase-total-review.json'),prior=JSON.parse(fs.readFileSync(baseFile,'utf8'));
  const issueReview=JSON.parse(fs.readFileSync(path.join(OUT,'v218-purchase-mismatch-review.json'),'utf8'));
  const currentManifest=hash(fs.readFileSync(manifestFile));
  assert(receipt.passed===true&&receipt.price_only_reuse_approved===true&&receipt.physical_installation_approved===false);
  assert.equal(receipt.from_host_manifest_sha256,prior.host_manifest_sha256);assert.equal(receipt.to_host_manifest_sha256,currentManifest);assert.equal(receipt.previous_scope_result_sha256,hash(fs.readFileSync(baseFile)));
  assert(receipt.unchanged_door_and_site_stack_functions===true&&receipt.pricing_only_js_change_verified===true);
  const installed=fingerprintInstalledHost(),changed=Object.keys(installed).filter(name=>installed[name]!==prior.installed_host_file_hashes[name]).sort();
  assert.deepEqual(changed,Object.keys(receipt.current_changed_file_hashes).sort());
  for(const filename of changed){assert(/^(?:apps\/web\/(?:js\/[^/]+\.js|sw\.js)|services\/core\/core\/service\.py)$/.test(filename),'Price-only reuse cannot modify geometry or installation rule services');assert.equal(installed[filename],receipt.current_changed_file_hashes[filename]);}
  for(const [filename,h] of Object.entries(prior.installed_host_file_hashes))if(!changed.includes(filename))assert.equal(installed[filename],h);
  const currentTime=new Date().toISOString();Object.assign(summary,prior,{passed:false,status:'final_price_consistency_and_cold_acceptance_in_progress',run_started_at_utc:currentTime,
    host_manifest_sha256:currentManifest,installed_host_file_hashes:installed,source_host_hashes:{},cold_context_runs:[],errors:[],known_issues:[issueReview.issue],
    v218_site_stack_and_boundary_evidence_reused_by_explicit_equivalence:true,site_stack_and_boundary_execution_manifest_sha256:prior.host_manifest_sha256,
    price_only_scope_equivalence_receipt:{file:path.relative(ROOT,receiptFile).replaceAll('\\','/'),sha256:hash(fs.readFileSync(receiptFile))}});
  summary.reused_v218_all56_ui_and_api_site_checks=summary.current_version_all56_ui_and_api_site_checks;delete summary.current_version_all56_ui_and_api_site_checks;
  for(const row of summary.official_stacks)row.execution_host_manifest_sha256=prior.host_manifest_sha256;
  for(const row of summary.negative_cases)row.execution_host_manifest_sha256=prior.host_manifest_sha256;
  summary.actual_height_boundary_checks.execution_host_manifest_sha256=prior.host_manifest_sha256;
  summary.current_version_clear_planar_violation.execution_host_manifest_sha256=prior.host_manifest_sha256;
  summary.prior_passed_scope_results={file:'docs/laundry/rear-r7/editor/v218-evidence/results-before-purchase-total-review.json',sha256:hash(fs.readFileSync(baseFile)),source_host_manifest_sha256:prior.host_manifest_sha256};
  write('results.json',summary);
  browser=await chromium.launch({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
  expectedExtraCount=2;
  const assert58=async(context,loaded)=>{
    const state=(await projectRequest(context)).scene_state;sameSkuIds(state);assert.equal(state.placements.length,58);
    for(const item of marker.items){const row=state.placements.find(row=>row.placement_id===item.placement_id);assert.notEqual(row.verdict,'fit');assert(row.reasons.some(reason=>reason.code==='laundry_site_unknown'));}
    const extras=state.placements.filter(row=>!ids().includes(row.placement_id));assert.equal(extras.length,2);assert.deepEqual(extras.map(row=>row.sku).sort(),['DUE6BGE','G646MEE021']);
    for(const item of marker.items){
      const old=prior.models.find(row=>row.sku===item.sku);assert.equal(hash(fs.readFileSync(path.join(ROOT,'models/lg/laundry',item.sku,'web',item.sku+'-interactive.glb'))),old.source_canonical_sha256);
      const asset=loaded.assets.get(old.host_asset);assert(asset&&asset.sha256===old.host_http_sha256,'Exact actual model asset '+item.sku);
    }
    for(const old of prior.other_appliances){
      await loaded.page.waitForFunction(id=>!!window.__lgbDoors?.(id)?.parts?.length,old.placement_id,{timeout:90000});
      const rig=await loaded.page.evaluate(id=>window.__lgbDoors(id),old.placement_id);assert.equal(rig.parts.filter(part=>part.kind==='door').length,old.actual_door_controller_opened);
      const asset=loaded.assets.get(old.host_asset);assert(asset&&asset.sha256===old.sha256,'Unchanged other-appliance actual asset '+old.sku);
    }
    const models=marker.items.map(item=>({...item,parts:prior.models.find(row=>row.sku===item.sku).door_checks.map(part=>({id:part.part}))}));
    const restored=await waitRestoredMotion(loaded.page,context,models);assert.equal(restored.length,56);return {state,restored};
  };
  for(let run=1;run<=3;run++){
    const {context,blocked}=await newContext();
    try{
      if(run===1)for(const filename of HOST_SOURCES){const body=await (await staticGet(context,'/'+filename)).body();const h=hash(body);assert.equal(h,hash(expectedHostSource(filename)));summary.source_host_hashes[filename]=h;}
      const loaded=await openPage(context,58),proof=await assert58(context,loaded);
      summary.cold_context_runs.push({run,controllers_loaded:58,laundry_controllers:56,other_appliance_controllers:2,exact_actual_assets:58,actual_saved_laundry_hinges_restored:76,errors:loaded.errors});
      if(run===1){
        summary.current_version_all58_assets_and_controllers_restored=true;summary.initial_server_restore=proof.restored;
        const plan=await loaded.page.evaluate(items=>items.map(item=>({id:item.placement_id,sku:item.sku,parts:window.__lgbDoors(item.placement_id).parts.filter(part=>part.kind==='door').map(part=>({id:part.id,value:window.__lgbDoors(item.placement_id).state[part.id]}))})),marker.items);
        const inspector=await inspectInstallation(loaded.page,plan);summary.current_version_all56_ui_and_api_site_checks={host_manifest_sha256:currentManifest,models:56,actual_restored_hinges:76,inspector,site_unknown_retained:true,closed_and_open_dimensions_separated:true};
        for(const old of prior.other_appliances){await loaded.page.evaluate(id=>window.__lgbSelect(id),old.placement_id);await focusProduct(loaded.page,old.placement_id);await screenshot(loaded.page,old.sku+'-final-current-existing-appliance',{placement_id:old.placement_id});}
        const baseline=proof.state.placements.map(row=>({id:row.placement_id,sku:row.sku,center_xz:row.center_xz,yaw_rad:row.yaw_rad,base_m:row.base_m??0,laundry_door_state:row.laundry_door_state??null}));
        summary.purchase_scope=await verifyPurchaseTotals(loaded.page,context);summary.benefit_eligibility=await verifyBenefitExclusion(loaded.page,context,summary.purchase_scope.expected_eligible_total_krw);
        const after=(await projectRequest(context)).scene_state.placements.map(row=>({id:row.placement_id,sku:row.sku,center_xz:row.center_xz,yaw_rad:row.yaw_rad,base_m:row.base_m??0,laundry_door_state:row.laundry_door_state??null}));
        assert.deepEqual(after,baseline,'Price inspection must preserve all58 synthetic placements');assert((await projectRequest(context,'/room')).walls.every(wall=>wall.measured==null));
        summary.purchase_total_checks_preserved_all58_poses_doors_and_null_measurements=true;
        for(const filename of HOST_SOURCES){const h=hash(await (await staticGet(context,'/'+filename)).body());assert.equal(summary.source_host_hashes[filename],h);}
      }
      await Promise.all(loaded.pending);assert.deepEqual(loaded.errors,[]);assert.deepEqual(blocked,[]);summary.cold_context_runs.at(-1).passed=true;
      console.log('R7 final price-only cold context',run,'58 actual models/controllers,76 saved laundry hinges, errors0');
    }catch(error){await pageFailure(activePage);throw error;}finally{await context.close();}
  }
  assert.deepEqual(fingerprintInstalledHost(),installed);assert.equal(hash(fs.readFileSync(manifestFile)),currentManifest);assert.equal(hash(fs.readFileSync(receiptFile)),summary.price_only_scope_equivalence_receipt.sha256);
  summary.resolved_issues=[{...issueReview.issue,status:'resolved',verified_in_host_manifest_sha256:currentManifest,purchase_total_result_file:'docs/laundry/rear-r7/editor/purchase-total-results.json'}];summary.known_issues=[];summary.errors=[];summary.engine_runtime_errors=[];
  summary.passed_scope={historical_v217_full_angle_phases_explicitly_reused:true,v218_site_stack_and_boundary_scope_explicitly_reused:true,current_all58_actual_assets_controllers_and76_saved_hinges_restored:true,current_purchase_rows_links_and_all_totals_consistent:true,current_three_cold_contexts_no_runtime_errors:true};
  summary.actual_editor_coverage='Final manifest:58 exact actual model assets/controllers (56 laundry plus2 preserved existing-appliance examples),76 saved laundry hinge states restored in3 cold contexts, all56 current site-status/closed-open-dimension checks, and consistent information-only-excluded purchase totals/benefits inputs. Full angle phases remain from v217; site/stack/height/legacy-door-control scope remains from v218, reused only with explicit unchanged-component receipts.';
  summary.status='final_acceptance_passed';summary.run_completed_at_utc=new Date().toISOString();summary.passed=true;summary.physical_installation_approved=false;
  write('results.json',summary);console.log('ACTUAL_8010_R7_FINAL_PRICE_ACCEPTANCE_PASSED 58 actual assets/controllers,3 cold contexts, consistent purchase totals');
}
async function pageFailure(page){
  if(!page||page.isClosed())return;
  const diagnostic=await page.evaluate(()=>({panel:document.querySelector('[data-laundry-panel]')?.innerText,
    sliders:[...document.querySelectorAll('[data-laundry-door-input]')].map(el=>({label:el.getAttribute('aria-label'),value:el.value})),
    toasts:[...document.querySelectorAll('.toast')].map(el=>el.innerText)})).catch(()=>null);
  write('failure-diagnostic.json',diagnostic);await page.screenshot({path:path.join(OUT,'acceptance-failure.png')}).catch(()=>{});
}
(process.env.LAUNDRY_R7_PRICE_ONLY_EQUIVALENCE?runPriceOnlyAcceptance():run()).catch(async error=>{
  summary.passed=false;summary.errors.push(safe(error.stack||error.message));
  if(activePage&&!activePage.isClosed())await activePage.screenshot({path:path.join(OUT,'acceptance-failure.png')}).catch(()=>{});
  write('results-failed.json',summary);write('results.json',summary);console.error(safe(error.stack||error.message));process.exitCode=1;
}).finally(async()=>{if(browser)await browser.close();});
