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
  try{
    const context=await browser.newContext({viewport:{width:1440,height:1000},serviceWorkers:'block'});
    await context.addInitScript(()=>localStorage.setItem('lgb.tour.v1','1'));
    await context.route('**/*',route=>{
      const r=route.request(),u=new URL(r.url()),pid=u.pathname.match(/^\/api\/projects\/([^/]+)/)?.[1];
      if((['localhost','127.0.0.1'].includes(u.hostname)&&u.port==='8010')||(pid&&pid!=='p_001')||(!['GET','HEAD','OPTIONS'].includes(r.method())&&u.origin!==url.origin))return route.abort('blockedbyclient');
      return route.continue();
    });
    const page=await context.newPage();
    await page.goto(url.href,{waitUntil:'domcontentloaded'});
    await page.waitForFunction(()=>window.__lgbScene?.().length===4);
    await page.locator('#libTabs [data-tab="decor"]').click();
    await page.locator('#lightingLib').waitFor({state:'visible',timeout:15000});
    assert.equal(await page.locator('#lightingLib [data-light-model]').count(),15);
    console.log('PASS 조명15종 웹 라이브러리');
  }finally{await browser.close();}
})().catch(e=>{console.error(safe(e.message));process.exitCode=1;});
