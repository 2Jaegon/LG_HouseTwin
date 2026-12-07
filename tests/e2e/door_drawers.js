// 김치냉장고 서랍·광파오븐 트레이를 하나씩 여닫기: 서버를 켠 뒤 실행
//   uv run lgb-api            (다른 창)
//   node tests/e2e/door_drawers.js [http://localhost:8000]
// 1) 김치냉장고(Z386GBB221) 문 칸에 '서랍 2개'가 있고, 가운데 서랍만 빼면 그 서랍만 나온다 (문·아래 서랍은 그대로)
// 2) 광파오븐(MLJ39HW) 문 칸에 '트레이'가 있고, 트레이를 빼면 문이 먼저 내려가고 트레이가 0.2 m 나온다
// 3) 문을 닫음으로 올리면 트레이가 먼저 들어간다
const { chromium } = require("playwright");
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const ROOT = path.resolve(__dirname, "../..");
const SHOT = process.env.SHOT_DIR || "";
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };
const KIMCHI = "Z386GBB221", OVEN = "MLJ39HW";
const dist = (a, b) => Math.hypot(...a.map((x, i) => x - b[i]));

(async () => {
  const browser = await chromium.launch({ args: ["--ignore-gpu-blocklist", "--enable-gpu", "--use-angle=d3d11"] }); // 소프트웨어로 그리면 몇 초에 한 장이라 문이 안 움직인다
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
  await page.waitForFunction(() => location.hash.startsWith("#/c/"), null, { timeout: 90000 });
  const pid = page.url().split("#/c/")[1].split("?")[0];
  const room = await api(`/api/projects/${pid}/room`, null, "GET");
  await api(`/api/projects/${pid}/objects/hidden`, { hidden: true, object_ids: room.objects.map((o) => o.object_id) }, "PUT");
  await api(`/api/projects/${pid}/home/skip`, {});
  const put = async (sku, x) => (await api(`/api/projects/${pid}/placements`, { sku, center_xz: [x, -0.5], yaw_rad: Math.PI / 2, snap: false })).placement.placement_id;
  const K = await put(KIMCHI, -3.0), O = await put(OVEN, -1.8);
  await page.reload();
  await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 });
  await page.waitForFunction((l) => l.every((id) => document.getElementById("viewer").viewer.doorsOf(id)), [K, O], { timeout: 90000 }).catch(() => {});
  const v = (fn, arg) => page.evaluate(([f, a]) => new Function("v", "a", `return (${f})(v, a)`)(document.getElementById("viewer").viewer, a), [fn.toString(), arg]);
  await v((vw) => vw.setCamera({ pos: [-2.4, 1.6, 2.2], target: [-2.4, 0.6, -0.5] }));
  await page.waitForTimeout(1200);
  const node = (id, part) => v((vw, a) => vw.doorNode(a[0], a[1]), [id, part]);
  const until = async (fn, ms = 15000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { if (await fn()) return true; await page.waitForTimeout(250); } return false; };
  const openPanel = async (id) => {
    await page.evaluate((i) => window.__lgbSelect(i), id);
    await page.waitForTimeout(400);
    await page.locator("#actDoor").evaluate((e) => e.click()); // 느린 PC에서 화면 멈춤에 걸리지 않게 DOM 클릭
    await page.waitForSelector("#doorPanel", { timeout: 5000 }).catch(() => {});
    const more = page.locator("#doorPanel .dp-more").first();
    if ((await more.count()) && !(await more.evaluate((d) => d.open))) await more.evaluate((d) => { d.open = true; });
  };
  const press = (part, v0) => page.locator(`#doorPanel .dp-stop[data-part="${part}"][data-v="${v0}"]`).first().evaluate((e) => e.click());
  const names = () => page.locator("#doorPanel").first().locator(".dp-name").allTextContents();

  // 1) 김치냉장고
  await openPanel(K);
  const kn = await names();
  check("김치냉장고: 문과 가운데·아래 서랍이 이름으로 나온다", ["가운데 서랍", "아래 서랍"].every((n) => kn.includes(n)) && kn.length === 3, kn.join(","));
  check("김치냉장고: '서랍 2개' 묶음", (await page.locator("#doorPanel .dp-more summary").first().innerText()).includes("서랍 2개"));
  const m0 = (await node(K, "drawer_middle")).world, l0 = (await node(K, "drawer_lower")).world;
  await press("drawer_middle", 1);
  const outM = await until(async () => dist((await node(K, "drawer_middle")).world, m0) > 0.3);
  const m1 = (await node(K, "drawer_middle")).world;
  check("가운데 서랍만 끝까지 나온다", outM, `${dist(m1, m0).toFixed(3)} m`);
  check("아래 서랍은 그대로", dist((await node(K, "drawer_lower")).world, l0) < 1e-6);
  check("문은 닫힌 채", (await v((vw, a) => vw.doorsOf(a).state.door_right, K)) === 0);
  if (SHOT) await page.screenshot({ path: path.join(SHOT, "kimchi-drawer.png") });
  await press("drawer_middle", 0);
  check("가운데 서랍을 닫으면 들어간다", await until(async () => dist((await node(K, "drawer_middle")).world, m0) < 1e-4));

  // 2) 광파오븐
  await openPanel(O);
  const on = await names();
  check("오븐: 문과 트레이가 나온다", on.includes("트레이") && on.length === 2, on.join(","));
  const t0 = (await node(O, "OvenTray")).pos[2];
  await press("OvenTray", 1);
  const out = await until(async () => (await node(O, "OvenTray")).pos[2] - t0 > 0.199);
  const door = await node(O, "OvenDoorHinge");
  check("트레이를 빼면 문이 먼저 내려가고 트레이가 0.2 m 나온다", out && door.rot[0] * 180 / Math.PI > 85, `문 ${(door.rot[0] * 180 / Math.PI).toFixed(1)}° · 트레이 ${((await node(O, "OvenTray")).pos[2] - t0).toFixed(3)} m`);
  if (SHOT) await page.screenshot({ path: path.join(SHOT, "oven-tray.png") });
  await press("OvenDoorHinge", 0);
  const shut = await until(async () => Math.abs((await node(O, "OvenDoorHinge")).rot[0]) < 1e-3);
  check("문을 닫으면 트레이가 들어가고 문이 올라간다", shut && Math.abs((await node(O, "OvenTray")).pos[2] - t0) < 1e-6);
  check("화면 오류 없음", errors.length === 0, errors.join(" | "));
  await browser.close();
  console.log(failed ? `${failed}개 실패` : "모두 통과");
  process.exit(failed ? 1 : 0);
})();
