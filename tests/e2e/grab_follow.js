// 끌어 잡은 가구가 마우스에 붙어 따라오는지 (2026-12-14 지예: 옮길 때 포인터에 딱 안 붙음)
//   node tests/e2e/grab_follow.js <웹 주소> <집 id>    (CHROME_PATH=깔린 크롬, playwright-core일 때)
//   시험용 집에서만 돌린다: 냉장고를 하나 놓고 끌어 옮긴다. 기본 자리는 p_006 스캔 집의 빈 거실 바닥
// 1) 냉장고 앞면 1.2 m·0.3 m 높이를 눌러 끌면, 누른 점이 화면에서 커서와 5 px 안에 있다 (전에는 바닥 평면을 따라가 17 → 63 px 벌어졌다)
// 2) '이동' 버튼으로 들면 커서가 물건 한가운데에 붙는다
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const { chromium } = pw;
const [base = "http://localhost:8031", pid = "p_006"] = process.argv.slice(2);
const C = (process.env.SPOT || "-3.8,-5.4").split(",").map(Number); // 사방 1 m 안에 가구·벽이 없는 바닥
(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });
  await page.addInitScript(() => { new MutationObserver(() => document.querySelectorAll(".onb").forEach((e) => e.remove())).observe(document, { childList: true, subtree: true }); });
  const pr = await (await page.request.post(`${base}/api/projects/${pid}/placements`, { data: { sku: "G646GBB031", center_xz: C, yaw_rad: Math.PI / 2, snap: false } })).json();
  await page.goto(`${base}/#/c/${pid}`, { waitUntil: "commit", timeout: 60000 });
  await page.waitForSelector("#lib .prod", { timeout: 60000 });
  await page.waitForTimeout(8000);
  for (const t of ["건너뛰기", "닫기", "나중에 할게요"]) { const b = page.getByRole("button", { name: t, exact: true }); if (await b.count()) await b.first().click({ timeout: 2000 }).catch(() => {}); }
  const pl = await page.evaluate(async ([base, pid]) => (await (await fetch(`${base}/api/projects/${pid}`)).json()).scene_state.placements.find((p) => p.sku === "G646GBB031"), [base, pid]);
  const results = {};
  for (const [name, H, cam] of [["앞면 1.2 m", 1.2, { pos: [C[0], 3.4, C[1] + 4], target: [C[0], 0.6, C[1]] }], ["앞면 0.3 m", 0.3, { pos: [C[0], 3.4, C[1] + 4], target: [C[0], 0.6, C[1]] }]]) {
    const cur = await page.evaluate(async ([base, pid, id]) => (await (await fetch(`${base}/api/projects/${pid}`)).json()).scene_state.placements.find((p) => p.placement_id === id), [base, pid, pl.placement_id]);
    const c0 = cur.center_xz, front = [c0[0], c0[1] + cur.size_m[2] / 2 - 0.01];
    await page.evaluate((cam) => document.querySelector("#viewer").viewer.setCamera(cam), cam);
    await page.waitForTimeout(800);
    const s0 = await page.evaluate(([f, H]) => window.__lgbToScreen(f, H), [front, H]);
    await page.mouse.click(s0[0], s0[1]); // 고르기
    await page.waitForTimeout(1200);
    await page.mouse.move(s0[0], s0[1]); await page.mouse.down(); await page.keyboard.down("Alt"); // Alt: 벽·가전 붙기 끔 (붙기는 일부러 커서에서 떨어진다)
    const errs = [];
    const path = [[30, 0], [60, 0], [90, -5], [120, -10], [120, -20], [90, -25], [60, -20]];
    for (const [dx, dy] of path) {
      const x = s0[0] + dx, y = s0[1] + dy;
      await page.mouse.move(x, y, { steps: 4 });
      await page.waitForTimeout(120);
      const r = await page.evaluate(([f, H, c0]) => { const h = document.querySelector("#viewer").viewer.held(); if (!h) return null;
        const p = [f[0] + h.xz[0] - c0[0], f[1] + h.xz[1] - c0[1]]; return { s: window.__lgbToScreen(p, H), xz: h.xz }; }, [front, H, c0]);
      if (r) errs.push([+Math.hypot(r.s[0] - x, r.s[1] - y).toFixed(1), r.xz.map((v) => +v.toFixed(2))]); else errs.push("none");
    }
    await page.mouse.up(); await page.keyboard.up("Alt");
    await page.waitForTimeout(6000); // 놓은 자리 저장(PATCH)이 끝난 뒤에 다음 판을 읽는다
    results[name] = { px_off: errs, c0, s0 };
  }
  // '이동' 버튼으로 집었을 때: 커서가 물건 어디에 있는지 (물건 가운데·바닥 가운데까지 거리)
  await page.getByRole("button", { name: "이동", exact: true }).first().click().catch(() => {});
  await page.waitForTimeout(500);
  const box = await page.locator("#viewer canvas").boundingBox();
  const mx = box.x + box.width * 0.45, my = box.y + box.height * 0.55;
  await page.mouse.move(mx, my, { steps: 5 }); await page.waitForTimeout(300);
  await page.mouse.move(mx + 40, my + 10, { steps: 5 }); await page.waitForTimeout(300);
  results["이동 버튼"] = await page.evaluate(([x, y, h]) => { const v = document.querySelector("#viewer").viewer.held(); if (!v) return null;
    const mid = window.__lgbToScreen(v.xz, h / 2), foot = window.__lgbToScreen(v.xz, 0);
    return { to_middle_px: +Math.hypot(mid[0] - x, mid[1] - y).toFixed(1), to_floor_center_px: +Math.hypot(foot[0] - x, foot[1] - y).toFixed(1) }; }, [mx + 40, my + 10, pl.size_m[1]]);
  await page.keyboard.press("Escape");
  let failed = 0;
  const check = (name, ok, info) => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}  · ${info}`); };
  for (const k of ["앞면 1.2 m", "앞면 0.3 m"]) {
    const px = results[k].px_off.map((e) => (Array.isArray(e) ? e[0] : Infinity));
    check(`${k}를 잡고 끌면 잡은 점이 커서에 붙어 있다`, Math.max(...px) <= 5, `커서와 거리 ${px.join(", ")} px`);
  }
  const mv = results["이동 버튼"];
  check("'이동'으로 들면 커서가 물건 가운데에 있다", mv && mv.to_middle_px <= 5, JSON.stringify(mv));
  await browser.close();
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
