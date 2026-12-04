// 시작 페이지 → '거실과 주방이 이어진 집' 예시 → 주방 전체 배치안 → 미리보기 → 적용까지 실제 흐름 점검.
// 내부 상태를 미리 넣지 않고 사용자가 누르는 순서 그대로 간다. 서버를 켠 뒤 실행:
//   uv run lgb-api            (다른 창, 복사본 STORAGE_DIR 권장)
//   node tests/e2e/kitchen_sample.js <주소> [스크린샷 폴더]
const { chromium } = require("playwright");
const path = require("path");
const fs = require("fs");

const [BASE = "http://localhost:8000", SHOTS = ""] = process.argv.slice(2);
const SKUS = ["G646MEE021", "DUB61TBE", "BEI3HRBLE"]; // 냉장고 · 식기세척기 · 인덕션
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: SHOTS ? 2 : 1 });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내 건너뛰기 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 3).join(" ")));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  const wait = (ms) => page.waitForTimeout(ms);
  const get = (u) => page.evaluate(async (u) => (await fetch(u)).json(), u);
  const shot = async (name) => { if (SHOTS) { fs.mkdirSync(SHOTS, { recursive: true }); await page.screenshot({ path: path.join(SHOTS, name) }); } };

  // 1. 시작 페이지에서 예시 집
  await page.goto(`${BASE}/#/new`);
  await page.waitForSelector("[data-sample]", { timeout: 60000 });
  await page.$$eval("[data-sample]", (bs) => bs.find((b) => b.textContent.includes("거실과 주방이 이어진 집")).click());
  await page.waitForFunction(() => /#\/c\/p_/.test(location.hash), null, { timeout: 120000 });
  const hash = await page.evaluate(() => location.hash);
  const pid = hash.match(/p_\d+/)[0];
  check("예시 집 주소에 실제 링크 토큰", /[?&]t=[^&]+/.test(hash) && !/t=undefined/.test(hash), hash);
  // 로그인 없이 시작 페이지에서 같은 예시 집을 다시 열어도 이 기기에 적어 둔 링크 토큰으로 연다 (예전: t=undefined)
  await page.goto(`${BASE}/#/new`); await page.reload();
  await page.waitForSelector("[data-sample]", { timeout: 60000 });
  await page.$$eval("[data-sample]", (bs) => bs.find((b) => b.textContent.includes("거실과 주방이 이어진 집")).click());
  await page.waitForFunction(() => /#\/c\/p_/.test(location.hash), null, { timeout: 120000 });
  const again = await page.evaluate(() => location.hash);
  check("같은 예시 집을 다시 열어도 같은 집, 같은 토큰", again === hash, again);
  await page.reload();
  await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 });
  await wait(3500);
  const later = await page.$$("text=나중에 할게요");
  if (later.length) { await later[0].click(); await wait(500); }

  // 2. 맞춤가구 → 가전 고르기 → 주방 전체 → 주방 벽
  await page.$eval('#libTabs [data-tab="kitchen"]', (b) => b.click());
  await page.waitForSelector("[data-run-new]", { timeout: 60000 });
  for (let i = 0; i < 5 && !(await page.$(".pfl")); i++) { await page.$eval("[data-run-new]", (b) => b.click()).catch(() => {}); await wait(1000); }
  for (const s of SKUS) {
    const cat = s.startsWith("DU") ? "dishwasher" : s.startsWith("BE") ? "cooktop" : "refrigerator";
    await page.$eval(`[data-pf-cat="${cat}"]`, (b) => b.click()); await wait(150);
    await page.fill("#pfQ", s); await wait(200);
    await page.$eval(`[data-pf-add="${s}"]`, (b) => b.click()); await wait(200);
  }
  await page.fill("#pfQ", ""); await wait(150);
  await page.$eval('[data-pf-scope="kitchen"]', (b) => b.click()); await wait(300);
  const room = await get(`/api/projects/${pid}/room`);
  const kw = room.walls.find((w) => Math.abs(w.start[1]) < 0.05 && Math.abs(w.end[1]) < 0.05); // 주방 벽 (z = 0)
  await page.evaluate((w) => window.__lgbRunPick?.(w), kw.wall_id); await wait(500);
  await page.$eval("[data-pf-run]", (b) => b.click());
  await page.waitForFunction(() => { const b = document.querySelector("[data-pf-run]"); return b && !b.disabled && (document.querySelector(".pfl-count") || document.querySelector(".pfl-err")); }, null, { timeout: 120000 });
  await wait(300);
  const cards = await page.$$eval(".pfl-cards .pfl-card", (els) => els.map((e) => e.innerText.replace(/\n/g, " | ")));
  console.log("cards:", JSON.stringify(cards, null, 1));
  check("주방 전체 배치안이 1개 이상", cards.length >= 1, `${cards.length}개`);

  // 3. 첫 카드 미리보기 → 장면에 있는 것
  await page.$eval(".pfl-cards .pfl-card", (c) => c.click());
  await page.waitForSelector("[data-pf-apply]", { timeout: 60000 }); await wait(3000);
  const items = await page.evaluate(() => window.__lgbScene().map((x) => ({ sku: x.sku, kind: x.cab?.kind, at: x.center_xz?.map((v) => +v.toFixed(3)), base: x.base_m, preview: !!x.preview })));
  fs.writeFileSync(path.join(SHOTS || ".", "preview_items.json"), JSON.stringify(items, null, 1));
  const skus = new Set(items.map((i) => i.sku).filter(Boolean));
  for (const s of SKUS) check(`미리보기 장면에 ${s}`, skus.has(s));
  await page.evaluate((c) => document.getElementById("viewer").viewer.lookAt?.(c), [(kw.start[0] + kw.end[0]) / 2, 0.6]); await wait(1500);
  await shot("k1_preview.png");

  // 4. 적용 → 저장된 설계
  await page.$eval("[data-pf-apply]", (b) => b.click());
  await page.waitForFunction(() => !document.querySelector(".pfl") && document.querySelector("#reOk"), null, { timeout: 90000 }).catch(() => {});
  await wait(3000);
  const proj = await get(`/api/projects/${pid}`);
  fs.writeFileSync(path.join(SHOTS || ".", "applied_scene.json"), JSON.stringify(proj.scene_state, null, 1));
  const placed = new Set((proj.scene_state.placements || []).map((p) => p.sku).filter(Boolean));
  for (const s of SKUS) check(`적용 뒤 저장된 배치에 ${s}`, placed.has(s));
  await shot("k2_applied.png");
  check("페이지 오류 없음", errors.length === 0, errors.slice(0, 3).join(" || "));
  console.log("pid", pid);
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
