// 상부장 줄 맞추기 점검 (지예 12-19): 타일로 놓은 높이가 보이던 대로 저장되고 옆 장 줄에 맞는지, 옆으로만 끌면 높이가 그대로인지, 세트째·여러 개 맞추기.
//   node tests/e2e/cab_row.js [http://localhost:8000] [스크린샷 폴더]   (시험 집을 만들고 끝나면 지운다)
let chromium; try { ({ chromium } = require("playwright")); } catch { ({ chromium } = require("playwright-core")); }
const path = require("path");
const BASE = process.argv[2] || "http://localhost:8000", SHOTS = process.argv[3] || "", ROOT = path.resolve(__dirname, "../..");
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };
const mm = (v) => Math.round((v || 0) * 1000), top = (x) => mm((x.base_m || 0) + x.size_m[1]);
// 벽 w8(x = -5.56)에 등을 대고 +x를 보는 장
const back = (x) => mm(x.center_xz[0] - x.size_m[2] / 2), front = (x) => mm(x.center_xz[0] + x.size_m[2] / 2);

(async () => {
  const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : {});
  const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  await page.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const errors = []; let api = "";
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (r) => { const m = r.url().match(/^(.*)\/api\/projects\/p_/); if (m) api = m[1]; });
  await page.goto(BASE + "/#/new", { waitUntil: "domcontentloaded" });
  await page.setInputFiles('[data-slot="scan"] input', path.join(ROOT, "data/samples/ugscan_2026-11-18.usdz"));
  await page.click("#go"); await page.waitForURL(/#\/c\/p_/, { timeout: 180000 });
  const ready = async () => { await page.waitForSelector("#lib [data-sku]", { timeout: 120000 }); await page.waitForTimeout(7000); await page.keyboard.press("Escape");
    await page.evaluate(() => window.__lgbCam({ pos: [0.6, 2.2, -2], target: [-5.5, 1.3, -2] })); await page.waitForTimeout(1200); };
  const pid = page.url().match(/p_\w+/)[0], tok = decodeURIComponent((page.url().match(/[?&]t=([^&]+)/) || [])[1] || "");
  // 운영 서버는 누가 머지하면 몇 초 다시 켜진다: 502·연결 끊김은 다시 부른다 (안 그러면 시험 집이 남는다)
  const send = async (p, body, method) => {
    for (let n = 0; ; n++) {
      const r = await fetch(`${api}/api/projects/${pid}${p}`, { method, headers: { "Content-Type": "application/json", "X-Share-Token": tok }, body: body ? JSON.stringify(body) : undefined }).catch(() => ({ status: 503 }));
      if (r.status < 502 || n >= 12) return r;
      await page.waitForTimeout(5000);
    }
  };
  const call = async (p, body, method = "POST") => (await send(p, body, method)).json().catch(() => null);
  const all = async () => (await call("", null, "GET")).scene_state.placements;
  const one = async (id) => (await all()).find((q) => q.placement_id === id);
  const at = (z, y, x = -5.5) => page.evaluate(([x, z, y]) => window.__lgbToScreen([x, z], y), [x, z, y]);
  const shot = async (n) => { if (SHOTS) await page.screenshot({ path: path.join(SHOTS, n) }); };
  const drag = async (a, b, keys = []) => {
    for (const k of keys) await page.keyboard.down(k);
    await page.mouse.move(...a); await page.mouse.down();
    for (let i = 1; i <= 12; i++) { await page.mouse.move(a[0] + (b[0] - a[0]) * i / 12, a[1] + (b[1] - a[1]) * i / 12); await page.waitForTimeout(40); }
    await page.waitForTimeout(300);
  };
  const drop = async (keys = []) => { await page.mouse.up(); for (const k of keys) await page.keyboard.up(k); await page.waitForTimeout(2500); };
  try {
    await ready();
    const base = (await call("/cabinets", { kind: "base", center_xz: [-5.1, -3], yaw_rad: 0 })).placement;
    const first = (await call("/cabinets", { kind: "wall", center_xz: [-5.3, -3.1], yaw_rad: 0, base_mm: 1400 })).placement;
    await page.reload({ waitUntil: "domcontentloaded" }); await ready();
    const tile = async (sku) => { await page.evaluate(() => document.querySelector('#libTabs [data-tab="all"]')?.click()); await page.waitForTimeout(700); await page.evaluate((s) => document.querySelector(`[data-decor="${s}"]`).click(), sku); await page.waitForTimeout(700); };

    // 1) 타일로 놓기: 조금 다른 높이를 가리켜도 옆 장 줄(밑 1400)에, 깊이도 옆 장 그대로
    const ups = [];
    for (const [z, y] of [[-1.5, 1.79], [-0.6, 1.71]]) {
      await tile("decor:cab_wall");
      const p = await at(z, y); await page.mouse.move(p[0] - 30, p[1] - 10); await page.mouse.move(p[0], p[1], { steps: 6 }); await page.waitForTimeout(1200);
      check("맞은 높이 선이 보인다", await page.evaluate(() => document.getElementById("viewer").viewer.rowLineY()) !== null); await shot("cab-row-hover.png");
      await page.mouse.click(p[0], p[1]); await page.waitForTimeout(3500);
      const x = (await all()).at(-1); ups.push(x);
      check(`가리킨 높이 ${y} m에 놓은 상부장이 옆 장과 같은 줄`, mm(x.base_m) === 1400 && top(x) === top(first), `밑 ${mm(x.base_m)} 위 ${top(x)} 깊이 ${mm(x.size_m[2])}`);
      check("깊이와 앞면도 옆 상부장과 같다", front(x) === front(first), `앞 ${front(x)} / ${front(first)} 뒤 ${back(x)} / ${back(first)}`);
    }
    await page.keyboard.press("Escape");
    // 하부장만 있는 자리 위에 다는 첫 상부장은 하부장 깊이와 앞면을 따른다
    const low = (await call("/cabinets", { kind: "base", center_xz: [-5.1, 1.2], yaw_rad: 0 })).placement;
    await page.reload({ waitUntil: "domcontentloaded" }); await ready();
    await page.evaluate(() => window.__lgbCam({ pos: [0.6, 2.2, 0.8], target: [-5.5, 1.3, 1.2] })); await page.waitForTimeout(1200);
    await tile("decor:cab_wall");
    const lp = await at(low.center_xz[1], 1.8); await page.mouse.move(lp[0] - 20, lp[1]); await page.mouse.move(lp[0], lp[1], { steps: 6 }); await page.waitForTimeout(1200); await shot("cab-row-depth.png");
    await page.mouse.click(lp[0], lp[1]); await page.waitForTimeout(3500); await page.keyboard.press("Escape");
    const over = (await all()).at(-1);
    check("하부장 위 첫 상부장은 깊이·앞면이 하부장과 같다", over.sku === "decor:cab_wall" && front(over) === front(low) && back(over) === back(low), `깊이 ${mm(over.size_m[2])} / ${mm(low.size_m[2])} 앞 ${front(over)} / ${front(low)} 자리 ${low.center_xz.map(mm)} ${low.yaw_rad.toFixed(2)}`);
    await page.evaluate(() => window.__lgbCam({ pos: [0.6, 2.2, -2], target: [-5.5, 1.3, -2] })); await page.waitForTimeout(1000);
    // 2) 옆으로만 끌기: 높이 그대로 (모서리를 잡아도)
    const id = ups[1].placement_id, sel = async (i) => { await page.evaluate((i) => window.__lgbSelect(i), i); await page.waitForTimeout(900); };
    const x0 = await one(id), grip = async (x, dz = 0.2, dy = 0.15) => at(x.center_xz[1] + dz, x.base_m + dy, x.center_xz[0] + x.size_m[2] / 2);
    await sel(id);
    await drag(await grip(x0), await at(x0.center_xz[1] + 0.4, x0.base_m + 0.17, x0.center_xz[0] + x0.size_m[2] / 2)); await shot("cab-row-drag.png"); await drop();
    const x1 = await one(id);
    check("옆으로 20 cm 끌면 높이는 그대로, 20 cm만 움직인다", mm(x1.base_m) === 1400 && Math.abs(x1.center_xz[1] - x0.center_xz[1] - 0.2) < 0.05, `밑 ${mm(x1.base_m)} 옆 ${mm(x1.center_xz[1] - x0.center_xz[1])}`);
    // 3) 줄에서 빼기(멀리 올리기)와 다시 줄 가까이 내리기
    await sel(id); await drag(await grip(x1), await at(x1.center_xz[1] + 0.2, x1.base_m + 0.15 - 0.3, x1.center_xz[0] + x1.size_m[2] / 2)); await drop();
    const x2 = await one(id); check("크게 내리면 줄에서 빠진다", Math.abs(mm(x2.base_m) - 1100) < 60, `밑 ${mm(x2.base_m)}`);
    await sel(id); await drag(await grip(x2), await at(x2.center_xz[1] + 0.2, 1.4 + 0.15 + 0.045, x2.center_xz[0] + x2.size_m[2] / 2)); await drop();
    check("줄 가까이 올리면 다시 딱 맞는다", mm((await one(id)).base_m) === 1400, `밑 ${mm((await one(id)).base_m)}`);
    // 4) 세트째 끌기: 거는 장끼리 높이가 같이 바뀌고 하부장은 바닥에
    await call("/groups", { ids: [ups[0].placement_id, id, base.placement_id] });
    await page.reload({ waitUntil: "domcontentloaded" }); await ready(); await sel(id);
    const g0 = await one(id);
    await drag(await grip(g0), await at(g0.center_xz[1] + 0.2, g0.base_m + 0.15 - 0.2, g0.center_xz[0] + g0.size_m[2] / 2)); await shot("cab-row-set.png"); await drop();
    const [s1, s2, s3] = [await one(id), await one(ups[0].placement_id), await one(base.placement_id)];
    check("세트를 내리면 거는 장이 같은 만큼 내려간다", mm(s1.base_m) === mm(s2.base_m) && mm(s1.base_m) < 1350, `${mm(s1.base_m)} / ${mm(s2.base_m)}`);
    check("하부장은 바닥에 그대로", mm(s3.base_m) === 0);
    await page.evaluate(() => document.getElementById("undo")?.click()); await page.waitForTimeout(3500);
    check("되돌리면 세트 높이가 돌아온다", mm((await one(id)).base_m) === 1400 && mm((await one(ups[0].placement_id)).base_m) === 1400);
    // 5) 여러 개 맞추기
    await call("/cabinets/even", { ids: [base.placement_id, first.placement_id], what: "d" });
    const [b, f] = [await one(base.placement_id), await one(first.placement_id)];
    check("깊이 맞추기: 상부장과 하부장 앞면·뒷면이 한 줄", front(b) === front(f) && back(b) === back(f), `앞 ${front(b)} / ${front(f)}`);
    check("화면 오류 없음", !errors.length, errors.join(" | "));
  } finally { const gone = await send("", null, "DELETE"); check("시험 집 지움", gone.status === 204, gone.status === 204 ? pid : `${gone.status} ${page.url()}`); await browser.close(); }
  console.log(failed ? `실패 ${failed}건` : "모두 통과"); process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
