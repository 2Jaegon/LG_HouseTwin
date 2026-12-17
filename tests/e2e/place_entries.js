// 배치하기 진입점이 모두 같게 움직이는지 (12-16 지예: 같은 기능은 다 같게)
// PC: 누르면 바로 놓이거나 추천 자리로 가지 않고 제품이 마우스를 따라온다(상판 제품은 누른 상판에). 바닥을 누르면 그 자리에 놓인다.
// 휴대폰: 화면 가운데 미리보기로 시작하고 추천 자리를 찾지 않는다.
//   node tests/e2e/place_entries.js <주소> [집 주소(#/c/p_…?t=…)]   (집 주소가 없으면 스캔으로 새로 만든다. SCAN=usdz 경로)
// 진입점: 담은 것 놓기, LG 가전 목록 배치하기, 가구 타일, 제품 상세 넣어 보기, 추천 카드 배치, 하우니 넣어 보기(대답은 가짜로)
const { chromium } = require("playwright");
const path = require("path");

const BASE = (process.argv[2] || "http://localhost:8000").replace(/\/$/, "");
const HOME = process.argv[3] || "";
const SCAN = process.env.SCAN || path.resolve(__dirname, "../../data/samples/ugscan_2026-11-18.usdz");
const COOKTOP = "BEI3QKBLOE";
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

async function open(browser, phone, url) {
  const ctx = await browser.newContext(phone ? { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } : { viewport: { width: 1366, height: 800 } });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내 건너뛰기 */ } });
  const page = await ctx.newPage();
  const calls = [];
  page.on("request", (r) => { if (r.method() === "POST" && /\/(placements|auto-spot|auto-place|cabinets)(\?|$)/.test(r.url())) calls.push(r.url().split("/").pop().split("?")[0]); });
  page.on("pageerror", (e) => console.log("pageerror", e.message));
  if (url) await page.goto(url, { waitUntil: "domcontentloaded" });
  else {
    await page.goto(BASE + "/#/new", { waitUntil: "domcontentloaded" });
    await page.setInputFiles('[data-slot="scan"] input', SCAN);
    await page.click("#go");
    await page.waitForURL(/#\/c\/p_/, { timeout: 180000 });
  }
  await page.waitForSelector("#lib [data-sku]", { timeout: 120000 });
  await page.waitForTimeout(6000);
  await page.keyboard.press("Escape");
  return { page, calls, ctx };
}

const js = (page, fn, arg) => page.evaluate(fn, arg);
const state = (page) => js(page, () => ({
  hint: document.getElementById("hint")?.textContent || "",
  draft: window.__lgbCatalogPreview?.().state || null,
  scene: window.__lgbScene().length,
}));
const reset = async (page) => {
  await page.keyboard.press("Escape");
  await js(page, () => document.getElementById("draftCancel")?.click());
  await page.waitForTimeout(600);
};

