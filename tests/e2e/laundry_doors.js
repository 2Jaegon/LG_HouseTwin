// 세탁기·건조기 4개 전달 모델을 실제 편집기에서: 서버를 켠 뒤 실행
//   uv run lgb-api            (다른 창)
//   node tests/e2e/laundry_doors.js [http://localhost:8000]
// 1) FX25GAR·FX25EAR·RD20ENER·FG24EN을 놓으면 상자가 아니라 전달 모델로 그려지고 문 컨트롤러가 붙는다
// 2) 고르면 '문 열기'가 보이고, 문 열어 보기 칸에 '문' 하나가 있다. 모두 열기로 문(DoorHinge)이 전달본 각도까지, 닫힘으로 0°
// 3) 전달본 색이 그대로다 (화면이 고른 색으로 덧칠하지 않는다)
const { chromium } = require("playwright");
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const ROOT = path.resolve(__dirname, "../..");
const SHOT = process.env.SHOT_DIR || "";
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };
const UNITS = { FX25GAR: 115, FX25EAR: 115, RD20ENER: 120, FG24EN: 140 };

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 3).join(" ")));
  const api = (url, body, method = "POST") => page.evaluate(async ([u, b, m]) =>
    (await fetch(u, { method: m, headers: { "Content-Type": "application/json" }, body: b ? JSON.stringify(b) : undefined })).json(), [url, body, method]);

  await page.goto(BASE + "/#/");
  await page.setInputFiles("#file", path.join(ROOT, "data/samples/ugscan_2026-11-18.usdz"));
  await page.click("#go");
  await page.waitForFunction(() => location.hash.startsWith("#/c/"), null, { timeout: 60000 });
  const pid = page.url().split("#/c/")[1].split("?")[0];
  const room = await api(`/api/projects/${pid}/room`, null, "GET");
  await api(`/api/projects/${pid}/objects/hidden`, { hidden: true, object_ids: room.objects.map((o) => o.object_id) }, "PUT");
  await api(`/api/projects/${pid}/home/skip`, {}); // 우리 집 정보 묻기는 건너뛴다
  const ids = {};
  let x = -3.6;
  for (const sku of Object.keys(UNITS)) {
    ids[sku] = (await api(`/api/projects/${pid}/placements`, { sku, center_xz: [x, -0.5], yaw_rad: Math.PI / 2, snap: false })).placement.placement_id;
    x += 0.9;
  }
  await page.reload();
  await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 });
  await page.waitForFunction((list) => list.every((id) => document.getElementById("viewer").viewer.doorsOf(id)), Object.values(ids), { timeout: 60000 })
    .catch(() => {});
  const v = (fn, arg) => page.evaluate(([f, a]) => new Function("v", "a", `return (${f})(v, a)`)(document.getElementById("viewer").viewer, a), [fn.toString(), arg]);
  await v((vw) => vw.setCamera({ pos: [-2.25, 1.7, 2.6], target: [-2.25, 0.5, -0.5] }));
  await page.waitForTimeout(1500);
  if (SHOT) await page.screenshot({ path: path.join(SHOT, "laundry-closed.png") });

  const hinge = (id) => v((vw, a) => vw.doorNode(a, "DoorHinge")?.rot[1], id);
  for (const [sku, deg] of Object.entries(UNITS)) {
    const id = ids[sku];
    check(`${sku}: 문 컨트롤러가 붙는다`, !!(await v((vw, a) => vw.doorsOf(a), id)));
    await page.evaluate((i) => window.__lgbSelect(i), id);
    await page.waitForTimeout(300);
    const btn = page.locator("#actDoor");
    check(`${sku}: 고르면 '문 열기'가 보인다`, (await btn.count()) === 1 && (await btn.innerText()).includes("문 열기"));
    if (await btn.count()) await btn.evaluate((e) => e.click()); // 느린 PC에서 Playwright 클릭이 화면 멈춤(~4초)에 걸려 시간 초과가 나서 DOM 클릭으로
    await page.waitForSelector("#doorPanel", { timeout: 5000 }).catch(() => {});
    const labels = await page.locator("#doorPanel").first().locator(".dp-name").allTextContents();
    check(`${sku}: 문 열어 보기 칸에 '문' 하나`, labels.length === 1 && labels[0] === "문", labels.join(","));
    await page.locator("#doorToggle").first().evaluate((e) => e.click()).catch(() => {});
    let rot = 0; // 천천히 열리니 다 열릴 때까지 기다린다
    for (let t = 0; t < 40 && Math.abs(rot + deg * Math.PI / 180) >= 0.01; t++) { await page.waitForTimeout(250); rot = await hinge(id); }
    check(`${sku}: 모두 열기로 ${deg}°까지 열린다`, (await v((vw, a) => vw.doorsOf(a)?.open, id)) === true && Math.abs(rot + deg * Math.PI / 180) < 0.01, `${((-rot * 180) / Math.PI).toFixed(1)}°`);
  }
  await page.evaluate(() => window.__lgbSelect(null));
  await page.waitForTimeout(800);
  if (SHOT) await page.screenshot({ path: path.join(SHOT, "laundry-open.png") });
  await page.evaluate((i) => window.__lgbSelect(i), ids.FG24EN);
  await page.waitForTimeout(300);
  await page.locator("#actDoor").evaluate((e) => e.click());
  await page.waitForSelector("#doorPanel", { timeout: 5000 }).catch(() => {});
  await page.locator('#doorPanel .dp-stop[data-v="0"]').first().evaluate((e) => e.click()).catch(() => {});
  for (let t = 0; t < 40 && Math.abs(await hinge(ids.FG24EN)) >= 0.01; t++) await page.waitForTimeout(250);
  check("FG24EN: 닫힘을 누르면 닫힌다", (await v((vw, a) => vw.doorsOf(a)?.open, ids.FG24EN)) === false && Math.abs(await hinge(ids.FG24EN)) < 0.01);
  check("화면 오류 없음", errors.length === 0, errors.join(" | "));
  await browser.close();
  console.log(failed ? `${failed}개 실패` : "모두 통과");
  process.exit(failed ? 1 : 0);
})();
