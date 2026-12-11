// 커튼 편집기 흐름 점검 (docs/curtain-double-2026-12-09.md 편집기 검수 ①②③⑤⑥). 서버를 켠 뒤 실행:
//   uv run lgb-api            (다른 창)
//   node tests/e2e/curtain_flow.js [http://localhost:8000]
// Playwright가 필요하다: npm i -g playwright && npx playwright install chromium
// 샘플 집(data/samples/apt_living_kitchen.usdz): 창 win1 2.8 m(동쪽 벽), win2 1.0 m(북쪽 벽), 문 d1
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const ROOT = path.resolve(__dirname, "../..");
const results = [];
const check = (name, ok, info = "") => {
  results.push({ name, ok: !!ok, info });
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`);
};
const safe = (s) => String(s).replace(/([?&]t=)[^&\s"']+/g, "$1[redacted]");

(async () => {
  const form = new FormData();
  form.append("file", new Blob([fs.readFileSync(path.join(ROOT, "data/samples/apt_living_kitchen.usdz"))]), "apt_living_kitchen.usdz");
  form.append("name", "커튼 e2e");
  const made = await (await fetch(BASE + "/api/projects", { method: "POST", body: form })).json();
  const pid = made.project_id, url = `${BASE}/#/c/${pid}?t=${made.share_token}`;

  // 프레임마다 노드를 적으므로 그래픽 카드로 그린다 (기본 헤드리스는 소프트웨어로 그려 3.5초 동안 한 프레임도 안 나왔다)
  const browser = await chromium.launch({ args: ["--ignore-gpu-blocklist", "--enable-gpu", "--use-angle=d3d11"] });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  const wait = (ms) => page.waitForTimeout(ms);
  const at = (xz, y) => page.evaluate(([p, h]) => window.__lgbToScreen(p, h), [xz, y]);
  const clickAt = async (xz, y) => { const [x, yy] = await at(xz, y); await page.mouse.click(x, yy); };
  const curtains = () => page.evaluate(() => window.__lgbCurtains().map((c) => ({ ...c })));
  const open = async () => {
    await page.goto(url);
    // 막 올린 스캔은 변환·장면 만들기를 기다린 뒤 커튼 패널이 그려진다 (이 PC에서 30~55초)
    await page.waitForFunction(() => typeof window.__lgbCurtains === "function" && document.querySelector("#curtainLib section"), null, { timeout: 90000 });
    for (const label of ["나중에 할게요", "건너뛰기"]) {
      const b = page.getByRole("button", { name: label });
      if (await b.isVisible().catch(() => false)) await b.click();
    }
    await page.click('#libTabs [data-tab="decor"]');
    await page.evaluate(() => {
      window.__toasts = [];
      new MutationObserver(() => {
        const s = document.querySelector("#toast, .toast")?.textContent?.trim();
        if (s && window.__toasts.at(-1) !== s) window.__toasts.push(s);
      }).observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true });
    });
  };
  // 한 번 여닫는 동안 프레임마다 GLB 노드 위치·모임 정도를 적는다 (순간이동·되돌아감·숨김이 없어야 한다)
  const record = (id, ms) => page.evaluate(([cid, dur]) => new Promise((done, fail) => {
    const rec = [], t0 = performance.now();
    const tick = (t) => {
      try {
        const i = window.__lgbCurtainInfo(cid), a = window.__lgbCurtainNode(cid, "Inner_L_M00"), b = window.__lgbCurtainNode(cid, "Outer_L_M00");
        rec.push({ t, fi: i.inner, fo: i.outer, xi: a.x, xo: b.x, yi: a.y, zi: a.z, v: a.visible && b.visible });
      } catch (e) { fail(e); return; } // rAF 안에서 난 오류는 그냥 두면 기록이 끝나지 않고 멈춘다
      if (t - t0 < dur) requestAnimationFrame(tick); else done(rec);
    };
    requestAnimationFrame(tick);
  }), [id, ms]);
  const smooth = (rec, key) => {
    let sign = 0, flips = 0, step = 0;
    for (let k = 1; k < rec.length; k++) {
      const d = rec[k][key] - rec[k - 1][key], s = Math.sign(d);
      if (s && sign && s !== sign) flips++;
      if (s) sign = s;
      step = Math.max(step, Math.abs(d));
    }
    return { flips, step };
  };
  // 순간이동 검사: 움직임은 시간 기준(다 여닫는 데 1.2초)이라 한 프레임 거리는 프레임 속도에 따라 달라진다
  // (헤드리스는 초당 약 20프레임, 한 프레임이 0.1~0.3초). 그래서 열림 정도로 본다: 처음 움직인 때부터 끝값까지 걸린 시간과
  // 한 프레임에 가장 크게 바뀐 양. 순간이동이면 한 프레임에 끝값으로 뛰어 시간이 0에 가깝다.
  const travel = (rec, key) => {
    const end = rec.at(-1)[key], k0 = rec.findIndex((r) => r[key] !== rec[0][key]), k1 = rec.findIndex((r) => r[key] === end);
    let jump = 0;
    for (let k = 1; k < rec.length; k++) jump = Math.max(jump, Math.abs(rec[k][key] - rec[k - 1][key]));
    return { ms: k0 < 0 ? 0 : rec[k1].t - rec[k0 - 1 < 0 ? 0 : k0 - 1].t, jump, fps: (rec.length - 1) / ((rec.at(-1).t - rec[0].t) / 1000) };
  };
  const calm = (m) => m.ms >= 900 && m.jump <= 0.35;
  const say = (m, s) => `${m.fps.toFixed(0)} fps, ${(m.ms / 1000).toFixed(2)}초에 걸쳐, 한 프레임 최대 ${m.jump.toFixed(2)}, 노드 되돌아감 ${s.flips}`;

  await open();

  // ① 창에만 단다: 벽·바닥을 누르면 안내만 하고 아무것도 안 생긴다
  await page.click("#curtainLib [data-ct-arm]");
  for (const [xz, y] of [[[7.8, 4.25], 1.6], [[4.2, 2.0], 0], [[1.2, 4.6], 1.05]]) { await clickAt(xz, y); await wait(400); }
  const toasts = await page.evaluate(() => window.__toasts);
  check("① 벽·바닥에는 안 달린다", (await curtains()).length === 0 && toasts.includes("창문을 골라 주세요"), toasts.join(" / "));
  await clickAt([7.8, 2.3], 1.2);
  await page.waitForFunction(() => window.__lgbCurtains().length === 1, null, { timeout: 10000 });
  let [A] = await curtains();
  const drawn = (id) => page.waitForFunction((cid) => !!window.__lgbCurtainInfo(cid) && !!window.__lgbCurtainNode(cid, "Inner_L_M00"), id, { timeout: 30000 });
  await drawn(A.curtain_id); // 저장 직후에는 GLB를 읽는 중이라 3D에 아직 없다
  check("① 2.8 m 창을 누르면 그 창에 달린다", A.target.kind === "opening" && A.target.id === "win1" && A.rail?.length_mm > 2800, `레일 ${A.rail?.length_mm} mm`);
  check("① 시공 확인 전으로 표시", A.installation_state === "unverified" && /시공 확인 전/.test(await page.textContent("#curtainLib")));

  // ② 속·겉·모두 여닫기: 실제 노드가 움직이고 저장 상태도 따로 남는다
  const press = async (key, ms = 3500) => { const rec = record(A.curtain_id, ms); await page.click(`#curtainLib [data-ct="${key}"]`); return rec; };
  let rec = await press("inner-open");
  let s = smooth(rec, "xi");
  let m = travel(rec, "fi");
  check("② 속만 열기: 속 노드만 순간이동 없이 움직인다", rec.at(-1).fi === 1 && rec.at(-1).fo === 0 && smooth(rec, "xo").step === 0 && s.flips === 0 && calm(m), say(m, s));
  check("② 높이·깊이 그대로, 숨김 없음", rec.every((r) => r.yi === rec[0].yi && r.zi === rec[0].zi && r.v));
  rec = await press("outer-open");
  s = smooth(rec, "xo");
  m = travel(rec, "fo");
  check("② 겉만 열기: 겉 노드만 순간이동 없이 움직인다", rec.at(-1).fo === 1 && smooth(rec, "xi").step === 0 && s.flips === 0 && calm(m), say(m, s));
  rec = await press("both-close");
  check("② 모두 닫기: 둘 다 끝까지", rec.at(-1).fi === 0 && rec.at(-1).fo === 0 && smooth(rec, "xi").flips === 0 && smooth(rec, "xo").flips === 0);
  rec = await press("outer-half");
  await wait(800);
  [A] = await curtains();
  check("② 겉 반 열기 저장", A.inner_open === 0 && A.outer_open === 0.5 && rec.at(-1).fo === 0.5);

  // ③ 폭이 다른 창 두 개: 1.0 m 창은 목록에서 고른다 (레일 길이·칸 수가 바뀐다, 늘리지 않는다)
  await page.click("#curtainLib [data-ct-close]");
  await page.selectOption("#curtainLib [data-ct-window]", "opening:win2");
  await page.click("#curtainLib [data-ct-place]");
  await page.waitForFunction(() => window.__lgbCurtains().length === 2, null, { timeout: 10000 });
  const B = (await curtains()).find((c) => c.target.id === "win2");
  await drawn(B.curtain_id);
  check("③ 1.0 m 창: 레일이 짧고 칸이 적다", B.rail.length_mm < A.rail.length_mm && B.panels.outer.L.count < A.panels.outer.L.count,
    `2.8 m ${A.rail.length_mm} mm·${A.panels.outer.L.count}칸 / 1.0 m ${B.rail.length_mm} mm·${B.panels.outer.L.count}칸`);

  // ⑤ A 창 색만 바꾼다
  await page.click("#curtainLib [data-ct-close]");
  await clickAt([7.62, 1.6], 1.3);
  await page.waitForFunction(() => document.querySelector("#curtainLib h3")?.textContent.includes("2.8"));
  await page.click('#curtainLib [data-ct-color="charcoal"]');
  await wait(1500);
  const colours = await page.evaluate(() => window.__lgbCurtainInfo().map((i) => [i.curtain_id, i.outer_color]));
  const saved = await curtains();
  check("⑤ A 창 겉만 차콜, B 창은 그대로", saved.find((c) => c.curtain_id === A.curtain_id).outer_color === "charcoal" && saved.find((c) => c.curtain_id === B.curtain_id).outer_color === "cream"
    && colours.find(([id]) => id === B.curtain_id)[1] === "#e8dcc3", JSON.stringify(colours));

  // ⑥ 새로 고침 뒤 그대로 (색·열림·창 연결), 처음 그릴 때부터 저장 값 (닫혔다 열리지 않는다)
  const before = JSON.stringify(saved.map((c) => [c.curtain_id, c.target, c.inner_open, c.outer_open, c.outer_color, c.rail?.length_mm]));
  await page.goto("about:blank");
  await open();
  await page.waitForFunction(() => (window.__lgbCurtainInfo() || []).length === 2 && window.__lgbCurtainInfo().every(Boolean));
  const first = await page.evaluate((id) => window.__lgbCurtainInfo(id), A.curtain_id);
  const after = JSON.stringify((await curtains()).map((c) => [c.curtain_id, c.target, c.inner_open, c.outer_open, c.outer_color, c.rail?.length_mm]));
  check("⑥ 새로 고침 뒤 저장 상태 그대로", after === before);
  check("⑥ 처음 그림부터 저장한 열림·색", first.outer === 0.5 && first.inner === 0 && first.outer_color === "#4b4946");

  check("콘솔 오류 없음", errors.length === 0, errors.slice(0, 3).map(safe).join(" | "));
  await browser.close();
  const failed = results.filter((r) => !r.ok).length;
  console.log(`\n${results.length - failed}/${results.length} PASS`);
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error("FAIL  " + safe(e.stack || e)); process.exit(1); });
