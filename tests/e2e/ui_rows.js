// 줄 맞춤 점검: 판 머리의 제목과 닫기·접기 단추, 한 줄에 놓인 단추들이 같은 높이·같은 가운데에 오는지 잰다.
// PC(1440×900)와 휴대폰(390×844)에서 편집기·배치 미리보기·고른 제품·맞춤장·영역 판을 차례로 연다.
//   uv run lgb-api            (다른 창, SHARE_GATE=0)
//   node tests/e2e/ui_rows.js [http://localhost:8000] [p_001]
let pw;
try { pw = require("playwright"); } catch { pw = require("playwright-core"); }

const BASE = process.argv[2] || "http://localhost:8000";
const PID = process.argv[3] || "p_001";
const TOL = 2;
let failed = 0;
const check = (name, ok, info = "") => {
  if (!ok) failed++;
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`);
};
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

// 한 부모 아래 같은 줄(세로로 겹치는)에 놓인 단추·입력칸의 높이와 가운데 차이
const measure = (TOL) => {
  const vis = (e) => { const b = e.getBoundingClientRect(), s = getComputedStyle(e); return b.width > 2 && b.height > 2 && s.visibility !== "hidden" && b.bottom > 0 && b.top < innerHeight && b.right > 0 && b.left < innerWidth; };
  const name = (e) => `${e.tagName.toLowerCase()}${e.id ? "#" + e.id : ""}"${(e.textContent || e.getAttribute("aria-label") || "").trim().replace(/\s+/g, " ").slice(0, 10)}"`;
  const ctl = [...document.querySelectorAll("button, select, input[type=text], input[type=search], input[type=number]:not([hidden])")].filter(vis)
    .filter((e) => !e.closest(".bot-hint")) // 하우니 말풍선: 두 줄 글과 닫기 X는 높이가 원래 다르다 (가운데만 맞으면 된다)
    .filter((e) => !e.closest("svg, .variants, .cab-sws, .sw-row, .vsw, .tool-ic, .orbit, .obj-menu, .seg2, .seg3, .pfl-scopes, #libTabs"));
  const groups = new Map();
  for (const e of ctl) { const p = e.closest("label")?.parentElement || e.parentElement; if (!groups.has(p)) groups.set(p, []); groups.get(p).push(e); }
  const bad = [];
  for (const list of groups.values()) {
    if (list.length < 2) continue;
    const items = list.map((e) => ({ e, b: e.getBoundingClientRect() }));
    const done = new Set();
    for (const a of items) {
      if (done.has(a)) continue;
      const row = items.filter((x) => !done.has(x) && x.b.top < a.b.bottom - 4 && x.b.bottom > a.b.top + 4);
      row.forEach((x) => done.add(x));
      if (row.length < 2) continue;
      const hs = row.map((x) => x.b.height), cs = row.map((x) => x.b.top + x.b.height / 2);
      const dh = Math.max(...hs) - Math.min(...hs), dc = Math.max(...cs) - Math.min(...cs);
      if (dh > TOL || dc > TOL) bad.push(`${row.map((x) => name(x.e) + Math.round(x.b.height)).join(" ")} (높이차 ${Math.round(dh)}, 가운데차 ${Math.round(dc)})`);
    }
  }
  // 부모가 달라도 바로 옆에 붙은 칸·단추(입력칸 옆 '맞추기' 같은)는 가운데가 같아야 한다
  for (let i = 0; i < ctl.length; i++) for (let j = i + 1; j < ctl.length; j++) {
    const a = ctl[i].getBoundingClientRect(), b = ctl[j].getBoundingClientRect();
    if (groups.get(ctl[i].closest("label")?.parentElement || ctl[i].parentElement)?.includes(ctl[j])) continue;
    const ov = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top), gap = Math.max(a.left, b.left) - Math.min(a.right, b.right);
    if (ov < Math.min(a.height, b.height) * 0.6 || gap < 0 || gap > 16) continue;
    const top = (e, r) => { const h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return h && (h === e || e.contains(h) || h.contains(e)); };
    if (!top(ctl[i], a) || !top(ctl[j], b)) continue; // 판 뒤에 가려진 단추는 옆이 아니다
    const dc = Math.abs(a.top + a.height / 2 - (b.top + b.height / 2));
    if (dc > TOL) bad.push(`${name(ctl[i])}${Math.round(a.height)} 옆 ${name(ctl[j])}${Math.round(b.height)} (가운데차 ${Math.round(dc)})`);
  }
  // 판 머리: 제목 가운데와 머리 단추 가운데
  const heads = [];
  const title = document.querySelector("#insp:has(.insp-close)");
  const close = document.querySelector("#insp .insp-close");
  if (title && close && vis(close) && getComputedStyle(title, "::before").content !== "none") { // 머리 글이 있을 때만 (휴대폰 간단 보기는 사진 위 닫기뿐)
    const t = title.getBoundingClientRect(), pb = getComputedStyle(title, "::before"), bt = parseFloat(pb.height) || 0;
    let top = t.top + (parseFloat(pb.marginTop) || 0) + parseFloat(getComputedStyle(title).paddingTop);
    if (pb.position === "sticky") { // 붙어 있는 머리는 스크롤 판의 안쪽 여백 + top 아래로는 못 올라간다
      let sc = title.parentElement; while (sc && !/(auto|scroll)/.test(getComputedStyle(sc).overflowY)) sc = sc.parentElement;
      if (sc) top = Math.max(top, sc.getBoundingClientRect().top + parseFloat(getComputedStyle(sc).paddingTop) + (parseFloat(pb.top) || 0));
    }
    const ty = top + bt / 2;
    const c = close.getBoundingClientRect();
    heads.push(["고른 제품", Math.abs(ty - (c.top + c.height / 2))]);
  }
  for (const h of document.querySelectorAll(".re-head h2, .wm-head h2, .hp-head h2, .insp-name")) {
    if (!vis(h)) continue;
    const head = h.closest(".re-head, .wm-head, .hp-head"); if (!head) continue;
    const btn = [...head.querySelectorAll("button")].find(vis); if (!btn) continue;
    const a = h.getBoundingClientRect(), b = btn.getBoundingClientRect();
    heads.push([h.textContent.trim().slice(0, 12), Math.abs(a.top + a.height / 2 - (b.top + b.height / 2))]);
  }
  // 떠 있는 하우니 단추가 판 머리 단추를 가리는지
  const bot = document.querySelector("#botBtn");
  const covered = [];
  if (bot && vis(bot)) {
    const r = bot.getBoundingClientRect();
    for (const e of ctl) { if (e === bot || bot.contains(e)) continue; const b = e.getBoundingClientRect(); if (b.left < r.right - 4 && b.right > r.left + 4 && b.top < r.bottom - 4 && b.bottom > r.top + 4 && e.closest(".side, .run-ed, #insp")) covered.push(name(e)); }
  }
  return { bad, heads, covered };
};

async function state(page, label) {
  const m = await page.evaluate(measure, TOL);
  check(`${label}: 한 줄 단추 높이·가운데`, !m.bad.length, m.bad.slice(0, 4).join(" | "));
  for (const [h, d] of m.heads) check(`${label}: '${h}' 머리 제목과 단추 가운데`, d <= 3, `${Math.round(d)}px`);
  check(`${label}: 하우니 단추가 판 단추를 가리지 않음`, !m.covered.length, m.covered.join(", "));
}

async function run(name, opts) {
  const browser = await pw.chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const ctx = await browser.newContext(opts);
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch {} });
  const page = await ctx.newPage(); page.setDefaultTimeout(20000);
  const click = async (sel) => { const l = page.locator(sel).filter({ visible: true }).first(); if (!(await l.count())) return false; await l.click(); return true; };
  await page.goto(`${BASE}/#/c/${PID}`, { waitUntil: "domcontentloaded" });
  await page.locator("#lib .prod").first().waitFor({ state: "attached", timeout: 60000 }); await wait(5000);
  await page.evaluate(() => [...document.querySelectorAll("button")].filter((b) => /나중에/.test(b.textContent) && b.offsetParent).forEach((b) => b.click()));
  await wait(800);
  await state(page, `${name} 편집기`);
  // 배치 미리보기 → 확정 → 고른 제품
  // 배치 미리보기를 바로 연다 (PC 목록의 배치하기는 손에 들기라 미리보기가 안 뜬다)
  await page.evaluate(() => window.__lgbOpenPreview(document.querySelector("#lib .prod .place-btn")?.dataset.place)); await wait(4500);
  await state(page, `${name} 배치 미리보기`);
  const bar = await page.evaluate(() => { const s = document.querySelector("#actBar .draft-status"); return s ? { h: s.getBoundingClientRect().height, lh: parseFloat(getComputedStyle(s).lineHeight) } : null; });
  check(`${name} 배치 미리보기: 어디에 놓을지 한 줄로 보임`, !!bar && bar.h <= bar.lh * 1.5, JSON.stringify(bar));
  await page.evaluate(() => document.querySelector("#draftConfirm")?.click()); await wait(4000);
  await state(page, `${name} 고른 제품`);
  await page.evaluate(() => document.querySelector("#inspClose")?.click()); await wait(800);
  await page.evaluate(async () => { // 점검하려고 놓은 제품은 지운다 (돌릴 때마다 집에 쌓이지 않게)
    const [pid, q] = location.hash.replace("#/c/", "").split("?"), t = new URLSearchParams(q).get("t"), api = window.LGB_API || "";
    const p = await (await fetch(`${api}/api/projects/${pid}`)).json(), last = p.scene_state.placements.at(-1);
    if (last) await fetch(`${api}/api/projects/${pid}/placements/${last.placement_id}`, { method: "DELETE", headers: { "X-Share-Token": t } });
  });
  // 영역 판
  if (await click("button:has-text('영역·설비')")) { await wait(2000); await state(page, `${name} 영역 판`); await page.keyboard.press("Escape"); await wait(500); }
  if (await click("#wallFixBtn")) { await wait(1500); await state(page, `${name} 벽 고치기`); await click("#wmClose"); await wait(500); }
  if (await click("[data-sim=daylight]")) { await wait(2500); await state(page, `${name} 채광`); await click("[data-sim=daylight]"); await wait(500); }
  // 제품 카드: 담기·배치 단추는 한 줄에 같은 너비
  const foot = await page.evaluate(() => { const b = [...document.querySelectorAll("#lib .prod .card-foot button.small")].filter((e) => e.offsetParent).slice(0, 2).map((e) => e.getBoundingClientRect()); return b.length === 2 ? { dw: Math.abs(b[0].width - b[1].width), dy: Math.abs(b[0].top - b[1].top) } : null; });
  check(`${name} 제품 카드: 담기·배치 단추 같은 줄 같은 너비`, !foot || (foot.dw <= 2 && foot.dy <= 2), JSON.stringify(foot));
  // 맞춤장: 첫 제품 상세 → 맞춤장 만들기 → 긴 벽
  await page.goto(`${BASE}/#/c/${PID}`, { waitUntil: "domcontentloaded" }); await page.locator("#lib .prod").first().waitFor({ state: "attached", timeout: 60000 }); await wait(4000);
  await page.evaluate(() => [...document.querySelectorAll("button")].filter((b) => /나중에/.test(b.textContent) && b.offsetParent).forEach((b) => b.click()));
  await page.evaluate(() => document.querySelector("#lib .prod")?.click()); await wait(1500);
  if (await page.evaluate(() => { const b = document.querySelector("#pdCab"); b?.click(); return !!b; })) {
    await wait(3000);
    const walls = await page.evaluate(async (pid) => { const r = await (await fetch(`${window.LGB_API || ""}/api/projects/${pid.split("?")[0]}/room`)).json(); return r.walls.map((w) => [w.wall_id, Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1])]).sort((a, b) => b[1] - a[1]).map((x) => x[0]); }, PID);
    for (const id of walls.slice(0, 4)) { const at = await page.evaluate((i) => window.__lgbWallSpot?.(i), id); if (!at) continue; await page.mouse.click(at[0], at[1]); await wait(3000); if (await page.$("#elSvg")) break; }
    if (await page.$("#elSvg")) {
      await state(page, `${name} 맞춤장 벽`);
      await page.$eval("[data-mid]", (g) => g.dispatchEvent(new MouseEvent("click", { bubbles: true }))).catch(() => {}); await wait(1500);
      await state(page, `${name} 맞춤장 칸`);
    } else check(`${name} 맞춤장: 벽 고르기`, false);
  }
  await browser.close();
}

(async () => {
  await run("PC", { viewport: { width: 1440, height: 900 } });
  await run("폰", { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
  console.log(failed ? `${failed}개 실패` : "모두 통과");
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
