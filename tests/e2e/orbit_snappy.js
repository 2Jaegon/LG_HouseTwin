// 3D 화면 돌리기 반응: 마우스를 끈 만큼만 돌고, 손을 떼면 바로 선다 (관성으로 더 돌지 않는다). 서버를 켠 뒤 실행:
//   uv run lgb-api            (다른 창)
//   node tests/e2e/orbit_snappy.js [http://localhost:8000]
// playwright가 없으면 playwright-core + CHROME_PATH(설치된 크롬)로 돈다.
let pw;
try { pw = require("playwright"); } catch { pw = require("playwright-core"); }

const BASE = process.argv[2] || "http://localhost:8000";
const SETTLE_MS = 60; // 손을 뗀 뒤 이만큼 안에 서야 한다 (한두 장면)

(async () => {
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  page.setDefaultTimeout(30000);
  await page.goto(`${BASE}/#/new`, { waitUntil: "domcontentloaded" });
  await page.click("[data-sample='0']");
  await page.waitForFunction(() => location.hash.startsWith("#/c/"));
  await page.waitForSelector("#lib .prod");
  await page.waitForTimeout(3000);
  if (await page.locator("#onbSkip").count()) { await page.click("#onbSkip"); await page.waitForTimeout(800); }

  // 매 장면 카메라 방위각을 적어 둔다
  await page.evaluate(() => {
    const v = document.getElementById("viewer").viewer;
    const az = () => { const c = v.camera(); return Math.atan2(c.pos[0] - c.target[0], c.pos[2] - c.target[2]); };
    window.__az = [];
    const f = () => { window.__az.push([performance.now(), az()]); requestAnimationFrame(f); };
    requestAnimationFrame(f);
  });
  // 3D 화면 중 다른 것에 가리지 않은 자리
  const [x, y] = await page.evaluate(() => {
    const c = [...document.querySelectorAll("#viewer canvas")].sort((a, b) => b.width * b.height - a.width * a.height)[0], r = c.getBoundingClientRect();
    for (let y = r.top + r.height * 0.3; y < r.bottom - 40; y += 20) for (let x = r.left + 40; x < r.left + r.width * 0.5; x += 20) if (document.elementFromPoint(x, y) === c) return [x, y];
    return [0, 0];
  });
  if (!x) throw new Error("3D 화면에 누를 자리가 없다");
  await page.mouse.move(x, y);
  await page.mouse.down();
  for (let i = 1; i <= 20; i++) { await page.mouse.move(x + i * 8, y); await page.waitForTimeout(16); }
  const up = await page.evaluate(() => performance.now());
  await page.mouse.up();
  await page.waitForTimeout(1200);
  const r = await page.evaluate((up) => {
    const s = window.__az, end = s[s.length - 1][1];
    let last = up;
    for (const [t, a] of s) if (t > up && Math.abs(a - end) > 1e-4) last = t;
    const before = s.filter((p) => p[0] <= up).pop()[1];
    return { settleMs: Math.round(last - up), afterDeg: +(((end - before) * 180) / Math.PI).toFixed(2), turnedDeg: +(((end - s[0][1]) * 180) / Math.PI).toFixed(1) };
  }, up);
  await browser.close();
  console.log(JSON.stringify(r));
  const ok = Math.abs(r.turnedDeg) > 1 && r.settleMs <= SETTLE_MS && Math.abs(r.afterDeg) < 0.5;
  console.log(`${ok ? "PASS" : "FAIL"}  끈 만큼 돌고(${r.turnedDeg}°), 손을 떼면 바로 선다 (뗀 뒤 ${r.settleMs}ms 동안 ${r.afterDeg}° 더 돎)`);
  process.exit(ok ? 0 : 1);
})().catch((e) => { console.error(e); process.exit(1); });
