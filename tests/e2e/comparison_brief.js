// Dedicated loopback fixture only. Never runs against a customer or live local project.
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
  let page;
  try{
    const context=await browser.newContext({viewport:{width:1440,height:1000},serviceWorkers:'block'});
    await context.addInitScript(()=>localStorage.setItem('lgb.tour.v1','1'));
    const unsafe=[],errors=[],writes=[];
    await context.route('**/*',route=>{
      const r=route.request(),u=new URL(r.url()),pid=u.pathname.match(/^\/api\/projects\/([^/]+)/)?.[1];
      if((['localhost','127.0.0.1'].includes(u.hostname)&&u.port==='8010')||(pid&&pid!=='p_001')||(!['GET','HEAD','OPTIONS'].includes(r.method())&&u.origin!==url.origin)){
        unsafe.push(`${r.method()} ${u.origin}${u.pathname}`);return route.abort('blockedbyclient');
      }
      return route.continue();
    });
    const request=async(suffix,method='GET',data)=>{
      const r=await context.request.fetch(`${url.origin}/api/projects/p_001${suffix}`,{method,data,headers:{'X-Share-Token':token}});
      assert(r.ok(),`${method} ${suffix}: ${safe(await r.text())}`);return r.json();
    };
    await request('/home/profile','PUT',{people:'4인 이상',people_count:null,comparison_space:null,comparison_zone_id:null});
    const initial=await request('/home'),planned=initial.profile.planned;
    page=await context.newPage();page.setDefaultTimeout(30000);
    page.on('pageerror',e=>errors.push(safe(e.message)));
    page.on('request',r=>{if(r.url().includes('/home/profile')&&r.method()==='PUT')writes.push(r.postDataJSON());});
    await page.goto(url.href,{waitUntil:'domcontentloaded'});
    await page.waitForFunction(()=>window.__lgbScene?.().length===4);
    await page.locator('#lib .prod .kit-tag').first().waitFor();
    assert.match(await page.locator('#designEntry .comparison-summary').innerText(),/^공간·가구원 정보에 맞춘 가전 비교\s*가구원 수·집 면적 입력$/);
    assert.match(await page.locator('#lib .prod').first().innerText(),/4명 이상 가구 참고 추천/);
    assert.doesNotMatch(await page.locator('#lib .prod').first().innerText(),/인원별 비교 범위|공식 표기 용량|스캔·도면 범위|설치 공간 확인이 필요/);
    console.log('PASS 초기 제목·버튼만 표시 / 4명 이상 참고 추천 상단 / 긴 설명 제거');
    const qty=await page.locator('#lib [data-design-qty]').evaluateAll(nodes=>nodes.map(n=>[n.dataset.designQty,n.value]));
    await page.locator('[data-comparison-edit]').click();
    await page.locator('[data-comparison-people]').fill('6');
    await page.locator('[data-comparison-next]').click();
    await page.locator('[data-comparison-space="utility"]').click();
    await page.locator('[data-comparison-next]').click();
    await page.locator('[data-comparison-new]').click();
    for(const [key,value] of Object.entries({x:1000,y:1000,w:4000,d:3000})){
      const input=page.locator(`[data-ka-dim="${key}"]`);
      await input.fill(String(value));await input.dispatchEvent('change');
    }
    assert.equal(writes.length,0,'save only on final confirmation');
    const [saved]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/home/profile')&&r.request().method()==='PUT'),page.locator('[data-ka-ok]').click()]);
    assert(saved.ok(),safe(await saved.text()));
    await page.locator('.comparison-brief').waitFor({state:'detached'});
    await page.waitForFunction(()=>document.querySelector('#lib .prod .kit-tag')?.textContent.includes('참고 추천'));
    assert.match(await page.locator('#designEntry .comparison-summary').innerText(),/6명\s+다용도실\s+3\.63평/);
    assert.match(await page.locator('#designEntry .comparison-summary').innerText(),/편집/);
    const home=await request('/home');assert.equal(home.profile.people_count,6);assert.equal(home.profile.comparison_space,'utility');
    assert.deepEqual(home.profile.planned,planned);
    const zones=await request('/zones'),selected=zones.find(z=>z.zone_id===home.profile.comparison_zone_id);
    assert.equal(selected.purpose,'utility');
    const rec=await request('/assembly/recommendations','POST',{scope:'space',space:'utility',zone_id:selected.zone_id});
    const recommended=new Set(rec.recommendations.map(r=>r.sku));
    const first=await page.locator('#lib .prod').first().getAttribute('data-sku');
    assert(recommended.has(first),'actual displayed variant is recommended');
    assert(rec.recommendations.every(r=>r.status==='check'));
    assert.equal(writes.length,1);assert(!('planned' in writes[0]));
    console.log('PASS 6명→다용도실→영역12㎡ 확정→동일 목록 / 가전·수량 보존 / 해당 공간 추천 상단');
    const lib=page.locator('.lib');await lib.evaluate(el=>el.scrollTop=180);
    const scroll=await lib.evaluate(el=>el.scrollTop);
    await page.locator('[data-comparison-edit]').click();await page.locator('[data-comparison-people]').fill('2');
    await page.locator('[data-comparison-close]').click();
    assert.equal(writes.length,1);assert.equal((await request('/home')).profile.people_count,6);
    assert(Math.abs((await lib.evaluate(el=>el.scrollTop))-scroll)<3);
    await page.reload({waitUntil:'domcontentloaded'});
    await page.waitForFunction(()=>document.querySelector('#designEntry .comparison-summary')?.textContent.includes('6명'));
    assert.match(await page.locator('#designEntry .comparison-summary').innerText(),/6명\s+다용도실\s+3\.63평/);
    assert.deepEqual((await request('/home')).profile.planned,planned);
    assert.equal(unsafe.length,0);assert.equal(errors.length,0,errors.join('\n'));
    assert.equal(new Set(qty.map(r=>r[0])).size,qty.length);
    if(process.env.COMPARISON_SHOT)await page.screenshot({path:process.env.COMPARISON_SHOT,fullPage:false});
    console.log('PASS 편집 취소·스크롤 보존 / 새로고침 복원 / 사용자 서버 쓰기0 / 브라우저 예외0');
    let held,arrived;
    const waiting=new Promise(resolve=>arrived=resolve);
    await context.route('**/api/projects/p_001/home/profile',route=>{
      if(route.request().method()==='PUT'){held=route;arrived();}else return route.continue();
    });
    await page.locator('[data-comparison-edit]').click();await page.locator('[data-comparison-people]').fill('7');
    await page.locator('[data-comparison-next]').click();await page.locator('[data-comparison-next]').click();
    await page.locator('[data-ka-ok]').click();await waiting;
    await page.evaluate(()=>{location.hash='#/new';});
    await page.locator('.comparison-brief').waitFor({state:'detached'});
    const late=page.waitForResponse(r=>r.url().endsWith('/home/profile')&&r.request().method()==='PUT');
    await held.continue();assert((await late).ok());
    assert.equal(new URL(page.url()).hash,'#/new');assert.equal(await page.locator('.comparison-brief').count(),0);
    assert.equal(errors.length,0,errors.join('\n'));assert.equal(unsafe.length,0);
    await request('/home/profile','PUT',{people_count:6});
    console.log('PASS 저장 중 화면 이동 정리 / 늦은 응답이 새 화면을 덮지 않음');
  }catch(error){
    if(page)console.error(safe(await page.locator('.comparison-brief,#designEntry,#lib .prod:first-child').allInnerTexts().catch(()=>[])));
    throw Error(safe(error.stack||error));
  }finally{await browser.close();}
})().catch(e=>{console.error(safe(e.stack||e));process.exitCode=1;});
