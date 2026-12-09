// Own8014 fixture only: real WebGL and failed WebGL must both reach a usable house editor.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require('playwright');
const fixture=JSON.parse(fs.readFileSync(process.argv[2]||path.resolve(__dirname,'../../../viewer-startup-browser-project.json'),'utf8'));
const url=new URL(fixture.url);assert(url.port==='8014'&&['localhost','127.0.0.1'].includes(url.hostname)&&fixture.project_id==='p_001');
const token=new URLSearchParams(url.hash.split('?')[1]).get('t');
const safe=e=>String(e).replaceAll(token,'[redacted]');
(async()=>{
 const browser=await chromium.launch({channel:'chrome'});
 try{
  for(const failedWebGL of [true,false]){
   const context=await browser.newContext({viewport:{width:1440,height:1000},serviceWorkers:'block'});
   const errors=[],unsafe=[];
   await context.route('**/*',route=>{
    const r=route.request(),u=new URL(r.url()),pid=u.pathname.match(/^\/api\/projects\/([^/]+)/)?.[1];
    if((u.hostname==='localhost'||u.hostname==='127.0.0.1')&&u.port==='8010'||pid&&pid!=='p_001'||!['GET','HEAD','OPTIONS'].includes(r.method())&&u.origin!==url.origin){unsafe.push(u.pathname);return route.abort();}
    return route.continue();
   });
   await context.addInitScript(({failedWebGL})=>{
    try{localStorage.setItem('lgb.tour.v1','1');localStorage.setItem('lgb.ui.p_001',JSON.stringify({view:'3d',cam:{pos:[8,9,10],target:[1,0,2]}}));}catch{}
    if(failedWebGL){const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(kind,...args){return /webgl/i.test(kind)?null:original.call(this,kind,...args);};}
   },{failedWebGL});
   const get=async suffix=>{const r=await context.request.get(url.origin+'/api/projects/p_001'+suffix,{headers:{'X-Share-Token':token}});assert(r.ok());return r.json();};
   const before=await get(''),home=await get('/home');
   const page=await context.newPage();page.setDefaultTimeout(45000);
   page.on('pageerror',e=>{errors.push(safe(e.stack||e.message));console.log('PAGE_ERROR',safe(e.stack||e.message));});
   page.on('console',m=>{if(m.type()==='error'&&/다시 읽기 실패|TypeError|ReferenceError/.test(m.text()))errors.push(safe(m.text()));});
   await page.goto(url.href,{waitUntil:'domcontentloaded'});
   await page.locator('#lib .prod').first().waitFor();
   await page.waitForFunction(n=>document.querySelectorAll('#plan [data-pl]').length===n,before.scene_state.placements.length);
   if(failedWebGL){
    await page.locator('.viewer-fallback').waitFor();
    assert.equal(await page.locator('#hud').count(),1,'실패한 canvas만 제거하고 편집기 HUD는 유지해야 한다');
    assert.equal(await page.locator('.studio').getAttribute('data-view'),'plan');
    assert(await page.locator('#walk').isDisabled());
    assert.equal(await page.locator('#viewer canvas').count(),0);
    const box=await page.locator('.canvas > .plan-pane').boundingBox();assert(box.width>400&&box.height>300);
    const original=before.scene_state.placements.find(p=>p.placement_id===fixture.ids.table);
    await page.locator(`#plan [data-pl="${fixture.ids.table}"]`).click();
    const saved=page.waitForResponse(r=>r.url().endsWith('/placements/'+fixture.ids.table)&&r.request().method()==='PATCH');
    await page.keyboard.press('ArrowRight');assert((await saved).ok());
    const after=(await get('')).scene_state.placements.find(p=>p.placement_id===fixture.ids.table);
    assert(after.center_xz[0]>original.center_xz[0]);assert.deepEqual(after.size_m,original.size_m);
    assert.deepEqual((await get('/home')).profile.planned,home.profile.planned);
    const place=page.locator('#lib [data-place]').first(),sku=await place.getAttribute('data-place');
    const placed=page.waitForResponse(r=>r.url().endsWith('/auto-place')&&r.request().method()==='POST');
    await place.click();const response=await placed;assert(response.ok(),safe(await response.text()));
    const added=(await response.json()).placement;assert.equal(added.sku,sku);
    assert(!before.scene_state.placements.some(p=>p.placement_id===added.placement_id));
    await page.locator(`#plan [data-pl="${added.placement_id}"]`).waitFor();
    assert.deepEqual((await get('/home')).profile.planned,home.profile.planned);
    const removed=await context.request.delete(url.origin+'/api/projects/p_001/placements/'+added.placement_id,{headers:{'X-Share-Token':token}});assert(removed.ok());
    const ui=await page.evaluate(()=>JSON.parse(localStorage.getItem('lgb.ui.p_001')));
    assert.equal(ui.view,'3d');assert.deepEqual(ui.cam,{pos:[8,9,10],target:[1,0,2]});
    await page.locator('[data-viewer-retry]').click();
    await page.locator('.viewer-fallback').waitFor();await page.locator('#lib .prod').first().waitFor();
    await page.waitForFunction(n=>document.querySelectorAll('#plan [data-pl]').length===n,before.scene_state.placements.length);
    console.log('PASS WebGL 실패→집·가전 목록·전체 평면도 / 실제 이동·가전 배치 / 치수·수량·카메라 보존 / 재시도');
   }else{
    await page.waitForFunction(()=>window.__lgbScene?.().length===4);
    assert.equal(await page.locator('.viewer-fallback').count(),0);
    assert(await page.locator('#viewer canvas').isVisible());
    console.log('PASS WebGL 지원→실제3D 모델4개와 편집기 정상 로딩');
   }
   assert.equal(errors.length,0,errors.join('\n'));assert.equal(unsafe.length,0);
   await context.close();
  }
 }finally{await browser.close();}
})().catch(error=>{console.error(safe(error.stack||error));process.exitCode=1;});
