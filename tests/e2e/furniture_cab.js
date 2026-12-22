// 일반 가구장 (지예 12-22): 타일로 빈 장을 놓고, 큰 가전을 넣어도 장이 커지지 않고 설치 불가가 보이는지 화면으로 본다.
// 시험 집은 새로 만들고 끝나면 지운다.
//   node tests/e2e/furniture_cab.js [https://lg-housetwin.pages.dev] [찍은 화면을 둘 폴더]
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); } // playwright-core면 CHROME_PATH로 깔린 크롬을 쓴다
const fs = require("fs"), path = require("path");

const BASE = (process.argv[2] || "http://localhost:8000").replace(/\/$/, ""), SHOTS = process.argv[3];
const SCAN = path.resolve(__dirname, "../../data/samples/ugscan_2026-11-18.usdz");
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ["--ignore-gpu-blocklist", "--enable-gpu", "--use-angle=d3d11"] });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, serviceWorkers: "block" });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  page.on("pageerror", (e) => console.log("page error:", e.message));
  await page.goto(`${BASE}/#/new`, { waitUntil: "domcontentloaded" });
  const API = await page.evaluate(() => window.LGB_API || location.origin);
  let pid, token;
  const api = async (url, body, method = body ? "POST" : "GET") => {
    const r = await fetch(API + url, { method, headers: { ...(body instanceof FormData ? {} : { "Content-Type": "application/json" }), "X-Share-Token": token || "" },
      body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined });
    if (!r.ok) throw new Error(`${method} ${url} ${r.status} ${(await r.text()).slice(0, 200)}`);
    return r.status === 204 ? null : r.json();
  };
  const shot = async (n) => { if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `${n}.png`) }); };
  try {
    const cat = await api("/api/catalog");
    const big = (c) => cat.filter((p) => p.category === c && p.product_dims_mm?.w && p.listed !== false && !p.demo_only).sort((a, b) => b.product_dims_mm.w - a.product_dims_mm.w)[0]?.sku;
    const FRIDGE = big("refrigerator"), OTHER = big("wash_tower") || big("washer") || cat.filter((p) => p.category === "refrigerator").map((p) => p.sku).find((s) => s !== FRIDGE);
    const form = new FormData();
    form.append("file", new Blob([fs.readFileSync(SCAN)]), "furniture-cab.usdz");
    form.append("scanned_by", "customer");
    ({ project_id: pid, share_token: token } = await api("/api/projects", form));
    console.log("시험 집", pid, "큰 가전", FRIDGE, OTHER);
    const room = await api(`/api/projects/${pid}/room`);
    await api(`/api/projects/${pid}/home/skip`, {}).catch(() => {});
    await api(`/api/projects/${pid}/objects/hidden`, { hidden: true, object_ids: room.objects.map((o) => o.object_id) }, "PUT");
    const pls = async () => (await api(`/api/projects/${pid}`)).scene_state.placements;

    await page.goto(`${BASE}/#/c/${pid}?t=${token}`, { waitUntil: "domcontentloaded" });
    await page.reload({ waitUntil: "domcontentloaded" }); // 해시만 바뀌면 편집기를 새로 안 연다
    await page.waitForFunction(() => window.__lgbToScreen, null, { timeout: 120000 });
    await page.waitForTimeout(4000);
    await page.evaluate(() => document.querySelector('#libTabs [data-tab="builtin"]')?.click());
    await page.waitForTimeout(500);
    await page.evaluate(() => document.querySelector('[data-builtin-group="cabinets"]')?.click());
    await page.waitForFunction(() => document.querySelector('[data-decor="decor:cab_furniture"]'), null, { timeout: 15000 });

    // 1) 타일: 제품 고르기 없이 빈 장
    await page.evaluate(() => document.querySelector('[data-decor="decor:cab_furniture"]').click());
    await page.waitForTimeout(800);
    check("타일을 눌러도 넣을 제품 고르기 판이 안 뜬다", !(await page.$("#insp .cp-side")));
    const at = await page.evaluate(() => window.__lgbToScreen([-1.9, -2.0], 0));
    await page.mouse.move(at[0], at[1]); await page.waitForTimeout(500);
    await page.mouse.click(at[0], at[1]);
    await page.waitForFunction(async () => true, null);
    let cab = null;
    for (let i = 0; i < 20 && !cab; i++) { await page.waitForTimeout(700); cab = (await pls()).find((q) => q.sku === "decor:cab_furniture"); }
    check("일반 가구장이 놓였다", !!cab);
    if (!cab) throw new Error("장이 안 놓였어요");
    const size0 = JSON.stringify(cab.cab.outer_mm);
    check("기본 크기 800 × 2100 × 600", size0 === JSON.stringify({ w: 800, h: 2100, d: 600 }), size0);
    check("빈 장으로 놓였다", !(await pls()).some((q) => q.in_cab === cab.placement_id));
    await shot("1-placed");

    // 2) 장 판 제품 탭에서 큰 냉장고 고르기 (일반형 냉장고도 목록에 있다)
    await page.evaluate((id) => window.__lgbSelect?.(id), cab.placement_id);
    await page.waitForTimeout(1200);
    await page.evaluate(() => document.querySelector('#insp [data-pane-tab="product"]')?.click());
    await page.waitForTimeout(500);
    const listed = await page.evaluate((s) => !!document.querySelector(`#insp .cab-apps [data-pick="${s}"]`), FRIDGE);
    check(`제품 목록에 ${FRIDGE}가 있다`, listed);
    await page.evaluate((s) => document.querySelector(`#insp .cab-apps [data-pick="${s}"]`)?.click(), FRIDGE);
    let after = null;
    for (let i = 0; i < 20 && !after; i++) { await page.waitForTimeout(700); after = (await pls()).find((q) => q.in_cab === cab.placement_id); }
    const c1 = (await pls()).find((q) => q.placement_id === cab.placement_id);
    check("큰 냉장고를 넣어도 장 크기 그대로", JSON.stringify(c1.cab.outer_mm) === size0, JSON.stringify(c1.cab.outer_mm));
    check("장 판정이 설치 불가", c1.cab_check?.verdict === "no_fit", c1.cab_check?.summary);
    check("가전 판정도 설치 불가", after?.verdict === "no_fit");
    await page.waitForTimeout(1500);
    const panel = await page.evaluate(() => ({ text: document.querySelector("#insp")?.innerText || "", suggest: !!document.querySelector("#cabSuggest") }));
    check("판에 불가가 보인다", /불가/.test(panel.text));
    check("'이 제품에 맞추기' 단추가 없다", !panel.suggest);
    await shot("2-no-fit");

    // 3) 빈 장 위에 가전 놓기 (putInCab): 빼고 다시 놓아도 안 커진다
    await page.evaluate(() => document.querySelector("#cabOut")?.click());
    for (let i = 0; i < 15 && (await pls()).some((q) => q.in_cab === cab.placement_id); i++) await page.waitForTimeout(700);
    await page.evaluate((s) => window.__lgbOpenPreview(s), OTHER);
    await page.waitForTimeout(1500);
    await page.evaluate((xz) => window.__lgbDraftMove(xz), c1.center_xz);
    await page.waitForFunction(() => { const b = document.querySelector("#draftConfirm"); return b && !b.disabled; }, null, { timeout: 30000 }).catch(() => {});
    await page.evaluate(() => document.querySelector("#draftConfirm")?.click());
    let a2 = null;
    for (let i = 0; i < 20 && !a2; i++) { await page.waitForTimeout(700); a2 = (await pls()).find((q) => q.in_cab === cab.placement_id); }
    const c2 = (await pls()).find((q) => q.placement_id === cab.placement_id);
    check(`빈 장 위에 ${OTHER}를 놓으면 장 안에 들어간다`, a2?.sku === OTHER, a2?.sku);
    check("장 위에 놓아도 장 크기 그대로", JSON.stringify(c2.cab.outer_mm) === size0, JSON.stringify(c2.cab.outer_mm));
    check("설치 불가", c2.cab_check?.verdict === "no_fit", c2.cab_check?.summary);
    await shot("3-put-in");
  } catch (e) {
    failed += 1; console.log("FAIL ", e.message, page.url()); await shot("fail").catch(() => {});
  } finally {
    if (pid) await api(`/api/projects/${pid}`, null, "DELETE").then(() => console.log("시험 집 지움", pid)).catch((e) => console.log("지우기 실패", e.message));
    await browser.close();
    console.log(failed ? `${failed}개 실패` : "모두 통과");
    process.exit(failed ? 1 : 0);
  }
})();
