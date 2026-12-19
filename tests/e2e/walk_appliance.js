// 걸어 보기에서 가전 누르기: 누른 문·서랍만 여닫히고, 끌기는 안 열고, 나오면 들어올 때대로. 시험 집은 새로 만들고 끝나면 지운다.
//   node tests/e2e/walk_appliance.js [http://localhost:8000] [찍은 화면을 둘 폴더]
//   배포 전: LOCAL_WEB=apps/web 을 붙이면 그 주소의 화면에 이 폴더의 CSS·JS를 끼워 본다
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); } // playwright-core면 CHROME_PATH로 깔린 크롬을 쓴다
const fs = require("fs"), path = require("path");

const BASE = (process.argv[2] || "http://localhost:8000").replace(/\/$/, ""), SHOTS = process.argv[3];
const SCAN = path.resolve(__dirname, "../../data/samples/ugscan_2026-11-18.usdz");
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ["--ignore-gpu-blocklist", "--enable-gpu", "--use-angle=d3d11"] });
  const open = async (opt = {}) => {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, serviceWorkers: "block", ...opt });
    await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
    const page = await ctx.newPage();
    if (process.env.LOCAL_WEB) await page.route(/\.(css|js)(\?|$)/, (rt) => {
      const u = new URL(rt.request().url()), f = path.join(process.env.LOCAL_WEB, u.pathname);
      return u.host === new URL(BASE).host && !/config\.js$/.test(f) && fs.existsSync(f) ? rt.fulfill({ path: f }) : rt.continue();
    });
    return page;
  };
  let page = await open();
  const errors = [], known = /isReady/; // three.js가 재질을 미리 준비하다 내는 오류: 이 기능 전부터 있다
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 2).join(" ")));
  await page.goto(`${BASE}/#/new`, { waitUntil: "domcontentloaded" });
  const API = await page.evaluate(() => window.LGB_API || location.origin);
  let pid, token;
  const api = async (url, body, method = body ? "POST" : "GET") => {
    const r = await fetch(API + url, { method, headers: { ...(body instanceof FormData ? {} : { "Content-Type": "application/json" }), "X-Share-Token": token || "" },
      body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined });
    if (!r.ok) throw new Error(`${method} ${url} ${r.status} ${(await r.text()).slice(0, 200)}`);
    return r.status === 204 ? null : r.json();
  };
  try {
    const form = new FormData();
    form.append("file", new Blob([fs.readFileSync(SCAN)]), "walk-appliance.usdz");
    form.append("scanned_by", "customer");
    ({ project_id: pid, share_token: token } = await api("/api/projects", form));
    console.log("시험 집", pid);
    const room = await api(`/api/projects/${pid}/room`);
    await api(`/api/projects/${pid}/home/skip`, {}).catch(() => {});
    await api(`/api/projects/${pid}/objects/hidden`, { hidden: true, object_ids: room.objects.map((o) => o.object_id) }, "PUT");
    const put = async (sku, x) => (await api(`/api/projects/${pid}/placements`, { sku, center_xz: [x, -2.2], yaw_rad: Math.PI / 2, snap: false })).placement;
    const F = await put("G646GBB341", -3), W = await put("FX25GAR", -1.9), S = await put("SC5GMR80S", -0.9), T = await put("AS305DWWL", 0);
    const cab = (await api(`/api/projects/${pid}/cabinets`, { kind: "dishwasher", sku: "DUE6BGL2E" })).placement;
    const D = (await api(`/api/projects/${pid}`)).scene_state.placements.find((q) => q.in_cab === cab.placement_id);

    const enter = async (p) => {
      await p.goto(`${BASE}/#/c/${pid}?t=${token}`, { waitUntil: "domcontentloaded" });
      await p.waitForSelector("#walk", { state: "attached", timeout: 60000 });
      await p.waitForFunction((ids) => ids.every((id) => document.getElementById("viewer")?.viewer?.doorsOf(id)), [F, W, D].map((q) => q.placement_id), { timeout: 120000 });
      await p.waitForTimeout(2500);
      await p.evaluate(() => document.getElementById("walk").click());
      await p.waitForTimeout(1200);
      await p.evaluate(() => document.exitPointerLock());
      await p.waitForTimeout(1500);
    };
    const V = (fn, ...a) => page.evaluate(([f, b]) => document.getElementById("viewer").viewer[f](...b), [fn, a]);
    const state = async (q) => (await V("doorsOf", q.placement_id))?.state;
    const opened = async (q) => Object.entries(await state(q)).filter(([, v]) => v > 0).map(([k]) => k).sort().join();
    const front = (q, m = 1.6) => [q.center_xz[0] + Math.cos(q.yaw_rad) * m, q.center_xz[1] + Math.sin(q.yaw_rad) * m];
    const stand = async (q, m, pitch = -0.2) => { // 제품 정면에 서서 본다
      const p = front(q, m);
      await V("walkPlace", p, Math.atan2(p[0] - q.center_xz[0], p[1] - q.center_xz[1]), pitch);
      await page.waitForTimeout(700);
    };
    const at = (q, dx, y) => { // 정면 판의 한 점: 오른쪽으로 dx, 높이 y
      const s = q.size_m, d = s[2] / 2, c = Math.cos(q.yaw_rad), n = Math.sin(q.yaw_rad);
      return V("toScreen", [q.center_xz[0] + c * d + n * dx, q.center_xz[1] + n * d - c * dx], y);
    };
    const shot = async (n) => { if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `${n}.png`) }); };
    const locked = async () => (await V("walkInfo")).locked;
    const tap = async (q, dx, y) => { await page.mouse.click(...await at(q, dx, y)); await page.waitForTimeout(1600); };

    await enter(page);
    check("안내에 가전을 누르라는 말이 있다", /문·가전/.test(await page.evaluate(() => document.querySelector(".walk-hud").textContent)));
    await stand(F, 1.9);
    await shot("1-before");
    await tap(F, -0.2, 1.4);
    const first = await opened(F);
    check("냉장고 왼쪽 위 문을 누르면 그 문만 열린다", first && !first.includes(","), first);
    check("가전을 눌렀을 때는 마우스를 고정하지 않는다", !(await locked()));
    await shot("2-fridge-door");
    await tap(F, 0.2, 0.4);
    check("오른쪽 아래를 누르면 그 문도 열린다", (await opened(F)).split(",").length === 2, await opened(F));
    await shot("3-fridge-two");
    const p0 = await at(F, 0.2, 1.4), keep = await opened(F);
    await page.mouse.move(...p0); await page.mouse.down();
    for (let i = 1; i <= 10; i++) { await page.mouse.move(p0[0] - i * 12, p0[1]); await page.waitForTimeout(16); }
    await page.mouse.up(); await page.waitForTimeout(600);
    check("가전 위에서 끌면 둘러보기만 하고 문은 그대로", (await opened(F)) === keep, await opened(F));

    await stand(W, 1.8, -0.5);
    await tap(W, 0, W.size_m[1] * 0.5);
    check("세탁기 문이 열린다", !!(await opened(W)), await opened(W));
    await shot("4-washer");

    await stand(D, 1.7, -0.5);
    await shot("5-dishwasher-before");
    await tap(D, 0, 0.5);
    check("맞춤장 안 식기세척기 문이 열린다", (await opened(D)).includes("DoorHinge"), await opened(D));
    await shot("6-dishwasher");
    await tap(D, 0, 0.45);
    check("열린 식기세척기 안 래크를 누르면 래크가 나온다", /Rack/.test(await opened(D)), await opened(D));
    await shot("6-rack");

    await stand(S, 1.8);
    await tap(S, 0, 1.2);
    check("문 자료가 없는 스타일러는 준비 중이라고 알린다", /준비 중/.test(await page.evaluate(() => document.body.innerText)));
    await shot("7-styler");

    // 가운데 십자로 누르기 (마우스 고정 중)
    await stand(T, 1.6, -0.5);
    await page.waitForTimeout(1500);
    await tap(T, 0, 0.3);
    check("문 없는 공기청정기를 누르면 화면을 누른 것처럼 마우스를 고정한다", await locked());
    await stand(W, 1.8, -0.5);
    await page.mouse.down(); await page.mouse.up(); await page.waitForTimeout(1600);
    check("고정 중에는 십자가 가리킨 세탁기 문이 닫힌다", !(await opened(W)), await opened(W));

    await page.evaluate(() => { document.exitPointerLock(); document.getElementById("viewTop").click(); });
    await page.waitForTimeout(2200);
    check("걸어 보기를 나오면 열어 둔 문이 닫힌다", !(await opened(F)) && !(await opened(D)), `${await opened(F)} / ${await opened(D)}`);
    await V("setDoorsOpen", W.placement_id, true); // 편집기에서 열어 둔 문
    await page.waitForTimeout(1200);
    await page.evaluate(() => document.getElementById("walk").click()); await page.waitForTimeout(1200);
    await page.evaluate(() => document.exitPointerLock()); await page.waitForTimeout(800);
    await stand(W, 1.8, -0.5);
    await V("setDoorPart", W.placement_id, "DoorHinge", 0); await page.waitForTimeout(1200);
    await page.evaluate(() => document.getElementById("viewTop").click()); await page.waitForTimeout(1500);
    check("편집기에서 열어 둔 문은 나오면 다시 열려 있다", !!(await opened(W)), await opened(W));
    await page.context().close();

    page = await open({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
    page.on("pageerror", (e) => errors.push("휴대폰 " + e));
    await enter(page);
    await page.evaluate(() => [...document.querySelectorAll("button")].find((b) => b.textContent.trim() === "나중에" && b.offsetParent)?.click());
    await stand(F, 2.2);
    const q = await at(F, -0.2, 1.4);
    await page.touchscreen.tap(...q); await page.waitForTimeout(1800);
    check("휴대폰에서 톡 눌러도 그 문이 열린다", (await opened(F)).split(",").filter(Boolean).length === 1, await opened(F));
    await shot("8-phone");
    const fresh = errors.filter((e) => !known.test(e));
    check("화면 오류 없음", !fresh.length, fresh.join(" | "));
  } finally {
    if (pid) await api(`/api/projects/${pid}`, undefined, "DELETE").then(() => console.log("시험 집 지움", pid), (e) => { failed += 1; console.log("시험 집을 못 지웠어요", e.message); });
    await browser.close();
  }
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
