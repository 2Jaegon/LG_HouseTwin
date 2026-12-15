// 왼쪽 도구 판 머리줄의 버튼(평면도에서 고치기·닫기 X·접기 ‹)이 가지런한지: 서버를 켠 뒤 실행
//   STORAGE_DIR=<빈 폴더> SHARE_GATE=0 API_PORT=8034 uv run lgb-api   (다른 창. 집 링크 없이 제품을 놓으려고 SHARE_GATE=0)
//   node tests/e2e/dock_head_buttons.js [http://localhost:8034] [스크린샷 폴더는 SHOT_DIR]
// 벽 고치기·영역·설비·조작키·고른 제품·살아 보기 판을 PC와 휴대폰 폭에서 열어 화면 픽셀로 잰다
// 1) X·‹ 그림이 버튼 한가운데 있다  2) 버튼끼리 높이·줄·모서리·간격이 같다
const { chromium } = require("playwright");
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8034";
const ROOT = path.resolve(__dirname, "../..");
const SHOT = process.env.SHOT_DIR || "";
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await chromium.launch({ ignoreDefaultArgs: ["--hide-scrollbars"] }); // 실제 창처럼 세로 스크롤바를 보인다 (스크롤바 폭만큼 간격이 벌어지던 것)
  const open = async (viewport, pid) => {
    const ctx = await browser.newContext({ viewport });
    await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
    await ctx.addInitScript(() => { setInterval(() => { for (const re of [/나중에 할게요/, /건너뛰기/]) { const b = [...document.querySelectorAll("button")].find((x) => re.test(x.textContent) && x.offsetParent); b?.click(); } }, 500); });
    const page = await ctx.newPage();
    // '평면도에서 고치기'는 도면으로 만든 집에만 나온다: 받은 집 정보의 출처만 도면으로 바꿔 보여 준다
    await page.route(new RegExp(`/api/projects/${pid}(\\?.*)?$`), async (r) => {
      if (r.request().method() !== "GET") return r.continue();
      const res = await r.fetch().catch(() => null); // 창을 닫는 중
      if (!res) return;
      if (res.status() !== 200) return r.fulfill({ response: res });
      const j = await res.json();
      j.scan = { ...(j.scan || {}), source: "floorplan_image" };
      return r.fulfill({ response: res, json: j });
    });
    const got = page.waitForResponse((r) => r.url().endsWith(`/api/projects/${pid}/room`), { timeout: 90000 }); // 집을 받기 전에 벽 고치기를 누르지 않게
    await page.goto(`${BASE}/#/c/${pid}`, { waitUntil: "domcontentloaded" });
    await page.waitForFunction(() => document.getElementById("viewer")?.viewer, null, { timeout: 60000 });
    await page.waitForFunction(() => document.querySelectorAll("#lib li").length > 0, null, { timeout: 90000 });
    await got;
    await page.waitForTimeout(3000);
    return page;
  };

  // 버튼 안쪽에서 바탕과 다른 픽셀을 모아 그림의 가운데를 구하고, 버튼 가운데와의 차이(px)를 준다
  const inkOff = async (page, sel) => {
    const r = await page.evaluate((q) => { const b = document.querySelector(q).getBoundingClientRect(); return { x: b.x, y: b.y, width: b.width, height: b.height }; }, sel); // 카드가 다시 그려져도 지금 버튼을 잰다
    const png = (await page.screenshot({ clip: r })).toString("base64");
    return page.evaluate(async ([b64, w, h]) => {
      const img = new Image(); img.src = "data:image/png;base64," + b64; await img.decode();
      const c = document.createElement("canvas"); c.width = img.width; c.height = img.height;
      const g = c.getContext("2d"); g.drawImage(img, 0, 0);
      const d = g.getImageData(0, 0, c.width, c.height).data, k = 4; // 테두리 4px은 뺀다
      let x0 = 1e9, x1 = -1, y0 = 1e9, y1 = -1;
      for (let y = k; y < c.height - k; y++) for (let x = k; x < c.width - k; x++) {
        const i = (y * c.width + x) * 4;
        if (d[i] + d[i + 1] + d[i + 2] < 450) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
      }
      return x1 < 0 ? null : [(x0 + x1 + 1) / 2 - w / 2, (y0 + y1 + 1) / 2 - h / 2].map((v) => Math.round(v * 10) / 10);
    }, [png, r.width, r.height]);
  };

  const measure = async (page, name, icons, texts = []) => {
    await page.mouse.move(700, 5); await page.waitForTimeout(400);
    if (SHOT) await page.screenshot({ path: path.join(SHOT, name.replace(/[ ·]/g, "_") + ".png") });
    const all = [...texts, ...icons];
    for (const s of all) if (!(await page.locator(s).isVisible().catch(() => false))) { check(`${name}: ${s} 보임`, false); return; }
    for (const s of icons) { const o = await inkOff(page, s); check(`${name}: ${s} 그림이 가운데`, !!o && Math.abs(o[0]) <= 1 && Math.abs(o[1]) <= 1, JSON.stringify(o)); }
    const b = await page.evaluate((ss) => ss.map((s) => { const e = document.querySelector(s), r = e.getBoundingClientRect(), c = getComputedStyle(e); return { s, x: r.x, r: r.right, y: r.y, w: r.width, h: r.height, rad: c.borderRadius, bc: c.borderTopColor, bw: c.borderTopWidth }; }), all);
    const same = (k, tol = 0.6) => b.every((q) => (typeof q[k] === "number" ? Math.abs(q[k] - b[0][k]) <= tol : q[k] === b[0][k]));
    const list = (k) => b.map((q) => (typeof q[k] === "number" ? Math.round(q[k] * 10) / 10 : q[k])).join(" / ");
    check(`${name}: 높이가 같다`, same("h"), list("h"));
    check(`${name}: 한 줄에 선다`, same("y"), list("y"));
    check(`${name}: 모서리·테두리가 같다`, same("rad") && same("bc") && same("bw"), `${list("rad")} · ${list("bc")}`);
    const gaps = b.slice(1).map((q, i) => Math.round((q.x - b[i].r) * 10) / 10);
    check(`${name}: 간격이 8px`, gaps.every((g) => Math.abs(g - 8) <= 0.6), gaps.join(" / "));
  };

  const fd = new FormData();
  fd.append("file", new Blob([require("fs").readFileSync(path.join(ROOT, "data/samples/ugscan_2026-11-18.usdz"))]), "home.usdz");
  fd.append("scanned_by", "customer");
  const pid = (await (await fetch(BASE + "/api/projects", { method: "POST", body: fd })).json()).project_id;
  const room = await (await fetch(`${BASE}/api/projects/${pid}/room`)).json();

  const send = (url, method, body) => fetch(BASE + url, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then((x) => x.json());
  await send(`/api/projects/${pid}/objects/hidden`, "PUT", { hidden: true, object_ids: room.objects.map((o) => o.object_id) }); // 빈 방에 하나만
  const put = (await send(`/api/projects/${pid}/placements`, "POST", { sku: "G646GBB031", center_xz: [-2.4, 0], yaw_rad: Math.PI / 2, snap: false })).placement;

  for (const [who, viewport] of [["PC", { width: 1440, height: 900 }], ["휴대폰", { width: 390, height: 844 }]]) {
    const page = await open(viewport, pid);
    const errors = [];
    page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 4).join(" ")));
    const press = (sel) => page.evaluate((s) => document.querySelector(s).click(), sel);

    await press("#wallFixBtn"); await page.waitForTimeout(800);
    await measure(page, `${who} 벽 고르기`, ["#wmClose", "#dockFold"]);
    let ok = false;
    for (const w of room.walls) {
      const p = await page.evaluate((c) => document.getElementById("viewer").viewer.toScreen(c, 1.2), [(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2]);
      if (!p || !(await page.evaluate(([x, y]) => document.elementFromPoint(x, y)?.tagName === "CANVAS", p))) continue;
      await page.mouse.click(...p); await page.waitForTimeout(900);
      if (await page.locator("#wmPlan").count()) { ok = true; break; }
    }
    check(`${who} 벽 카드가 열린다`, ok);
    if (ok) await measure(page, `${who} 벽 카드`, ["#wmClose", "#dockFold"], ["#wmPlan"]);
    await press("#wmClose"); await page.waitForTimeout(600);

    await press("#pinBtn"); await page.waitForTimeout(1500);
    const plan = (await page.locator("#hpPlanView").count()) ? ["#hpPlanView"] : [];
    await measure(page, `${who} 영역·설비`, ["#hpClose", "#dockFold"], plan);
    if (await page.locator("#hpClose").count()) await press("#hpClose");
    await page.waitForTimeout(600);

    if (who === "PC") {
      await press("#keysBtn"); await page.waitForTimeout(600);
      await measure(page, `${who} 조작키`, ["#keysClose", "#dockFold"]);
      await press("#keysClose"); await page.waitForTimeout(400);
    }
    const p = await page.evaluate((c) => document.getElementById("viewer").viewer.toScreen(c, 0.5), put.center_xz);
    await page.mouse.click(...p); await page.waitForTimeout(1500);
    await measure(page, `${who} 고른 제품`, ["#inspClose", "#dockFold"]);
    // 제목 '고른 제품'은 #insp 맨 위 60px 머리(::before)의 가운데에 선다: 그 가운데와 버튼 가운데가 같은 높이인지
    const t = await page.evaluate(() => { const b = document.getElementById("inspClose").getBoundingClientRect(); return [document.getElementById("insp").getBoundingClientRect().y + 30, b.y + b.height / 2]; });
    check(`${who} 고른 제품: 제목과 버튼이 한 줄`, Math.abs(t[0] - t[1]) <= 1, t.join(" / "));
    await press("#inspClose"); await page.waitForTimeout(600);
    await press('[data-sim="wifi"]'); await page.waitForTimeout(2500);
    await measure(page, `${who} 살아 보기`, ["#simFold"]);
    await press("#simFold"); await page.waitForTimeout(600);
    if (SHOT) await page.screenshot({ path: path.join(SHOT, `${who}_살아_보기_접음.png`) });
    check(`${who} 페이지 오류 없음`, !errors.length, errors.join(" | "));
    await page.context().close();
  }
  await browser.close();
  console.log(failed ? `${failed}개 실패` : "모두 통과");
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
