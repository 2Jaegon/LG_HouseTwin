// Actual 8010 WebGL acceptance. Only the newly seeded synthetic project may be mutated.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {createRequire}=require('node:module');
const ROOT=path.resolve(__dirname,'../..'),OUT=path.join(ROOT,'docs/laundry/rear-r7/editor');
const req=createRequire(process.env.PLAYWRIGHT_PACKAGE||'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/playwright/package.json');
const {chromium}=req('playwright');
const marker=JSON.parse(fs.readFileSync(process.env.LAUNDRY_R7_QA_MARKER||path.join(ROOT,'tmp/host-r7/actual-8010-qa-private.json'),'utf8'));
assert(marker.new_synthetic_project===true&&marker.items.length===56);
assert(!['p_001','p_002'].includes(marker.project_id),'The original projects are read-only');
const PID=marker.project_id,BASE='http://localhost:8010',fragment=new globalThis.URL(marker.customer_url).hash;
const token=new URLSearchParams(fragment.split('?')[1]||'').get('t');assert(token);
const QA_URL=BASE+'/#/c/'+encodeURIComponent(PID)+'?t='+encodeURIComponent(token);
const safe=e=>String(e).replaceAll(token,'[redacted]');
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
fs.mkdirSync(OUT,{recursive:true});

(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
 let page;
 try{
  const context=await browser.newContext({viewport:{width:1600,height:1100},serviceWorkers:'block'});
  await context.addInitScript(()=>localStorage.setItem('lgb.tour.v1','1'));
  await context.route('**/*',route=>{
   const r=route.request(),u=new globalThis.URL(r.url()),pid=u.pathname.match(/^\/api\/projects\/([^/]+)/)?.[1];
   if(![BASE,'http://127.0.0.1:8010'].includes(u.origin)||pid&&pid!==PID||!['GET','HEAD','OPTIONS'].includes(r.method())&&!pid)return route.abort('blockedbyclient');
   return route.continue();
  });
  page=await context.newPage();const errors=[],assets=new Map(),pending=[];
  page.on('pageerror',e=>errors.push(safe(e.stack||e.message)));
  page.on('response',r=>{if(/\/models\/products\/[^/]+\.glb$/.test(r.url()))pending.push(r.body().then(b=>assets.set(new globalThis.URL(r.url()).pathname.split('/').pop(),{sha256:hash(b),bytes:b.length})));});
  await page.goto(QA_URL,{waitUntil:'domcontentloaded'});
  await page.waitForFunction(n=>window.__lgbScene?.().length===n,56,{timeout:90000});
  for(const item of marker.items){
   await page.waitForFunction(id=>!!window.__lgbDoors?.(id)?.parts?.length,item.placement_id,{timeout:60000});
  }
  const first=marker.items.find(x=>x.sku==='FG24EN');
  await page.evaluate(id=>window.__lgbSelect(id),first.placement_id);
  await page.locator('[data-laundry-panel]').waitFor({timeout:15000});
  const result=await page.evaluate(id=>({scene:window.__lgbScene().length,doors:window.__lgbDoors(id),node:window.__lgbDoorNode(id,'DoorHinge'),bounds:window.__lgbBounds(id)}),first.placement_id);
  await Promise.all(pending);
  console.log('ACTUAL_8010_PROBE',JSON.stringify({project_id:PID,loaded_model_assets:assets.size,diagnostic:result,panel:(await page.locator('[data-laundry-panel]').innerText()).slice(0,1400),page_errors:errors}));
  await page.screenshot({path:path.join(OUT,'all56-in-actual-editor.png')});
 }finally{await browser.close();}
})().catch(e=>{console.error(safe(e.stack||e.message));process.exitCode=1;});
