// 작은 가전을 끌고 가다 장 위를 지나면 그 윗면에 올라가는지 점검 (지예 12-21).
// 놓은 것 끌기, 배치하기로 따라오기, 배치 미리보기 끌기 셋 다: 끄는 동안 보이는 높이 = 놓은 뒤 저장된 높이.
//   node tests/e2e/stack_on_top.js [http://localhost:8000] [스크린샷 폴더]   (시험 집을 만들고 끝나면 지운다)
let chromium; try { ({ chromium } = require("playwright")); } catch { ({ chromium } = require("playwright-core")); }
const path = require("path");
const BASE = process.argv[2] || "http://localhost:8000", SHOTS = process.argv[3] || "", ROOT = path.resolve(__dirname, "../..");
const SKU = "W0082GLE"; // 미니 와인셀러: 가구 위에 올려 두는 가전
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };
const near = (a, b) => a != null && Math.abs(a - b) < 0.012;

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
  const cam = () => page.evaluate(() => window.__lgbCam({ pos: [0.2, 3.0, -2.4], target: [-5.3, 0.5, -2.4] }));
  const ready = async () => { await page.waitForSelector("#lib [data-sku]", { timeout: 120000 }); await page.waitForTimeout(7000); await page.keyboard.press("Escape"); await cam(); await page.waitForTimeout(1200); };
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
  const at = (x, z, y) => page.evaluate(([x, z, y]) => window.__lgbToScreen([x, z], y), [x, z, y]);
  const v = (fn, arg) => page.evaluate(([f, a]) => document.getElementById("viewer").viewer[f](a), [fn, arg]);
  const shot = async (n) => { if (SHOTS) await page.screenshot({ path: path.join(SHOTS, n) }); };
  const glide = async (a, b) => { for (let i = 1; i <= 14; i++) { await page.mouse.move(a[0] + (b[0] - a[0]) * i / 14, a[1] + (b[1] - a[1]) * i / 14); await page.waitForTimeout(40); } await page.waitForTimeout(400); };
  try {
    await ready();
    await call("/furniture/clear"); // 스캔 가구(책상 등)를 치워 빈 바닥에서 본다
    // 벽(x ≈ -5.56)에 등을 댄 하부장 둘. 윗면 높이 = 밑 + 높이
    const cab1 = (await call("/cabinets", { kind: "base", center_xz: [-5.1, -3], yaw_rad: 0 })).placement;
    const cab2 = (await call("/cabinets", { kind: "base", center_xz: [-5.1, -1.8], yaw_rad: 0 })).placement;
    const top1 = (cab1.base_m || 0) + cab1.size_m[1], top2 = (cab2.base_m || 0) + cab2.size_m[1];
    const wine = (await call("/placements", { sku: SKU, center_xz: [-3.9, -3], yaw_rad: 0, snap: false, slot: false })).placement;
    check("바닥에 놓은 와인셀러", wine && wine.base_m === 0 && wine.tabletop === true, `base ${wine?.base_m} tabletop ${wine?.tabletop}`);
    await page.reload({ waitUntil: "domcontentloaded" }); await ready();

    // 1) 놓은 것을 골라 끌어 하부장 위로: 끄는 동안 이미 장 윗면에 올라 있다
    await page.evaluate((i) => window.__lgbSelect(i), wine.placement_id); await page.waitForTimeout(900);
    const from = await at(-3.9, -3, 0.2), to = await at(-5.05, -3, top1);
    await page.mouse.move(...from); await page.mouse.down(); await glide(from, to);
    const midY = await v("nodeY", wine.placement_id); await shot("stack-drag-on.png");
    await page.mouse.up(); await page.waitForTimeout(3000);
    const w1 = await one(wine.placement_id);
    check("끄는 동안 하부장 윗면에 올라 보인다", near(midY, top1), `보인 높이 ${midY} 윗면 ${top1.toFixed(3)}`);
    check("놓으면 하부장 위에 저장된다", w1.on === cab1.placement_id && near(w1.base_m, top1), `on ${w1.on} base ${w1.base_m}`);
    check("하부장과 겹친다고 나오지 않는다", !w1.reasons.some((r) => r.code === "overlaps_placement"), w1.reasons.map((r) => r.code).join(","));
    check("놓은 뒤 보이는 높이도 그대로", near(await v("nodeY", wine.placement_id), top1));

    // 2) 다시 바닥으로 끌어 내리기
    await page.evaluate((i) => window.__lgbSelect(i), wine.placement_id); await page.waitForTimeout(900);
    const back = await at(-5.05, -3, top1 + 0.15), floor = await at(-3.9, -3, 0);
    await page.mouse.move(...back); await page.mouse.down(); await glide(back, floor);
    const downY = await v("nodeY", wine.placement_id);
    await page.mouse.up(); await page.waitForTimeout(3000);
    const w2 = await one(wine.placement_id);
    check("장 밖으로 끌면 바닥으로 내려온다", near(downY, 0) && near(w2.base_m, 0) && !w2.on, `보인 ${downY} 저장 ${w2.base_m} on ${w2.on}`);
    await page.keyboard.press("Escape"); await page.mouse.click(5, 300); await page.waitForTimeout(600);

    // 3) 배치하기: 마우스를 따라오다 장 위를 가리키면 장 위로, 누르면 그 위에 놓인다
    await page.evaluate(() => document.querySelector('#libTabs [data-tab="all"]')?.click()); await page.waitForTimeout(600);
    const armed = await page.evaluate((s) => { const b = document.querySelector(`#lib [data-place="${s}"]`); b?.click(); return !!b; }, SKU);
    check("목록에서 배치하기를 눌렀다", armed);
    const over = await at(-5.05, -3, top1);
    await page.mouse.move(over[0] - 120, over[1] + 60); await page.mouse.move(over[0], over[1], { steps: 8 }); await page.waitForTimeout(900);
    const g = await v("ghostPos"); await shot("stack-follow.png");
    check("따라오는 제품이 장 윗면에 올라 보인다", g && near(g[1], top1), `ghost ${g && g.map((n) => n.toFixed(3))}`);
    const n0 = (await all()).length;
    await page.mouse.click(over[0], over[1]); await page.waitForTimeout(3500);
    const w3 = (await all()).slice(n0).find((q) => q.sku === SKU);
    check("누르면 장 위에 놓인다", w3 && w3.on === cab1.placement_id && near(w3.base_m, top1), `on ${w3?.on} base ${w3?.base_m}`);
    await page.keyboard.press("Escape"); await page.mouse.click(5, 300); await page.waitForTimeout(600);

    // 4) 배치 미리보기를 끌어 다른 장 위로: 받침·높이를 같이 바꾸고 확정하면 그대로 저장
    await page.evaluate((s) => window.__lgbOpenPreview(s), SKU); await page.waitForTimeout(2500);
    await page.evaluate(() => window.__lgbDraftMove([-3.9, -1.8])); await page.waitForTimeout(1500); await cam(); await page.waitForTimeout(1200); // 자동 자리로 화면이 옮겨 가니 다시 맞춘다
    const p0 = await at(-3.9, -1.8, 0.2), p1 = await at(-5.05, -1.8, top2);
    await page.mouse.move(...p0); await page.mouse.down(); await glide(p0, p1);
    const pv = await page.evaluate(() => window.__lgbCatalogPreview()); await shot("stack-preview.png");
    await page.mouse.up(); await page.waitForTimeout(2500);
    const st = (await page.evaluate(() => window.__lgbCatalogPreview())).state;
    check("미리보기를 끄는 동안 장 윗면에 올라 보인다", pv.render && near(pv.render.position[1], top2), `보인 ${pv.render?.position?.[1]} 윗면 ${top2.toFixed(3)} 끌기 ${pv.render?.dragging} 자리 ${pv.state?.pose?.center_xz}`);
    check("미리보기 받침이 그 장으로 바뀐다", st?.surface?.id === cab2.placement_id && near(st.base_m, top2), JSON.stringify({ s: st?.surface, b: st?.base_m }));
    await page.evaluate(() => document.getElementById("draftConfirm")?.click()); await page.waitForTimeout(4000);
    const w4 = (await all()).find((q) => q.sku === SKU && q.on === cab2.placement_id);
    check("확정하면 그 장 위에 저장된다", w4 && near(w4.base_m, top2), `base ${w4?.base_m}`);
    check("화면 오류 없음", !errors.length, errors.join(" | "));
  } finally { const gone = await send("", null, "DELETE"); check("시험 집 지움", gone.status === 204, gone.status === 204 ? pid : `${gone.status} ${page.url()}`); await browser.close(); }
  console.log(failed ? `실패 ${failed}건` : "모두 통과"); process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
