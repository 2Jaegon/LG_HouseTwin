// 격리 8013/p_001에서 catalog/families 대기 중 CTA를 누르는 읽기 전용 Chrome 회귀.
// NODE_PATH=<Playwright node_modules> node tests/e2e/appliance_first_early_load.js [--baseline=hash] [--home-failure=once] [--fixture=path]
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {chromium} = require('playwright');
const option = name => process.argv.find(arg => arg.startsWith(`--${name}=`))?.slice(name.length + 3);
const baseline = option('baseline');
const homeFailure = option('home-failure');
assert(!baseline || /^[a-f0-9]{7,40}$/.test(baseline), 'baseline은 로컬 commit hash만 허용');
assert(!homeFailure || homeFailure === 'once', 'home-failure는 첫 GET 1회 실패만 허용');
const fixture = JSON.parse(fs.readFileSync(option('fixture') || path.resolve(__dirname, '../../../appliance-first-browser-project.json'), 'utf8'));
const target = new URL(fixture.url);
assert(target.protocol === 'http:' && ['localhost','127.0.0.1'].includes(target.hostname) && target.port === '8013', '격리 loopback 8013만 허용');
assert(/^#\/c\/p_?001(?:[/?#]|$)/.test(decodeURIComponent(target.hash)) && !/p_?002/.test(target.href), '격리 p_001만 허용');
const token = new URLSearchParams(target.hash.split('?')[1] || '').get('t');
const safe = value => String(value).replaceAll(token || '\0', '[redacted]').replace(/([?&](?:t|token|share_token)=)[^&\s"']+/g, '$1[redacted]');
const pinned = baseline ? Object.fromEntries(['remodel.js','applianceentry.js'].map(name => [name,
  execFileSync('git', ['show', `${baseline}:apps/web/js/${name}`], {cwd:path.resolve(__dirname, '../..'), encoding:'utf8'})])) : {};
let release, signal;
const gate = new Promise(resolve => { release = resolve; });
const waiting = new Promise(resolve => { signal = resolve; });
let stage = 'Chrome 시작', browser;
const deadline = setTimeout(() => {
  console.error('TIMEOUT: '+stage);
  process.exitCode = 2;
  browser?.close().catch(()=>{});
  setTimeout(()=>process.exit(2),1000).unref();
},59000);
(async () => {
  browser = await chromium.launch({channel:'chrome', headless:true,timeout:15000});
  const context = await browser.newContext({viewport:{width:1440,height:1000},serviceWorkers:'block'});
  const errors = [], blockedWrites = [];let homeReads = 0;
  try {
    let expectedSkus = [];
    if (homeFailure) {
      stage = 'fixture home 읽기';
      const response = await context.request.get(`${target.origin}/api/projects/${fixture.project_id}/home`, {headers:token?{'X-Share-Token':token}:{},timeout:15000});
      assert(response.ok(), '격리 fixture의 기존 선택을 읽을 수 없음');
      const home = await response.json();
      expectedSkus = (home.profile?.planned || []).map(row => row.sku);
      assert(expectedSkus.length && expectedSkus.every(sku => typeof sku === 'string' && sku), '503 시나리오는 기존 확정 SKU가 있는 fixture만 허용');
    }
    await context.addInitScript(() => {localStorage.setItem('lgb.tour.v1','1');});
    await context.route('**/*', async route => {
      const request = route.request(), url = new URL(request.url());
      const project = url.pathname.match(/^\/api\/projects\/([^/]+)/)?.[1];
      if ((['localhost','127.0.0.1'].includes(url.hostname) && url.port === '8010') || project && !/^p_?001$/.test(decodeURIComponent(project))) return route.abort('blockedbyclient');
      if (!['GET','HEAD','OPTIONS'].includes(request.method()) && !url.pathname.endsWith('/assembly/recommendations')) {
        blockedWrites.push(request.method()+' '+url.pathname);return route.abort('blockedbyclient');
      }
      const file = url.pathname.split('/').pop();
      if (url.origin === target.origin && pinned[file]) return route.fulfill({status:200,contentType:'text/javascript',body:pinned[file]});
      if (url.origin === target.origin && /^\/api\/projects\/p_?001\/home$/.test(url.pathname) && request.method() === 'GET') {
        homeReads++;
        if (homeFailure && homeReads === 1) return route.fulfill({status:503,contentType:'application/json',body:'{"detail":"프로브: 첫 home 조회만 일시 실패"}'});
      }
      if (url.origin === target.origin && url.pathname === '/api/catalog/families') {signal();await gate;}
      return route.continue();
    });
    const page = await context.newPage();
    page.setDefaultTimeout(10000);
    page.on('pageerror', error => errors.push(safe(error.message)));
    stage = '페이지 준비';
    await page.goto(target.href, {waitUntil:'domcontentloaded',timeout:15000});
    stage = 'families 보류 확인';
    let timeout;
    try {await Promise.race([waiting,new Promise((_,reject)=>{timeout=setTimeout(()=>reject(Error('families 요청이 관찰되지 않음')),15000);})]);}
    finally {clearTimeout(timeout);}
    stage = '조기 CTA 클릭';
    await page.locator('#libTabs [data-tab="kitchen"]').click();
    await page.locator('[data-hd-open]:visible').first().click();
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    const toast = await page.locator('#toast').textContent().catch(() => '');
    const early = {baseline:baseline || 'working-tree',refresh_tdz:/refresh.*initialization|initialization.*refresh/.test(toast || ''),
      picker_count:await page.locator('#designAppliances .appliance-picker').count(),page_errors:errors};
    console.log(JSON.stringify(early));
    release();
    assert.equal(early.refresh_tdz,false,'catalog/families 대기 중 클릭에서 refresh TDZ가 발생함');
    assert.equal(early.picker_count,0,'저장 선택을 읽기 전에 모델 선택창이 열림');
    stage = '저장 선택 준비 후 진입';
    await page.waitForFunction(() => document.querySelector('#runEd .pfl') || document.querySelector('#designAppliances .appliance-picker'), null, {timeout:20000});
    if (homeFailure) {
      const latePicker = await page.locator('#designAppliances .appliance-picker').count();
      console.log(JSON.stringify({scenario:'home-first-503',home_reads:homeReads,late_picker_count:latePicker,expected_count:expectedSkus.length}));
      assert.equal(latePicker,0,'첫 home GET 실패를 빈 선택으로 취급해 기존 모델 대신 picker를 열었음');
      const summary = await page.locator('#runEd [data-panel-section="appliances"]').innerText();
      for (const sku of new Set(expectedSkus)) assert(summary.includes(sku) && summary.includes(`${expectedSkus.filter(value=>value===sku).length}대`), '재조회 후 기존 모델·수량이 요약에 유지되어야 함');
    }
    console.log(JSON.stringify({result:'PASS',late_entry:true,home_reads:homeReads,blocked_writes:blockedWrites.length,page_errors:errors}));
  } finally {release();stage='Chrome 정리';await browser.close();clearTimeout(deadline);}
})().catch(error => {clearTimeout(deadline);console.error(safe(stage+': '+error.message));process.exitCode=1;});
