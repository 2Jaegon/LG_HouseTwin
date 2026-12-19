// 제품 맞춤장이 옆에 붙여도, 크기를 줄여도, 너비를 맞춰도 설치 규격을 지키는지 화면으로 본다. 시험 집은 새로 만들고 끝나면 지운다.
//   node tests/e2e/cab_install_rules.js [http://localhost:8000] [찍은 화면을 둘 폴더]
//   배포 전: LOCAL_WEB=apps/web 을 붙이면 그 주소의 화면에 이 폴더의 CSS·JS를 끼워 본다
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
  if (process.env.LOCAL_WEB) await page.route(/\.(css|js)(\?|$)/, (rt) => {
    const u = new URL(rt.request().url()), f = path.join(process.env.LOCAL_WEB, u.pathname);
    return u.host === new URL(BASE).host && !/config\.js$/.test(f) && fs.existsSync(f) ? rt.fulfill({ path: f }) : rt.continue();
  });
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
    const form = new FormData();
    form.append("file", new Blob([fs.readFileSync(SCAN)]), "cab-install-rules.usdz");
    form.append("scanned_by", "customer");
    ({ project_id: pid, share_token: token } = await api("/api/projects", form));
    console.log("시험 집", pid);
    const room = await api(`/api/projects/${pid}/room`);
    await api(`/api/projects/${pid}/home/skip`, {}).catch(() => {});
    await api(`/api/projects/${pid}/objects/hidden`, { hidden: true, object_ids: room.objects.map((o) => o.object_id) }, "PUT");
    const pls = async () => (await api(`/api/projects/${pid}`)).scene_state.placements;
    const inCab = async (id) => (await pls()).find((q) => q.in_cab === id);

    // 키큰장 옆에 제품 맞춤장 붙이기: 워시타워·스타일러
    const host = (await api(`/api/projects/${pid}/cabinets`, { kind: "tall", center_xz: [-1.9, -2.2], yaw_rad: Math.PI / 2, snap: false })).placement;
    const tower = (await api(`/api/projects/${pid}/cabinets/${host.placement_id}/beside`, { kind: "appliance_tall", side: 1, sku: "W2520WZNM" })).placement;
    const styler = (await api(`/api/projects/${pid}/cabinets/${host.placement_id}/beside`, { kind: "appliance_tall", side: -1, sku: "SC5GMR80S" })).placement;
    for (const [n, c] of [["워시타워", tower], ["스타일러", styler]]) {
      const a = await inCab(c.placement_id);
      check(`키큰장에 붙인 ${n} 장이 치수 때문에 설치 불가가 아니다`, !(a.reasons || []).some((r) => r.verdict === "no_fit" && !/벽|겹/.test(r.label)), a.reasons.map((r) => r.label).join(" / "));
    }

    await page.goto(`${BASE}/#/c/${pid}?t=${token}`, { waitUntil: "domcontentloaded" });
    await page.waitForFunction((id) => window.__lgbBounds?.(id), tower.placement_id, { timeout: 120000 });
    await page.waitForTimeout(3000);
    const ctrlClick = async (c) => { // 세트 안 장 하나만 고르기
      const [x, z] = [c.center_xz[0] + Math.cos(c.yaw_rad) * c.size_m[2] / 2, c.center_xz[1] + Math.sin(c.yaw_rad) * c.size_m[2] / 2];
      const p = await page.evaluate(([xz, y]) => window.__lgbToScreen(xz, y), [[x, z], 2.15]);
      await page.keyboard.down("Control"); await page.mouse.click(...p); await page.keyboard.up("Control");
      await page.waitForTimeout(1200);
    };
    await ctrlClick(tower);
    const ow = page.locator("[data-ow]").first();
    check("워시타워 장을 누르면 맞춤장 판이 열린다", await ow.count() > 0);
    await page.evaluate(() => [...document.querySelectorAll('.pane-tabs button, [role="tab"]')].find((b) => b.textContent.trim() === "치수")?.click());
    const w0 = tower.cab.outer_mm.w;
    await ow.fill("600"); await ow.press("Tab");
    await page.waitForFunction(() => /설치 규격에 맞게/.test(document.body.innerText), null, { timeout: 20000 }).catch(() => {});
    const said = await page.evaluate(() => (document.body.innerText.match(/[^\n]*설치 규격에 맞게[^\n]*/) || [""])[0]);
    await shot("1-held");
    const now = (await pls()).find((q) => q.placement_id === tower.placement_id);
    check("폭을 600으로 줄여도 설치 여유에서 멈추고 이유를 알린다", said && now.cab.outer_mm.w > 600 && now.cab.outer_mm.w <= w0, `${said} (${w0} → ${now.cab.outer_mm.w})`);
    await page.waitForTimeout(2500);
    check("폭 칸에도 실제 폭이 다시 보인다", Number(await ow.inputValue()) === now.cab.outer_mm.w, await ow.inputValue());
    check("줄인 뒤에도 설치 불가가 아니다", (await inCab(tower.placement_id)).verdict !== "no_fit" || !(await inCab(tower.placement_id)).reasons.some((r) => /여유|부족/.test(r.label)));
  } finally {
    if (pid) await api(`/api/projects/${pid}`, undefined, "DELETE").then(() => console.log("시험 집 지움"), (e) => console.log("시험 집을 못 지움", pid, e.message));
    await browser.close();
  }
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