// 진입점마다 누르는 법 (sku를 돌려준다)
const ENTRIES = [
  ["담은 것 놓기", async (page) => {
    const sku = await js(page, () => document.querySelector("[data-design-add]:not([disabled])")?.dataset.designAdd);
    await js(page, (s) => { if (!document.querySelector(`[data-cart-place="${s}"]`)) document.querySelector(`[data-design-add="${s}"]`).click(); }, sku);
    await page.waitForTimeout(1500);
    await js(page, () => document.querySelector('#catalogDesignEntry [data-tab="cart"]').click());
    await page.waitForTimeout(800);
    await js(page, (s) => document.querySelector(`[data-cart-place="${s}"]`).click(), sku);
    return sku;
  }],
  ["LG 가전 목록 배치하기", async (page) => {
    await js(page, () => document.querySelector('#libTabs [data-tab="lg"]')?.click());
    await page.waitForTimeout(800);
    return js(page, () => { const b = document.querySelector("#lib [data-place]"); b.click(); return b.dataset.place; });
  }],
  ["가구 타일", async (page) => {
    await js(page, () => document.querySelector('#libTabs [data-tab="furniture"]')?.click());
    await page.waitForTimeout(800);
    return js(page, () => { const b = [...document.querySelectorAll("[data-decor]")].find((x) => x.dataset.decor !== "decor:wall" && x.offsetParent); b.click(); return b.dataset.decor; });
  }],
  ["제품 상세 넣어 보기", async (page) => {
    await js(page, () => document.querySelector('#libTabs [data-tab="lg"]')?.click());
    await page.waitForTimeout(800);
    const sku = await js(page, () => document.querySelector("#lib [data-place]").dataset.place);
    await js(page, (s) => window.__lgbOpenDetail ? window.__lgbOpenDetail(s) : document.querySelector(`#lib [data-sku="${s}"] .prod, #lib [data-sku="${s}"]`).click(), sku);
    await page.waitForSelector("#pdPlace:not([disabled])", { timeout: 10000 });
    await js(page, () => document.getElementById("pdPlace").click());
    return sku;
  }],
  ["추천 카드 배치", async (page) => {
    await page.waitForSelector("[data-splace]", { state: "attached", timeout: 30000 });
    return js(page, () => { const b = document.querySelector("[data-splace]"); b.click(); return b.dataset.splace; });
  }],
  ["하우니 넣어 보기", async (page) => {
    const sku = await js(page, () => document.querySelector("#lib [data-place]").dataset.place);
    await page.route("**/assist", (r) => r.fulfill({ contentType: "application/json",
      body: JSON.stringify({ type: "products", message: "이건 어때요", items: [{ product: { sku, name: "시험" }, family_name: "시험", reasons: [] }] }) }));
    await js(page, () => { document.getElementById("botIn").value = "가전 추천해 줘"; document.getElementById("botForm").requestSubmit(); });
    await page.waitForSelector(`[data-try="${sku}"]`, { state: "attached", timeout: 15000 });
    await js(page, (s) => document.querySelector(`[data-try="${s}"]`).click(), sku);
    await page.unroute("**/assist");
    return sku;
  }],
];

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const pc = await open(browser, false, HOME ? HOME : "");
  const home = HOME || pc.page.url();
  console.log("집", home);
  for (const phone of [false, true]) {
    const { page, calls, ctx } = phone ? await open(browser, true, home) : pc;
    const who = phone ? "휴대폰" : "PC";
    for (const [name, run] of ENTRIES) {
      await reset(page);
      const before = calls.length, scene0 = (await state(page)).scene;
      let sku;
      try { sku = await run(page); } catch (e) { check(`${who} ${name}: 누를 수 있다`, false, e.message.split("\n")[0]); continue; }
      await page.waitForTimeout(2500);
      const s = await state(page), made = calls.slice(before);
      check(`${who} ${name}: 바로 놓지 않는다`, s.scene === scene0 && !made.includes("placements") && !made.includes("auto-place"), `${sku} 요청 ${made.join(",") || "-"}`);
      check(`${who} ${name}: 추천 자리를 찾지 않는다`, !made.includes("auto-spot"));
      if (phone) check(`${who} ${name}: 가운데 미리보기로 시작`, s.draft?.sku === sku, s.hint);
      else check(`${who} ${name}: 마우스를 따라온다`, !s.draft && /따라와요|벽을 가리키면/.test(s.hint), s.hint);
    }
    // 바닥을 누르면 그 자리에 놓인다 (PC: 든 제품, 휴대폰: 미리보기 옮기기)
    await reset(page);
    await js(page, () => document.querySelector('#libTabs [data-tab="lg"]')?.click());
    const sku = await js(page, () => { const b = document.querySelector("#lib [data-place]"); b.click(); return b.dataset.place; });
    await page.waitForTimeout(1500);
    const vp = page.viewportSize(), at = [Math.round(vp.width / 2), Math.round(vp.height * 0.55)];
    const n0 = (await state(page)).scene;
    if (phone) {
      const c0 = (await state(page)).draft?.pose?.center_xz;
      const tap = [at[0] + 30, Math.round(vp.height * 0.4)]; // 아래쪽은 확정 막대라 3D 위쪽을 누른다
      check(`${who} 누를 자리가 3D 화면`, await js(page, ([x, y]) => document.elementFromPoint(x, y)?.tagName === "CANVAS", tap));
      await page.touchscreen.tap(tap[0], tap[1]);
      await page.waitForTimeout(1500);
      const c1 = (await state(page)).draft?.pose?.center_xz;
      check(`${who} 바닥을 누르면 미리보기가 그 자리로`, !!c0 && !!c1 && Math.hypot(c1[0] - c0[0], c1[1] - c0[1]) > 0.01, `${JSON.stringify(c0)} → ${JSON.stringify(c1)}`);
    } else {
      await page.mouse.move(at[0] - 40, at[1]); await page.mouse.move(at[0], at[1], { steps: 5 });
      await page.waitForTimeout(1200);
      await page.mouse.click(at[0], at[1]);
      await page.waitForTimeout(3500);
      check(`${who} 바닥을 누르면 놓인다`, (await state(page)).scene === n0 + 1, sku);
      // 상판 제품(쿡탑)도 따라오고 상판을 누르면 놓인다 (추천 자리로 가지 않는다)
      await reset(page);
      const before = calls.length;
      const has = await js(page, (s) => !!document.querySelector(`[data-design-add="${s}"]`), COOKTOP);
      if (has) {
        await js(page, (s) => { document.querySelector(`[data-design-add="${s}"]`).click(); }, COOKTOP);
        await page.waitForTimeout(1500);
        await js(page, () => document.querySelector('#catalogDesignEntry [data-tab="cart"]').click());
        await page.waitForTimeout(800);
        await js(page, (s) => document.querySelector(`[data-cart-place="${s}"]`).click(), COOKTOP);
        await page.waitForTimeout(2500);
        const s = await state(page);
        // 12-17 지예: 화면 가운데에 미리 놓지 않고 마우스를 따라오다 상판을 누르면 놓인다
        check(`${who} 쿡탑: 가운데에 미리 놓지 않고 따라온다`, s.draft?.sku === COOKTOP && !s.draft?.pose && !calls.slice(before).includes("auto-spot") && /따라와요/.test(s.hint), s.hint);
      }
    }
    if (phone) await ctx.close();
  }
  await browser.close();
  console.log(failed ? `실패 ${failed}` : "모두 통과");
  process.exit(failed ? 1 : 0);
})();
