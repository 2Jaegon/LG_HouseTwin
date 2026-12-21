// 벽 고치기 '새 벽 그리기' 점검: 3D 바닥에 두 점을 찍으면 집 벽으로 서고(평면도에 보이고 골라짐), 높이는 지금 집 벽 높이.
//   uv run lgb-api            (다른 창)
//   node tests/e2e/wall_draw.js [http://localhost:8000] [스크린샷 폴더]
const { chromium } = require("playwright");
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const SHOTS = process.argv[3] || "";
const ROOT = path.resolve(__dirname, "../..");
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: SHOTS ? 2 : 1 });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e)));
  const api = (url, body, method = "POST") => page.evaluate(async ([u, b, m]) =>
    (await fetch(u, { method: m, headers: { "Content-Type": "application/json" }, body: b ? JSON.stringify(b) : undefined })).json(), [url, body, method]);
  const toScreen = (c, y = 0) => page.evaluate(([c, y]) => document.getElementById("viewer").viewer.toScreen(c, y), [c, y]);
  const until = async (fn, ms = 25000) => { for (const t0 = Date.now(); Date.now() - t0 < ms;) { if (await fn()) return true; await page.waitForTimeout(500); } return false; };

  await page.goto(BASE + "/#/", { waitUntil: "domcontentloaded" });
  await page.setInputFiles("#file", path.join(ROOT, "data/samples/apt_living_kitchen.usdz"));
  await page.click("#go");
  await page.waitForFunction(() => location.hash.startsWith("#/c/"), null, { timeout: 60000 });
  const pid = page.url().split("#/c/")[1].split("?")[0];
  await page.waitForFunction(() => document.getElementById("plan")?.children.length > 0, null, { timeout: 60000 });
  await page.waitForTimeout(2500);
  const room0 = await api(`/api/projects/${pid}/room`, null, "GET");
  for (const w of room0.walls) await api(`/api/projects/${pid}/walls/${w.wall_id}/height`, { height_m: 2.65 }, "PUT"); // 집 높이를 바꿔 둔다
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.getElementById("plan")?.children.length > 0, null, { timeout: 60000 });
  await page.waitForTimeout(2500);

  const xs = room0.walls.flatMap((w) => [w.start[0], w.end[0]]), zs = room0.walls.flatMap((w) => [w.start[1], w.end[1]]);
  const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cz = (Math.min(...zs) + Math.max(...zs)) / 2;
  await page.click("#wallFixBtn");
  await page.click("#wmDraw");
  for (const p of [[cx - 0.5, cz], [cx + 0.5, cz]]) {
    const s = await toScreen(p);
    await page.mouse.move(...s);
    await page.waitForTimeout(200);
    await page.mouse.click(...s);
    await page.waitForTimeout(400);
  }
  const grew = await until(async () => (await api(`/api/projects/${pid}/room`, null, "GET")).walls.length === room0.walls.length + 1);
  check("새 벽이 집 벽(room.walls)으로 들어간다", grew);
  const room1 = await api(`/api/projects/${pid}/room`, null, "GET");
  const nw = room1.walls.find((w) => !room0.walls.some((o) => o.wall_id === w.wall_id));
  check("새 벽 높이 = 지금 집 벽 높이 2.65 m", nw && Math.abs(nw.scanned.height_m - 2.65) < 1e-6, nw && String(nw.scanned.height_m));
  const pl = (await api(`/api/projects/${pid}`, null, "GET")).scene_state.placements || [];
  check("가벽 배치(decor:wall)는 안 생긴다", !pl.some((x) => x.sku === "decor:wall"));
  check("평면도에 새 벽이 그려진다", nw && await until(() => page.evaluate((id) => !!document.querySelector(`#plan [data-wall="${id}"]`), nw.wall_id), 15000));
  check("세운 뒤 벽 고치기에서 그 벽이 골라져 있다", await page.evaluate(() => /벽 고치기/.test(document.getElementById("insp")?.textContent || "") && !document.getElementById("wmDraw")));
  if (SHOTS) await page.screenshot({ path: path.join(SHOTS, "wall_draw.png") });
  // 되돌리기
  await page.keyboard.press("Control+z");
  check("되돌리면 새 벽이 없어진다", await until(async () => (await api(`/api/projects/${pid}/room`, null, "GET")).walls.length === room0.walls.length));
  check("화면 오류 없음", errors.length === 0, errors[0] || "");
  await api(`/api/projects/${pid}`, null, "DELETE");
  await browser.close();
  console.log(failed ? `\n${failed}개 실패` : "\n모두 통과");
  process.exit(failed ? 1 : 0);
})();
