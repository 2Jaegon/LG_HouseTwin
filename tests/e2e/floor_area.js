// 바닥 누르기 점검: 영역은 영역·설비 창을 열었을 때만 보인다. 평소 편집기 3D에서 빈 바닥을 눌러도 영역 테두리·이름이 뜨지 않는다 (지예 12-14).
//   벽지·바닥 탭은 원래대로 누른 방을 칠할 방으로 고른다. 집은 바꾸지 않는다.
//   uv run lgb-api            (다른 창)
//   node tests/e2e/floor_area.js [http://localhost:8000] [pid] [스크린샷 폴더]
//   pid는 방이 둘 이상인 집 (도면으로 만든 집 등)
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); } // playwright-core면 CHROME_PATH로 깔린 크롬을 쓴다
const { chromium } = pw;
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const PID = process.argv[3];
const SHOTS = process.argv[4] || "";
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: SHOTS ? 2 : 1 });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  page.setDefaultTimeout(180000); // 느린 PC에서 처음 불러올 때 모듈이 많다
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e)));
  const shot = async (name) => { if (SHOTS) await page.screenshot({ path: path.join(SHOTS, name) }); };

  await page.goto(`${BASE}/#/c/${PID}`, { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.getElementById("plan")?.children.length > 0, null, { timeout: 90000 });
  await page.waitForTimeout(4000);
  await page.evaluate(() => { document.querySelector("section.onb")?.remove(); document.querySelector(".pf")?.remove(); }); // 설문·도면 맞추기 창은 이 점검과 상관없다
  const { rooms } = await page.evaluate(async (u) => (await fetch(u)).json(), `/api/projects/${PID}/rooms`);
  check("방이 둘 이상", rooms.length > 1, rooms.map((r) => r.name).join(", "));
  const room = rooms.find((r) => r.name === "거실") || rooms[0];
  const c = room.polygon.reduce((a, p) => [a[0] + p[0] / room.polygon.length, a[1] + p[1] / room.polygon.length], [0, 0]);
  const marked = () => page.evaluate(() => window.__lgbRoomMarked()); // 3D 바닥에 영역·방 테두리가 떠 있나
  const clickFloor = async () => { const xy = await page.evaluate((c) => window.__lgbToScreen(c, 0), c); await page.mouse.click(xy[0], xy[1]); await page.waitForTimeout(700); };

  for (const tab of ["lg", "furniture"]) {
    await page.click(`#libTabs [data-tab="${tab}"]`);
    await page.waitForTimeout(500);
    await clickFloor();
    check(`${tab} 탭: 바닥을 눌러도 영역이 뜨지 않는다`, !(await marked()));
    if (tab === "lg") await shot("floor-area.png");
  }
  check("평면도(미니맵)에도 영역이 안 보인다", (await page.locator("#plan polygon.zone").count()) === 0);
  await page.click("#pinBtn");
  await page.waitForTimeout(1500);
  check("영역·설비 창을 열면 평면도에 영역이 보인다", (await page.locator("#plan polygon.zone").count()) > 0);
  await page.click("#pinBtn");
  await page.waitForTimeout(800);
  await page.click('#libTabs [data-tab="finish"]');
  await page.waitForTimeout(500);
  await clickFloor();
  check("벽지·바닥 탭은 원래대로 칠할 방을 고른다", (await page.locator("#decorLib .room-pick .chip.on").textContent()).trim() === room.name);
  check("페이지 오류 없음", errors.length === 0, errors[0]);
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
