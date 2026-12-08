// 격리 p_001 전용. 새 fixture에서 실행하며 사용자 서버/브라우저와 저장소를 사용하지 않는다.
// NODE_PATH=<별도 Playwright node_modules> node tests/e2e/appliance_first.js [BASE] [customerURL] [fixture.json]
// 또는 APPLIANCE_FIRST_BASE / APPLIANCE_FIRST_CUSTOMER_URL / APPLIANCE_FIRST_FIXTURE.
// fixture: {project_id:"p_001",url:"http://localhost:8013/#/c/p_001?t=..."}
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');

if (process.argv.includes('--help')) {
  console.log('NODE_PATH=<Playwright node_modules> node tests/e2e/appliance_first.js [http://127.0.0.1:8013] [customerURL] [fixture.json]\n격리 8013의 p_001만 허용. 초기 planned에는 category만 있고 확정 SKU가 없어야 합니다.');
  process.exit(0);
}
const [baseArg, customerArg, fixtureArg] = process.argv.slice(2);
const base = new URL(baseArg || process.env.APPLIANCE_FIRST_BASE || 'http://127.0.0.1:8013');
const fixturePath = fixtureArg || process.env.APPLIANCE_FIRST_FIXTURE || path.resolve(__dirname, '../../work/appliance-first-browser-project.json');
const fixture = fs.existsSync(fixturePath) ? JSON.parse(fs.readFileSync(fixturePath, 'utf8')) : {};
const rawCustomer = customerArg || process.env.APPLIANCE_FIRST_CUSTOMER_URL || fixture.url;
assert(base.protocol === 'http:' && ['localhost', '127.0.0.1'].includes(base.hostname) && base.port === '8013', '격리 loopback 8013 서버만 실행할 수 있습니다');
assert(rawCustomer, 'customerURL 또는 격리 fixture JSON을 지정해 주세요');
const customer = new URL(rawCustomer, base);
const decoded = decodeURIComponent(customer.pathname + customer.hash);
const projectId = decoded.match(/#\/c\/(p_?001)(?:[/?#]|$)/)?.[1];
assert(projectId && (!fixture.project_id || fixture.project_id === projectId), '격리 p_001 customerURL만 허용합니다');
assert(!/p_?002(?:[/?#]|$)/.test(decoded), '사용자 p002에는 접근할 수 없습니다');
// fixture의 localhost와 CLI의 127.0.0.1 차이는 같은 격리 origin으로 맞춘다.
const customerUrl = new URL(customer.pathname + customer.search + customer.hash, base.origin).href;
const shareToken = new URLSearchParams(customer.hash.split('?')[1] || '').get('t') || customer.searchParams.get('t');
const safe = value => String(value).replace(/([?&](?:t|token|share_token)=)[^&\s"']+/g, '$1[redacted]').replaceAll(shareToken || '\0', '[redacted]');
const count = (items, sku) => items.filter(x => x === sku).length;
const shots = process.env.APPLIANCE_FIRST_SHOTS;
if (shots) fs.mkdirSync(shots, {recursive:true});
let stage = '격리 브라우저 시작';
const check = (name, ok, detail = '') => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ` · ${safe(detail)}` : ''}`);
  assert(ok, name);
};

(async () => {
  const { chromium } = require('playwright'); // NODE_PATH로 외부 설치를 사용한다.
  const browser = await chromium.launch({channel:process.env.PLAYWRIGHT_CHANNEL||undefined});
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, serviceWorkers: 'block' });
  const errors = [], unsafeRequests = [], calls = [];
  let page;
  try {
    await ctx.addInitScript(() => { localStorage.setItem('lgb.tour.v1', '1'); });
    await ctx.route('**/*', async route => {
      const request = route.request(), url = new URL(request.url());
      const requestedProject = url.pathname.match(/^\/api\/projects\/([^/]+)/)?.[1];
      const originalServer = ['localhost', '127.0.0.1'].includes(url.hostname) && url.port === '8010';
      const foreignWrite = !['GET', 'HEAD', 'OPTIONS'].includes(request.method()) && url.origin !== base.origin;
      if (originalServer || foreignWrite || requestedProject && decodeURIComponent(requestedProject) !== projectId) {
        unsafeRequests.push(`${request.method()} ${url.origin}${url.pathname}`);
        return route.abort('blockedbyclient');
      }
      return route.continue();
    });
    page = await ctx.newPage();
    page.setDefaultTimeout(30000);
    page.on('pageerror', error => errors.push(safe(error.stack || error)));
    page.on('console', message => { if (message.type() === 'error') errors.push(safe(message.text())); });
    page.on('request', request => {
      const url = new URL(request.url());
      if (!url.pathname.startsWith(`/api/projects/${projectId}/`)) return;
      let body = null;
      try { body = request.postDataJSON(); } catch { /* GET 또는 JSON이 아닌 본문 */ }
      calls.push({ path: url.pathname, method: request.method(), body });
    });
    const home = async () => {
      const response = await ctx.request.get(`${base.origin}/api/projects/${projectId}/home`, { headers: shareToken ? { 'X-Share-Token': shareToken } : {} });
      assert(response.ok(), `격리 home 조회 HTTP ${response.status()}`);
      return response.json();
    };
    const plannedSkus = value => (value.profile?.planned || []).map(x => x.sku).filter(Boolean);
    const profileWrites = () => calls.filter(c => c.path.endsWith('/home/profile') && ['POST', 'PUT', 'PATCH'].includes(c.method));
    const tab = async name => {
      await page.locator(`#libTabs [data-tab="${name}"]`).click();
      await page.locator('[data-run-new]:visible').first().waitFor();
    };
    const entry = () => page.locator('[data-run-new]:visible').first().click();
    const picker = () => page.locator('#designAppliances .appliance-picker');
    const readonlySummary = async (fridge, dishwasher, fridgeCount) => {
      const summary = page.locator('#runEd section[data-panel-section="appliances"]');
      await summary.waitFor({ state: 'visible' });
      const text = await summary.innerText();
      check('설계 안에는 선택 모델·수량 요약과 변경만 표시', text.includes(fridge) && text.includes(dishwasher) && text.includes(`${fridgeCount}대`) && await summary.locator('[data-pf-change-appliances]').count() === 1);
      check('설계 안의 모델 검색·종류·추가·삭제 제거', await page.locator('#runEd [data-pf-add], #runEd [data-pf-drop], #runEd [data-pf-cat], #runEd #pfQ').count() === 0);
    };
    const selectionWrites = async action => {
      const response = page.waitForResponse(r => new URL(r.url()).pathname === `/api/projects/${projectId}/home/profile` && ['POST', 'PUT', 'PATCH'].includes(r.request().method()));
      await action();
      check('가전 확정 저장 성공', (await response).ok());
    };
    const scene = () => page.evaluate(() => JSON.stringify(window.__lgbScene().map(p => [p.placement_id, p.sku, p.center_xz])));
    const flowSnapshot = () => page.evaluate(() => {
      const root = document.querySelector('#runEd'), scroll = root.querySelector('.pfl');
      const key = element => JSON.stringify(element.dataset);
      return {
        scroll: scroll.scrollTop,
        scopes: [...root.querySelectorAll('[data-pf-scope]')].map(e => [e.dataset.pfScope, e.getAttribute('aria-pressed')]),
        zones: [...root.querySelectorAll('[data-pf-zone]')].map(e => [e.dataset.pfZone, e.getAttribute('aria-pressed'), e.className]),
        fields: [...root.querySelectorAll('input,select')].map(e => [key(e), e.value, e.checked ?? null]),
        details: [...root.querySelectorAll('details')].map(e => [e.querySelector('summary')?.textContent, e.open]),
      };
    });

    stage = '미확정 가전의 모든 진입점';
    const initial = await home();
    check('fixture는 종류만 고른 미확정 상태', (initial.profile?.planned || []).length > 0 && plannedSkus(initial).length === 0);
    await page.goto(customerUrl, { waitUntil: 'domcontentloaded' });
    await page.locator('#libTabs').waitFor();
    for (const name of ['kitchen', 'furniture', 'all']) {
      await tab(name); await entry(); await picker().waitFor({ state: 'visible' });
      check(`${name}: 외부 picker 먼저 표시`, await picker().isVisible() && !await page.locator('#runEd').isVisible());
      check('picker는 .lib 안에 표시', await page.locator('.lib.appliance-picking #designAppliances .appliance-picker').count() === 1);
      await picker().locator('[data-ap-cancel]').click();
      await picker().waitFor({ state: 'hidden' });
    }
    check('미확정 진입·취소는 선택 저장 없음', profileWrites().length === 0 && plannedSkus(await home()).length === 0);

    stage = '모델 2대와 식기세척기 1대 확정';
    await tab('kitchen'); await entry(); await picker().waitFor({ state: 'visible' });
    await picker().locator('[data-ap-cat="refrigerator"]').click();
    const fridgeAdd = picker().locator('[data-ap-add]:not([disabled])').first();
    const fridge = await fridgeAdd.getAttribute('data-ap-add');
    await picker().locator(`[data-ap-add=${JSON.stringify(fridge)}]:not([disabled])`).first().click();
    await picker().locator(`[data-ap-qty=${JSON.stringify(fridge)}]`).fill('2');
    await picker().locator(`[data-ap-qty=${JSON.stringify(fridge)}]`).press('Tab');
    await picker().locator('[data-ap-cat="dishwasher"]').click();
    const dishwasherAdd = picker().locator('[data-ap-add]:not([disabled])').first();
    const dishwasher = await dishwasherAdd.getAttribute('data-ap-add');
    await picker().locator(`[data-ap-add=${JSON.stringify(dishwasher)}]:not([disabled])`).first().click();
    await selectionWrites(() => picker().locator('[data-ap-confirm]').click());
    await page.locator('#runEd [data-pf-scope="kitchen"]').waitFor({ state: 'visible' });
    await readonlySummary(fridge, dishwasher, 2);
    const firstWrite = profileWrites().at(-1)?.body;
    const stored = plannedSkus(await home());
    check('profile에 동일 SKU 2대가 중복 레코드로 저장', count(stored, fridge) === 2 && count(stored, dishwasher) === 1 && count((firstWrite?.planned || []).map(p => p.sku), fridge) === 2);

    stage = '실제 영역과 후보 미리보기';
    await page.locator('#runEd [data-pf-scope="kitchen"]').click();
    await page.locator('#runEd [data-pf-zone]').first().click();
    const shapeDetails = page.locator('#runEd details').filter({ has: page.locator('[data-pf-shape]') }).first();
    if (await shapeDetails.count()) {
      if (await shapeDetails.getAttribute('open') === null) await shapeDetails.locator('summary').first().click();
      for (const box of await shapeDetails.locator('[data-pf-island]').all()) await box.setChecked(await box.getAttribute('data-pf-island') === 'storage');
      // 다중 형태 요청 예산을 쓰되 이 테스트에는 두 형태·수납 기능만 필요하다.
      for (const box of await shapeDetails.locator('[data-pf-shape]').all()) await box.setChecked(['rectangle', 'waterfall'].includes(await box.getAttribute('data-pf-shape')));
      await page.locator('#runEd [data-pf-dining-mode="none"]').click();
    }
    const originalScene = await scene();
    await page.locator('#runEd [data-pf-run]').click();
    await page.locator('#runEd [data-pf-card]').first().waitFor({ state: 'visible', timeout: 180000 });
    const request = calls.filter(c => c.path.endsWith('/assembly/plans') && c.body?.skus?.length).at(-1)?.body;
    check('실제 배치 요청에 영역과 정확한 2+1 모델 수량 유지', request?.scope === 'kitchen' && !!request.zone_id && count(request.skus, fridge) === 2 && count(request.skus, dishwasher) === 1);
    await page.locator('#runEd [data-pf-card]').first().locator('header').click();
    await page.locator('#runEd [data-pf-apply]').waitFor({ state: 'visible', timeout: 60000 });
    const previewScene = await scene();
    check('실제 후보 미리보기가 장면에 반영', previewScene !== originalScene);
    if(shots) await page.screenshot({path:path.join(shots,'designer-preview.png')});
    await page.locator('#runEd [data-pf-change-appliances]').waitFor({state:'visible'});
    await page.locator('#runEd .pfl').evaluate(el => { el.scrollTop = Math.min(80, el.scrollHeight - el.clientHeight); });
    const beforeCancel = await flowSnapshot(), writesBeforeCancel = profileWrites().length;

    stage = '가전 변경 취소의 영역·설정·스크롤 보존';
    await page.locator('#runEd [data-pf-change-appliances]').click();
    await picker().waitFor({ state: 'visible' });
    check('변경도 .lib 외부 picker에서 진행', await page.locator('.lib.appliance-picking #designAppliances .appliance-picker').count() === 1 && !await page.locator('#runEd').isVisible());
    if(shots) await page.screenshot({path:path.join(shots,'appliance-selection.png')});
    await picker().locator(`[data-ap-qty=${JSON.stringify(fridge)}]`).fill('3');
    await picker().locator(`[data-ap-qty=${JSON.stringify(fridge)}]`).press('Tab');
    await picker().locator('[data-ap-cancel]').click();
    await page.locator('#runEd').waitFor({ state: 'visible' });
    const afterCancel = await flowSnapshot();
    check('취소 시 영역·설정 유지', JSON.stringify({ ...afterCancel, scroll: 0 }) === JSON.stringify({ ...beforeCancel, scroll: 0 }));
    check('취소 시 보던 스크롤 유지', beforeCancel.scroll > 0 && Math.abs(afterCancel.scroll - beforeCancel.scroll) <= 1, `${beforeCancel.scroll} → ${afterCancel.scroll}`);
    check('취소 시 기존 미리보기·선택·저장 상태 유지', await scene() === previewScene && await page.locator('#runEd [data-pf-apply]').count() === 1 && profileWrites().length === writesBeforeCancel && count(plannedSkus(await home()), fridge) === 2);

    stage = '변경 확정과 이전 후보 무효화';
    await page.locator('#runEd [data-pf-change-appliances]').click(); await picker().waitFor({ state: 'visible' });
    await picker().locator(`[data-ap-qty=${JSON.stringify(fridge)}]`).fill('3');
    await picker().locator(`[data-ap-qty=${JSON.stringify(fridge)}]`).press('Tab');
    await selectionWrites(() => picker().locator('[data-ap-confirm]').click());
    await readonlySummary(fridge, dishwasher, 3);
    check('변경 확정 시 이전 후보·적용 버튼 무효화', await page.locator('#runEd [data-pf-apply], #runEd [data-pf-card]').count() === 0 && await scene() === originalScene);
    check('변경한 3+1 수량 저장', count(plannedSkus(await home()), fridge) === 3 && count(plannedSkus(await home()), dishwasher) === 1);

    stage = 'reload 복원과 미선택 기본 생성 차단';
    await page.reload({ waitUntil: 'domcontentloaded' }); await page.locator('#libTabs').waitFor();
    await tab('kitchen');
    const comboRun = page.locator('.hc [data-hc-run]:visible:not([disabled])');
    if (await comboRun.count()) await comboRun.click();
    await entry(); await page.locator('#runEd').waitFor({ state: 'visible' });
    check('reload 뒤 확정 선택으로 바로 설계 진입', !await picker().isVisible());
    await readonlySummary(fridge, dishwasher, 3);
    check('homecombos의 미선택 기본 가전 생성 요청 없음', !calls.some(c => c.path.endsWith('/assembly/candidates') && c.method === 'POST' && (!c.body || Object.keys(c.body).length === 0)));
    check('원본 서버·다른 프로젝트 접근 없음', unsafeRequests.length === 0, unsafeRequests.join(' | '));
    check('페이지·console 오류 없음', errors.length === 0, errors.slice(0, 3).join(' | '));
    console.log(`\n모두 통과 · 격리 ${base.origin} / ${projectId}`);
  } catch(error) {
    if(page){console.error('진입 진단 '+JSON.stringify(await page.evaluate(()=>({editorHidden:document.querySelector('#runEd')?.hidden,editorText:document.querySelector('#runEd')?.innerText.slice(0,300),toasts:[...document.querySelectorAll('.toast')].map(e=>e.textContent)})).catch(()=>({}))));}
    throw error;
  } finally {
    await ctx.close();
    await browser.close();
  }
})().catch(error => { console.error(`FAIL  ${stage} · ${safe(error.message || error)}`); process.exitCode = 1; });
