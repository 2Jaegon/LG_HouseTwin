// 붙박이장 디자인 고르기 (지예 12-19): 추천·문·색·손잡이 탭, 모두 같게, 되돌리기, 처음 모습, 새로고침 뒤에도 그대로, 휴대폰
//   node tests/e2e/closet_design.js <도면 붙박이장이 있는 시험 집 주소(#/c/…?t=…)> [API 주소] [스크린샷 폴더]
// 그 집 붙박이장 디자인을 바꾸니 시험용 집으로만 돌린다.
const { chromium } = require(process.env.PW || "playwright-core");
const [HOME, API0, SHOT] = process.argv.slice(2);
const m = HOME?.match(/^(https?:\/\/[^/#]+).*#\/c\/(p_[^?]+)\?t=([^&]+)/);
if (!m) { console.error("시험 집 주소를 주세요"); process.exit(2); }
const [, WEB, PID, TOKEN] = m;
let fails = 0;
const ok = (c, s) => { console.log(c ? "  ok" : "FAIL", s); if (!c) fails++; };

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"] });
  const errors = [];
  const ready = async (page) => {
    await page.waitForFunction(() => !!window.__lgbSelectObj && !!document.querySelector("#lib .prod"), null, { timeout: 120000 });
    await page.waitForTimeout(6000);
    const fit = page.locator('button:has-text("이 자리로 맞추기")').first();
    if (await fit.isVisible().catch(() => false)) { await fit.click(); await fit.waitFor({ state: "hidden", timeout: 120000 }); await page.waitForTimeout(8000); }
    await page.evaluate(() => document.querySelectorAll(".setup-guide .x, .setup-guide [data-close]").forEach((b) => b.click()));
  };
  const open = async (opt) => {
    const ctx = await browser.newContext(opt);
    await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 저장 막힘 */ } new MutationObserver(() => document.querySelectorAll(".onb").forEach((e) => e.remove())).observe(document, { childList: true, subtree: true }); });
    const page = await ctx.newPage();
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(`${WEB}/#/c/${PID}?t=${TOKEN}`, { waitUntil: "domcontentloaded" });
    await ready(page);
    return page;
  };
  const page = await open({ viewport: { width: 1440, height: 900 } });
  const api = API0 || (await page.evaluate(() => window.LGB_API)) || WEB, head = { "X-Share-Token": decodeURIComponent(TOKEN), "Content-Type": "application/json" };
  const call = async (method, path, data) => { const r = await page.request.fetch(`${api}/api/projects/${PID}${path}`, { method, headers: head, ...(data ? { data } : {}) }); if (!r.ok()) throw Error(`${method} ${path} ${r.status()}`); return r.json(); };
  const closets = async () => (await call("GET", "/closets")).closets;
  const list = (await call("GET", "/room")).objects.filter((o) => o.plan_builtin).sort((a, b) => b.bbox_m.w - a.bbox_m.w);
  ok(list.length > 0, `도면 붙박이장 ${list.length}개`);
  const id = list[0].object_id;
  await call("PUT", "/closets", { designs: Object.fromEntries(list.map((o) => [o.object_id, null])) });
  await page.waitForTimeout(3000);
  const look = async (p, o, far) => {
    const y = o.yaw_rad + Math.PI / 2, v = [Math.cos(y), Math.sin(y)], c = [o.position[0], o.position[2]];
    await p.evaluate(([c, v, k]) => window.__lgbCam({ pos: [c[0] + v[0] * k + v[1] * 0.8, 1.9, c[1] + v[1] * k - v[0] * 0.8], target: [c[0], 1.15, c[1]] }), [c, v, far]);
    await p.waitForTimeout(700);
  };
  const shot = (p, n) => (SHOT ? p.screenshot({ path: `${SHOT}/${n}.png` }) : null);
  const tap = async (p, sel) => { await p.locator(sel).first().click(); await p.waitForTimeout(1200); };

  await look(page, list[0], 3.1);
  await page.evaluate((i) => window.__lgbSelectObj(i), id); await page.waitForTimeout(800);
  ok(await page.isVisible("#insp .cd-panel"), "붙박이장을 고르면 디자인 판이 열린다");
  ok(await page.isVisible("#actDesign") && !(await page.isVisible("#actColor")), "위 메뉴는 색 대신 디자인");
  await shot(page, "1_처음");
  const first = (await closets())[id];
  ok(first.handle || first.open === "sliding", "처음부터 손잡이나 미닫이 틀이 있다");

  for (const [i, want] of [[0, "flat"], [1, "flat"], [2, "rib"], [3, "shaker"], [4, "mirror"], [5, "glass"]]) {
    await tap(page, `[data-preset="${i}"]`);
    ok((await closets())[id].door === want && await page.locator(`[data-preset="${i}"].on`).count() === 1, `추천 ${i + 1} → ${want}`);
    await shot(page, `2_추천${i + 1}`);
  }
  await tap(page, '[data-pane-tab="door"]'); await tap(page, '[data-door="shaker"]');
  const before = (await closets())[id].doors;
  if (await page.locator(`[data-doors="${before - 1}"]:not([disabled])`).count()) { await tap(page, `[data-doors="${before - 1}"]`); ok((await closets())[id].doors === before - 1, `문짝 ${before} → ${before - 1}`); }
  await tap(page, '[data-pane-tab="front"]'); await tap(page, '[data-fpart="front"][data-fin="sage_matte"]');
  ok((await closets())[id].front.id === "sage_matte", "색 세이지"); await shot(page, "3_세이지 쉐이커");
  // 답을 기다리지 않고 연달아 고르기: 하나도 안 사라진다. 운영처럼 저장이 느릴 때를 본다 (이 PC 서버는 너무 빨라 놓친다)
  await page.route("**/closets", async (r) => { if (r.request().method() === "PUT") await new Promise((f) => setTimeout(f, 300)); await r.continue(); });
  for (const sel of ['[data-door="slim"]', '[data-fin="navy_matte"]', '[data-fpart="metal"][data-fin="steel"]', '[data-door="shaker"]', '[data-fin="sage_matte"]']) { await page.evaluate((q) => document.querySelector(`#insp ${q}`).click(), sel); await page.waitForTimeout(60); }
  await page.waitForTimeout(6000);
  const quick = (await closets())[id];
  ok(quick.door === "shaker" && quick.front.id === "sage_matte" && quick.metal.id === "steel", `빠르게 연달아 골라도 다 남는다 (${quick.door}·${quick.front.id}·${quick.metal.id})`);
  await page.unroute("**/closets");
  await page.locator('[data-fin="sage_matte"]').focus(); await page.keyboard.press("Tab"); await page.keyboard.press("Enter"); await page.waitForTimeout(2500);
  ok(await page.evaluate(() => !!document.activeElement?.matches('#insp [data-fpart="front"].on')), "키보드로 골라도 초점이 그 자리에 있다");
  await tap(page, '[data-fin="sage_matte"]');
  if (list.length > 1) {
    await tap(page, "#closetAll");
    const all = Object.values(await closets());
    ok(all.every((c) => c.door === "shaker" && c.front.id === "sage_matte"), "모두 같게");
    await tap(page, "#undo");
    ok(Object.entries(await closets()).filter(([k]) => k !== id).every(([, c]) => !c.custom), "되돌리면 다른 장은 처음 모습");
  }
  await tap(page, "#undo");
  ok((await closets())[id].front.id !== "sage_matte", "색도 되돌린다");
  await tap(page, "#redo");
  ok((await closets())[id].front.id === "sage_matte", "다시 하기");
  await page.reload({ waitUntil: "domcontentloaded" }); await ready(page);
  await look(page, list[0], 3.1); await page.evaluate((i) => window.__lgbSelectObj(i), id); await page.waitForTimeout(800);
  ok((await page.locator('[data-fpart="front"][data-fin="sage_matte"]').getAttribute("aria-pressed")) === "true", "새로고침해도 그대로"); await shot(page, "4_새로고침");

  const phone = await open({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  await look(phone, list[0], 4); await phone.evaluate((i) => window.__lgbSelectObj(i), id); await phone.waitForTimeout(1000);
  ok(await phone.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "휴대폰 가로 넘침 없음");
  const small = await phone.evaluate(() => [...document.querySelectorAll(".cd-panel button")].filter((b) => b.offsetParent && b.getBoundingClientRect().height < 36).map((b) => b.textContent.trim() || b.title));
  ok(!small.length, `누를 곳 36px 이상 ${small.join(", ")}`); await shot(phone, "5_휴대폰");

  await page.locator("#closetReset").click(); await page.waitForTimeout(1200);
  ok(!(await closets())[id].custom, "처음 모습으로");
  ok(!errors.length, `화면 오류 없음 ${errors.slice(0, 3).join(" / ")}`);
  await browser.close();
  console.log(fails ? `실패 ${fails}` : "모두 통과"); process.exit(fails ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
