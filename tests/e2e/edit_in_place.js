// 본 화면 평면도에서 바로 고치기 점검 (영역·설비는 2D 평면도 창이라 tests/e2e/area_zones.js가 본다)
//   STORAGE_DIR=<빈 폴더> SHARE_GATE=0 CATALOG_INCLUDE_DEMO=1 uv run python tests/e2e/area_zones_server.py 8037   (다른 창)
//   node tests/e2e/edit_in_place.js http://127.0.0.1:8037   (스크린샷 폴더는 SHOT_DIR)
// 평면도에서 문·창을 끌어 옮기고, 벽을 고르고 새로 그리고, 확대·이동하고, 창을 없애고, 스캔한 가구를 끌어 옮긴다.
// 8 × 6 m 집(거실·주방·발코니)과 스캔한 집을 새로 만들어 쓴다.
const { chromium } = require("playwright");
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

  const browser = await chromium.launch();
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

  const at2 = ([x, y]) => page.evaluate(([a, b]) => { const m = document.querySelector("#plan .grid").getScreenCTM(), g = document.querySelector("#plan [data-wall]").getScreenCTM(); const q = new DOMPoint(a, b).matrixTransform(g || m); return [q.x, q.y]; }, [x, y]);
  const drag = async (a, b, n = 8) => { await page.mouse.move(...a); await page.mouse.down(); for (let i = 1; i <= n; i++) await page.mouse.move(a[0] + ((b[0] - a[0]) * i) / n, a[1] + ((b[1] - a[1]) * i) / n); await page.mouse.up(); };
  const room0 = await getRoom();

  // 영역·설비는 2D 평면도 창에서 한다 (#201, tests/e2e/area_zones.js). 여기서는 본 화면 평면도의 문·창·벽·가구만 본다
  const win = room0.openings.find((o) => o.type === "window"), wall = room0.walls.find((w) => w.wall_id === win.wall_id);
  const L = Math.hypot(wall.end[0] - wall.start[0], wall.end[1] - wall.start[1]), t = (win.offset_m + win.width_m / 2) / L;
  const c = [wall.start[0] + (wall.end[0] - wall.start[0]) * t, wall.start[1] + (wall.end[1] - wall.start[1]) * t];
  await page.evaluate(() => document.querySelector('[data-swap="plan"], .toolbar [data-view="plan"]').click());
  await page.waitForTimeout(1200);

  // ---- 평면도에서 문·창·벽 ----
  const opOf = async (id) => (await getRoom()).openings.find((o) => o.opening_id === id);
  const wallFix = () => page.getAttribute("#wallFixBtn", "aria-pressed"), opFix = () => page.getAttribute("#opFixBtn", "aria-pressed");
  // 벽은 '벽 고치기', 창·문은 '창·문' 모드에서만 고친다 (지예 12-15). 평소에는 눌러도 끌어도 그대로
  await page.mouse.click(...(await at2(c))); await page.waitForTimeout(600);
  check("평면도: 평소에 창을 눌러도 고르지 않는다", !(await page.locator(`#plan [data-op].sel`).count()) && !(await page.locator("#wmGo").count()));
  await drag(await at2(c), await at2([c[0] + 0.5 * (wall.end[0] - wall.start[0]) / L, c[1] + 0.5 * (wall.end[1] - wall.start[1]) / L])); await page.waitForTimeout(3000);
  check("평면도: 평소에 창을 끌어도 옮겨지지 않는다", Math.abs((await opOf(win.opening_id)).offset_m - win.offset_m) < 0.001);

  await page.click('[data-swap="3d"]'); await page.waitForTimeout(800);
  await page.click("#wallFixBtn"); await page.waitForTimeout(600);
  await page.click("#wmPlan"); await page.waitForTimeout(1200);
  check("벽 고치기: 평면도로 바꾸면 본 화면 평면도가 크게 보인다", (await page.evaluate(() => document.querySelector(".studio").dataset.view)) === "plan" && !(await page.locator(".wc").count()));
  check("벽 고치기: 평면도로 바꿔도 벽 고치기가 켜져 있다", (await wallFix()) === "true");
  await page.mouse.click(...(await at2(c))); await page.waitForTimeout(600);
  check("벽 고치기: 평면도에서 창을 누르면 그 창이 달린 벽이 골라진다", (await page.locator("#wmGo").count()) === 1 && (await page.locator(`#plan .wall.sel[data-wall="${wall.wall_id}"]`).count()) === 1);
  check("벽 고치기: 창을 눌러도 창은 고르지 않는다 (창·문은 '창·문' 모드)", !(await page.locator(`#plan [data-op].sel`).count()) && !(await page.locator("#wmOpGone").count()));
  await page.click("#opFixBtn"); await page.waitForTimeout(600);
  check("창·문: 벽 고치기에서 바로 바뀐다", (await opFix()) === "true" && (await wallFix()) === "false");
  await page.mouse.click(...(await at2(c))); await page.waitForTimeout(600);
  check("창·문: 평면도에서 창을 누르면 그 창이 골라진다", (await page.locator(`#plan [data-op="${win.opening_id}"].sel`).count()) === 1 && (await page.locator("#wmOpGone").count()) === 1 && !(await page.locator("#wmGo").isVisible()));
  await drag(await at2(c), await at2([c[0] + 0.5 * (wall.end[0] - wall.start[0]) / L, c[1] + 0.5 * (wall.end[1] - wall.start[1]) / L])); await page.waitForTimeout(9000);
  check("창·문: 평면도에서 창을 끌면 벽을 따라 옮겨진다", Math.abs((await opOf(win.opening_id)).offset_m - win.offset_m - 0.5) < 0.03, `${win.offset_m} → ${(await opOf(win.opening_id)).offset_m}`);
  const c2 = await opOf(win.opening_id).then((o) => { const k = (o.offset_m + o.width_m / 2) / L; return [wall.start[0] + (wall.end[0] - wall.start[0]) * k, wall.start[1] + (wall.end[1] - wall.start[1]) * k]; });
  await shot("6-plan-wall");
  await page.keyboard.press("Escape"); await page.waitForTimeout(500);
  if ((await wallFix()) !== "true") await page.click("#wallFixBtn");
  await page.waitForTimeout(500);

  const placements = async () => (await req(`/api/projects/${pid}`)).scene_state.placements;
  const w0 = (await placements()).length;
  await page.click("#wmDraw", { timeout: 3000 }).catch(() => {}); await page.waitForTimeout(400);
  await page.mouse.click(...(await at2([1, 4.5]))); await page.mouse.move(...(await at2([2.2, 4.5]))); await page.waitForTimeout(200);
  check("평면도: 벽을 그리는 동안 선이 미리 보인다", (await page.locator("#plan #draft .wm-ghost").count()) === 1);
  await page.mouse.click(...(await at2([2.2, 4.5]))); await page.waitForTimeout(2500);
  const made = (await placements()).find((x) => x.sku === "decor:wall");
  check("평면도: 두 번 누르면 새 벽이 선다", (await placements()).length === w0 + 1 && Math.abs((made?.size_m?.[0] || 0) - 1.2) < 0.06, JSON.stringify(made?.size_m));
  await shot("7-plan-new-wall");

  // ---- 평면도 크게·작게, 옮겨 보기 ----
  const pxM = async () => { const a = await at2([1, 1]), b = await at2([2, 1]); return Math.hypot(b[0] - a[0], b[1] - a[1]); };
  const k0 = await pxM(), at0 = await at2([2, 2]);
  await page.mouse.move(...at0); for (let i = 0; i < 4; i++) await page.mouse.wheel(0, -120);
  await page.waitForTimeout(300);
  const at1 = await at2([2, 2]);
  check("평면도: 휠을 굴리면 마우스 자리를 가운데로 커진다", (await pxM()) > k0 * 1.5 && Math.hypot(at1[0] - at0[0], at1[1] - at0[1]) < 3, `${k0.toFixed(0)} → ${(await pxM()).toFixed(0)} px/m`);
  await page.mouse.move(...at0); await page.mouse.down({ button: "right" }); await page.mouse.move(at0[0] + 80, at0[1] + 40, { steps: 5 }); await page.mouse.up({ button: "right" });
  const at22 = await at2([2, 2]);
  check("평면도: 오른쪽 단추로 끌면 옮겨 본다", Math.abs(at22[0] - at0[0] - 80) < 4 && Math.abs(at22[1] - at0[1] - 40) < 4);
  await page.waitForTimeout(2600); // 2초마다 다시 읽어 그려도 그대로
  check("평면도: 다시 그려도 크게 본 채로 있다", (await pxM()) > k0 * 1.5);
  await shot("8-plan-zoom");
  await page.click('#planZoom [data-pzoom="fit"]', { timeout: 2000 }).catch((e) => console.log(String(e).slice(0, 900))); await page.waitForTimeout(200);
  check("평면도: '집 전체 보기'로 돌아온다", Math.abs((await pxM()) - k0) < 1);

  // ---- 창 없애기 · 되돌리기 ----
  const hiddenOps = async () => (await req(`/api/projects/${pid}`)).scene_state.hidden_openings || [];
  if ((await opFix()) !== "true") await page.click("#opFixBtn");
  await page.mouse.click(...(await at2(c2))); await page.waitForTimeout(500);
  await page.click("#wmOpGone", { timeout: 2000 }).catch((e) => console.log(String(e).slice(0, 900))); await page.waitForTimeout(2500);
  check("평면도: 고른 창을 없앤다", (await hiddenOps()).includes(win.opening_id));
  check("평면도: 창을 없애면 고른 표시도 사라진다", !(await page.locator("#wmOpGone").count()) && !(await page.locator("#plan [data-op].sel").count()));
  await page.keyboard.press("Control+z"); await page.waitForTimeout(2500);
  check("평면도: Ctrl+Z로 창이 돌아온다", !(await hiddenOps()).includes(win.opening_id));

  // ---- 잘못 읽은 문 없애기 · 되돌리기 ----
  const door = (await getRoom()).openings.find((o) => o.type === "door");
  const dw = (await getRoom()).walls.find((w) => w.wall_id === door.wall_id), dL = Math.hypot(dw.end[0] - dw.start[0], dw.end[1] - dw.start[1]), dk = (door.offset_m + door.width_m / 2) / dL;
  await page.mouse.click(...(await at2([dw.start[0] + (dw.end[0] - dw.start[0]) * dk, dw.start[1] + (dw.end[1] - dw.start[1]) * dk]))); await page.waitForTimeout(600);
  check("평면도: 고른 문에 '이 문 없애기'가 나온다", ((await page.locator("#wmOpGone").textContent({ timeout: 2000 }).catch(() => "")) || "").includes("이 문 없애기"));
  await page.click("#wmOpGone", { timeout: 2000 }).catch((e) => console.log(String(e).slice(0, 900))); await page.waitForTimeout(2500);
  check("평면도: 고른 문을 없앤다", (await hiddenOps()).includes(door.opening_id));
  check("평면도: 없앤 문은 평면도에서 빠진다", !(await page.locator(`#plan [data-op="${door.opening_id}"]`).count()));
  await page.keyboard.press("Control+z"); await page.waitForTimeout(2500);
  check("평면도: Ctrl+Z로 문이 돌아온다", !(await hiddenOps()).includes(door.opening_id));

  // ---- 스캔한 집: 평면도에서 스캔 가구 끌기 ----
  const fd2 = new FormData();
  fd2.append("file", new Blob([fs.readFileSync(path.join(__dirname, "../../data/samples/apt_living_kitchen.usdz"))]), "home.usdz"); fd2.append("scanned_by", "customer");
  const pid2 = (await req("/api/projects", { method: "POST", body: fd2, form: true })).project_id;
  await req(`/api/projects/${pid2}/home/skip`, { method: "POST", body: "{}" });
  await page.goto(`${BASE}/#/c/${pid2}`, { waitUntil: "domcontentloaded" }); await page.reload();
  await page.waitForFunction(() => document.querySelectorAll("#plan [data-obj]").length > 0, null, { timeout: 90000 });
  await page.waitForTimeout(5000);
  if (await page.evaluate(() => document.querySelector(".studio").dataset.view) !== "plan") { await page.click('[data-swap="plan"]'); await page.waitForTimeout(1000); }
  const objs = async () => (await req(`/api/projects/${pid2}/room`)).objects;
  const pick = await page.evaluate(() => { for (const r of document.querySelectorAll("#plan rect[data-obj]")) { const b = r.getBoundingClientRect(), x = b.x + b.width / 2, y = b.y + b.height / 2; if (b.width > 25 && document.elementFromPoint(x, y)?.closest("[data-obj]") === r) return { id: r.dataset.obj, x, y }; } return null; });
  const o0 = (await objs()).find((o) => o.object_id === pick?.id);
  let o1 = o0;
  for (const [dx, dy] of [[25, 0], [-25, 0], [0, 25], [0, -25]]) { // 옆이 막혀 있을 수 있어 네 쪽을 차례로
    await drag([pick.x, pick.y], [pick.x + dx, pick.y + dy]); await page.waitForTimeout(2500);
    o1 = (await objs()).find((o) => o.object_id === pick.id);
    if (Math.hypot(o1.position[0] - o0.position[0], o1.position[2] - o0.position[2]) > 0.03) break;
  }
  check("평면도: 스캔한 가구를 끌면 옮겨진다", Math.hypot(o1.position[0] - o0.position[0], o1.position[2] - o0.position[2]) > 0.03, `${o0.category} ${JSON.stringify(o0.position)} → ${JSON.stringify(o1.position)}`);
  await shot("9-plan-object");
  check("페이지 오류 없음", !errors.length, errors.join(" | "));
  await browser.close();
  console.log(failed ? `${failed}개 실패` : "모두 통과");
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
