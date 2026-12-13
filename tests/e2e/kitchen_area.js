// 주방 영역 편집기 · 고른 가전 상태 · 새 규칙으로 다시 맞추기를 실제 흐름으로 점검한다.
// 시작 페이지 → '거실과 주방이 이어진 집' 예시 → 맞춤가구 → 주방 전체 → 한 영역 그리기 → 가전 셋(끌기·모서리·숫자) → 확정
// → 배치안 다시 계산(그린 주방 영역) → 미리보기 → 가전별 상태 → 적용 → 새 규칙으로 다시 맞추기 미리보기 → 취소.
// 폰 크기(터치)도 한 번 본다. 서버를 켠 뒤 실행:
//   node tests/e2e/kitchen_area.js <주소> [스크린샷 폴더]
const { chromium, devices } = require("playwright");
const path = require("path");
const fs = require("fs");

const [BASE = "http://localhost:8000", SHOTS = ""] = process.argv.slice(2);
const SKUS = ["G646MEE021", "DUB61TBE", "BEI3HRBLE"];
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

async function openKitchen(ctx, label) {
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 3).join(" ")));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  const wait = (ms) => page.waitForTimeout(ms);
  const get = (u) => page.evaluate(async (u) => {
    const base = String(window.LGB_API || "").replace(/\/+$/, "");
    const t = (location.hash.match(/[?&]t=([^&]+)/) || [])[1];
    return (await fetch(base + u, { headers: t ? { "x-share-token": decodeURIComponent(t) } : {} })).json();
  }, u);
  const shot = async (name) => { if (SHOTS) { fs.mkdirSync(SHOTS, { recursive: true }); await page.screenshot({ path: path.join(SHOTS, `${label}_${name}`) }); } };
  await page.goto(`${BASE}/#/new`);
  await page.waitForSelector("[data-sample]", { timeout: 60000 });
  await page.$$eval("[data-sample]", (bs) => bs.find((b) => b.textContent.includes("거실과 주방이 이어진 집")).click());
  await page.waitForFunction(() => /#\/c\/p_/.test(location.hash), null, { timeout: 120000 });
  const pid = (await page.evaluate(() => location.hash)).match(/p_\d+/)[0];
  await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 });
  await wait(3500);
  for (const b of await page.$$("text=나중에 할게요")) await b.click().catch(() => {});
  await page.$eval('#libTabs [data-tab="kitchen"]', (b) => b.click());
  await page.waitForSelector("[data-run-new]", { timeout: 60000 });
  for (let i = 0; i < 4 && !(await page.$(".pfl")); i++) { // 패널이 늦게 열리면 한 번 더 누르다 닫히지 않게 열릴 때까지 기다린다
    await page.$eval("[data-run-new]", (b) => b.click()).catch(() => {});
    await page.waitForSelector(".pfl", { timeout: 10000 }).catch(() => {});
  }
  // 설계 범위 → 한 주방 영역 → 기존 가구·설비 → 가전. 시작 벽은 선택하지 않는다.
  await page.$eval('[data-pf-scope="kitchen"]', b=>b.click());
  await page.waitForSelector('[data-ka-new]', {timeout:30000});
  await page.$eval('[data-ka-new]', b=>b.click());
  await page.$eval('[data-ka-ok]', b=>b.click());
  await page.waitForSelector('#pfQ', {timeout:30000});
  check("전체 주방은 시작 벽 없이 영역으로 시작", !(await page.$('[data-pf-range]')) && !!(await page.$('[data-pf-zone][aria-pressed="true"]')));
  for (const s of SKUS) {
    const cat = s.startsWith("DU") ? "dishwasher" : s.startsWith("BE") ? "cooktop" : "refrigerator";
    await page.$eval(`[data-pf-cat="${cat}"]`, (b) => b.click()); await wait(150);
    await page.fill("#pfQ", s); await wait(200);
    await page.$eval(`[data-pf-add="${s}"]`, (b) => b.click()).catch(() => {}); await wait(200);
  }
  await page.fill("#pfQ", ""); await wait(150);
  const room = await get(`/api/projects/${pid}/room`);
  const kw = room.walls.find((w) => Math.abs(w.start[1]) < 0.05 && Math.abs(w.end[1]) < 0.05);
  return { page, errors, wait, get, shot, pid, room, kw };
}

const centerOf = (page, sel) => page.$eval(sel, (c) => { const r = c.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; });
const num = async (page, k) => Number(await page.$eval(`[data-ka-dim="${k}"]`, (i) => i.value));
const setNum = async (page, k, v) => { await page.fill(`[data-ka-dim="${k}"]`, String(v)); await page.$eval(`[data-ka-dim="${k}"]`, (i) => i.dispatchEvent(new Event("change"))); };

