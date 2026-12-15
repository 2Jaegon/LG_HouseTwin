// 우리 집에서 가구를 끌어 벽 너머·문 자리로 옮겨 본다 (docs/specs/collide.md 벽 넘어가기)
//   우리 집 도면(집도면.jpg)으로 만든 집:   node tests/e2e/move_through_home.js http://localhost:8031 p_001 [스크린샷 폴더]
//   우리 집 스캔(RoomPlan.usdz)으로 만든 집: HOUSE=scan node tests/e2e/move_through_home.js <웹 주소> <집 id> [스크린샷 폴더]
//   배포본(웹과 API 주소가 다름)은 TOKEN=<고객 링크 토큰>. 놓인 제품은 다 지우고 시작하니 시험용 집에서만 돌린다
// 1) 냉장고를 방 사이 벽 너머 1.5 m 넘게 끌면 건너편 방으로 넘어간다
// 2) 하부장을 문 자리(도면 집은 복도·거실 양개문 d9, 스캔 집은 거실·주방 사이 트인 곳)로 끌면 지나간다
// 3) 바깥벽 너머(집 밖)로 끌면 벽에 붙은 채로 있다
// 4) 벽 앞 30 cm만 더 가리키면 넘어가지 않고 붙어 선다
// 5) 메뉴의 '이동'으로 들고 옮겨도 벽 너머로 넘어간다
// 6) 목록의 '배치하기'로 새로 놓는 미리보기도 벽 너머로 끌면 넘어간다
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); } // playwright-core면 CHROME_PATH로 깔린 크롬을 쓴다
const { chromium } = pw;
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8031";
const PID = process.argv[3] || "p_001";
const SHOT = process.argv[4] || "";
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };
const FRIDGE = "S834MEE111", TOKEN = process.env.TOKEN || "";
// 방 사이 벽 x = wall (a 쪽 → b 쪽), 바깥벽 x = outer (b 쪽 방), 문 자리 y = door[0] ~ door[1], 냉장고·하부장이 지나는 줄 y = fy, by
const HOUSES = {
  plan: { wall: 5.0, a: 5.6, b: 3.5, back: 6.6, outer: 0.0, fy: 4.1, by: 8.4, door: [7.52, 9.24], ba: 6.2, bb: 4.1, bmin: 3.135 },
  scan: { wall: 1.33, a: 2.1, b: -0.3, back: 2.4, outer: -5.6, fy: -1.6, by: -5.2, door: [-6.6, -3.8], ba: 2.2, bb: 0.2, bmin: -5.6 },
};
const H = HOUSES[process.env.HOUSE || "plan"];
const S = H.wall > H.b ? 1 : -1; // a 쪽이 벽보다 큰 x

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 3).join(" ")));
  await page.goto(BASE + "/#/", { waitUntil: "domcontentloaded", timeout: 90000 });
  const api = (url, body, method = "POST") => page.evaluate(async ([u, b, m, t]) =>
    (await fetch((window.LGB_API || "") + u, { method: m, headers: { "Content-Type": "application/json", ...(t ? { "X-Share-Token": t } : {}) }, body: b ? JSON.stringify(b) : undefined })).json(), [url, body, method, TOKEN]);
  const toScreen = (c, y = 0) => page.evaluate(([c, y]) => document.getElementById("viewer").viewer.toScreen(c, y), [c, y]);
  const pl = async (id) => (await api(`/api/projects/${PID}`, null, "GET")).scene_state.placements.find((q) => q.placement_id === id);
  const put = async (sku, xz, yaw, size) => {
    const r = await api(`/api/projects/${PID}/placements`, { sku, center_xz: xz, yaw_rad: yaw, snap: false, slot: false, ...(size ? { size_m: size } : {}) });
    if (!r.placement) throw new Error(JSON.stringify(r).slice(0, 300));
    return r.placement.placement_id;
  };
  const clear = async () => {
    const ss = (await api(`/api/projects/${PID}`, null, "GET")).scene_state;
    for (const q of ss.placements) await api(`/api/projects/${PID}/placements/${q.placement_id}`, null, "DELETE");
  };
  const open = async (cam) => {
    await page.goto(`${BASE}/#/c/${PID}${TOKEN ? `?t=${TOKEN}` : ""}`, { waitUntil: "domcontentloaded", timeout: 90000 });
    await page.waitForSelector("#lib .prod", { state: "attached", timeout: 90000 }); // 3D와 제품 목록이 다 뜰 때까지 (목록 칸을 접어 두면 안 보인다)
    await page.waitForTimeout(5000);
    await page.click("#onbSkip", { timeout: 1500 }).catch(() => {}); // 우리 집 설문은 나중에
    await page.click("#pfClose", { timeout: 1500 }).catch(() => {}); // 도면에 맞추기 창이 뜨면 닫는다
    await page.evaluate((c) => document.getElementById("viewer").viewer.setCamera(c), cam);
    await page.waitForTimeout(1200);
  };
  // 위에서 비스듬히 내려다보며 끈다 (바로 위는 화면 방향이 정해지지 않는다)
  const top = (x, z) => ({ pos: [x, 7, z + 3.5], target: [x, 0, z] });
  // 눌러 고른 뒤, 고른 것 위를 눌러 끈다 (편집기는 고른 것만 잡혀 따라온다). 바닥 위 자리로 가리키되 누른 높이만큼 화면에서 띄운다
  const drag = async (from, to, h = 0.9) => {
    const p = await toScreen(from, h), p0 = await toScreen(from, 0), q0 = await toScreen(to, 0);
    await page.mouse.click(...p);
    await page.waitForTimeout(1200);
    await page.mouse.move(...p);
    await page.mouse.down();
    const q = [q0[0] + p[0] - p0[0], q0[1] + p[1] - p0[1]];
    for (let i = 1; i <= 30; i++) { await page.mouse.move(p[0] + ((q[0] - p[0]) * i) / 30, p[1] + ((q[1] - p[1]) * i) / 30); await page.waitForTimeout(30); }
    await page.waitForTimeout(400);
    const saved = page.waitForResponse((r) => r.request().method() === "PATCH", { timeout: 30000 }).catch(() => null);
    await page.mouse.up();
    await saved; // 놓은 자리가 저장될 때까지
    await page.waitForTimeout(2500);
  };
  const shot = async (n) => { if (SHOT) await page.screenshot({ path: path.join(SHOT, n) }); };

  // 1) 냉장고: a 쪽 방 → 벽 너머 b 쪽 방. 스캔 가구는 치워 둔다
  await clear();
  const room = await api(`/api/projects/${PID}/room`, null, "GET");
  if (room.objects?.length) await api(`/api/projects/${PID}/objects/hidden`, { hidden: true, object_ids: room.objects.map((o) => o.object_id) }, "PUT");
  let F = await put(FRIDGE, [H.a, H.fy], Math.PI / 2);
  await open(top(H.wall, H.fy));
  await drag([H.a, H.fy], [H.b, H.fy]);
  let f = await pl(F);
  check("냉장고를 벽 너머 1.5 m 넘게 끌면 건너편 방으로 넘어간다", S * (H.wall - f.center_xz[0]) > 0.45, `x ${f.center_xz[0].toFixed(3)}`);
  await shot("1-fridge-through.png");

  // 4) 벽 앞 30 cm만 더 가리키면 붙어 선다 (b 쪽 → 벽)
  await drag([f.center_xz[0], H.fy], [H.wall + S * (0.3 - 0.46), H.fy]);
  f = await pl(F);
  const gap = S * (H.wall - f.center_xz[0]);
  check("벽 너머 조금만 가리키면 넘어가지 않고 벽에 붙는다", gap > 0.45 && gap < 0.6, `x ${f.center_xz[0].toFixed(3)}`);

  // 3) 바깥벽 너머로 끌면 집 안에 남는다
  await open(top((f.center_xz[0] + H.outer) / 2, H.fy));
  await drag([f.center_xz[0], H.fy], [H.outer - S * 1.8, H.fy]);
  f = await pl(F);
  check("바깥벽 너머(집 밖)로 끌면 벽에 붙은 채 집 안에 있다", S * (f.center_xz[0] - H.outer) > 0.4 && S * (f.center_xz[0] - H.outer) < 0.7, `x ${f.center_xz[0].toFixed(3)}`);
  await shot("3-outside.png");

  // 2) 하부장: a 쪽 → 문 자리 → b 쪽
  const B = await put("decor:basecab", [H.ba, H.by], Math.PI / 2, [0.6, 0.85, 0.6]);
  await open(top(H.wall, H.by));
  await drag([H.ba, H.by], [H.bb, H.by]);
  const b = await pl(B);
  check("하부장이 문 자리를 지나 건너편에 선다", S * (H.wall - b.center_xz[0]) > 0.3 && S * (b.center_xz[0] - H.bmin) > 0.3 && b.center_xz[1] > H.door[0] && b.center_xz[1] < H.door[1], `xz ${b.center_xz.map((v) => v.toFixed(3))}`);
  await shot("2-door.png");

  // 5) '이동'으로 들고 옮기기: 냉장고를 다시 a 쪽 방으로
  await open(top((f.center_xz[0] + H.back) / 2, H.fy));
  const p0 = await toScreen(f.center_xz, 1.0);
  await page.mouse.click(...p0);
  await page.waitForTimeout(1500);
  const moveBtn = page.locator("#actBar button", { hasText: "이동" }).first();
  if (await moveBtn.count()) {
    await moveBtn.click();
    await page.waitForTimeout(600);
    for (let k = 1; k <= 5; k++) { await page.mouse.move(...(await toScreen([f.center_xz[0] + ((H.back - f.center_xz[0]) * k) / 5, H.fy], 0))); await page.waitForTimeout(120); }
    let end = await toScreen([H.back, H.fy], 0); // 든 것 위에 메뉴가 떠 있으면 그 아래 바닥을 누른다
    for (let k = 0; k < 6 && !(await page.evaluate(([x, y]) => document.elementFromPoint(x, y)?.tagName === "CANVAS", end)); k++) end = [end[0], end[1] + 40];
    const saved = page.waitForResponse((r) => r.request().method() === "PATCH", { timeout: 30000 }).catch(() => null);
    await page.mouse.click(...end);
    await saved;
    await page.waitForTimeout(2500);
    f = await pl(F);
    check("들고 옮겨도 벽 너머 a 쪽 방으로 넘어간다", S * (f.center_xz[0] - H.wall) > 0.45, `x ${f.center_xz[0].toFixed(3)}`);
  } else check("메뉴에 '이동' 버튼이 있다", false, await page.evaluate(() => document.getElementById("actBar").innerText));
  await shot("5-held.png");

  // 6) 새로 놓을 때: 목록의 '배치하기'로 띄운 미리보기를 벽 너머로 끌어도 건너편 방에 놓인다
  await clear();
  await open(top(H.a, H.fy)); // 미리보기는 화면 가운데 바닥(a 쪽 방)에 뜬다
  // 목록 칸이 접혀 있거나 다른 판이 덮어도 누를 수 있게 버튼을 바로 누른다
  await page.waitForSelector(`#lib [data-place="${FRIDGE}"]`, { state: "attached", timeout: 30000 });
  await page.evaluate((sku) => window.__lgbOpenPreview(sku), FRIDGE); // PC 목록의 배치하기는 손에 들기라 미리보기를 바로 연다
  await page.waitForTimeout(1500);
  const pv = () => page.evaluate(() => document.getElementById("viewer").viewer.placementPreviewInfo()?.pose?.center_xz);
  if (await pv()) {
    // 미리보기를 a 쪽 방으로 먼저 옮긴 뒤 벽 너머 b 쪽 방으로 끈다
    const dragPreview = async (to) => {
      const from = await pv();
      await page.mouse.move(...(await toScreen(from, 0.9)));
      await page.mouse.down();
      for (let k = 1; k <= 12; k++) await page.mouse.move(...(await toScreen([from[0] + ((to[0] - from[0]) * k) / 12, from[1] + ((to[1] - from[1]) * k) / 12], 0.9)), { steps: 2 });
      await page.mouse.up();
      await page.waitForTimeout(800);
    };
    await dragPreview([H.a, H.fy]);
    const start = await pv();
    check("새로 놓는 미리보기가 a 쪽 방에서 시작한다", S * (start[0] - H.wall) > 0.45, `x ${start[0].toFixed(3)}`);
    await dragPreview([H.b, H.fy]);
    const at = await pv();
    check("새로 놓는 미리보기도 벽 너머로 끌면 건너편 방으로 넘어간다", S * (H.wall - at[0]) > 0.45, `x ${at[0].toFixed(3)}`);
    await shot("6-new-through.png");
    await page.click("#draftCancel").catch(() => {}); // 놓기 판정(문 열림 공간 등)은 이 점검 밖
  } else check("목록의 '배치하기'로 미리보기가 뜬다", false);
  check("페이지 오류 없음", errors.length === 0, errors.join(" | "));
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
