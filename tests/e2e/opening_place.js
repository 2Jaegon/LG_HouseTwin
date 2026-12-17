// 창·문 모드 점검 (지예 12-16: 창·문 배치는 벽 고치기가 아니라 따로, 가전·가구 배치처럼)
//   STORAGE_DIR=<빈 폴더> SHARE_GATE=0 CATALOG_INCLUDE_DEMO=1 uv run python tests/e2e/area_zones_server.py 8037   (다른 창)
//   node tests/e2e/opening_place.js http://127.0.0.1:8037   (스크린샷 폴더는 SHOT_DIR)
// 창·문 카드에 벽 정보가 없는지, 창을 고르면 벽 위에 자리가 따라오고 누르면 그 자리에 들어가는지,
// 넣은 창이 바로 골라져 테두리·끌기로 고쳐지는지, 벽 고치기 카드에는 창·문이 없는지 본다.
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); } // playwright-core면 CHROME_PATH로 깔린 크롬을 쓴다
const { chromium } = pw;
const fs = require("fs"), path = require("path");

const BASE = process.argv[2] || "http://127.0.0.1:8037";
const SHOT = process.env.SHOT_DIR || "";
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const req = async (p, opt = {}) => { const r = await fetch(BASE + p, { ...opt, headers: opt.form ? {} : { "content-type": "application/json" } }); return r.json(); };
  const fd = new FormData();
  fd.append("file", new Blob([fs.readFileSync(path.join(__dirname, "out", "area_zones_plan.png"))], { type: "image/png" }), "plan.png");
  const pid = (await req("/api/projects/from-plan", { method: "POST", body: fd, form: true })).project_id;
  await req(`/api/projects/${pid}/home/skip`, { method: "POST", body: "{}" });
  const getRoom = () => req(`/api/projects/${pid}/room`);

  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  await ctx.addInitScript(() => { setInterval(() => { for (const re of [/나중에 할게요/, /건너뛰기/]) { const b = [...document.querySelectorAll("button")].find((x) => re.test(x.textContent) && x.offsetParent); b?.click(); } }, 500); });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 3).join(" ")));
  const shot = async (n) => { if (SHOT) await page.screenshot({ path: path.join(SHOT, `${n}.png`) }); };
  await page.goto(`${BASE}/#/c/${pid}`, { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.getElementById("viewer")?.viewer, null, { timeout: 60000 });
  await page.waitForFunction(() => document.querySelectorAll("#lib li").length > 0, null, { timeout: 90000 });
  await page.waitForTimeout(4000);
  const toScreen = (c, y = 0) => page.evaluate(([c, y]) => document.getElementById("viewer").viewer.toScreen(c, y), [c, y]);
  const frame = () => page.evaluate(() => document.getElementById("viewer").viewer.edgeFrameInfo());
  const card = () => page.evaluate(() => document.querySelector(".wm-head")?.closest(".wm")?.textContent || "");
  const room0 = await getRoom();

  // ---- 창·문 모드 켜기: 벽 정보 없이 넣을 창·문 목록부터 ----
  await page.click("#opFixBtn"); await page.waitForTimeout(600);
  const c0 = await card();
  check("창·문 카드: 제목이 창·문이고 벽 길이·두께·옮기기·철거가 없다", /창·문/.test(c0) && !/두께|옮기기|철거|평면도에서 고치기/.test(c0), c0.slice(0, 80));
  check("창·문 카드: 넣을 창 4가지와 문이 있다", (await page.locator("[data-op-arm]").count()) === 5);
  check("벽 고치기는 꺼져 있다", (await page.getAttribute("#wallFixBtn", "aria-pressed")) !== "true" && (await page.getAttribute("#opFixBtn", "aria-pressed")) === "true");

  // ---- 일반 창을 들고 벽 위로: 자리가 따라온다 ----
  await page.click('[data-op-arm="2"]'); await page.waitForTimeout(300);
  check("고른 창 칸이 눌린 채로 보인다", (await page.getAttribute('[data-op-arm="2"]', "aria-pressed")) === "true");
  let target = null, ghost = null;
  const empty = room0.walls.filter((w) => !room0.openings.some((o) => o.wall_id === w.wall_id) && Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) > 2.5);
  for (const w of [...empty, ...room0.walls]) {
    for (const t of [0.5, 0.35, 0.65]) {
      const p = [w.start[0] + (w.end[0] - w.start[0]) * t, w.start[1] + (w.end[1] - w.start[1]) * t];
      const s = await toScreen(p, 1.3);
      if (!s || s[0] < 380 || s[0] > 1100 || s[1] < 80 || s[1] > 860) continue;
      await page.mouse.move(s[0] - 4, s[1]); await page.mouse.move(...s); await page.waitForTimeout(150);
      const f = await frame();
      if (f?.key === "new-op") { target = s; ghost = f; break; }
    }
    if (ghost) break;
  }
  check("벽 위에 마우스를 올리면 넣을 창 테두리가 보인다 (손잡이 없이)", !!ghost && ghost.edges.length === 0 && Math.round(ghost.rect.r - ghost.rect.l) === 1500, JSON.stringify(ghost));
  if (target) {
    await page.mouse.move(target[0] + 60, target[1]); await page.waitForTimeout(150);
    const moved = await frame();
    check("마우스를 옮기면 테두리도 따라간다", !!moved && Math.abs(moved.rect.l - ghost.rect.l) > 20, `${ghost?.rect.l} → ${moved?.rect.l}`);
    ghost = moved || ghost;
    await shot("op-ghost");
    await page.mouse.click(target[0] + 60, target[1]); await page.waitForTimeout(2500);
  }
  const room1 = await getRoom();
  const added = room1.openings.filter((o) => !room0.openings.some((q) => q.opening_id === o.opening_id));
  check("누르면 창이 하나 들어간다", added.length === 1 && added[0].type === "window", JSON.stringify(added.map((o) => [o.wall_id, o.offset_m, o.width_m])));
  const nw = added[0];
  check("보여 준 자리에 들어간다 (1 cm 안)", !!nw && !!ghost && Math.abs(nw.offset_m * 1000 - ghost.rect.l) <= 10, `${nw?.offset_m} vs ${ghost?.rect.l}`);
  const f1 = await frame();
  check("넣은 창이 바로 골라져 네 변 테두리 손잡이가 나온다", !!nw && f1?.key === nw.opening_id && f1.edges.length === 4, JSON.stringify(f1));
  check("고른 창 칸: 위치 조정·디자인 탭과 맨 아래 삭제 (지예 12-16)", (await page.locator("[data-op-tab]").count()) === 2 && ((await page.textContent("#wmOpGone")) || "").trim() === "삭제");
  check("위치 조정 탭: 그림 위 폭·옆 높이·창 아래 칸에 지금 크기", (await page.inputValue('.op-fig [data-endmm="w"]')) === String(Math.round(nw?.width_m * 1000)) && (await page.inputValue('.op-fig [data-endmm="h"]')) === String(Math.round(nw?.height_m * 1000)));
  // 지예 12-16: 높이를 낮추면 그림이 넓어져 폭이 는 것처럼 보였다. 그림 폭·저장된 폭 둘 다 그대로여야 한다
  const figW = () => page.evaluate(() => document.querySelector(".op-shape")?.getBoundingClientRect().width);
  const fw0 = await figW(), h0 = Number(await page.inputValue('.op-fig [data-endmm="h"]'));
  await page.fill('.op-fig [data-endmm="h"]', String(h0 - 400)); await page.waitForTimeout(200);
  const fwTyping = await figW();
  await page.press('.op-fig [data-endmm="h"]', "Enter"); await page.waitForTimeout(2000);
  const lowered = (await getRoom()).openings.find((o) => o.opening_id === nw?.opening_id);
  check("높이를 400 낮춰도 그림 폭·저장된 폭은 그대로, 높이만 준다", Math.abs(fwTyping - fw0) < 1 && Math.abs((await figW()) - fw0) < 1 && Math.abs(lowered?.width_m - nw?.width_m) < 0.001 && Math.abs(lowered?.height_m * 1000 - (h0 - 400)) < 2,
    `fig ${fw0}→${fwTyping}→${await figW()} · w ${nw?.width_m}→${lowered?.width_m} · h ${lowered?.height_m}`);
  await shot("op-lowered");
  await page.fill('.op-fig [data-endmm="h"]', String(h0)); await page.press('.op-fig [data-endmm="h"]', "Enter"); await page.waitForTimeout(2000); // 아래 끌기 점검은 원래 크기 기준
  await page.click('[data-op-tab="design"]'); await page.waitForTimeout(400);
  check("디자인 탭: 창 종류 4가지", (await page.locator("[data-wm-style]").count()) === 4 && (await page.locator("#wmOpGone").count()) === 1);
  await page.click('[data-op-tab="pos"]'); await page.waitForTimeout(400);
  check("넣은 뒤에는 든 창이 없다", (await page.locator('[data-op-arm][aria-pressed="true"]').count()) === 0);
  await shot("op-placed");

  // ---- 넣은 창 가운데를 잡고 벽 따라 끌기 ----
  if (nw) {
    const w = room1.walls.find((x) => x.wall_id === nw.wall_id), L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]);
    const u = [(w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L], mid = nw.offset_m + nw.width_m / 2;
    const at = (a) => [w.start[0] + u[0] * a, w.start[1] + u[1] * a];
    const dir = mid + 0.6 + nw.width_m / 2 < L - 0.2 ? 1 : -1;
    const a = await toScreen(at(mid), nw.sill_m + nw.height_m / 2), b = await toScreen(at(mid + dir * 0.5), nw.sill_m + nw.height_m / 2);
    await page.mouse.move(...a); await page.mouse.down();
    for (let i = 1; i <= 10; i++) await page.mouse.move(a[0] + ((b[0] - a[0]) * i) / 10, a[1] + ((b[1] - a[1]) * i) / 10);
    await page.mouse.up(); await page.waitForTimeout(2500);
    const after = (await getRoom()).openings.find((o) => o.opening_id === nw.opening_id);
    check("가운데를 잡고 끌면 벽을 따라 옮겨진다", Math.abs(after.offset_m - nw.offset_m - dir * 0.5) < 0.08, `${nw.offset_m} → ${after.offset_m}`);
    // 다른 벽 위로 끌어 놓으면 그 벽으로 (지예 12-16: 옆벽 문이 앞뒤로만 움직였다)
    const busy = new Set((await getRoom()).openings.map((o) => o.wall_id));
    let moved = null;
    for (const v of room1.walls.filter((x) => x.wall_id !== nw.wall_id && !busy.has(x.wall_id) && Math.hypot(x.end[0] - x.start[0], x.end[1] - x.start[1]) > 2.5)) {
      const c = await toScreen([(v.start[0] + v.end[0]) / 2, (v.start[1] + v.end[1]) / 2], 1.4);
      if (!c || c[0] < 380 || c[0] > 1400 || c[1] < 100 || c[1] > 860) continue;
      const a2 = await toScreen(at(after.offset_m + nw.width_m / 2), nw.sill_m + nw.height_m / 2);
      await page.mouse.move(...a2); await page.mouse.down();
      for (let i = 1; i <= 12; i++) await page.mouse.move(a2[0] + ((c[0] - a2[0]) * i) / 12, a2[1] + ((c[1] - a2[1]) * i) / 12);
      await page.mouse.up(); await page.waitForTimeout(2500);
      moved = (await getRoom()).openings.find((o) => o.opening_id === nw.opening_id);
      if (moved.wall_id !== nw.wall_id) { check("다른 벽 위로 끌어 놓으면 그 벽으로 옮겨진다", moved.wall_id === v.wall_id, `${nw.wall_id} → ${moved.wall_id}`); break; }
    }
    if (!moved || moved.wall_id === nw.wall_id) check("다른 벽 위로 끌어 놓으면 그 벽으로 옮겨진다", false, "화면에 맞는 빈 벽이 없거나 안 옮겨짐");
    await page.keyboard.press("Control+z"); await page.waitForTimeout(2500);
    check("되돌리면 원래 벽으로", (await getRoom()).openings.find((o) => o.opening_id === nw.opening_id)?.wall_id === nw.wall_id);
  }

  // ---- 고른 창 정보·복사·붙여넣기 (지예 12-17) ----
  if (nw) {
    const info = await page.evaluate(() => document.querySelector(".op-info")?.textContent || "");
    check("고른 창 정보: 종류와 크기가 보인다", /종류/.test(info) && /크기/.test(info) && /미닫이|고정/.test(info), info);
    const src = (await getRoom()).openings.find((o) => o.opening_id === nw.opening_id);
    await page.keyboard.press("Control+c"); await page.waitForTimeout(400);
    check("Ctrl+C 뒤 넣기 칸에 붙여넣기가 생긴다", (await page.locator('[data-op-arm="clip"]').count()) === 1);
    await page.keyboard.press("Control+v"); await page.waitForTimeout(400);
    check("Ctrl+V로 복사한 창을 든다", (await page.getAttribute('[data-op-arm="clip"]', "aria-pressed")) === "true");
    const before = await getRoom(), busy = new Set(before.openings.map((o) => o.wall_id));
    let at = null, g = null;
    for (const w of before.walls.filter((x) => !busy.has(x.wall_id) && Math.hypot(x.end[0] - x.start[0], x.end[1] - x.start[1]) > 2.5)) {
      const s = await toScreen([(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2], 1.3);
      if (!s || s[0] < 380 || s[0] > 1100 || s[1] < 80 || s[1] > 860) continue;
      await page.mouse.move(s[0] - 4, s[1]); await page.mouse.move(...s); await page.waitForTimeout(150);
      const f = await frame();
      if (f?.key === "new-op") { at = s; g = f; break; }
    }
    check("붙여넣을 창이 마우스를 따라 벽 위에 같은 크기로 보인다", !!g && Math.round(g.rect.r - g.rect.l) === Math.round(src.width_m * 1000) && Math.round(g.rect.t - g.rect.b) === Math.round(src.height_m * 1000), JSON.stringify(g?.rect));
    if (at) { await page.mouse.click(...at); await page.waitForTimeout(2500); }
    const pasted = (await getRoom()).openings.filter((o) => !before.openings.some((q) => q.opening_id === o.opening_id));
    const p0 = pasted[0];
    check("누르면 같은 창이 그 벽에 들어간다 (폭·높이·창 아래·종류)", pasted.length === 1 && p0.type === src.type && Math.abs(p0.width_m - src.width_m) < 0.001 && Math.abs(p0.height_m - src.height_m) < 0.001 && Math.abs(p0.sill_m - src.sill_m) < 0.001 && (p0.style || null) === (src.style || null),
      JSON.stringify([src, p0].map((o) => o && [o.wall_id, o.width_m, o.height_m, o.sill_m, o.style])));
    check("붙여넣은 창이 골라진다", (await frame())?.key === p0?.opening_id);
    await page.click("#wmOpCopy"); await page.waitForTimeout(300);
    check("복사 단추도 붙여넣기 칸을 남긴다", (await page.locator('[data-op-arm="clip"]').count()) === 1);
    await page.keyboard.press("Control+z"); await page.waitForTimeout(2500);
    check("되돌리면 붙여넣은 창이 빠진다", !(await getRoom()).openings.some((o) => o.opening_id === p0?.opening_id));
    await shot("op-pasted");
  }

  // ---- Esc: 든 것만 내려놓고 모드는 그대로 ----
  await page.click('[data-op-arm="door"]'); await page.waitForTimeout(300);
  await page.keyboard.press("Escape"); await page.waitForTimeout(300);
  check("Esc는 든 문만 내려놓고 창·문 모드는 켜 둔다", (await page.locator('[data-op-arm][aria-pressed="true"]').count()) === 0 && (await page.getAttribute("#opFixBtn", "aria-pressed")) === "true");

  // ---- 벽 고치기 카드에는 창·문이 없다 ----
  await page.click("#wallFixBtn"); await page.waitForTimeout(600);
  if (target) { await page.mouse.click(target[0] + 200, target[1] - 120); await page.waitForTimeout(800); }
  const c1 = await card();
  check("벽 고치기 카드에 창·문 넣기·없애기·문 디자인이 없다", /벽 고치기/.test(c1) && !/창·문 넣기|없애기|문 디자인|경첩/.test(c1) && !(await page.locator("[data-op-arm], #wmOpGone, #wmOpDoor").count()), c1.slice(0, 120));
  await shot("wall-card");

  // ---- 휴대폰: 창·문 단추가 보이고 카드가 열린다 ----
  await page.keyboard.press("Escape");
  await page.setViewportSize({ width: 390, height: 844 }); await page.waitForTimeout(1200);
  const btn = page.locator("#opFixBtn");
  await btn.scrollIntoViewIfNeeded().catch(() => {});
  check("휴대폰: 창·문 단추가 보인다", await btn.isVisible());
  await btn.click(); await page.waitForTimeout(800);
  check("휴대폰: 창·문 카드가 열린다", (await page.locator("[data-op-arm]").count()) === 6 && await page.locator('[data-op-arm="0"]').isVisible()); // 넣을 창 넷·문·붙여넣기(앞에서 복사함)
  await shot("phone-op");

  check("화면 오류 없음", !errors.length, errors.join(" | ").slice(0, 400));
  await browser.close();
  console.log(failed ? `실패 ${failed}` : "모두 통과");
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
