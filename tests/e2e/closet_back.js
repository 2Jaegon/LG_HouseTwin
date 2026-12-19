// 꺼낸 붙박이장 다시 넣기 (지예 12-19): 끌어서 빼고 비뚤게 밀어 넣기, 제자리로 단추, 되돌리기, 평면도, 빈 칸에 다른 장 넣기, 휴대폰 미리보기
//   node tests/e2e/closet_back.js <도면 붙박이장이 있는 시험 집 주소(#/c/…?t=…)> [API 주소] [스크린샷 폴더]
// 그 집의 붙박이장·놓은 가구를 움직이니 시험용 집으로만 돌린다.
const { chromium } = require(process.env.PW || "playwright-core");
const [HOME, API0, SHOT] = process.argv.slice(2);
const m = HOME?.match(/^(https?:\/\/[^/#]+).*#\/c\/(p_[^?]+)\?t=([^&]+)/);
if (!m) { console.error("시험 집 주소를 주세요"); process.exit(2); }
const [, WEB, PID, TOKEN] = m;
let fails = 0;
const ok = (c, s) => { console.log(c ? "  ok" : "FAIL", s); if (!c) fails++; };
const hyp = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"] });
  const errors = [];
  const open = async (opt) => {
    const ctx = await browser.newContext(opt);
    await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 저장 막힘 */ } new MutationObserver(() => document.querySelectorAll(".onb").forEach((e) => e.remove())).observe(document, { childList: true, subtree: true }); });
    const page = await ctx.newPage();
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(`${WEB}/#/c/${PID}?t=${TOKEN}`, { waitUntil: "domcontentloaded" });
    await page.waitForFunction(() => !!window.__lgbSelectObj && !!window.__lgbToScreen && !!document.querySelector("#lib .prod"), null, { timeout: 120000 });
    await page.waitForTimeout(7000);
    const fit = page.locator('button:has-text("이 자리로 맞추기")').first(); // 도면+스캔 집은 자리 맞추기 화면이 먼저 뜬다
    if (await fit.isVisible().catch(() => false)) { await fit.click(); await fit.waitFor({ state: "hidden", timeout: 120000 }); await page.waitForTimeout(8000); }
    await page.evaluate(() => document.querySelectorAll(".setup-guide .x, .setup-guide [data-close]").forEach((b) => b.click()));
    return page;
  };
  const page = await open({ viewport: { width: 1440, height: 900 } });
  const api = API0 || (await page.evaluate(() => window.LGB_API)) || WEB, head = { "X-Share-Token": decodeURIComponent(TOKEN), "Content-Type": "application/json" };
  const call = async (method, path, data) => { const r = await page.request.fetch(`${api}/api/projects/${PID}${path}`, { method, headers: head, ...(data ? { data } : {}) }); if (!r.ok()) throw Error(`${method} ${path} ${r.status()} ${(await r.text()).slice(0, 200)}`); return r.json().catch(() => null); };
  const room = () => call("GET", "/room"), state = async () => (await call("GET", "")).scene_state;
  const shot = (p, n) => (SHOT ? p.screenshot({ path: `${SHOT}/${n}.png` }) : null);

  // 폭이 좁은 붙박이장 하나로 (넓은 장은 방을 다 막아 다른 시험을 못 한다)
  const first = await room(), o = first.objects.filter((q) => q.plan_builtin).sort((a, b) => a.bbox_m.w - b.bbox_m.w)[0], id = o.object_id;
  await call("DELETE", `/objects/${id}/pose`).catch(() => {});
  await page.waitForTimeout(3000);
  const home = first.object_homes[id].center_xz, yaw = first.object_homes[id].yaw_rad + Math.PI / 2;
  const v = [Math.cos(yaw), Math.sin(yaw)], u = [Math.sin(yaw), -Math.cos(yaw)];
  const at = (f, s) => [home[0] + v[0] * f + u[0] * s, home[1] + v[1] * f + u[1] * s];
  const pos = async () => { const q = (await room()).objects.find((x) => x.object_id === id).position; return [q[0], q[2]]; };
  const look = (p) => p.evaluate(([c, n]) => window.__lgbCam({ pos: [c[0] + n[0] * 3.2, 6.5, c[1] + n[1] * 3.2], target: [c[0] + n[0] * 0.8, 0.6, c[1] + n[1] * 0.8] }), [home, v]);
  await look(page); await page.waitForTimeout(1200);
  const scr = (p, q, y) => p.evaluate(([a, b]) => window.__lgbToScreen(a, b), [q, y]);
  // 물건 앞면 가운데를 잡아 to(가운데 자리)까지 끈다
  const drag = async (from, to, depth, { y = 1.3, drop = true, shots = null } = {}) => {
    const g = [v[0] * depth / 2, v[1] * depth / 2], s = await scr(page, [from[0] + g[0], from[1] + g[1]], y), t = await scr(page, [to[0] + g[0], to[1] + g[1]], y);
    await page.mouse.move(s[0], s[1]); await page.mouse.down();
    for (let i = 1; i <= 24; i++) { await page.mouse.move(s[0] + (t[0] - s[0]) * i / 24, s[1] + (t[1] - s[1]) * i / 24); await page.waitForTimeout(35); }
    if (shots) await shot(page, shots);
    if (drop) { await page.mouse.up(); await page.waitForTimeout(3500); }
  };
  const pick = async () => { await page.evaluate((i) => window.__lgbSelectObj(i), id); await page.waitForTimeout(600); };

  console.log("3D에서 끌기");
  await pick(); await drag(home, at(1.2, 0.05), o.bbox_m.d, { shots: "1_꺼내는중" });
  let p = await pos();
  ok(hyp(p, at(1.2, 0.05)) < 0.03, `끈 만큼 꺼내진다 (${(hyp(p, home) * 100).toFixed(1)} cm)`);
  ok(await page.isVisible("#actHome"), "꺼낸 붙박이장에 '제자리로' 단추가 있다"); await shot(page, "2_꺼냄");
  await pick(); await drag(p, at(0.1, -0.12), o.bbox_m.d, { shots: "3_넣는중" });
  ok(hyp(await pos(), home) < 1e-3 && !(await state()).object_poses?.[id], "12 cm 비뚤게 밀어도 처음 자리 그대로"); await shot(page, "4_넣음");
  ok(!(await page.$("#actHome")), "제자리에 있으면 단추가 없다");

  console.log("되돌리기 · 단추");
  await page.click("#undo"); await page.waitForTimeout(3000);
  ok(hyp(await pos(), p) < 5e-3, "되돌리면 꺼낸 자리로");
  await page.click("#redo"); await page.waitForTimeout(3000);
  ok(hyp(await pos(), home) < 1e-3, "다시 하면 제자리로");
  await page.click("#undo"); await page.waitForTimeout(3000);
  await pick(); await page.click("#actHome"); await page.waitForTimeout(3500);
  ok(hyp(await pos(), home) < 1e-3, "'제자리로' 한 번에 들어간다");
  await page.click("#undo"); await page.waitForTimeout(3000);
  ok(hyp(await pos(), p) < 5e-3, "단추로 넣은 것도 되돌려진다");
  await pick(); await page.click("#actHome"); await page.waitForTimeout(3500);

  console.log("빈 칸에 장롱 넣기");
  await pick(); await page.click("#hide"); await page.waitForTimeout(2500); // 오른쪽 판 '치우기'
  const size = [+(o.bbox_m.w - 0.02).toFixed(3), 2, 0.5];
  const made = (await call("POST", "/placements", { sku: "decor:wardrobe", center_xz: at(1.3, 0), yaw_rad: yaw, size_m: size, snap: false, slot: false })).placement, wid = made.placement_id;
  const wpos = async () => (await state()).placements.find((q) => q.placement_id === wid);
  await page.waitForFunction((i) => !!document.querySelector(`[data-pl="${i}"]`), wid, { timeout: 20000 });
  await page.waitForTimeout(2500); await look(page); await page.waitForTimeout(1000); await shot(page, "5_장롱");
  const on = await scr(page, [made.center_xz[0] + v[0] * size[2] / 2, made.center_xz[1] + v[1] * size[2] / 2], 1.2);
  await page.mouse.click(on[0], on[1]); await page.waitForTimeout(1200); // 골라야 끌린다
  ok(hyp((await wpos()).center_xz, made.center_xz) < 1e-6, "누르기만 해서는 안 움직인다");
  await drag(made.center_xz, at(0, 0.2), size[2], { y: 1.2, shots: "6_장롱넣는중" });
  let w = await wpos(), d = [w.center_xz[0] - home[0], w.center_xz[1] - home[1]];
  ok(Math.abs(d[0] * u[0] + d[1] * u[1]) < 0.02 && d[0] * v[0] + d[1] * v[1] < 0.1, `20 cm 비뚤게 밀어도 빈 칸에 들어간다 (옆 ${((d[0] * u[0] + d[1] * u[1]) * 100).toFixed(1)} cm, 앞 ${((d[0] * v[0] + d[1] * v[1]) * 100).toFixed(1)} cm)`);
  await shot(page, "7_장롱넣음");
  await call("DELETE", `/placements/${wid}`);

  console.log("휴대폰 미리보기 (담은 것·배치하기)");
  const ph = await open({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  await look(ph); await ph.waitForTimeout(1000);
  await ph.evaluate(() => window.__lgbOpenPreview("decor:cab_tall")); await ph.waitForTimeout(3000);
  const st = () => ph.evaluate(() => window.__lgbCatalogPreview().state);
  const s0 = await st(), q = await scr(ph, at(0.05, 0.15), 0);
  await ph.touchscreen.tap(q[0], q[1]); await ph.waitForTimeout(1500);
  const s1 = await st(), c = s1?.pose?.center_xz || [99, 99];
  d = [c[0] - home[0], c[1] - home[1]];
  console.log("     키큰장", s0?.size_m, s1?.checked?.verdict, (s1?.checked?.reasons || []).map((r) => r.code).join(","), "옆", (d[0] * u[0] + d[1] * u[1]).toFixed(3), "앞", (d[0] * v[0] + d[1] * v[1]).toFixed(3));
  ok(Math.abs(d[0] * u[0] + d[1] * u[1]) <= (o.bbox_m.w - (s1?.size_m?.[0] || 0)) / 2 + 0.01 && Math.abs(d[0] * v[0] + d[1] * v[1]) < 0.3, "빈 칸 바닥을 누르면 칸 안에 놓인다");
  ok(!(s1?.checked?.reasons || []).some((r) => r.code === "hits_wall"), "빈 칸에 놓은 장을 벽을 뚫었다고 하지 않는다"); await shot(ph, "8_휴대폰");

  await call("PUT", `/objects/${id}/hidden`, { hidden: false }); await page.waitForTimeout(3500);

  console.log("평면도에서 끌기");
  await page.click('button[data-view="plan"], [data-swap="plan"]').catch(() => {}); await page.waitForTimeout(2500);
  const rect = page.locator(`rect[data-obj="${id}"]`).first();
  if (await rect.count() && await rect.isVisible()) {
    const move2d = async (f, s) => {
      const [a, b] = await page.evaluate(([c, d]) => { const r = document.querySelector(`rect[data-obj="${c}"]`), g = r.parentNode.getScreenCTM(), q = r.getBoundingClientRect(); return [[q.x + q.width / 2, q.y + q.height / 2], [g.a * d[0] + g.c * d[1], g.b * d[0] + g.d * d[1]]]; }, [id, [v[0] * f + u[0] * s, v[1] * f + u[1] * s]]);
      await page.mouse.move(a[0], a[1]); await page.mouse.down();
      for (let i = 1; i <= 16; i++) { await page.mouse.move(a[0] + b[0] * i / 16, a[1] + b[1] * i / 16); await page.waitForTimeout(30); }
      await page.mouse.up(); await page.waitForTimeout(3500);
    };
    await move2d(1.2, 0.05); p = await pos();
    ok(hyp(p, home) > 1, `평면도에서도 꺼내진다 (${(hyp(p, home) * 100).toFixed(1)} cm)`);
    await move2d(-1.1, -0.15);
    ok(hyp(await pos(), home) < 1e-3, "평면도에서 비뚤게 밀어도 제자리에"); await shot(page, "5_평면도");
  } else ok(false, "평면도에 붙박이장이 보인다");
  await page.click('button[data-view="3d"], [data-swap="3d"]').catch(() => {}); await page.waitForTimeout(2500);

  ok(!errors.length, `화면 오류 없음 ${errors.slice(0, 3).join(" / ").slice(0, 300)}`);
  await browser.close();
  console.log(fails ? `${fails}개 실패` : "모두 통과");
  process.exit(fails ? 1 : 0);
})().catch((e) => { console.error("ERR", e.message); process.exit(1); });
