// 하우니 포인터로 벽 고르기 → "맞춤장 설계해 줘" → 그 벽의 맞춤가구 편집기가 열림. 의자는 앞에 있으면 의자가 골라짐. 시험 집은 새로 만들고 끝나면 지운다.
//   node tests/e2e/hauni_aim_wall.js [http://localhost:8000] [찍은 화면을 둘 폴더]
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
  const page = await ctx.newPage(), errors = [];
  page.on("pageerror", (e) => { if (!/isReady/.test(e.message) && !/install\.js/.test(e.stack)) errors.push(e.message); });
  await page.goto(`${BASE}/#/new`, { waitUntil: "domcontentloaded" });
  const API = await page.evaluate(() => window.LGB_API || location.origin);
  let pid, token;
  const api = async (url, body, method = body ? "POST" : "GET") => {
    const r = await fetch(API + url, { method, headers: { ...(body instanceof FormData ? {} : { "Content-Type": "application/json" }), "X-Share-Token": token || "" },
      body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined });
    if (!r.ok) throw new Error(`${method} ${url} ${r.status} ${(await r.text()).slice(0, 200)}`);
    return r.status === 204 ? null : r.json();
  };
  const shot = async (name) => { if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `${name}.png`) }); };
  try {
    const form = new FormData();
    form.append("file", new Blob([fs.readFileSync(SCAN)]), "hauni-aim-wall.usdz");
    form.append("scanned_by", "customer");
    ({ project_id: pid, share_token: token } = await api("/api/projects", form));
    console.log("시험 집", pid);
    await api(`/api/projects/${pid}/home/skip`, {}).catch(() => {});
    const room = await api(`/api/projects/${pid}/room`);
    await api(`/api/projects/${pid}/objects/hidden`, { hidden: true, object_ids: room.objects.map((o) => o.object_id) }, "PUT");

    await page.goto(`${BASE}/#/c/${pid}?t=${token}`, { waitUntil: "domcontentloaded" });
    await page.waitForFunction(() => window.__lgbToScreen && document.querySelector("#viewer canvas"), null, { timeout: 90000 });
    await page.waitForTimeout(8000);
    await page.evaluate(() => document.getElementById("botBtn").click());
    const reply = async (text, re) => {
      await page.type("#botIn", text); await page.press("#botIn", "Enter");
      await page.waitForFunction((s) => new RegExp(s).test([...document.querySelectorAll("#botLog .msg.hb")].at(-1)?.textContent || ""), re, { timeout: 60000 });
      return [...await page.$$eval("#botLog .msg.hb", (els) => els.map((e) => e.textContent))].at(-1);
    };

    // 화면 안에 보이는 벽 가운데(눈높이 1.2 m)를 차례로 눌러 벽 번호가 들어가는 곳을 찾는다
    let tag = "", picked = null;
    for (const w of room.walls) {
      const xz = [(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2];
      const [x, y] = await page.evaluate(([p]) => window.__lgbToScreen(p, 1.2), [xz]);
      if (!(x > 380 && x < 1060 && y > 120 && y < 780)) continue;
      await page.fill("#botIn", "");
      await page.click("#botAim");
      await page.mouse.move(x, y); await page.waitForTimeout(200);
      await page.mouse.click(x, y);
      await page.waitForTimeout(400);
      tag = (await page.inputValue("#botIn")).trim();
      if (!tag) { await page.keyboard.press("Escape"); continue; }
      const said = await reply(" 이건 뭐야", "예요");
      if (/\(벽\)/.test(said)) { picked = w; check("포인터로 벽이 골라짐", true, `${tag} ${said}`); break; }
    }
    if (!picked) check("포인터로 벽이 골라짐", false, "벽을 누른 곳이 없음");
    await shot("aim_wall_pick");
    if (picked) {
      await page.fill("#botIn", `${tag} 맞춤장 설계해 줘`);
      await page.press("#botIn", "Enter");
      await page.waitForFunction(() => [...document.querySelectorAll("#botLog .msg.hb")].at(-1)?.textContent.includes("맞춤장 설계를 열게요"), null, { timeout: 60000 });
      await page.waitForFunction(() => { const m = document.getElementById("runEd"); return m && !m.hidden && /벽 [\d,]+ mm/.test(m.textContent); }, null, { timeout: 30000 }).then(
        () => check("그 벽의 맞춤가구 편집기가 열림", true), () => check("그 벽의 맞춤가구 편집기가 열림", false));
      await shot("aim_wall_run");
      check("장은 아직 안 놓음", !(await api(`/api/projects/${pid}`)).scene_state.placements.some((x) => x.cab));
    }
    check("화면 오류 없음", !errors.length, errors.join(" | "));
  } finally {
    if (pid) await api(`/api/projects/${pid}`, undefined, "DELETE").then(() => console.log("시험 집 지움"), (e) => console.log("시험 집 못 지움", e.message));
    await browser.close();
  }
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
