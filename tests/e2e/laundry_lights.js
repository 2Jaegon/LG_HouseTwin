// 사용자 서버/원본 집을 차단한 별도8014/p_001 fixture의 실제 웹 통합 검증.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require('playwright');
const fixture=JSON.parse(fs.readFileSync(process.argv[2]||path.resolve(__dirname,'../../../laundry-lights-browser-project.json'),'utf8'));
const url=new URL(fixture.url);
assert(url.protocol==='http:'&&['localhost','127.0.0.1'].includes(url.hostname)&&url.port==='8014'&&fixture.project_id==='p_001');
assert(/^#\/c\/p_001(?:[/?#]|$)/.test(url.hash));
const token=new URLSearchParams(url.hash.split('?')[1]||'').get('t');
const safe=e=>String(e).replaceAll(token||'\0','[redacted]');
(async()=>{
  const browser=await chromium.launch({channel:process.env.PLAYWRIGHT_CHANNEL||'chrome'});
  let activePage;
  try{
    const context=await browser.newContext({viewport:{width:1440,height:1000},serviceWorkers:'block'});
    await context.addInitScript(()=>localStorage.setItem('lgb.tour.v1','1'));
    await context.route('**/*',route=>{
      const r=route.request(),u=new URL(r.url()),pid=u.pathname.match(/^\/api\/projects\/([^/]+)/)?.[1];
      if((['localhost','127.0.0.1'].includes(u.hostname)&&u.port==='8010')||(pid&&pid!=='p_001')||(!['GET','HEAD','OPTIONS'].includes(r.method())&&u.origin!==url.origin))return route.abort('blockedbyclient');
      return route.continue();
    });
    const page=activePage=await context.newPage();
    const errors=[];page.on('pageerror',e=>errors.push(safe(e.message)));
    const get=async()=>{const r=await context.request.get(`${url.origin}/api/projects/p_001`,{headers:{'X-Share-Token':token}});assert(r.ok());return r.json();};
    const fixtureRequest=async(suffix,method,data)=>{const r=await context.request.fetch(`${url.origin}/api/projects/p_001${suffix}`,{method,data,headers:{'X-Share-Token':token}});assert(r.ok(),`${method} ${suffix}`);return r.json();};
    // 이 스크립트 전용 집만 초기화한다. 동일 테스트 반복 시 사용자 집은 접근할 수 없다.
    for(const light of (await get()).scene_state.ceiling_lights||[])await fixtureRequest(`/ceiling-lights/${encodeURIComponent(light.light_id)}`,'DELETE');
    await fixtureRequest('/ceiling','PUT',{base_mm:null});
    await fixtureRequest(`/placements/${fixture.ids.table}`,'PATCH',{center_xz:[5,4],yaw_rad:Math.PI/2,snap:false,slot:false,check:'off'});
    const response=async(action,suffix,method='POST')=>{const [r]=await Promise.all([page.waitForResponse(r=>r.url().split('?')[0].endsWith(suffix)&&r.request().method()===method,{timeout:60000}),action()]);assert(r.ok(),`${method} ${suffix}: ${await r.text()}`);return r.json();};
    const field=async(key,value)=>{const el=page.locator(`[data-light-field="${key}"]`);await el.fill(String(value));await el.dispatchEvent('change');};
    const clickFloor=async(xz)=>{const p=await page.evaluate(xz=>window.__lgbToScreen(xz),xz);assert(p&&p.every(Number.isFinite));await page.mouse.click(p[0],p[1]);};
    await page.goto(url.href,{waitUntil:'domcontentloaded'});
    await page.waitForFunction(()=>window.__lgbScene?.().length===4);
    await page.locator('#libTabs [data-tab="decor"]').click();
    await page.locator('#lightingLib').waitFor({state:'visible',timeout:15000});
    assert.equal(await page.locator('#lightingLib [data-light-model]').count(),15);
    console.log('PASS 조명15종 웹 라이브러리');
    await page.evaluate(id=>window.__lgbSelect(id),fixture.ids.washer);
    await page.locator('[data-lp-target]').waitFor();
    assert.equal(await page.locator('[data-lp-target]').inputValue(),'id:'+fixture.ids.dryer);
    const dryerBefore=(await get()).scene_state.placements.find(p=>p.placement_id===fixture.ids.dryer);
    const stackPreview=await response(()=>page.locator('[data-lp-preview]').click(),'/laundry-stacks');
    assert(stackPreview.ok&&!stackPreview.applied);
    assert.deepEqual((await get()).scene_state.placements.find(p=>p.placement_id===fixture.ids.dryer),dryerBefore);
    const stacked=await response(()=>page.locator('[data-lp-apply]').click(),'/laundry-stacks');
    assert(stacked.applied);
    await page.waitForFunction(id=>window.__lgbScene().find(p=>p.placement_id===id)?.base_m>0,fixture.ids.dryer);
    const placements=(await get()).scene_state.placements;
    assert.equal(placements.length,4);assert.equal(placements.find(p=>p.placement_id===fixture.ids.dryer).stack_on,fixture.ids.washer);
    await page.waitForFunction(id=>window.__lgbBounds(id)?.y0>1,fixture.ids.dryer);
    console.log('PASS 기존 건조기 재사용·수량 유지·실제 3D 적층·저장');
    await page.evaluate(id=>window.__lgbSelect(id),fixture.ids.fridge);
    await page.waitForFunction(id=>window.__lgbDoors(id)?.parts.some(p=>p.kind!=='door'),fixture.ids.fridge);
    // 문 열기는 따로 창 없이 누르자마자 문·서랍을 모두 열고, 다시 누르면 닫는다
    await page.locator('#actDoor').click();
    assert.equal(await page.locator('#actBar #doorPanel').count(),0); // 메뉴 자리에 문 창이 뜨지 않는다
    await page.waitForFunction(id=>{const d=window.__lgbDoors(id);return d.parts.every(p=>d.state[p.id]>0);},fixture.ids.fridge);
    assert.match(await page.locator('#actDoor').innerText(),/문 닫기/);
    await page.locator('#actDoor').click();
    await page.waitForFunction(id=>Object.values(window.__lgbDoors(id).state).every(v=>v===0),fixture.ids.fridge);
    console.log('PASS 문·서랍 전체 열기/닫기 실제 컨트롤러');
    const tableBefore=(await get()).scene_state.placements.find(p=>p.placement_id===fixture.ids.table);
    const edge=await fixtureRequest(`/placements/${fixture.ids.table}`,'PATCH',{center_xz:[30,30],snap:false,slot:false,check:'off'});
    assert.equal(edge.blocked.kind,'boundary');
    const table=edge.placement,[w,,d]=table.size_m,[cx,cz]=table.center_xz,a=table.yaw_rad;
    for(const x of [-w/2,w/2])for(const z of [-d/2,d/2]){const px=cx+x*Math.sin(a)+z*Math.cos(a),pz=cz-x*Math.cos(a)+z*Math.sin(a);assert(px>=-1e-5&&px<=8+1e-5&&pz>=-1e-5&&pz<=7+1e-5);}
    await fixtureRequest(`/placements/${fixture.ids.table}`,'PATCH',{center_xz:tableBefore.center_xz,yaw_rad:tableBefore.yaw_rad,snap:false,slot:false,check:'off'});
    console.log('PASS 검사 끔 요청도 가구 전체 외곽을 집 바닥 안으로 제한');
    await page.locator('#libTabs [data-tab="decor"]').click();
    await page.locator('#lightingLib [data-decor-pick="floor"]').click();
    assert.equal(await page.locator('#lightingLib [data-light-model]').count(),1);
    await page.locator('[data-light-model="floor1"]').click();
    const floor=await response(()=>clickFloor([4,3]),'/ceiling-lights');
    assert(floor.check.can_place&&!floor.applied);assert.equal(((await get()).scene_state.ceiling_lights||[]).length,0);
    await page.locator('[data-light-field="power"]').selectOption('no');
    const blocked=await response(()=>page.locator('[data-light-preview]').click(),'/ceiling-lights');
    assert(!blocked.check.can_place);assert(await page.locator('[data-light-apply]').isDisabled());
    await page.locator('[data-light-field="power"]').selectOption('unknown');
    const checked=await response(()=>page.locator('[data-light-preview]').click(),'/ceiling-lights');
    assert(checked.check.can_place&&!checked.check.installation_verified);
    const applied=await response(()=>page.locator('[data-light-apply]').click(),'/ceiling-lights');
    assert(applied.applied);
    await page.waitForFunction(id=>window.__lgbLightInfo(id)?.visible,applied.light.light_id);
    assert(Math.abs((await page.evaluate(id=>window.__lgbLightInfo(id),applied.light.light_id)).bounds_m.min[1])<.002);
    console.log('PASS 실제 바닥 조명·확인 필요 보존·불가 조건 차단');
    await page.locator('[data-light-model="dome1"]').click();
    const missing=await response(()=>clickFloor([4,5]),'/ceiling-lights');
    assert(!missing.check.can_place);
    await page.locator('[data-light-ceiling]').evaluate(el=>{el.closest('details').open=true;});
    await page.locator('[data-light-ceiling]').fill('2800');
    await page.locator('[data-light-ceiling-source]').selectOption('measured');
    await page.locator('[data-light-ceiling-confirmed]').check();
    await response(()=>page.locator('[data-light-ceiling-save]').click(),'/ceiling','PUT');
    await field('bottom_mm',2100);
    const pendant=await response(()=>page.locator('[data-light-preview]').click(),'/ceiling-lights');
    assert(pendant.check.can_place);
    const pendantSaved=await response(()=>page.locator('[data-light-apply]').click(),'/ceiling-lights');
    assert(pendantSaved.applied);
    await page.waitForFunction(id=>window.__lgbLightInfo(id)?.lamps.length>0,pendantSaved.light.light_id);
    const before=await page.evaluate(id=>window.__lgbLightInfo(id),pendantSaved.light.light_id);
    await page.locator('[data-light-ceiling]').fill('3000');
    await response(()=>page.locator('[data-light-ceiling-save]').click(),'/ceiling','PUT');
    await page.waitForFunction(({id,cord})=>Math.abs(window.__lgbLightInfo(id)?.lamps[0]?.cord_mm-cord-200)<1,{id:pendantSaved.light.light_id,cord:before.lamps[0].cord_mm});
    const after=await page.evaluate(id=>window.__lgbLightInfo(id),pendantSaved.light.light_id);
    assert(Math.abs(after.lamps[0].shade_bottom_mm-before.lamps[0].shade_bottom_mm)<1);
    console.log('PASS 실측 천장 저장·실제 줄 길이 변경·등갓 높이 보존');
    await page.reload({waitUntil:'domcontentloaded'});
    await page.waitForFunction(id=>window.__lgbBounds?.(id)?.y0>1,fixture.ids.dryer);
    await page.waitForFunction(()=>window.__lgbLights?.().length===2&&window.__lgbLightInfo?.().length===2);
    assert.equal((await get()).scene_state.placements.length,4);
    assert.deepEqual(errors,[]);
    await page.screenshot({path:path.resolve(__dirname,'../../../laundry-lights-browser-final.png')});
    console.log('PASS 새로고침 저장 복원·브라우저 예외 없음');
  }catch(error){
    if(activePage){
      const diagnostic=await activePage.evaluate(()=>{const el=document.querySelector('[data-light-model="floor1"]'),parents=[];for(let n=el;n;n=n.parentElement)parents.push({tag:n.tagName,id:n.id,className:n.className,open:n.open,hidden:n.hidden,display:getComputedStyle(n).display});return {parents,tab:document.querySelector('.lib')?.dataset.tab};}).catch(()=>null);
      fs.writeFileSync(path.resolve(__dirname,'../../../laundry-lights-browser-failure.json'),JSON.stringify(diagnostic,null,2));
      await activePage.screenshot({path:path.resolve(__dirname,'../../../laundry-lights-browser-failure.png')}).catch(()=>{});
    }
    throw error;
  }finally{await browser.close();}
})().catch(e=>{console.error(safe(e.message));process.exitCode=1;});
