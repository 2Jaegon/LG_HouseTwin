// 맞춤장 안쪽 칸과 바깥 수치 고치기 (지예 12-19): 안쪽 탭에서 칸 수·칸 치수, 치수 탭에서 장 크기, 되돌리기, 모든 장 종류, 휴대폰
//   node tests/e2e/cab_inner.js <웹 주소> [API 주소] [스크린샷 폴더]
// 시험 집을 새로 만들고 끝나면 지운다.
const { chromium } = require(process.env.PW || "playwright-core");
const fs = require("fs"), path = require("path");
const [WEB, API0, SHOT] = process.argv.slice(2);
if (!WEB) { console.error("웹 주소를 주세요"); process.exit(2); }
const API = API0 || WEB;
let fails = 0;
const ok = (c, s) => { console.log(c ? "  ok" : "FAIL", s); if (!c) fails++; };

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"] });
  const errors = [];
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const made = await ctx.request.post(`${API}/api/projects`, { multipart: { scanned_by: "customer", file: { name: "home.usdz", mimeType: "application/octet-stream", buffer: fs.readFileSync(path.join(__dirname, "../../data/samples/ugscan_2026-11-18.usdz")) } } });
  const { project_id: PID, share_token: TOKEN } = await made.json();
  const head = { "X-Share-Token": TOKEN || "", "Content-Type": "application/json" };
  const call = async (method, p, data) => { const r = await ctx.request.fetch(`${API}/api/projects/${PID}${p}`, { method, headers: head, maxRetries: 3, ...(data ? { data } : {}) }); if (!r.ok()) throw Error(`${method} ${p} ${r.status()} ${(await r.text()).slice(0, 200)}`); return r.json().catch(() => null); };
  const cab = async (id) => (await call("GET", "")).scene_state.placements.find((q) => q.placement_id === id);
  try {
    await call("PUT", "/objects/hidden", { hidden: true });
    const ids = {};
    const room = await call("GET", "/room"), w = room.walls.reduce((a, b) => (Math.hypot(b.end[0] - b.start[0], b.end[1] - b.start[1]) > Math.hypot(a.end[0] - a.start[0], a.end[1] - a.start[1]) ? b : a));
    console.log("집", PID, "벽", w.wall_id);
    ids.wall = (await call("POST", "/cabinets", { kind: "wall", parts: { style: "open" } })).placement.placement_id;
    const open = async (c) => {
      await c.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 저장 막힘 */ } new MutationObserver(() => document.querySelectorAll(".onb").forEach((e) => e.remove())).observe(document, { childList: true, subtree: true }); });
      const page = await c.newPage();
      page.on("pageerror", (e) => errors.push(e.message));
      await page.goto(`${WEB}/#/c/${PID}?t=${encodeURIComponent(TOKEN || "")}`, { waitUntil: "domcontentloaded" });
      await page.waitForFunction(() => !!window.__lgbSelect && !!document.querySelector("#lib .prod"), null, { timeout: 120000 });
      await page.waitForTimeout(6000);
      await page.evaluate(() => document.querySelectorAll(".setup-guide .x, .setup-guide [data-close]").forEach((b) => b.click()));
      return page;
    };
    const page = await open(ctx);
    const shot = (p, n) => (SHOT ? p.screenshot({ path: `${SHOT}/${n}.png` }) : null);
    const look = async (p, id, far = 2.2) => { const q = await cab(id), f = [Math.cos(q.yaw_rad), Math.sin(q.yaw_rad)], y = (q.base_m || 0) + q.size_m[1] / 2;
      await p.evaluate(([c, f, y, far]) => window.__lgbCam({ pos: [c[0] + f[0] * far - f[1] * .5, y + .5, c[1] + f[1] * far + f[0] * .5], target: [c[0], y, c[1]] }), [q.center_xz, f, y, far]); await p.waitForTimeout(1200); };
    const pick = async (p, id, tab) => { await p.evaluate((i) => window.__lgbSelect(i), id); await p.waitForTimeout(500); if (tab) { await p.click(`.cab-panel [data-pane-tab="${tab}"]`); await p.waitForTimeout(400); } };
    const settle = (p) => p.waitForTimeout(3500);
    const parts = (p, id) => p.evaluate((i) => { const out = []; window.__lgbScene?.()?.traverse?.((o) => { if (o.userData?.placementId === i && o.userData.cabPart) out.push(o.userData.cabPart); }); return out; }, id);

    console.log("안쪽 탭");
    await pick(page, ids.wall, "inner"); await look(page, ids.wall); await shot(page, "1_안쪽탭");
    ok(await page.locator("[data-ci-cell]").count() === 3, "오픈 상부장은 세 칸으로 시작한다");
    const before = await cab(ids.wall);
    for (let i = 0; i < 2; i++) await page.click('[data-ci-step="cell:1"]');
    ok(await page.locator("[data-ci-cell]").count() === 5, "+를 두 번 누르면 바로 다섯 칸");
    await settle(page);
    let now = await cab(ids.wall);
    ok(now.cab.parts.inner?.main[0].cells.length === 5, "다섯 칸이 저장된다");
    ok(JSON.stringify(now.cab.outer_mm) === JSON.stringify(before.cab.outer_mm) && JSON.stringify(now.center_xz) === JSON.stringify(before.center_xz), "장 바깥 크기와 자리는 그대로");
    await page.click('[data-ci-cell="0-1"]');
    await page.fill('[data-ci-mm="h"]', "200"); await page.press('[data-ci-mm="h"]', "Tab"); await settle(page);
    now = await cab(ids.wall);
    ok(now.cab.parts.inner.main[0].cells[1].mm === 200, "고른 칸 높이 200");
    ok(await page.evaluate(() => document.activeElement?.dataset?.ciMm) === "d", "탭 키로 깊이 칸으로 넘어간다");
    await page.fill('[data-ci-mm="d"]', "180"); await page.press('[data-ci-mm="d"]', "Enter"); await settle(page);
    await page.click('[data-ci-step="line:1"]'); await settle(page);
    await page.fill('[data-ci-mm="w"]', "300"); await page.press('[data-ci-mm="w"]', "Enter"); await settle(page);
    now = await cab(ids.wall);
    ok(now.cab.parts.inner.main.length === 2 && now.cab.parts.inner.main[0].mm === 300 && now.cab.parts.inner.main[0].cells[1].d === 180, "두 줄, 첫 줄 300, 칸 깊이 180");
    await look(page, ids.wall); await shot(page, "2_나눈칸");
    await page.fill('[data-ci-mm="w"]', "5000"); await page.press('[data-ci-mm="w"]', "Enter"); await page.waitForTimeout(400);
    ok(/mm 사이로/.test(await page.textContent("#toast").catch(() => "")), "못 들어가는 값은 되는 범위를 알려 준다");
    ok((await cab(ids.wall)).cab.parts.inner.main[0].mm === 300, "못 들어가는 값은 저장하지 않는다");
    await page.click("#undo"); await settle(page);
    ok((await cab(ids.wall)).cab.parts.inner.main[0].mm == null, "되돌리면 너비 정하기 전으로");
    for (let i = 0; i < 6 && (await cab(ids.wall)).cab.parts.inner; i++) { await page.click("#undo"); await settle(page); }
    ok(!(await cab(ids.wall)).cab.parts.inner, "끝까지 되돌리면 처음 세 칸으로");

    await page.click('[data-ci-step="cell:1"]'); await settle(page);
    await page.click("[data-ci-reset]"); await settle(page);
    ok(await page.locator("[data-ci-cell]").count() === 3 && (await page.locator("[data-ci-reset]").isDisabled()), "'처음대로'를 누르면 처음 세 칸");
    for (let i = 0; i < 4 && (await page.locator("#undo").isEnabled()); i++) { await page.click("#undo"); await settle(page); }

    console.log("치수 탭");
    await pick(page, ids.wall, "size"); await shot(page, "3_치수탭");
    const wide = () => page.evaluate(() => Number(document.querySelector(".ci-fig.outer .ci-svg").getAttribute("width")) / Number(document.querySelector(".ci-fig.outer .ci-svg").getAttribute("height")));
    const r0 = await wide();
    await page.fill("[data-ow]", "600");
    ok(await wide() < r0, "치는 동안 그림이 따라 바뀐다");
    await page.press("[data-ow]", "Tab"); await settle(page);
    ok((await cab(ids.wall)).cab.outer_mm.w === 600, "너비 600 저장");
    await page.click("#undo"); await settle(page);
    ok((await cab(ids.wall)).cab.outer_mm.w === 800, "되돌리면 800");
    await call("DELETE", `/placements/${ids.wall}`);

    console.log("다른 장 종류");
    for (const [kind, p] of [["base", { style: "drawer" }], ["base", { style: "door" }], ["drawer"], ["sink"], ["cooktop_base"], ["tall", { style: "hanger" }], ["tall", { style: "homecafe" }], ["oven_tall"], ["fridge"], ["wall", { style: "niche", niche_h: 250 }], ["low_wall"], ["glass_tall"], ["pantry"], ["corner"], ["tvwall"], ["island_storage", { storage: "both" }]]) {
      let id;
      try { id = (await call("POST", "/cabinets", { kind, ...(p ? { parts: p } : {}) })).placement.placement_id; } catch (e) { console.log("  --", kind, e.message.slice(0, 120)); continue; }
      await page.waitForTimeout(3000);
      await pick(page, id, "inner"); await look(page, id, kind === "tvwall" || kind === "island_storage" ? 3.6 : 2.8);
      const n = await page.locator("[data-ci-cell]").count();
      const plus = page.locator('[data-ci-step="line:1"]');
      if (await plus.isEnabled()) { await plus.click(); await settle(page); }
      const got = await cab(id), m = await page.locator("[data-ci-cell]").count();
      ok(m > n && got.cab.parts.inner, `${kind} ${p?.style || ""} ${n}칸 → ${m}칸`);
      await shot(page, `4_${kind}_${p?.style || ""}`);
      await call("DELETE", `/placements/${id}`); await page.waitForTimeout(2500);
    }

    console.log("사진에는 문을 달고");
    const shut = (await call("POST", "/cabinets", { kind: "wall", parts: { style: "door" } })).placement.placement_id;
    await page.waitForTimeout(3000); await pick(page, shut, "inner"); await look(page, shut); await page.waitForTimeout(1500);
    const photo = () => page.evaluate(async () => { // 실사에 보내는 사진 가운데 절반의 밝기
      const im = new Image(); im.src = window.__lgbPhoto().image; await im.decode();
      const c = document.createElement("canvas"); c.width = im.width; c.height = im.height; const g = c.getContext("2d"); g.drawImage(im, 0, 0);
      const d = g.getImageData(im.width / 4, im.height / 4, im.width / 2, im.height / 2).data, out = []; for (let i = 0; i < d.length; i += 4) out.push((d[i] + d[i + 1] + d[i + 2]) / 3); return out;
    });
    const gap = (a, b) => a.reduce((n, v, i) => n + Math.abs(v - b[i]), 0) / a.length;
    const p1 = await photo(); await page.waitForTimeout(1500); await shot(page, "10_사진뒤_안쪽");
    await page.click('.cab-panel [data-pane-tab="size"]'); await page.waitForTimeout(2000);
    const p2 = await photo();
    ok(gap(p1, p2) < 2, `안쪽 탭을 보고 있어도 실사 사진에는 문이 달려 있다 (밝기 차 ${gap(p1, p2).toFixed(2)})`);
    await call("DELETE", `/placements/${shut}`); await page.waitForTimeout(2500);

    console.log("벽면 세트");
    let run = null; // 문·창을 안 막는 첫 자리
    for (const q of room.walls) for (const at of [3000, 2000, 1000, 0]) run ||= await call("POST", "/runs", { wall_id: q.wall_id, absolute: true, rows: { base: [{ kind: "base", parts: { style: "drawer" }, s_mm: at }], wall: [{ kind: "wall", parts: { style: "open" }, s_mm: at }] } }).catch(() => null);
    const rid = run.run.run.run_id, inRun = async () => (await call("GET", "")).scene_state.placements.filter((q) => q.cab?.run?.id === rid);
    const top = (await inRun()).find((q) => q.cab.kind === "wall");
    await page.waitForTimeout(4000);
    await pick(page, top.placement_id); await page.click("#cabRunEdit"); await page.waitForTimeout(5000);
    if (!(await page.locator("[data-modpane]").count())) { await page.evaluate(() => { const g = [...document.querySelectorAll(".el-mod")].at(-1); for (const t of ["pointerdown", "pointerup"]) g?.dispatchEvent(new PointerEvent(t, { bubbles: true, pointerId: 1 })); }); await page.waitForTimeout(1500); }
    ok(await page.locator(".re-props .ci-fig.outer").count() === 1, "세트 편집에도 장 크기 그림이 있다"); await shot(page, "7_세트_치수");
    await page.click('[data-modpane="inner"]'); await page.waitForTimeout(500);
    const c0 = await page.locator(".re-props [data-ci-cell]").count();
    await page.click('.re-props [data-ci-step="cell:1"]'); await page.waitForTimeout(4000);
    ok(await page.locator(".re-props [data-ci-cell]").count() === c0 + 1, `세트 편집 안쪽 ${c0}칸 → ${c0 + 1}칸`); await shot(page, "8_세트_안쪽");
    await page.locator(".run-ed button", { hasText: "변경 저장" }).first().click(); await page.waitForTimeout(6000);
    ok((await inRun()).some((q) => q.cab.parts.inner), "세트를 저장하면 나눈 칸도 저장된다");
    await page.click("#undo"); await page.waitForTimeout(3000);
    await page.locator(".run-ed button", { hasText: "변경 저장" }).first().click(); await page.waitForTimeout(6000);
    ok((await inRun()).every((q) => !Object.keys(q.cab.parts.inner || {}).length), "되돌려 저장하면 나누기 전으로");

    console.log("휴대폰");
    const id = (await call("POST", "/cabinets", { kind: "wall", parts: { style: "open" } })).placement.placement_id;
    const phone = await open(await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }));
    await pick(phone, id, null); await shot(phone, "5_휴대폰_고름");
    const tab = phone.locator('.cab-panel [data-pane-tab="inner"]');
    if (await tab.isVisible().catch(() => false)) { await tab.click(); await phone.waitForTimeout(500); }
    await shot(phone, "6_휴대폰_안쪽");
    ok(await phone.evaluate(() => { const e = document.querySelector(".ci"); return !!e && e.scrollWidth <= e.clientWidth + 1; }), "좁은 화면에서 옆으로 넘치지 않는다");
  } finally {
    const r = await ctx.request.delete(`${API}/api/projects/${PID}`, { headers: head });
    console.log("시험 집 지움", PID, r.status());
    await browser.close();
  }
  ok(!errors.length, `화면 오류 없음 ${errors.slice(0, 3).join(" | ")}`);
  console.log(fails ? `실패 ${fails}` : "모두 통과");
  process.exit(fails ? 1 : 0);
})();
