// 배치 미리보기에서 제품을 벽에서 떼어 방 가운데에 놓고 '벽에 붙이기'를 누르면 경고 없이 가장 가까운 벽에 붙어야 한다.
// 예전에는 화면이 20 cm 안의 벽만 찾아서 "가까운 벽으로 옮긴 뒤 누르라"는 경고만 떴다.
// 쓰기: node tests/e2e/align_draft.js <주소> <pid?t=토큰> [검색어]   (lgb-api를 켠 뒤. Playwright 또는 playwright-core + CHROME_PATH)
let pw;
try { pw = require("playwright"); } catch { pw = require("playwright-core"); }

const base = process.argv[2] || "http://localhost:8000";
const house = process.argv[3], query = process.argv[4] || "냉장고";
if (!house) { console.error("집 주소(pid?t=토큰)를 넣어 주세요"); process.exit(2); }

(async () => {
  const browser = await pw.chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch {} });
  const toasts = [];
  await page.exposeFunction("__seenToast", (t) => toasts.push(t));
  await page.addInitScript(() => new MutationObserver(() => {
    for (const el of document.querySelectorAll(".toast, #toast")) if (el.textContent.trim()) window.__seenToast(el.textContent.trim());
  }).observe(document, { subtree: true, childList: true, characterData: true }));
  await page.goto(`${base}/#/c/${house}`);
  await page.waitForSelector(".lib .prod", { timeout: 30000 });
  await page.waitForTimeout(1500);
  for (const b of await page.$$("button:has-text('나중에')")) await b.click().catch(() => {});
  await page.fill("#q", query);
  await page.waitForTimeout(1500);
  // PC의 목록 '배치하기'는 제품을 손에 든다(마우스 따라오기). 이 점검은 배치 미리보기의 '벽에 붙이기'라 미리보기를 바로 연다
  await page.evaluate(() => window.__lgbOpenPreview(document.querySelector(".lib .prod .place-btn").dataset.place));
  await page.waitForSelector("#draftAlign", { timeout: 15000 });
  await page.waitForTimeout(3000);
  const st = () => page.evaluate(() => window.__lgbCatalogPreview().state);
  const s0 = await st();
  const room = await page.evaluate(async (pid) => (await (await fetch(`${window.LGB_API || ""}/api/projects/${pid}/files/room.json`)).json()), house.split("?")[0]);
  const gap = (xz) => Math.min(...room.walls.map((w) => {
    const [ax, ay] = w.start, [bx, by] = w.end, L2 = (bx - ax) ** 2 + (by - ay) ** 2;
    const t = Math.max(0, Math.min(1, ((xz[0] - ax) * (bx - ax) + (xz[1] - ay) * (by - ay)) / L2));
    return Math.hypot(xz[0] - ax - t * (bx - ax), xz[1] - ay - t * (by - ay));
  }));
  // 방 가운데로 끌어 놓는다 (장 줄에 끼운 자리는 조금 끌면 줄을 따라 미끄러지기만 해서 한 번에 멀리 끈다)
  const xs = room.walls.flatMap((w) => [w.start[0], w.end[0]]), zs = room.walls.flatMap((w) => [w.start[1], w.end[1]]);
  const to = [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...zs) + Math.max(...zs)) / 2];
  const c = s0.pose.center_xz;
  const scr = (p) => page.evaluate((p) => window.__lgbToScreen(p, 0.05), p);
  const [x0, y0] = await scr(c), [x1, y1] = await scr(to);
  await page.mouse.move(x0, y0); await page.mouse.down(); await page.mouse.move(x1, y1, { steps: 20 }); await page.mouse.up();
  await page.waitForTimeout(1200);
  const moved = (await st()).pose.center_xz;
  toasts.length = 0;
  await page.click("#draftAlign");
  await page.waitForTimeout(2500);
  const after = (await st()).pose.center_xz;
  const res = { c, moved, after, sku: s0.sku, gap_before: +gap(moved).toFixed(3), gap_after: +gap(after).toFixed(3), start_gap: +gap(c).toFixed(3), toasts };
  console.log(JSON.stringify(res));
  const ok = res.gap_before > 0.8 && res.gap_after < 0.6 && !toasts.some((t) => /옮긴 뒤|못 찾았/.test(t));
  console.log(ok ? "통과: 떼어 놓은 제품이 벽에 붙었다" : "실패");
  await page.click("#draftCancel").catch(() => {});
  await browser.close();
  process.exit(ok ? 0 : 1);
})().catch((e) => { console.error(e); process.exit(1); });
