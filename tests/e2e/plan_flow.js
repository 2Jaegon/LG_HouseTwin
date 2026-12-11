// 벽면 맞춤가구: 범위 → 벽 → 가전 여러 개 → 배치안 → 적용 (apps/web/js/planflow.js) 실제 편집기 점검.
// 하우니·레퍼런스 없이 규칙 배치안만. 서버를 켠 뒤 실행:
//   uv run lgb-api            (다른 창, 시연 데이터가 아닌 복사본 STORAGE_DIR 권장)
//   node tests/e2e/plan_flow.js <주소> <주방 전체용 새 pid> <벽 한 면용 pid> <좁은 벽 pid> <기존 집 pid> [스크린샷 폴더]
const { chromium } = require("playwright");
const path = require("path");

const [BASE = "http://localhost:8000", PID_K, PID_W, PID_T, PID_X, SHOTS = ""] = process.argv.slice(2);
const SKUS = ["G646MEE021", "DUB61TBE", "BEI3HRBLE"]; // 냉장고 · 식기세척기 · 인덕션
const TINY = ["G646MEE021", "Z386MEE221", "DUB61TBE", "BEI3HRBLE"];
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: SHOTS ? 2 : 1 });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내 건너뛰기 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 3).join(" ")));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); if (m.text().startsWith("[배치안]")) console.log("   log:", m.text()); });
  const wait = (ms) => page.waitForTimeout(ms);
  const get = (u) => page.evaluate(async (u) => (await fetch(u)).json(), u);
  const shot = async (name, sel, focus) => {
    if (!SHOTS) return;
    // 패널 안에서 스크롤되므로, 보여 줄 부분을 먼저 패널 위쪽으로 올린다
    if (focus) { await page.$$eval(focus, (es) => es[0]?.scrollIntoView({ block: "start" })).catch(() => {}); await wait(300); }
    const clip = sel ? await page.$eval(sel, (e) => { const r = e.getBoundingClientRect(); return { x: r.x, y: r.y, width: r.width, height: Math.min(r.height, innerHeight - r.y) }; }).catch(() => null) : null;
    await page.screenshot({ path: path.join(SHOTS, name), ...(clip && clip.width > 0 && clip.height > 0 ? { clip } : {}) });
  };
  const open = async (pid) => {
    await page.goto(`${BASE}/#/c/${pid}`);
    await page.reload(); // 주소 뒤(#)만 바뀌면 다시 읽지 않는다
    await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 });
    await wait(3500);
    await page.$eval('#libTabs [data-tab="kitchen"]', (b) => b.click());
    await page.waitForSelector("[data-hd-open]", { timeout: 60000 }); // 맞춤가구 목록을 다 불러온 뒤에 생긴다
    for (let i = 0; i < 5 && !(await page.$(".pfl")); i++) { await page.$eval("[data-hd-open]", (b) => b.click()).catch(() => {}); await wait(1000); }
  };
  const clickWall = async (pid, wid) => {
    const room = await get(`/api/projects/${pid}/room`);
    const w = room.walls.find((q) => q.wall_id === wid);
    const mid = [(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2];
    await page.evaluate((c) => document.getElementById("viewer").viewer.lookAt?.(c), mid); await wait(1200);
    const [sx, sy] = await page.evaluate((c) => document.getElementById("viewer").viewer.toScreen(c, 1.2), mid);
    await page.mouse.click(sx, sy); await wait(700);
  };
  const pickWall = async (pid, wid) => { // 3D 클릭이 다른 벽에 맞으면 같은 경로(편집기 pickWall)로 그 벽을 정한다
    await clickWall(pid, wid);
    const on = await page.$eval(".pfl-on", (e) => e.textContent).catch(() => "");
    const room = await get(`/api/projects/${pid}/room`);
    const n = room.walls.findIndex((q) => q.wall_id === wid) + 1;
    if (!on.includes(`벽 ${n}`)) await page.evaluate((w) => window.__lgbRunPick?.(w), wid);
    await wait(400);
    return page.$eval(".pfl-on", (e) => e.textContent).catch(() => "");
  };
  const addSkus = async (skus) => {
    for (const s of skus) {
      const cat = s.startsWith("Z") ? "kimchi_refrigerator" : s.startsWith("DU") ? "dishwasher" : s.startsWith("BE") ? "cooktop" : "refrigerator";
      await page.$eval(`[data-pf-cat="${cat}"]`, (b) => b.click()); await wait(150);
      await page.fill("#pfQ", s); await wait(200);
      await page.$eval(`[data-pf-add="${s}"]`, (b) => b.click()); await wait(200);
    }
    await page.fill("#pfQ", ""); await wait(150);
  };
  const runPlans = async () => {
    await page.$eval("[data-pf-run]", (b) => b.click());
    await page.waitForFunction(() => { const b = document.querySelector("[data-pf-run]"); return b && !b.disabled && (document.querySelector(".pfl-count") || document.querySelector(".pfl-err")); }, null, { timeout: 120000 });
    await wait(300);
  };
  const scene = async (pid) => (await get(`/api/projects/${pid}`)).scene_state;
  const runsBy = (ss) => Object.fromEntries((ss.cab_runs || []).map((r) => [r.wall_id, JSON.stringify(r.rows)]));
  const asmSkus = (ss) => [...new Set((ss.kitchen_assembly?.runs || []).flatMap((r) => [...(r.apps.fridges || []), r.apps.dishwasher, r.apps.cooktop].filter(Boolean).map((a) => a.sku)))].sort();

  // ---------- A. 주방 전체 (기존 프로젝트) ----------
  await open(PID_K);
  let html = await page.$eval("#runEd", (e) => e.innerText);
  check("A 패널을 열면 범위부터 묻는다", html.includes("주방 전체 꾸미기") && html.includes("벽 한 면 꾸미기") && !html.includes("기존 주방 수정"), html.slice(0, 80));
  const before = await scene(PID_K);
  await shot("a1_scope.png", "#runEd");
  await page.$eval('[data-pf-scope="kitchen"]', (b) => b.click()); await wait(300);
  const wallTxt = await pickWall(PID_K, "w1");
  check("A 벽을 누르면 고른 벽만 표시", /벽 1/.test(wallTxt), wallTxt);
  check("A 벽 클릭만으로는 저장된 장면이 그대로", JSON.stringify(await scene(PID_K)) === JSON.stringify(before));
  await addSkus(SKUS);
  html = await page.$eval(".pfl-picked", (e) => e.innerText);
  check("A 고른 가전 3개가 목록에 모델명과 함께", html.includes("선택한 가전 3개") && SKUS.every((s) => html.includes(s)), html.replace(/\n/g, " | "));
  await shot("a2_apps.png", "#runEd", ".pfl-picked");
  await runPlans();
  const nA = await page.$$eval(".pfl-cards .pfl-card", (els) => els.length);
  const btn = await page.$eval("[data-pf-run]", (b) => b.textContent);
  check("A '주방 전체 배치안 보기'로 배치안이 사이드바에 뜬다", btn.includes("주방 전체 배치안 보기") && nA >= 1, `카드 ${nA}개`);
  await shot("a3_plans.png", "#runEd", ".pfl-count");
  const sc0 = (await page.evaluate(() => window.__lgbScene().length));
  await page.$eval(".pfl-cards .pfl-card", (c) => c.click()); await page.waitForSelector("[data-pf-apply]", { timeout: 60000 }); await wait(2500);
  const sc1 = (await page.evaluate(() => window.__lgbScene().length));
  check("A 카드를 누르면 3D 미리보기만 바뀐다", sc1 > sc0 && JSON.stringify(await scene(PID_K)) === JSON.stringify(before), `${sc0} → ${sc1}`);
  await shot("a4_preview.png", null, ".pfl-card.on");
  if (nA > 1) {
    const ids = await page.evaluate(() => window.__lgbScene().filter((x) => x.cab).map((x) => `${x.cab.kind}@${x.center_xz.map((v) => v.toFixed(2))}`).sort().join());
    await page.$$eval(".pfl-cards .pfl-card", (cs) => cs[1].click());
    await page.waitForFunction(() => document.querySelectorAll(".pfl-cards .pfl-card")[1]?.classList.contains("on"), null, { timeout: 60000 }); await wait(2500);
    const ids2 = await page.evaluate(() => window.__lgbScene().filter((x) => x.cab).map((x) => `${x.cab.kind}@${x.center_xz.map((v) => v.toFixed(2))}`).sort().join());
    check("A 다른 카드를 누르면 배치 구조가 달라진다", ids !== ids2);
    await shot("a5_preview2.png", null, ".pfl-card.on");
  }
  await page.$eval("[data-pf-off]", (b) => b.click()); await wait(1500);
  check("A 미리보기 끄면 원래 장면", (await page.evaluate(() => window.__lgbScene().length)) === sc0 && JSON.stringify(await scene(PID_K)) === JSON.stringify(before));
  await page.$eval('[data-pf-scope="wall"]', (b) => b.click()); await wait(300);
  await page.$eval('[data-pf-scope="kitchen"]', (b) => b.click()); await wait(300);
  html = await page.$eval(".pfl-picked", (e) => e.innerText);
  check("A 범위를 바꿔도 가전 목록은 남고 배치안만 지운다", html.includes("선택한 가전 3개") && !(await page.$(".pfl-count")));
  await runPlans();
  await page.$eval(".pfl-cards .pfl-card", (c) => c.click()); await page.waitForSelector("[data-pf-apply]", { timeout: 60000 }); await wait(1500);
  await page.$eval("[data-pf-apply]", (b) => b.click());
  await page.waitForFunction(() => !document.querySelector(".pfl") && document.querySelector("#reOk"), null, { timeout: 90000 }).catch(() => {});
  await wait(2500);
  let ss = await scene(PID_K);
  check("A 적용하면 세 모델로 저장되고 바로 장 편집기로", JSON.stringify(asmSkus(ss)) === JSON.stringify([...SKUS].sort()) && !!(await page.$("#reAuto")), asmSkus(ss).join());
  await shot("a6_applied_editor.png");
  await page.reload(); await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 }); await wait(3500);
  ss = await scene(PID_K);
  check("A 새로고침해도 세 모델 그대로", JSON.stringify(asmSkus(ss)) === JSON.stringify([...SKUS].sort()) && ss.kitchen?.scope === "full", `${asmSkus(ss).join()} · ${ss.kitchen?.scope}`);
  await shot("a7_reload.png");

  // ---------- B. 벽 한 면 (새 프로젝트) ----------
  await open(PID_W);
  await page.$eval('[data-pf-scope="wall"]', (b) => b.click()); await wait(300);
  await pickWall(PID_W, "w3");
  await addSkus(["Z386MEE221"]);
  await runPlans();
  await page.$eval(".pfl-cards .pfl-card", (c) => c.click()); await page.waitForSelector("[data-pf-apply]", { timeout: 60000 }); await wait(800);
  await page.$eval("[data-pf-apply]", (b) => b.click()); await wait(5000);
  const b0 = runsBy(await scene(PID_W));
  await page.$eval("#rePlans", (b) => b.click()); await wait(800);
  html = await page.$eval(".pfl-picked", (e) => e.innerText).catch(() => "");
  check("B 편집기에서 '배치안'으로 돌아가면 앞 가전 목록이 남아 있다", html.includes("선택한 가전 1개"), html.replace(/\n/g, " | "));
  await page.$$eval("[data-pf-drop]", (bs) => bs.forEach((b) => b.click())); await wait(200);
  await page.$eval('[data-pf-scope="wall"]', (b) => b.click()).catch(() => {});
  await pickWall(PID_W, "w1");
  await addSkus(SKUS);
  await runPlans();
  const btnB = await page.$eval("[data-pf-run]", (b) => b.textContent);
  const cardsB = await page.$$eval(".pfl-cards .pfl-card", (els) => els.map((e) => e.innerText));
  check("B '이 벽 배치안 보기', 고른 벽만, 싱크대 경고 없음", btnB.includes("이 벽 배치안 보기") && cardsB.length && cardsB.every((t) => /벽 1:/.test(t) && !/벽 [234]:/.test(t) && !t.includes("싱크대")), cardsB.map((t) => t.split("\n")[1]).join(" / "));
  await shot("b1_wall_plans.png", "#runEd", ".pfl-count");
  await page.$eval(".pfl-cards .pfl-card", (c) => c.click()); await page.waitForSelector("[data-pf-apply]", { timeout: 60000 }); await wait(1500);
  await page.$eval("[data-pf-apply]", (b) => b.click()); await wait(6000);
  ss = await scene(PID_W);
  const b1 = runsBy(ss);
  check("B 고르지 않은 벽(벽 3) 세트는 적용 전후 같다", b0.w3 && b0.w3 === b1.w3);
  const req = await page.$eval("#runEd", (e) => e.innerText);
  check("B 적용 뒤 편집기에 '필수 싱크대'가 없다", !/싱크대/.test(req.split("\n").slice(0, 6).join(" ")) && ss.kitchen?.scope === "wall", ss.kitchen?.scope);
  await shot("b2_wall_applied.png");

  // ---------- C. 좁은 벽에 넷 ----------
  await open(PID_T);
  await page.$eval('[data-pf-scope="wall"]', (b) => b.click()); await wait(300);
  await pickWall(PID_T, "w2");
  await addSkus(TINY);
  await runPlans();
  html = await page.$eval("#runEd", (e) => e.innerText);
  const nC = await page.$$eval(".pfl-cards .pfl-card", (els) => els.length);
  check("C 다 안 들어가면 빈 화면 대신 까닭, 전체 안 0개", nC === 0 && /한꺼번에 놓을 자리가 없어요/.test(html), html.split("\n").filter((l) => l.includes("자리")).slice(0, 2).join(" / "));
  const parts = await page.$$eval(".pfl-part .pfl-card", (els) => els.map((e) => e.innerText));
  check("C 일부만 넣은 안은 따로, 빠진 모델과 까닭이 보인다, 다른 벽으로 옮기지 않는다", parts.every((t) => /빠짐/.test(t) && /벽 2:/.test(t) && !/벽 [134]:/.test(t)), `${parts.length}개`);
  await shot("c1_tiny.png", "#runEd", ".pfl-count, .pfl-msg");

  // ---------- D. 기존 프로젝트 (캡처한 집 복사본): 다 안 들어가면 까닭 + 일부만 넣은 안은 직접 골라야 적용 ----------
  await open(PID_X);
  await page.$eval('[data-pf-scope="kitchen"]', (b) => b.click()); await wait(300);
  await pickWall(PID_X, "w1");
  await addSkus(SKUS);
  await runPlans();
  html = await page.$eval("#runEd", (e) => e.innerText);
  const nD = await page.$$eval(".pfl-cards .pfl-card", (els) => els.length);
  const pD = await page.$$eval(".pfl-part .pfl-card", (els) => els.length);
  check("D 기존 집: 결과를 숨기지 않는다 (전체 안 또는 까닭 + 일부만 넣은 안)", nD > 0 || (/한꺼번에 놓을 자리가 없어요/.test(html) && pD > 0), `전체 ${nD} · 일부 ${pD}`);
  await shot("d1_existing.png", "#runEd", ".pfl-count, .pfl-msg");
  if (!nD && pD) {
    const xb = await scene(PID_X);
    await page.$eval(".pfl-part .pfl-card", (c) => c.click()); await page.waitForSelector("[data-pf-apply]", { timeout: 60000 }); await wait(2000);
    const lab = await page.$eval("[data-pf-apply]", (b) => b.textContent);
    check("D 일부만 넣은 안은 버튼 이름이 다르고, 누르기 전에는 저장 안 됨", lab.includes("일부만") && JSON.stringify(await scene(PID_X)) === JSON.stringify(xb), lab);
    await shot("d2_partial_preview.png", null, ".pfl-card.on");
    await page.$eval("[data-pf-apply]", (b) => b.click()); await wait(6000);
    await page.reload(); await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 }); await wait(3500);
    const xs = await scene(PID_X);
    check("D 일부만 넣은 안 적용 → 새로고침 뒤에도 남음", asmSkus(xs).length >= 1, asmSkus(xs).join());
    await shot("d3_partial_reload.png");
  }

  check("페이지 오류 없음", errors.length === 0, errors.slice(0, 3).join(" || "));
  await browser.close();
  console.log(failed ? `\n${failed}개 실패` : "\n모두 통과");
  process.exit(failed ? 1 : 0);
})();
