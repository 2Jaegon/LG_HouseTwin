// v2 화면설계서 화면 캡처. 기준 코드를 로컬에 띄운 뒤 돌린다 (샘플 집만 쓴다).
//
//   NODE_PATH=<전역 node_modules> node docs/산출물/v2/그림/src/shots_02.js [주소] [--only=new,make,...]
//
// 주소 기본 http://localhost:8031. 그림은 한 단계 위 폴더에 02_SCR_*.png로 남는다 (1440×900, 2배 선명도).
// 번호 배지는 화면 위에 잠깐 얹어 찍고 지운다. 앱 코드는 건드리지 않는다.
// 서버에 AI 키·할인 연동·관리자 계정이 없어도 돌게, 아래 두 화면만 서버 응답을 대신 넣어 찍는다.
//   - 벽 확인(SCR_MAKE_01): 샘플 집 벽 + 가상 도면(figs_02.py가 그린 02_가상도면.png)
//   - 기사 관리(SCR_ADMIN_01): 가짜 기사 3명 (홍길동 등)
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const args = process.argv.slice(2);
const BASE = (args.find((a) => /^https?:/.test(a)) || process.env.LGB_BASE || "http://localhost:8031").replace(/\/$/, "");
const ONLY = (args.find((a) => a.startsWith("--only=")) || "").slice(7).split(",").filter(Boolean);
const OUT = path.resolve(__dirname, "..");
const ROOT = path.resolve(__dirname, "../../../../..");
const SCAN = path.join(ROOT, "data", "samples", "apt_living_kitchen.usdz");
const PLAN_PNG = path.join(__dirname, "02_가상도면.png");
const PLAN_K = 100, PLAN_PAD = 80; // figs_02.py의 값과 같다
const FRIDGE = "G646GBB031"; // 편집기·상세·실측 화면에 쓰는 냉장고
const KITCHEN = ["G646MEE021", "DUB61TBE", "BEI3HRBLE"]; // 맞춤 설계에 넣는 냉장고·식기세척기·인덕션

const want = (k) => !ONLY.length || ONLY.includes(k);
const log = (...a) => console.log(...a);

async function newPage(browser, viewport = { width: 1440, height: 900 }) {
  const ctx = await browser.newContext({ viewport, deviceScaleFactor: 2, serviceWorkers: "block", locale: "ko-KR" });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내 창 끄기 */ } });
  const page = await ctx.newPage();
  page.on("pageerror", (e) => log("  page error:", String(e).slice(0, 160)));
  return page;
}
const wait = (page, ms) => page.waitForTimeout(ms);

// 번호 배지: [번호, 선택자 또는 [x, y], {at: 붙일 모서리, dx, dy}]
async function shot(page, name, marks = [], opts = {}) {
  await page.evaluate(() => { const h = document.querySelector("#botHint"); if (h && !h.hidden) h.querySelector("[data-pass]")?.click(); }); // 하우니 제안 말풍선은 닫고 찍는다
  await page.waitForTimeout(250);
  const missing = await page.evaluate((marks) => {
    document.querySelectorAll(".shot-badge").forEach((e) => e.remove());
    const miss = [];
    for (const [n, target, o = {}] of marks) {
      let x, y, host = document.body;
      if (Array.isArray(target)) [x, y] = target;
      else {
        const el = [...document.querySelectorAll(target)].find((e) => { const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1; });
        if (!el) { miss.push(`${n}:${target}`); continue; }
        const r = el.getBoundingClientRect();
        const [ax, ay] = { tl: [0, 0], t: [0.5, 0], tr: [1, 0], l: [0, 0.5], c: [0.5, 0.5], r: [1, 0.5], bl: [0, 1], b: [0.5, 1], br: [1, 1] }[o.at || "tl"];
        x = r.left + r.width * ax + (o.dx || 0); y = r.top + r.height * ay + (o.dy || 0);
        host = el.closest("dialog[open]") || document.body;
      }
      const b = document.createElement("span");
      b.className = "shot-badge"; b.textContent = n;
      const px = Math.max(3, Math.min(innerWidth - 29, x - 13)), py = Math.max(3, Math.min(innerHeight - 29, y - 13));
      b.style.cssText = `position:fixed;left:${px}px;top:${py}px;width:26px;height:26px;border-radius:50%;background:#1746c9;color:#fff;` +
        `font:700 14px/26px "Malgun Gothic",sans-serif;text-align:center;z-index:2147483647;box-shadow:0 0 0 2px #fff,0 2px 6px rgba(0,0,0,.4);pointer-events:none`;
      host.appendChild(b);
    }
    return miss;
  }, marks);
  if (missing.length) log(`  ${name}: 배지 자리를 못 찾음 ${missing.join(", ")}`);
  await page.screenshot({ path: path.join(OUT, `${name}.png`), ...opts });
  await page.evaluate(() => document.querySelectorAll(".shot-badge").forEach((e) => e.remove()));
  log("  찍음", `${name}.png`);
}

