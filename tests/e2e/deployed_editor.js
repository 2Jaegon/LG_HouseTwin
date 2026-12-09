// Read-only acceptance of an explicitly supplied deployed house. Never creates a sample or changes a customer project.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require('playwright');
const input=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const url=new URL(input.url),pid=url.hash.match(/^#\/c\/(p_\d+)\?/)[1];
assert(url.origin==='https://lg-housetwin.pages.dev');
const token=new URLSearchParams(url.hash.split('?')[1]).get('t');assert(token);
const safe=e=>String(e).replaceAll(token,'[redacted]');
(async()=>{
 const browser=await chromium.launch({channel:'chrome'});
 try{
  const context=await browser.newContext({viewport:{width:1440,height:1000},serviceWorkers:'block'});
  const config=await (await context.request.get(new URL('/config.js',url).href)).text();
  const api=new URL(config.match(/window\.LGB_API\s*=\s*"([^"]+)"/)[1]);assert(api.protocol==='https:');
  const get=async suffix=>{const r=await context.request.get(new URL('/api/projects/'+pid+suffix,api).href,{headers:{'X-Share-Token':token}});assert(r.ok(),`GET ${suffix}: ${r.status()}`);return r.json();};
  const before=await get(''),home=await get('/home'),version=await get('/version');
  const blocked=[],errors=[];
  await context.route('**/*',route=>{
   const r=route.request();
   if(!['GET','HEAD','OPTIONS'].includes(r.method())){blocked.push({method:r.method(),path:new URL(r.url()).pathname});return route.abort();}
   return route.continue();
  });
  await context.addInitScript(()=>{
   try{localStorage.setItem('lgb.tour.v1','1');}catch{}
   document.addEventListener('lgb:scene-ready',event=>{window.__acceptanceScene={ok:event.ok,url:event.url};});
  });
  const page=await context.newPage();page.setDefaultTimeout(60000);
  page.on('pageerror',e=>errors.push(safe(e.message)));
  page.on('console',m=>{if(m.type()==='error'&&/다시 읽기 실패|TypeError|ReferenceError/.test(m.text()))errors.push(safe(m.text()));});
  await page.goto(url.href,{waitUntil:'domcontentloaded'});
  await page.locator('#lib .prod').first().waitFor();
  await page.waitForFunction(pid=>window.__acceptanceScene?.ok===true&&window.__acceptanceScene.url.includes('/projects/'+pid+'/'),pid);
  assert.equal(await page.locator('.viewer-fallback').count(),0);
  assert(await page.locator('#viewer canvas').isVisible());
  const shapes=await page.locator('#plan [data-wall]').count();
  const after=await get(''),afterHome=await get('/home'),afterVersion=await get('/version');
  assert.deepEqual(after.scene_state,before.scene_state);
  assert.deepEqual(afterHome.profile,home.profile);assert.deepEqual(afterVersion,version);
  assert.equal(errors.length,0,errors.join('\n'));
  await page.screenshot({path:path.resolve(__dirname,'../../../deployed-editor-3d.png')});
  const proof={verified:true,origin:url.origin,project_id:pid,actual_3d_scene_ready:true,canvas_visible:true,
   product_cards:await page.locator('#lib .prod').count(),plan_wall_nodes:shapes,unchanged_project:true,unchanged_profile:true,
   project_version_unchanged:true,blocked_non_get_requests:blocked.length,successful_write_requests:0,page_errors:errors.length};
  fs.writeFileSync(path.resolve(__dirname,'../../../deployed-editor-proof.json'),JSON.stringify(proof,null,2));
  console.log(JSON.stringify(proof));
 }finally{await browser.close();}
})().catch(e=>{console.error(safe(e.stack||e));process.exitCode=1;});
