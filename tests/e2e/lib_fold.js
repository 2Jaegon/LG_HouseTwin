// 편집기 왼쪽 제품 패널 접기 점검. 접으면 3D가 화면 가득 넓어지고, 펴면 원래대로 돌아와야 한다.
// (리디자인 뒤 접으면 빈 머리 줄이 화면을 차지해 3D가 아래 한 뼘으로 밀려 내려가던 것)
//   uv run lgb-api            (다른 창)
//   node tests/e2e/lib_fold.js [http://localhost:8000] [p_004]
const { chromium } = require("playwright");

const BASE = process.argv[2] || "http://localhost:8000";
const PID = process.argv[3] || "p_004";
let failed = 0;
const check = (name, ok, info = "") => {
  if (!ok) failed++;
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`);
};

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  for (const vp of [{ width: 1440, height: 900 }, { width: 1280, height: 720 }]) {
    const ctx = await browser.newContext({ viewport: vp });
    await ctx.addInitScript(() => { try { localStorage.clear(); localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
    const page = await ctx.newPage();
    await page.goto(`${BASE}/#/c/${PID}`, { waitUntil: "domcontentloaded" });
    await page.waitForSelector("#lib .prod");
    await page.waitForTimeout(2000);
    await page.evaluate(() => document.querySelectorAll(".onb").forEach((e) => e.remove()));
    const box = (sel) => page.evaluate((s) => { const b = document.querySelector(s)?.getBoundingClientRect(); return b && { x: b.x, y: b.y, w: b.width, h: b.height }; }, sel);
    const tag = `${vp.width}×${vp.height}`;
    if (!(await page.isVisible("#libFold"))) { check(`${tag}: 접기 버튼 보임`, false); await ctx.close(); continue; }
    const before = await box(".stage");
    await page.click("#libFold");
    await page.waitForTimeout(600);
    const stage = await box(".stage"), canvas = await box(".stage canvas"), studio = await box(".studio");
    check(`${tag}: 접으면 3D가 왼쪽 끝까지`, stage.x <= 1 && stage.w >= studio.w - 2, `x ${stage.x}, 폭 ${stage.w}/${studio.w}`);
    check(`${tag}: 접어도 3D 높이 그대로`, Math.abs(stage.y - before.y) <= 1 && Math.abs(stage.h - before.h) <= 1, `y ${before.y}→${stage.y}, 높이 ${before.h}→${stage.h}`);
    check(`${tag}: 3D 그림판도 넓어짐`, canvas.w >= stage.w - 4 && canvas.h >= before.h * 0.8, `${canvas.w}×${canvas.h}`);
    const btn = await box("#libFold");
    check(`${tag}: 펼치기 버튼이 3D 왼쪽 가운데`, btn.x <= 2 && btn.y > stage.y && btn.y + btn.h < stage.y + stage.h, `x ${btn.x}, y ${btn.y}`);
    await page.click("#libFold");
    await page.waitForTimeout(600);
    const back = await box(".stage");
    check(`${tag}: 펴면 원래대로`, Math.abs(back.x - before.x) <= 1 && Math.abs(back.w - before.w) <= 1 && Math.abs(back.h - before.h) <= 1, `x ${back.x}, 폭 ${back.w}`);
    await ctx.close();
  }
  await browser.close();
  console.log(failed ? `${failed} FAIL` : "ALL PASS");
  process.exit(failed ? 1 : 0);
})();