// 3D 화면의 집 좌표 → 화면 좌표
const toScreen = (page, pt, h = 0) => page.evaluate(([t, y]) => document.getElementById("viewer").viewer.toScreen(t, y), [pt, h]);
// 영역·설비 판의 집 좌표 → 화면 좌표
const hpXY = (page, x, y) => page.evaluate(([x, y]) => {
  const svg = document.querySelector("#hpPlan"), pt = svg.createSVGPoint(); pt.x = x; pt.y = y;
  const s = pt.matrixTransform(svg.getScreenCTM()); return [s.x, s.y];
}, [x, y]);
const hpClick = async (page, x, y) => { const [sx, sy] = await hpXY(page, x, y); await page.mouse.click(sx, sy); await wait(page, 350); };
const pidOf = (page) => page.evaluate(() => (location.hash.match(/#\/c\/([^?]+)/) || [])[1]);
const tokenOf = (page) => page.evaluate(() => new URLSearchParams(location.hash.split("?")[1] || "").get("t"));
const project = (page) => page.evaluate(async () => { const pid = (location.hash.match(/#\/c\/([^?]+)/) || [])[1]; return (await fetch(`/api/projects/${pid}`)).json(); });
async function editorReady(page) {
  await page.waitForSelector("#lib .prod", { timeout: 120000 });
  await wait(page, 2000);
  await page.waitForSelector(".onb", { timeout: 5000 }).then(() => page.click("#onbSkip")).catch(() => {}); // 설문이 뜨면 나중에 하기
  await wait(page, 600);
}

// 고른 제품 풀기 (앱이 e2e용으로 열어 둔 window.__lgbSelect를 쓴다)
async function deselect(page) {
  await page.evaluate(() => window.__lgbSelect(null));
  await page.mouse.move(720, 30); await wait(page, 600);
}

// 영역(주방·거실)과 설비(콘센트·급수·배수) 찍기. 영역·설비 판이 열려 있어야 한다
async function drawHome(page) {
  await page.click('[data-hpzoom="1.25"]'); await wait(page, 500); // 작게 보기: 모서리가 다른 버튼에 가리지 않게
  await page.click('[data-tab="zone"]');
  for (const [purpose, q] of [["kitchen", [[0, 0], [3.9, 0], [3.9, 2.0], [0, 2.0]]], ["living", [[3.9, 0], [7.8, 0], [7.8, 4.6], [3.9, 4.6]]]]) {
    await page.click(`[data-purpose="${purpose}"]`);
    for (const p of q) await hpClick(page, ...p);
    await hpClick(page, ...q[0]); await wait(page, 700);
  }
  await page.click('[data-tool="select"]'); await wait(page, 200); // 이름을 우리말로
  for (const [x, y, name] of [[1.0, 1.5, "주방"], [6.5, 2.0, "거실"]]) {
    await hpClick(page, x, y);
    await page.fill("#hpZName", name).then(() => page.keyboard.press("Enter")).catch(() => log("  영역 이름 칸 없음", name));
    await wait(page, 700);
  }
  for (const [tab, x] of [["power", 3.2], ["water", 1.3], ["drain", 1.6]]) { await page.click(`[data-tab="${tab}"]`); await wait(page, 250); await hpClick(page, x, 0.05); await wait(page, 500); }
  await page.click('[data-tab="zone"]'); await wait(page, 400);
}

// 글자로 요소를 찾아 data-shot 이름을 붙인다 (배지 자리용)
const tagText = (page, name, re, root = "body") => page.evaluate(([name, src, root]) => {
  const re = new RegExp(src), top = document.querySelector(root);
  if (!top) return false;
  const hit = [...top.querySelectorAll("*")].filter((e) => e.getClientRects().length && re.test(e.textContent || ""));
  const el = hit.find((e) => ![...e.children].some((c) => re.test(c.textContent || "")));
  if (el) el.setAttribute("data-shot", name);
  return !!el;
}, [name, re.source, root]);

// ---------------- 화면별 ----------------
async function scrNew(browser) {
  const page = await newPage(browser, { width: 1440, height: 1240 });
  await page.goto(`${BASE}/#/new`); await page.waitForSelector("#go"); await wait(page, 1500);
  // 방문 스캔 신청 링크는 문서 범위 밖이라 그림에서 가린다 (팀 결정 2026-12-13: 스캔은 고객이 한다)
  await page.evaluate(() => document.querySelectorAll("a.quiet").forEach((a) => { if (/방문/.test(a.textContent)) a.style.visibility = "hidden"; }));
  const h = await page.evaluate(() => document.documentElement.scrollHeight);
  await page.setViewportSize({ width: 1440, height: Math.min(1500, Math.max(900, h)) }); await wait(page, 600);
  await shot(page, "02_SCR_NEW_01", [[1, '[data-slot="plan"]'], [2, '[data-slot="scan"]'], [3, "#go", { at: "l", dx: -18 }],
    [4, '[data-sample="0"]'], [5, "#recentLogin", { at: "r", dx: 18 }], [6, "#acctLogin", { at: "bl", dy: 6 }]]);
  await page.context().close();
}

// 스캔 파일로 새 집을 만들고 영역·설비 판(처음 한 번)까지 간다
async function makeHouse(browser, { capture }) {
  const page = await newPage(browser);
  await page.goto(`${BASE}/#/new`); await page.waitForSelector("#go");
  await page.setInputFiles('[data-slot="scan"] input', SCAN);
  await page.click("#go");
  await page.waitForSelector("#hpPlan", { timeout: 120000 }); await wait(page, 1200);
  await drawHome(page);
  if (capture) await shot(page, "02_SCR_MAKE_02", [[1, '[data-tab="zone"]', { at: "tl" }], [2, '[data-purpose="kitchen"]', { at: "tl" }], [3, "#hpPlan", { at: "tl", dx: 70, dy: 70 }],
    [4, '[data-tab="power"]', { at: "tr" }], [5, "#hpSkip", { at: "tl" }], [6, "#hpDone", { at: "tr" }]]);
  await page.click("#hpDone");
  await page.waitForSelector(".onb", { timeout: 60000 }); await wait(page, 1500);
  await page.click('[data-people="3인"]').catch(() => {}); await wait(page, 300);
  if (capture) { // 설문 카드만 잘라 찍는다 (밑에서는 3D가 열리는 중)
    const r = await page.$eval(".onb", (e) => { const c = [...e.querySelectorAll("*")].map((x) => x.getBoundingClientRect()).filter((b) => b.width > 300 && b.width < 900 && b.height > 150).sort((a, b) => b.width * b.height - a.width * a.height)[0]; return [c.x, c.y, c.width, c.height]; });
    await shot(page, "02_SCR_MAKE_02b", [[7, '[data-people="3인"]', { at: "tl" }], [8, "#onbNext", { at: "tr" }], [9, "#onbSkip", { at: "tl" }]],
      { clip: { x: Math.max(0, r[0] - 24), y: Math.max(0, r[1] - 24), width: r[2] + 48, height: r[3] + 48 } });
  }
  await page.click("#onbSkip"); await editorReady(page);
  return page;
}

async function scrWallCheck(page) {
  const pid = await pidOf(page), token = await tokenOf(page);
  const room = await page.evaluate(async (pid) => (await fetch(`/api/projects/${pid}/room`)).json(), pid);
  const xs = room.walls.flatMap((w) => [w.start[0], w.end[0]]), ys = room.walls.flatMap((w) => [w.start[1], w.end[1]]);
  const x0 = Math.min(...xs), y0 = Math.min(...ys), w = Math.max(...xs) - x0, h = Math.max(...ys) - y0;
  if (Math.abs(w - 7.8) > 0.01 || Math.abs(h - 4.6) > 0.01) log("  경고: 집 크기가 가상 도면(7.8 × 4.6 m)과 다르다", w, h);
  const data = { needed: true, turn_deg: 0, labels: [{ text: "주방", at: [x0 + 1.6, y0 + 1.1] }, { text: "거실", at: [x0 + 5.6, y0 + 2.4] }],
    walls: room.walls.map((wl) => ({ id: wl.wall_id, start: wl.start, end: wl.end, thickness_m: wl.thickness_m || 0.1, height_m: wl.scanned?.height_m || 2.4 })),
    openings: room.openings.map((o) => ({ id: o.opening_id, type: o.type, wall_id: o.wall_id, offset_m: o.offset_m, width_m: o.width_m, height_m: o.height_m, sill_m: o.sill_m, style: o.style || null })),
    image: { w: Math.round(w * PLAN_K) + 2 * PLAN_PAD, h: Math.round(h * PLAN_K) + 2 * PLAN_PAD, matrix: [1 / PLAN_K, 0, 0, 1 / PLAN_K, x0 - PLAN_PAD / PLAN_K, y0 - PLAN_PAD / PLAN_K] } };
  const check = `**/api/projects/${pid}/walls/check`, plan = `**/api/projects/${pid}/files/floorplan*`;
  await page.route(check, (r) => r.fulfill({ json: data }));
  await page.route(plan, (r) => r.fulfill({ contentType: "image/png", body: fs.readFileSync(PLAN_PNG) }));
  await page.evaluate(([pid, token]) => { import("/js/wallcheck.js").then((m) => m.openWallCheck({ pid, token })); }, [pid, token]);
  await page.waitForSelector(".wc", { timeout: 20000 }); await wait(page, 2000);
  await tagText(page, "wcTools", /^\s*제거하기\s*$/, ".wc");
  await shot(page, "02_SCR_MAKE_01", [[1, "#wcTitle", { at: "r", dx: 20 }], [2, [720, 470]], [3, '[data-shot="wcTools"]', { at: "bl", dx: -14, dy: 30 }],
    [4, "#wcUndo", { at: "tr" }], [5, "#wcImg", { at: "l", dx: -18 }], [6, "#wcDone", { at: "l", dx: -18 }]]);
  await page.unroute(check); await page.unroute(plan);
}

// 벽 재기 (지금은 편집기 버튼으로 연다)
async function scrMeasure(page) {
  await page.click("#measureBtn"); await wait(page, 600);
  const [sx, sy] = await toScreen(page, [5.5, 0.0], 1.6);
  await page.mouse.click(sx, sy); await page.waitForSelector("#measureCard:not([hidden])", { timeout: 8000 }); await wait(page, 800);
  const wallMark = (await toScreen(page, [6.3, 0.0], 0)).map((v, i) => v - (i ? 22 : 0));
  await shot(page, "02_SCR_MAKE_03", [[1, "#measureBtn", { at: "bl", dy: 4 }], [2, wallMark], [3, "#measureMm", { at: "tl" }], [4, "#measureCard button[type=submit], #measureCard .primary", { at: "tr" }]]);
  await page.click("#measureBtn"); await wait(page, 500); // 벽 재기 끄기
}

// 제품 상세 → 놓기 → 편집기 → 자리 실측
async function scrEditor(page) {
  await page.click('#libTabs [data-tab="lg"]').catch(() => {}); await wait(page, 500);
  await page.fill("#q", FRIDGE); await wait(page, 1500);
  await page.click("#lib .prod >> nth=0"); await page.waitForSelector("#pdModal"); await wait(page, 1500);
  await tagText(page, "pdPrice", /^\s*[\d,]+원\s*$/, "#pdModal"); await tagText(page, "pdSpec", /^\s*용량\s*$/, "#pdModal"); await tagText(page, "pdLink", /LGE\.COM에서 보기/, "#pdModal");
  await shot(page, "02_SCR_EDIT_02", [[1, '[data-shot="pdPrice"]', { at: "l", dx: -18 }], [2, "[data-pd-variant]", { at: "tl", dx: -6, dy: -6 }], [3, '[data-shot="pdSpec"]', { at: "l", dx: -18 }],
    [4, "#pdPlace", { at: "l", dx: -18 }], [5, "#pdCab", { at: "bl", dx: 14, dy: 12 }], [6, '[data-shot="pdLink"]', { at: "br", dx: -14, dy: 12 }], [7, "#pdClose", { at: "bl", dy: 6 }]]);
  await page.click("#pdPlace"); await page.waitForSelector("#draftConfirm", { timeout: 20000 }); await wait(page, 800);
  await page.click("#draftConfirm"); await wait(page, 3500);
  await deselect(page); // 제품을 고른 동안은 왼쪽 라이브러리 자리에 '고른 제품' 판이 뜰 수 있다
  await page.fill("#q", ""); await wait(page, 800);
  let pl = (await project(page)).scene_state.placements.find((p) => p.sku === FRIDGE);
  let [sx, sy] = await toScreen(page, pl.center_xz, 0.9); // 고르고 → 이동 → 벽 앞 자리 → 벽에 붙이기
  await page.mouse.click(sx, sy); await wait(page, 600);
  await page.click("#actMove"); await wait(page, 300);
  [sx, sy] = await toScreen(page, [3.35, 0.42], 0);
  await page.mouse.move(sx, sy, { steps: 12 }); await wait(page, 400); await page.mouse.click(sx, sy); await wait(page, 2500);
  await page.click("#actAlign").catch(() => log("  벽에 붙이기 버튼 없음")); await wait(page, 2500);
  pl = (await project(page)).scene_state.placements.find((p) => p.sku === FRIDGE);
  log("  냉장고 판정:", pl.verdict, pl.wall_id || "");
  await page.evaluate((id) => window.__lgbSelect(id), pl.placement_id); await wait(page, 1500);
  await tagText(page, "banner", /배치가 가능합니다|현장 확인이 필요|설치할 수 없/, "body"); await tagText(page, "orderCard", /LG 가전 \d+개/, "body");
  await shot(page, "02_SCR_EDIT_01", [[1, "#saveBtn", { at: "bl", dy: 6 }], [2, "#libTabs", { at: "tl", dx: 8, dy: 4 }], [3, "#boxSelBtn", { at: "tl" }], [4, '[data-shot="banner"]', { at: "l", dx: -20 }],
    [5, "#actMove", { at: "tl", dx: -8, dy: -8 }], [6, '[data-sim="daylight"]', { at: "bl", dy: 4 }], [7, "#viewTop", { at: "tl", dx: 2 }], [8, "#miniGrow", { at: "tr", dx: 4 }],
    [9, '[data-shot="orderCard"]', { at: "tl", dx: 6, dy: -16 }], [10, "#botBtn", { at: "tl" }]]);
  // 자리 실측 칸은 화면 폭 1,100px 이하(앱 배치)에서 오른쪽 작업 정보에 보인다
  await page.setViewportSize({ width: 1100, height: 900 }); await wait(page, 1500);
  await page.evaluate((id) => window.__lgbSelect(id), pl.placement_id); await wait(page, 1500);
  await page.$eval(".site-form", (e) => e.scrollIntoView({ block: "center" })).catch(() => log("  자리 실측 칸 없음")); await wait(page, 500);
  await page.fill('.site-form input >> nth=0', "7690").catch(() => {}); // 지금 값과 너무 다르면 앱이 받지 않는다
  await tagText(page, "siteTitle", /^\s*자리 실측/, "#insp"); await tagText(page, "inspDims", /검사 치수/, "#insp"); await tagText(page, "inspDoor", /문 열어 보기/, "#insp");
  await shot(page, "02_SCR_EDIT_03", [[1, '[data-shot="inspDims"]', { at: "l", dx: -16 }], [2, '[data-shot="siteTitle"]', { at: "l", dx: -16 }], [3, ".site-form input", { at: "tr", dx: 0 }],
    [4, ".site-form button[type=submit]", { at: "r", dx: 18 }], [5, '[data-shot="inspDoor"]', { at: "l", dx: -16 }]]);
  await page.fill('.site-form input >> nth=0', "").catch(() => {});
  await page.setViewportSize({ width: 1440, height: 900 }); await wait(page, 1500);
  await deselect(page);
}

async function scrFinish(page) {
  await page.click('#libTabs [data-tab="finish"]'); await page.waitForSelector("[data-fin]"); await wait(page, 800);
  await page.click('[data-fin][aria-label*="샌드"]').catch(() => page.click("[data-fin] >> nth=4")); await wait(page, 2500);
  await tagText(page, "finWhere", /^\s*칠할 곳\s*$/, "#lib, .lib"); await tagText(page, "finWall", /^\s*벽지\s*$/, "#lib, .lib"); await tagText(page, "finFloor", /^\s*바닥\s*$/, "#lib, .lib");
  await shot(page, "02_SCR_EDIT_05", [[1, '#libTabs [data-tab="finish"]', { at: "l", dx: -14 }], [2, '[data-shot="finWhere"]', { at: "r", dx: 18 }], [3, '[data-shot="finWall"]', { at: "r", dx: 18 }],
    [4, '[data-fin][aria-checked="true"]', { at: "tr" }], [5, [1010, 330]]]);
  await page.click('#libTabs [data-tab="all"]'); await wait(page, 600);
}

async function scrSim(page) {
  await deselect(page);
  await page.click('[data-sim="daylight"]'); await wait(page, 3500);
  await shot(page, "02_SCR_EDIT_08", [[1, '[data-sim="daylight"]', { at: "bl", dy: 14 }], [2, "#sunTime", { at: "l", dx: -16 }], [3, '[data-sim="wifi"]', { at: "bl", dy: 14 }], [4, '[data-sim="flow"]', { at: "bl", dy: 14 }],
    [5, "#walk", { at: "bl", dx: 8, dy: 8 }], [6, "#render", { at: "bl", dx: 8, dy: 8 }]]);
  await page.click('[data-sim="daylight"]'); await wait(page, 800);
}

async function scrHauni(page) {
  await deselect(page);
  await page.click("#botBtn"); await page.waitForSelector("#botIn"); await wait(page, 800);
  await page.fill("#botIn", "식기세척기 추천해 줘"); await page.keyboard.press("Enter");
  await page.waitForFunction(() => /넣어 보기/.test(document.querySelector("#bot")?.innerText || ""), null, { timeout: 60000 }).catch(() => log("  하우니 카드가 안 옴"));
  await wait(page, 1500);
  await tagText(page, "botCard", /^\s*넣어 보기\s*$/, "#bot"); await tagText(page, "botAns", /이 집에는/, "#bot"); await tagText(page, "botMe", /^\s*식기세척기 추천해 줘\s*$/, "#bot");
  await shot(page, "02_SCR_EDIT_06", [[1, "#botClose", { at: "l", dx: -20 }], [2, '[data-shot="botMe"]', { at: "l", dx: -18 }], [3, '[data-shot="botAns"]', { at: "tl", dx: -22, dy: 6 }],
    [4, '[data-shot="botCard"]', { at: "tr", dx: 4 }], [5, '#bot [data-act="design"]', { at: "tl", dx: -4 }], [6, "#botIn", { at: "bl", dx: -30, dy: 16 }]]);
  await page.click("#botClose"); await wait(page, 500);
}

async function scrOrder(page) {
  await page.setViewportSize({ width: 1440, height: 1800 }); await wait(page, 1200); // 긴 창이라 화면을 키워 찍고 창만 자른다
  if (!(await page.isVisible("#orderBtn"))) { await page.click("#orderFold"); await wait(page, 500); }
  await page.click("#orderBtn"); await page.waitForSelector(".order-sheet"); await wait(page, 2500);
  await page.click("#irOpen"); await wait(page, 600);
  // 할인 연동을 끈 로컬 서버라 뜨는 설정 안내문은 그림에서 가린다 (고객이 보는 글이 아니다)
  await page.evaluate(() => document.querySelectorAll(".order-sheet *").forEach((e) => { if (!e.children.length && /LGB_API_KEY/.test(e.textContent)) e.style.visibility = "hidden"; }));
  await page.fill(".order-sheet [name=name]", "홍길동"); await page.fill(".order-sheet [name=contact]", "010-0000-0000"); await page.fill(".order-sheet [name=address]", "서울시 가상구 예시로 1, 101동 101호");
  await page.$eval(".order-sheet", (e) => { e.scrollTop = 0; e.querySelectorAll("*").forEach((c) => { if (c.scrollTop) c.scrollTop = 0; }); }); await wait(page, 400);
  await tagText(page, "ordSum", /^\s*합계\s*$/, ".order-sheet"); await tagText(page, "ordBuy", /LGE\.COM에서 구매/, ".order-sheet"); await tagText(page, "ordSubmit", /^\s*요청 남기기\s*$/, ".order-sheet");
  const r = await page.$eval(".order-sheet", (e) => { const b = e.getBoundingClientRect(); return [b.x, b.y, b.width, b.height]; });
  log("  신청 창 크기", r.map(Math.round).join(","));
  await shot(page, "02_SCR_EDIT_09", [[1, "#ucShow", { at: "r", dx: 18 }], [2, '[data-shot="ordBuy"]', { at: "l", dx: -18 }], [3, '[data-shot="ordSum"]', { at: "l", dx: -16 }], [4, "#benefitIssuer", { at: "bl", dx: 4, dy: 6 }],
    [5, ".order-sheet [name=name]", { at: "tr", dx: -4, dy: -12 }], [6, '[data-shot="ordSubmit"]', { at: "l", dx: -20 }]],
    { clip: { x: Math.max(0, r[0] - 40), y: Math.max(0, r[1] - 20), width: Math.min(1440 - Math.max(0, r[0] - 40), r[2] + 60), height: Math.min(1800 - Math.max(0, r[1] - 20), r[3] + 40) } });
  await page.click("#orderClose").catch(() => {}); await wait(page, 500);
  await page.setViewportSize({ width: 1440, height: 900 }); await wait(page, 800);
}

// 집 2: 샘플 집에서 하우니와 맞춤 설계 → 적용 → 벽면 맞춤가구 편집
async function scrDesign(browser) {
  const page = await newPage(browser);
  await page.goto(`${BASE}/#/new`); await page.waitForSelector('[data-sample="0"]');
  await page.click('[data-sample="0"]'); await editorReady(page);
  await page.click("#pinBtn"); await page.click("#hpPlanView"); await page.waitForSelector("#hpPlan"); await wait(page, 800);
  await drawHome(page);
  await page.click("#hpClose"); await wait(page, 800);
  // 주방 벽에 있던 스캔 가구(장 4칸)는 새로 설계할 자리라 치운다
  const pid = await pidOf(page), token = await tokenOf(page);
  await page.evaluate(async ([pid, token]) => { for (const o of ["o1", "o2", "o3", "o4"]) await fetch(`/api/projects/${pid}/objects/${o}/hidden`, { method: "PUT", headers: { "x-share-token": token, "content-type": "application/json" }, body: JSON.stringify({ hidden: true }) }); }, [pid, token]);
  await page.reload(); await editorReady(page);

  await page.click("[data-hd-open]"); await page.waitForSelector("[data-hd-zone]"); await wait(page, 800);
  await page.click("[data-hd-zone]"); await wait(page, 1200); // 1. 공간: 주방
  await page.click('[data-hd-pickmode="manual"]'); await page.waitForSelector("#pfQ"); await wait(page, 800); // 3. 넣을 가전: 직접 고르기
  for (const [cat, sku] of [["refrigerator", KITCHEN[0]], ["dishwasher", KITCHEN[1]], ["cooktop", KITCHEN[2]]]) {
    await page.$eval(`[data-pf-cat="${cat}"]`, (b) => b.click()); await wait(page, 300);
    await page.fill("#pfQ", sku); await wait(page, 600);
    await page.$eval(`[data-pf-add="${sku}"]`, (b) => b.click()); await wait(page, 500);
  }
  await page.fill("#pfQ", ""); await wait(page, 200);
  await page.evaluate(() => document.querySelector('[data-pf-dining-mode="none"]').click()); await wait(page, 500); // 식탁은 지금 자리 그대로
  for (const sel of ['[data-hd-construction="furniture"]', '[data-hd-priority="storage"]', '[data-hd-finish="화이트"]']) { await page.click(sel).catch(() => log("  없음", sel)); await wait(page, 300); }
  await page.$eval("[data-pf-run]", (b) => b.click());
  await page.waitForFunction(() => { const b = document.querySelector("[data-pf-run]"); return b && !b.disabled && (document.querySelector(".pfl-count") || document.querySelector(".pfl-err")); }, null, { timeout: 120000 });
  await wait(page, 800);
  log("  ", await page.$eval(".pfl-count", (e) => e.textContent.trim()).catch(() => "배치안 없음"));
  await page.$eval(".pfl-cards .pfl-card", (c) => c.click()); // 첫 안 미리보기
  await page.waitForSelector("[data-pf-apply]", { timeout: 60000 }); await wait(page, 3500);
  await tagText(page, "hdAsk", /어떻게 바꿀까요|어느 공간을 꾸밀까요/, "#bot");
  // 판이 길어 두 장으로 찍는다: 07은 '내 설계'와 3D 미리보기, 07b는 배치안 카드와 색·마감
  await page.$eval(".hd-mine", (b) => { for (let e = b.parentElement; e; e = e.parentElement) e.scrollTop = 0; }); await wait(page, 500);
  const kit = await toScreen(page, [2.0, 0.4], 1.3);
  await shot(page, "02_SCR_EDIT_07", [[1, ".hd-mine", { at: "tl", dx: 4, dy: 4 }], [2, "[data-hd-reset]", { at: "l", dx: -18 }], [3, kit], [4, '[data-shot="hdAsk"]', { at: "r", dx: 18 }]]);
  await page.$eval("[data-pf-apply]", (b) => b.scrollIntoView({ block: "center" })); await wait(page, 500);
  await page.setViewportSize({ width: 1440, height: 1100 }); await wait(page, 1000);
  await page.$eval("[data-pf-apply]", (b) => b.scrollIntoView({ block: "center" })); await wait(page, 500);
  log("  판 차례", await page.evaluate(() => [...document.querySelectorAll("#runEd [data-panel-section], #runEd h4, #runEd summary")].map((e) => e.dataset.panelSection || e.textContent.trim().slice(0, 18)).join(" | ")));
  await tagText(page, "pfDetail", /^\s*설치 판정 상세/, "#runEd");
  await shot(page, "02_SCR_EDIT_07b", [[5, '[data-shot="pfDetail"]', { at: "tr", dx: -6 }], [6, "[data-pf-apply]", { at: "tl", dx: 4 }], [7, "[data-pf-more]", { at: "r", dx: 18 }]],
    { clip: { x: 0, y: 128, width: 390, height: 972 } });
  await page.setViewportSize({ width: 1440, height: 900 }); await wait(page, 800);

  await page.$eval("[data-pf-apply]", (b) => b.click()); // 적용
  await page.waitForFunction(() => !document.querySelector(".pfl"), null, { timeout: 90000 }).catch(() => log("  설계 판이 안 닫힘"));
  await wait(page, 3500);
  await page.click("#botClose").catch(() => {}); await wait(page, 300);
  const pls = (await project(page)).scene_state.placements;
  log("  적용 뒤 놓인 것", pls.length, "개 ·", KITCHEN.map((k) => `${k}:${pls.find((p) => p.sku === k)?.verdict}`).join(" "));
  const cab = pls.find((p) => /cab_base/.test(p.sku || ""));
  await page.evaluate((id) => window.__lgbSelect(id), cab.placement_id); await page.waitForSelector("#cabRunEdit", { timeout: 15000 }); await wait(page, 800);
  await page.click("#cabRunEdit"); await page.waitForSelector("#runEd:not([hidden])", { timeout: 20000 }); await wait(page, 3000);
  const kit2 = await toScreen(page, [2.0, 0.4], 1.3);
  await tagText(page, "reSwap", /^\s*빌트인 조합 가전/, "#runEd"); await tagText(page, "rePal", /^\s*마감 조합/, "#runEd");
  await shot(page, "02_SCR_EDIT_04", [[1, "#rePlans", { at: "t", dy: -12 }], [2, "#reCeilIn", { at: "r", dx: 20 }], [3, "#reTarget", { at: "tl" }], [4, '[data-shot="reSwap"]', { at: "l", dx: -16 }],
    [5, '[data-shot="rePal"]', { at: "l", dx: -16 }], [6, kit2], [7, "#reOk", { at: "tr" }]]);
  await page.context().close();
}

async function scrAuth(browser) {
  const page = await newPage(browser);
  await page.goto(`${BASE}/#/new`); await page.waitForSelector("#acctLogin"); await wait(page, 1200);
  await page.evaluate(() => document.querySelectorAll("a.quiet").forEach((a) => { if (/방문/.test(a.textContent)) a.style.visibility = "hidden"; })); // 문서 범위 밖 링크
  await page.click("#acctLogin"); await page.waitForSelector(".auth-form"); await wait(page, 1200);
  await shot(page, "02_SCR_AUTH_01", [[1, "#aEmail", { at: "l", dx: -18 }], [2, "#aPw", { at: "l", dx: -18 }], [3, ".auth-go", { at: "l", dx: -18 }], [4, '[data-go="signup:customer"]', { at: "r", dx: 18 }],
    [5, '[data-go="signup:technician"]', { at: "r", dx: 18 }], [6, ".auth-x", { at: "l", dx: -18 }]]);
  await page.context().close();
}

// 기사 관리: 관리자 계정을 쓰지 않고 서버 응답을 가짜 값으로 대신 넣어 화면만 찍는다
async function scrAdmin(browser) {
  const page = await newPage(browser);
  const me = { user_id: "u_capture", role: "admin", status: "approved", name: "관리자", email: "admin@example.com" };
  const techs = [["홍길동", "가상 서비스센터", "T-0001", "pending"], ["김가상", "예시 서비스센터", "T-0002", "pending"], ["이예시", "가상 서비스센터", "T-0003", "approved"]]
    .map(([name, center, employee_no, status], i) => ({ user_id: `u_t${i}`, role: "technician", status, name, center, employee_no, phone: "010-0000-0000", email: `tech${i + 1}@example.com`, created_at: "2026-12-12T09:00:00+09:00" }));
  await page.context().addInitScript((me) => { try { localStorage.setItem("lgb.auth", JSON.stringify({ token: "capture-only", user: me })); } catch { /* 없음 */ } }, me);
  await page.route("**/api/**", (r) => { const u = r.request().url(); return r.fulfill({ json: /\/auth\/me/.test(u) ? me : /\/admin\/technicians/.test(u) ? techs : [] }); });
  await page.goto(`${BASE}/#/admin/techs`); await page.waitForSelector("#tb tr"); await wait(page, 1200);
  await page.addStyleTag({ content: '.admin-tabs a[href="#/admin"]{display:none}' }); // 방문 신청 탭은 문서 범위 밖
  await shot(page, "02_SCR_ADMIN_01", [[1, "#tf", { at: "tl", dx: -4, dy: -4 }], [2, "#tb tr", { at: "l", dx: -22 }], [3, '#tb [data-s="approved"]', { at: "l", dx: -18 }], [4, '#tb [data-s="rejected"]', { at: "r", dx: 18 }]],
    { clip: { x: 0, y: 0, width: 1440, height: 520 } });
  await page.context().close();
}

(async () => {
  if (!fs.existsSync(SCAN)) throw new Error(`샘플 스캔이 없다: ${SCAN}`);
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    if (want("new")) { log("SCR_NEW_01"); await scrNew(browser); }
    const P1 = ["make", "measure", "editor", "finish", "sim", "hauni", "order", "wall"];
    if (P1.some(want)) {
      log("집 1: 스캔으로 만들기 → 우리 집 정보 (SCR_MAKE_02)");
      const page = await makeHouse(browser, { capture: want("make") });
      if (want("measure")) { log("SCR_MAKE_03 벽 재기"); await scrMeasure(page); }
      if (want("editor")) { log("SCR_EDIT_02 · 01 · 03"); await scrEditor(page); }
      if (want("finish")) { log("SCR_EDIT_05 벽지·바닥"); await scrFinish(page); }
      if (want("sim")) { log("SCR_EDIT_08 살아 보기"); await scrSim(page); }
      if (want("hauni")) { log("SCR_EDIT_06 하우니"); await scrHauni(page); }
      if (want("order")) { log("SCR_EDIT_09 구매 및 설치 신청"); await scrOrder(page); }
      if (want("wall")) { log("SCR_MAKE_01 벽 확인 (서버 응답 대신 넣음)"); await scrWallCheck(page); }
      await page.context().close();
    }
    if (want("design")) { log("집 2: SCR_EDIT_07 하우니와 맞춤 설계 → SCR_EDIT_04 맞춤가구"); await scrDesign(browser); }
    if (want("auth")) { log("SCR_AUTH_01"); await scrAuth(browser); }
    if (want("admin")) { log("SCR_ADMIN_01 (서버 응답 대신 넣음)"); await scrAdmin(browser); }
  } finally { await browser.close(); }
})().catch((e) => { console.error("실패:", e); process.exit(1); });
