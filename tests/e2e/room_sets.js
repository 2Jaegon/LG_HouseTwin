// 방마다 벽면 맞춤가구 세트 점검 (docs/specs/wall-run.md '방 세트'):
// 1. 침실 영역 벽을 누르면 붙박이장 세트가 저장 안 한 채로 놓이고 오른쪽에 '세트' 칩이 뜬다
// 2. 칩으로 드레스룸으로 바꾸고, '빈 벽'으로 비우고, 다시 붙박이장으로
// 3. 저장하면 장이 생기고 세트에 장 정면 쪽(inward_xz)이 남는다
// 4. 현관 벽은 신발장, 세탁실 벽은 워시타워 칸 + 수납장
//   uv run lgb-api            (다른 창)
//   node tests/e2e/room_sets.js [http://localhost:8000] [스크린샷 폴더]
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); } // playwright-core면 CHROME_PATH로 깔린 크롬을 쓴다
const { chromium } = pw;
const path = require("path");
const math = Math;

const BASE = process.argv[2] || "http://localhost:8000";
const SHOTS = process.argv[3] || "";
const ROOT = path.resolve(__dirname, "../..");
let failed = 0;
const check = (name, ok, info = "") => {
  if (!ok) failed += 1;
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`);
};

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: SHOTS ? 2 : 1 });
  await ctx.addInitScript(() => {
    try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ }
    new MutationObserver(() => document.querySelectorAll(".onb").forEach((e) => e.remove())).observe(document, { childList: true, subtree: true }); // 우리 집 설문은 이 점검과 상관없다
  });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 3).join(" ")));
  page.on("console", (m) => { if (m.type() === "error" && !/422|400/.test(m.text())) errors.push(m.text()); });
  const wait = (ms) => page.waitForTimeout(ms);
  const api = (url, body, method = "POST") => page.evaluate(async ([u, b, m]) => {
    const r = await fetch(u, { method: m, headers: { "Content-Type": "application/json" }, body: b ? JSON.stringify(b) : undefined });
    return r.json();
  }, [url, body, method]);
  const shot = async (name) => { if (SHOTS) await page.screenshot({ path: path.join(SHOTS, name) }); };
  let ver = "";
  const mark = async () => { ver = await page.evaluate(() => document.getElementById("runEd")?.dataset.ver || ""); };
  const fresh = () => page.waitForFunction((v) => { const e = document.getElementById("runEd"); return e && e.dataset.ver && e.dataset.ver !== v; }, ver, { timeout: 45000 }).catch(() => {});
  const mods = () => page.evaluate(() => [...document.querySelectorAll(".el-mod")].map((g) => g.getAttribute("aria-label") || ""));
  const chips = () => page.evaluate(() => [...document.querySelectorAll(".re-set [data-set]")].map((b) => ({ id: b.dataset.set, on: b.getAttribute("aria-pressed") === "true" })));

  // 새 집: 스캔 하나를 올리고 영역 셋(침실·현관·세탁실)을 벽 안쪽에 붙여 만든다
  const fs = require("fs");
  const fd = new FormData();
  fd.append("file", new Blob([fs.readFileSync(path.join(ROOT, "data/samples/ugscan_2026-11-18.usdz"))]), "home.usdz");
  fd.append("scanned_by", "customer");
  const made = await (await fetch(BASE + "/api/projects", { method: "POST", body: fd })).json();
  const pid = made.project_id;
  await page.goto(`${BASE}/#/c/${pid}`, { waitUntil: "domcontentloaded" });
  await api(`/api/projects/${pid}/objects/hidden`, { hidden: true }, "PUT");
  const room = await api(`/api/projects/${pid}/room`, null, "GET");
  const len = (w) => math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]);
  const pts = room.walls.flatMap((w) => [w.start, w.end]);
  const cx = pts.reduce((a, p) => a + p[0], 0) / pts.length, cz = pts.reduce((a, p) => a + p[1], 0) / pts.length;
  const byLen = [...room.walls].sort((a, b) => len(b) - len(a));
  const zone = async (w, purpose, name) => {
    const [x0, z0] = w.start, [x1, z1] = w.end, L = len(w);
    let nx = -(z1 - z0) / L, nz = (x1 - x0) / L;
    if ((cx - x0) * nx + (cz - z0) * nz < 0) { nx = -nx; nz = -nz; }
    const poly = [[x0 + nx * 0.05, z0 + nz * 0.05], [x1 + nx * 0.05, z1 + nz * 0.05], [x1 + nx * 1.4, z1 + nz * 1.4], [x0 + nx * 1.4, z0 + nz * 1.4]];
    await api(`/api/projects/${pid}/zones`, { purpose, polygon_m: poly, name });
  };
  const [bed, ent] = [byLen[0], byLen[2]];
  const util = byLen.find((w) => w !== bed && w !== ent && len(w) > 1.6 && !room.openings.some((o) => o.wall_id === w.wall_id)) || byLen[4]; // 창·문 없는 벽
  await zone(bed, "bedroom", "안방"); await zone(ent, "entrance", "현관"); await zone(util, "utility", "세탁실");
  // 맞춤가구 설계는 쓸 가전을 먼저 정해야 열린다 (세탁실 워시타워)
  await api(`/api/projects/${pid}/home/profile`, { planned: [{ category: "wash_tower", sku: "WL21WDU" }] }, "PUT");
  await page.reload();
  await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 });
  await wait(4000);

  const openEditor = async () => {
    await page.$eval('#libTabs [data-tab="furniture"]', (b) => b.click()); await wait(400);
    for (let i = 0; i < 10; i++) {
      await page.$eval("[data-run-new]", (b) => b.click()).catch(() => {});
      await wait(800);
      await page.$eval("[data-pf-manual]", (b) => b.click()).catch(() => {});
      if (await page.waitForSelector(".run-ed.compact .re-step", { timeout: 3000 }).catch(() => null)) return;
      await page.$eval('#libTabs [data-tab="furniture"]', (b) => b.click()).catch(() => {});
    }
    await shot("0-editor-not-open.png");
  };
  const clickWall = async (wid) => {
    await page.waitForSelector(".run-ed.compact .re-step", { timeout: 15000 });
    await wait(600);
    const at = await page.evaluate((id) => window.__lgbWallSpot?.(id), wid);
    await mark();
    if (at) { await page.mouse.move(at[0], at[1]); await wait(150); await page.mouse.click(at[0], at[1]); }
    else await page.evaluate((id) => window.__lgbRunPick(id), wid); // 지금 카메라에서 안 보이는 벽은 같은 경로로 고른다
    await page.waitForSelector("#elSvg", { timeout: 60000 }).catch(() => {}); await fresh(); await wait(1200);
  };
  const pickSet = async (id) => { await mark(); await page.$eval(`.re-set [data-set="${id}"]`, (b) => b.click()); await fresh(); await wait(800); };

  // ---- 1. 침실 벽 → 붙박이장 ----
  await openEditor();
  await clickWall(bed.wall_id);
  let m = await mods(), c = await chips();
  check("침실 벽을 누르면 붙박이장 세트가 놓인다", m.length > 0 && c.find((x) => x.id === "wardrobe")?.on, `${m.length}개 · ${m.join(",")}`);
  check("세트 칩: 붙박이장·스타일러·드레스룸·빈 벽", ["wardrobe", "wardrobe_styler", "dressroom", ""].every((id) => c.some((x) => x.id === id)), c.map((x) => x.id).join(","));
  check("저장 전이라 '저장 안 됨'이고 아무것도 저장되지 않았다", (await page.$eval(".re-head h2", (e) => e.textContent)).includes("저장 안 됨")
    && !(await api(`/api/projects/${pid}`, null, "GET")).scene_state.placements.some((x) => x.cab));
  await shot("1-bedroom-wardrobe.png");

  // ---- 2. 드레스룸 → 빈 벽 → 붙박이장 ----
  await pickSet("dressroom");
  m = await mods();
  check("드레스룸으로 바꾸면 행거·선반 장", m.length > 0 && (await chips()).find((x) => x.id === "dressroom")?.on, m.join(","));
  await shot("2-bedroom-dressroom.png");
  await pickSet("");
  check("'빈 벽'을 누르면 장이 없다", (await mods()).length === 0);
  await pickSet("wardrobe");

  // ---- 3. 저장 ----
  await mark(); await page.$eval("#reOk", (b) => b.click()); await fresh(); await wait(2500);
  const st = (await api(`/api/projects/${pid}`, null, "GET")).scene_state;
  const run = (st.cab_runs || []).find((r) => r.wall_id === bed.wall_id);
  check("저장하면 장이 생기고 세트에 장 정면 쪽이 남는다", !!run && run.room === "bedroom" && run.inward_xz?.length === 2 && st.placements.filter((x) => x.cab).length > 0,
    run ? `${run.rows.base.length}개 · ${run.inward_xz}` : "세트 없음");
  check("저장한 벽에는 세트 칩이 사라진다", (await chips()).length === 0);
  await shot("3-bedroom-saved.png");

  // ---- 4. 현관·세탁실 ----
  await page.$eval("#reWall", (b) => b.click()); await wait(800);
  await clickWall(ent.wall_id);
  c = await chips();
  check("현관 벽은 신발장 세트", c.find((x) => x.id === "shoes")?.on && (await mods()).length > 0, (await mods()).join(","));
  await shot("4-entrance-shoes.png");
  await page.$eval("#reWall", (b) => b.click()); await wait(1500);
  check("세트 제안만 보고 다른 벽으로 가면 저장하지 않는다", !((await api(`/api/projects/${pid}`, null, "GET")).scene_state.cab_runs || []).some((r) => r.wall_id === ent.wall_id));
  await clickWall(util.wall_id);
  c = await chips(); m = await mods();
  check("세탁실 벽은 워시타워 칸 + 수납장", c.find((x) => x.id === "laundry")?.on && m.length > 0, m.join(","));
  await shot("5-utility-laundry.png");
  check("세탁실 세트는 바로 저장할 수 있다 (문이 안 열리는 장은 제안에서 빠짐)", !(await page.$eval("#reOk", (b) => b.disabled)), await page.$eval(".re-set", (e) => e.textContent).catch(() => ""));
  await page.$eval("#reAddBtn", (b) => b.click()); await wait(600);
  const tabs = await page.$$eval(".re-palroom button", (bs) => bs.map((b) => ({ t: b.textContent, on: b.classList.contains("on"), top: Math.round(b.getBoundingClientRect().top) })));
  check("가구 추가 방 탭 5개가 한 줄, 세탁실이 골라져 있다", tabs.length === 5 && new Set(tabs.map((x) => x.top)).size === 1 && tabs.find((x) => x.on)?.t === "세탁실", tabs.map((x) => x.t).join(","));
  await page.setViewportSize({ width: 1024, height: 800 }); await wait(1200);
  const tabs2 = await page.$$eval(".re-palroom button", (bs) => bs.map((b) => Math.round(b.getBoundingClientRect().top)));
  check("좁은 화면에서도 방 탭이 한 줄", new Set(tabs2).size === 1, String(tabs2));
  await shot("6-palette-narrow.png");

  check("페이지 오류 없음", errors.length === 0, errors.slice(0, 3).join(" | "));
  await browser.close();
  console.log(failed ? `${failed} FAIL` : "ALL PASS");
  process.exit(failed ? 1 : 0);
})();