(async () => {
  const browser = await chromium.launch();

  // ---------- 1. 데스크톱: 마우스로 끌기 · 숫자 입력 · 확정 ----------
  {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: SHOTS ? 2 : 1 });
    await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내 건너뛰기 */ } });
    const { page, errors, wait, get, shot, pid, kw } = await openKitchen(ctx, "d");
    await page.waitForSelector("[data-ka-open]", { timeout: 30000 });
    check("주방 영역 요약이 배치안 버튼 위에 보인다", !!(await page.$(".ka-sum")));
    await page.$eval("[data-ka-open]", (b) => b.click()); await wait(300);
    check("편집기: 사각형·손잡이 4개·숫자 칸 4개", !!(await page.$(".ka-rect")) && (await page.$$("[data-ka-corner]")).length === 4 && (await page.$$("[data-ka-dim]")).length === 4);
    check("편집 중에는 배치안을 만들지 않는다", await page.evaluate(()=>!document.querySelector("[data-pf-run]") || document.querySelector("[data-pf-run]").disabled));
    await page.$eval(".ka", (e) => e.scrollIntoView({ block: "center" })); await wait(300);
    await shot("ka1_open.png");
    const w0 = await num(page, "w");
    const se = await centerOf(page, '[data-ka-corner="se"] .ka-h');
    await page.mouse.move(se[0], se[1]); await page.mouse.down();
    await page.mouse.move(se[0] - 60, se[1] - 30, { steps: 8 }); await page.mouse.up(); await wait(200);
    const w1 = await num(page, "w");
    check("모서리를 끌면 가로가 줄고 숫자 칸도 따라 바뀐다", w1 < w0 && w1 >= 500, `${w0} → ${w1} mm`);
    const x0 = await num(page, "x");
    const rc = await centerOf(page, ".ka-rect");
    await page.mouse.move(rc[0], rc[1]); await page.mouse.down();
    await page.mouse.move(rc[0] + 40, rc[1], { steps: 6 }); await page.mouse.up(); await wait(200);
    const x1 = await num(page, "x");
    check("사각형을 끌면 위치가 바뀐다", x1 > x0, `${x0} → ${x1} mm`);
    await page.$eval("[data-ka-reset]", (b) => b.click()); await wait(200);
    const kwLen = Math.round(Math.hypot(kw.end[0] - kw.start[0], kw.end[1] - kw.start[1]) * 1000);
    const wr = await num(page, "w"), dr = await num(page, "d");
    check("벽 선택 없이 초기화해도 가로·세로가 표시된다", wr >= 500 && dr >= 500, `${wr} × ${dr} mm`);
    await setNum(page, "d", 2000); await wait(150);
    const wantW = Math.max(1500, wr - 600);
    await setNum(page, "w", wantW); await wait(150);
    check("숫자 칸으로 맞춘 값이 치수 글자에도 보인다", (await page.$eval("[data-ka-g]", (g) => g.textContent)).includes("세로 2,000 mm"));
    await shot("ka2_edited.png");
    await page.$eval("[data-ka-ok]", (b) => b.click());
    await page.waitForSelector("#pfQ");
    await page.$eval("[data-pf-run]", b=>b.click());
    await page.waitForFunction(() => !document.querySelector(".ka") && (document.querySelector(".pfl-count") || document.querySelector(".pfl-err")) && !document.querySelector("[data-pf-run]")?.disabled, null, { timeout: 120000 });
    await wait(300);
    const zid=await page.$eval('[data-pf-zone][aria-pressed="true"]',b=>b.dataset.pfZone);
    const kz = (await get(`/api/projects/${pid}/zones`)).find(z=>z.zone_id===zid);
    const xs = kz.polygon_m.map((p) => p[0]), ys = kz.polygon_m.map((p) => p[1]);
    check("서버에 주방 영역 저장 (가로·세로가 입력값)", Math.abs((Math.max(...xs) - Math.min(...xs)) * 1000 - wantW) <= 2 && Math.abs((Math.max(...ys) - Math.min(...ys)) * 1000 - 2000) <= 2, JSON.stringify(kz.polygon_m));
    check("영역을 고치면 배치안을 다시 만들고 '그린 주방 영역'이라고 보여 준다", /그린 주방 영역/.test(await page.$eval(".pfl-count", (e) => e.textContent).catch(() => "")));
    check("요약에 저장한 크기", (await page.$eval(".ka-sum", (e) => e.textContent)).includes(`${wantW.toLocaleString("ko-KR")} × 2,000 mm`));
    await page.$eval(".ka-sum", (e) => e.scrollIntoView({ block: "start" })); await wait(300);
    await shot("ka3_saved.png");

    // 미리보기 → 고른 가전 상태
    await page.$$eval(".pfl-part", (ds) => ds.forEach((d) => { d.open = true; }));
    const card = (await page.$(".pfl-cards .pfl-card")) ? ".pfl-cards .pfl-card" : ".pfl-part .pfl-card[data-pf-card]";
    if (await page.$(card)) {
      await page.$eval(card, (c) => c.click());
      await page.waitForSelector(".pfl-st", { timeout: 60000 });
      await page.waitForFunction(() => !document.querySelector(".pfl-st .st-loading"), null, { timeout: 60000 }).catch(() => {});
      const st = await page.$$eval(".pfl-st li", (ls) => ls.map((l) => l.innerText.replace(/\n/g, " ")));
      console.log("status:", st);
      check("고른 가전 셋 모두 상태가 보인다", st.length === 3, st.join(" | "));
      const scene = await page.evaluate(() => window.__lgbScene().map((x) => x.sku));
      for (const s of SKUS) {
        const row = st.find((t) => t.includes(s)) || "";
        check(`${s}: 상태가 장면과 맞다`, scene.includes(s) ? /3D 표시 완료|치수 상자/.test(row) : /배치하지 못함/.test(row), row);
      }
      await page.$eval(".pfl-st", (e) => e.scrollIntoView({ block: "center" })); await wait(800);
      await shot("ka4_status.png");
      await page.$eval("[data-pf-apply]", (b) => b.click()).catch(() => {});
      await page.waitForFunction(() => !document.querySelector(".pfl"), null, { timeout: 90000 }).catch(() => {});
      await wait(2000);
      const applied=await get(`/api/projects/${pid}`);
      for(const sku of SKUS) check(`영역 설계 적용 뒤 ${sku} 유지`, applied.scene_state.placements.some(p=>p.sku===sku));
      check("전체 주방 적용 뒤 편집기 완료", !(await page.$(".pfl")));

    } else check("영역 안 배치안 카드", false, await page.$eval(".pfl", (e) => e.innerText.slice(0, 400)));
    check("페이지 오류 없음 (데스크톱)", errors.length === 0, errors.slice(0, 3).join(" || "));
    console.log("pid", pid);
    await ctx.close();
  }

  // ---------- 2. 폰: 손가락으로 모서리 끌기 ----------
  {
    const ctx = await browser.newContext({ ...devices["Pixel 7"], deviceScaleFactor: SHOTS ? 2 : undefined });
    await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내 건너뛰기 */ } });
    const { page, errors, wait, shot } = await openKitchen(ctx, "m");
    await page.waitForSelector("[data-ka-open]", { timeout: 30000 });
    await page.$eval("[data-ka-open]", (b) => b.click()); await wait(300);
    await page.$eval(".ka", (e) => e.scrollIntoView({ block: "center" })); await wait(300);
    const d0 = await num(page, "d");
    const at = await centerOf(page, '[data-ka-corner="sw"] .ka-h');
    // 실제 터치 입력(CDP)으로 아래 모서리를 위로 끈다. 브라우저가 pointerType touch 포인터 이벤트를 만든다
    const cdp = await ctx.newCDPSession(page);
    const touch = (type, y) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints: type === "touchEnd" ? [] : [{ x: at[0], y }] });
    await touch("touchStart", at[1]);
    for (let k = 1; k <= 6; k++) { await touch("touchMove", at[1] - 6 * k); await wait(30); }
    await touch("touchEnd", at[1] - 36);
    await wait(200);
    const d1 = await num(page, "d");
    check("폰: 손가락으로 모서리를 끌면 세로가 줄어든다", d1 < d0, `${d0} → ${d1} mm`);
    const ta = await page.$eval("[data-ka-svg]", (s) => getComputedStyle(s).touchAction);
    check("폰: 편집기를 끌 때 화면이 같이 움직이지 않는다 (touch-action none)", ta === "none", ta);
    const hit = await page.$eval('[data-ka-corner="ne"] .ka-hit', (c) => c.getBoundingClientRect().width);
    check("폰: 모서리 손잡이를 잡는 범위 36 px 이상", hit >= 36, `${Math.round(hit)} px`);
    await shot("ka6_mobile.png");
    await page.$eval("[data-ka-cancel]", (b) => b.click()); await wait(200);
    check("폰: 취소하면 편집기를 닫는다", !(await page.$(".ka")));
    check("페이지 오류 없음 (폰)", errors.length === 0, errors.slice(0, 3).join(" || "));
    await ctx.close();
  }
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
