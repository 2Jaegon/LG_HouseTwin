// Local copied fixtures only. node plan_recovery.cjs <base-url> <fixture-pid> <output-dir>
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const [base, pid, out] = process.argv.slice(2);
if (!base || !pid || !out || !/^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(base)) throw Error('Use a local fixture server');
fs.mkdirSync(out, { recursive: true });
(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' });
  const writes = [], pageErrors = [], results = [];
  page.on('pageerror', e => pageErrors.push(e.message));
  page.on('request', r => { if (r.method() !== 'GET' && /\/assembly\/.+\/apply/.test(r.url())) writes.push(r.url()); });
  const snapshot = async () => page.evaluate(async pid => {
    const s = (await (await fetch(`/api/projects/${pid}`)).json()).scene_state;
    return JSON.stringify([s.placements, s.cab_runs, s.kitchen_assembly]);
  }, pid);
  const run = async () => {
    await page.locator('[data-pf-run]').click();
    await page.waitForFunction(() => !document.querySelector('[data-pf-run]')?.disabled && !!document.querySelector('.pfl-count'), null, { timeout: 65000 });
  };
  const shot = async name => {
    await page.locator('.pfl-count').scrollIntoViewIfNeeded();
    await page.locator('#runEd').screenshot({ path: path.join(out, name) });
  };
  try {
    // The checked-in config may point at production. Never send fixture requests there.
    await page.route('**/*', r => new URL(r.request().url()).origin === base ? r.continue() : r.abort());
    await page.route('**/config.js', r => r.fulfill({ contentType: 'application/javascript', body: 'window.LGB_API = "";' }));
    await page.addInitScript(() => localStorage.setItem('lgb.tour.v1', '1'));
    await page.goto(`${base}/#/c/${pid}`);
    await page.waitForSelector('#libTabs', { timeout: 45000 });
    const onboarding = page.locator('#onbSkip');
    if (await onboarding.waitFor({ state: 'visible', timeout: 8000 }).then(() => true).catch(() => false)) await onboarding.click();
    await page.locator('#libTabs [data-tab="kitchen"]').click();
    await page.locator('[data-hd-open]').first().click();
    await page.waitForSelector('.pfl');
    await page.locator('[data-pf-cat="cooktop"]').click();
    await page.locator('#pfQ').fill('BEI3HRBLE');
    await page.locator('[data-pf-add="BEI3HRBLE"]').click();
    await page.locator('[data-pf-scope="wall"]').click();
    await page.evaluate(() => window.__lgbRunPick('w1'));
    const before = await snapshot();
    await page.route('**/assembly/plans', r => r.fulfill({ status: 405, contentType: 'application/json', body: '{"detail":"Method Not Allowed"}' }));
    await run();
    assert.ok(await page.locator('[data-pf-card]').count(), '405 must recover a real server-computed draft');
    await page.locator('[data-pf-card]').first().click();
    await page.waitForSelector('[data-pf-off]');
    assert.equal(await page.locator('[data-pf-apply]').count(), 0);
    assert.equal(await snapshot(), before);
    await shot('405-recovered-draft.png');
    results.push('405: recovered draft, previewed, apply disabled, saved layout unchanged');

    await page.route('**/assembly/candidates', r => r.fulfill({ status: 503, contentType: 'application/json', body: '{"detail":"unavailable"}' }));
    await run();
    assert.equal(await page.locator('[aria-label="조건 조정안"]').count(), 1);
    assert.equal(await page.locator('[data-pf-card], [data-pf-apply]').count(), 0);
    assert.match(await page.locator('[aria-label="조건 조정안"]').innerText(), /BEI3HRBLE|인덕션|전기레인지/);
    assert.equal(await snapshot(), before);
    await shot('connection-review-desktop.png');
    await page.setViewportSize({ width: 390, height: 844 });
    await shot('connection-review-mobile.png');
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    results.push('405 + 503: adjustment visible, selected product retained, no apply or writes, mobile fits');

    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.unroute('**/assembly/plans');
    await page.unroute('**/assembly/candidates');
    await run();
    assert.ok(await page.locator('[data-pf-card]').count());
    await page.locator('[data-pf-card]').first().click();
    await page.waitForSelector('[data-pf-apply]');
    assert.equal(await snapshot(), before);
    await shot('modern-plan-preview.png');
    results.push('modern server: plan preview and apply control available, not saved without confirmation');
    assert.deepEqual(writes, []);
    assert.deepEqual(pageErrors, []);
    fs.writeFileSync(path.join(out, 'browser-results.json'), JSON.stringify({ passed: true, results, writes, pageErrors }, null, 2));
    console.log(JSON.stringify({ passed: true, results, writes, pageErrors }));
  } catch (e) {
    await page.screenshot({ path: path.join(out, 'failure.png'), fullPage: true }).catch(() => {});
    fs.writeFileSync(path.join(out, 'browser-results.json'), JSON.stringify({ passed: false, results, error: e.stack, pageErrors }, null, 2));
    throw e;
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
