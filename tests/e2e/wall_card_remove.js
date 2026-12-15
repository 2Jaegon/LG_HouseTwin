// 3D '벽 고치기' 카드에서 벽 철거: 서버를 켠 뒤 실행
//   STORAGE_DIR=<빈 폴더> SHARE_GATE=0 API_PORT=8033 uv run lgb-api   (다른 창. 집 링크 없이 API로 읽으려고 SHARE_GATE=0)
//   node tests/e2e/wall_card_remove.js [http://localhost:8033] [스크린샷 폴더는 SHOT_DIR]
// 1) 벽 고치기 → 3D에서 벽을 누르면 카드에 '이 벽 철거하기'가 있다
// 2) 누르면 그 벽 하나만 숨겨지고(hidden_walls), 벽 고치기는 켠 채 다음 벽을 고르라고 한다
// 3) Ctrl+Z로 다시 선다
const { chromium } = require("playwright");
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8033";
const ROOT = path.resolve(__dirname, "../..");
const SHOT = process.env.SHOT_DIR || "";
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  await ctx.addInitScript(() => { setInterval(() => { for (const re of [/나중에 할게요/, /건너뛰기/]) { const b = [...document.querySelectorAll("button")].find((x) => re.test(x.textContent) && x.offsetParent); b?.click(); } }, 500); });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 3).join(" ")));
  const api = (url) => page.evaluate(async (u) => (await fetch(u)).json(), url);
  const onCanvas = (p) => page.evaluate(([x, y]) => document.elementFromPoint(x, y)?.tagName === "CANVAS", p);

  const fd = new FormData();
  fd.append("file", new Blob([require("fs").readFileSync(path.join(ROOT, "data/samples/ugscan_2026-11-18.usdz"))]), "home.usdz");
  fd.append("scanned_by", "customer");
  const pid = (await (await fetch(BASE + "/api/projects", { method: "POST", body: fd })).json()).project_id;
  await page.goto(`${BASE}/#/c/${pid}`, { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.getElementById("viewer")?.viewer, null, { timeout: 60000 });
  await page.reload();
  await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 });
  await page.waitForFunction(() => document.querySelectorAll("#lib li").length > 0, null, { timeout: 90000 }); // 집과 목록을 다 받을 때까지
  await page.waitForTimeout(3000);
  const hiddenWalls = async () => (await api(`/api/projects/${pid}`)).scene_state.hidden_walls || [];
  const room = await api(`/api/projects/${pid}/room`);

  await page.click("#wallFixBtn");
  await page.waitForTimeout(800);
  check("벽 고치기를 켜면 벽을 누르라는 카드가 뜬다", await page.locator(".wm .wm-meta", { hasText: "3D에서 고칠 벽을 누르세요" }).count() === 1);

  // 3D에서 벽 가운데(높이 1.2 m)를 차례로 눌러 카드에 철거 버튼이 뜨는 벽을 찾는다
  let picked = false;
  for (const w of room.walls) {
    const mid = [(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2];
    const p = await page.evaluate(([c]) => document.getElementById("viewer").viewer.toScreen(c, 1.2), [mid]);
    if (!p || !(await onCanvas(p))) continue;
    await page.mouse.click(...p);
    await page.waitForTimeout(900);
    if (await page.locator("#wmRemove").count()) { picked = true; break; }
  }
  check("3D에서 벽을 누르면 카드에 '이 벽 철거하기'가 있다", picked);
  if (SHOT) await page.screenshot({ path: path.join(SHOT, "1-card.png") });
  if (!picked) { await browser.close(); console.log(`${failed}개 실패`); process.exit(1); }

  const before = await hiddenWalls();
  await page.click("#wmRemove");
  await page.waitForTimeout(2500);
  const after = await hiddenWalls();
  check("누르면 벽 하나가 숨겨진다", after.length === before.length + 1, JSON.stringify(after));
  check("철거 안내가 뜬다", (await page.evaluate(() => document.getElementById("toast")?.textContent || "")).includes("철거"));
  check("벽 고치기는 켠 채 다음 벽을 고르라고 한다", await page.locator(".wm .wm-meta", { hasText: "3D에서 고칠 벽을 누르세요" }).count() === 1
    && (await page.getAttribute("#wallFixBtn", "aria-pressed")) === "true");
  if (SHOT) await page.screenshot({ path: path.join(SHOT, "2-removed.png") });

  await page.keyboard.press("Control+z");
  await page.waitForTimeout(2500);
  check("Ctrl+Z로 다시 선다", (await hiddenWalls()).length === before.length, JSON.stringify(await hiddenWalls()));

  check("페이지 오류 없음", !errors.length, errors.join(" | "));
  await browser.close();
  console.log(failed ? `${failed}개 실패` : "모두 통과");
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
