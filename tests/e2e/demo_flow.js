// 시연 흐름 전체 점검 (plans/virtual-remodel.md S1~S10). 서버를 켠 뒤 실행:
//   uv run lgb-api            (다른 창)
//   node tests/e2e/demo_flow.js [http://localhost:8000]
// Playwright가 필요하다: npm i -g playwright && npx playwright install chromium
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); } // playwright-core면 CHROME_PATH로 깔린 크롬을 쓴다
const { chromium } = pw;
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const ROOT = path.resolve(__dirname, "../..");
const results = [];
const check = (name, ok, info = "") => {
  results.push({ name, ok: !!ok, info });
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`);
};
const j = async (p) => (await fetch(BASE + p)).json();

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => { errors.push(String(e)); console.log("pageerror", e.stack); });
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  const toScreen = (pt, y = 0) => page.evaluate(([t, h]) => document.getElementById("viewer").viewer.toScreen(t, h), [pt, y]);
  const wait = (ms) => page.waitForTimeout(ms);
  const project = (pid) => j(`/api/projects/${pid}`);

  // S1 셀프 스캔: 실제 UGScan 파일 + 도면 올리기
  await page.goto(BASE + "/#/");
  check("첫 화면: 내 집 스캔", await page.isVisible('[data-slot="scan"]'));
  await page.setInputFiles("#fp", path.join(ROOT, "docs/specs/usdz-analysis-2026-11-18.png"));
  await page.setInputFiles("#file", path.join(ROOT, "data/samples/apt_living_kitchen.usdz"));
  await page.click("#go");
  await require("./pass_making.js")(page);
  await page.evaluate(() => document.querySelectorAll(".onb #onbSkip").forEach((b) => b.click())).catch(() => {}); // 늦게 뜬 설문은 건너뛴다
  const pid = page.url().split("#/c/")[1].split("?")[0];
  await page.waitForSelector("#lib .prod");
  await wait(2500);
  let pj = await project(pid);
  const room = await j(`/api/projects/${pid}/room`);
  check("셀프 스캔으로 프로젝트 생성", pj.scan.scanned_by === "customer", pid);
  check("스캔 변환: 벽·창·문", room.walls.length >= 4 && room.openings.length >= 1,
    `벽 ${room.walls.length}, 문·창 ${room.openings.length}, 가구 ${room.objects.length}`);
  check("도면 첨부", !!pj.floorplan);
  check("기본 보기 = 3D", (await page.getAttribute(".studio", "data-view")) === "3d");

  const xs = room.walls.flatMap((w) => [w.start[0], w.end[0]]);
  const ys = room.walls.flatMap((w) => [w.start[1], w.end[1]]);
  const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2;

  // S10 3D에서 놓기 → 끌기 → 돌리기
  // 제품 카드를 누르면 상세 창(사진·치수·사양·색상) → "넣어 보기"로 미리 놓아 보고 배치 확정하면 고른 상태로 둔다
  await page.click("#lib .prod:not(.nosize) >> nth=0");
  check("제품 상세 창", await page.isVisible("#pdModal") && /폭/.test(await page.textContent("#pdModal")) && (await page.$$("#pdModal [data-pd-variant]")).length >= 1);
  await page.click("#pdPlace");
  await require("./confirm_draft.js")(page); // 넣어 보기는 미리 놓아 보고 '배치 확정'으로 놓는다
  pj = await project(pid);
  const pl = pj.scene_state.placements[0];
  check("넣어 보기 → 배치 확정으로 놓기", pj.scene_state.placements.length === 1 && !(await page.isVisible("#pdModal")) && (await page.isVisible("#actMove")), pl && `${pl.verdict}`);
  // 고른 제품은 끌면 따라온다 (방 가운데 쪽으로: 벽 쪽이면 벽에 막힌다)
  let [sx, sy] = await toScreen(pl.center_xz, 0.5);
  // 놓인 자리가 방 가운데와 가까울 수 있으니 거리 비율이 아니라 가운데 쪽으로 1 m를 끈다
  const dd = Math.hypot(cx - pl.center_xz[0], cy - pl.center_xz[1]), ux = dd > 0.1 ? (cx - pl.center_xz[0]) / dd : 1, uy = dd > 0.1 ? (cy - pl.center_xz[1]) / dd : 0;
  const [tx, ty] = await toScreen([pl.center_xz[0] + ux, pl.center_xz[1] + uy], 0.5);
  await page.mouse.move(sx, sy);
  await page.mouse.down();
  for (let i = 1; i <= 10; i++) { await page.mouse.move(sx + ((tx - sx) * i) / 10, sy + ((ty - sy) * i) / 10); await wait(30); }
  await page.mouse.up();
  await wait(2000);
  pj = await project(pid);
  const moved = pj.scene_state.placements[0];
  check("3D에서 끌어 옮기기", Math.hypot(moved.center_xz[0] - pl.center_xz[0], moved.center_xz[1] - pl.center_xz[1]) > 0.3, `${pl.center_xz.map((v) => v.toFixed(2))} → ${moved.center_xz.map((v) => v.toFixed(2))} (방 가운데 ${cx.toFixed(2)},${cy.toFixed(2)}) 화면 ${Math.round(sx)},${Math.round(sy)}→${Math.round(tx)},${Math.round(ty)}`);
  await page.keyboard.press("r");
  await wait(1500);
  pj = await project(pid);
  check("R 키로 45° 돌리기", Math.abs(pj.scene_state.placements[0].yaw_rad - moved.yaw_rad - Math.PI / 4) < 1e-3);

  // 건축 모드: '이동'으로 집어 들기 → 커서 따라오기 → Shift+R → 눌러 내려놓기 (누르기만 하면 고르기)
  const before = pj.scene_state.placements[0];
  await page.click("#actMove");
  await wait(400);
  const h0 = await page.evaluate(() => document.getElementById("viewer").viewer.held());
  check("'이동'으로 집어 들기", !!h0);
  const [hx, hy] = await toScreen([before.center_xz[0] + (cx - before.center_xz[0]) * 0.3, before.center_xz[1] + (cy - before.center_xz[1]) * 0.3 + 0.4], 0.5);
  await page.mouse.move(hx, hy, { steps: 8 });
  await page.keyboard.press("Shift+R");
  await wait(300);
  await page.mouse.click(hx, hy);
  await wait(2000);
  pj = await project(pid);
  const after = pj.scene_state.placements[0];
  check("내려놓으면 자리·방향 저장", Math.hypot(after.center_xz[0] - before.center_xz[0], after.center_xz[1] - before.center_xz[1]) > 0.3
    && Math.abs(after.yaw_rad - before.yaw_rad + Math.PI / 4) < 1e-3,
    `${before.center_xz.map((v) => v.toFixed(2))} → ${after.center_xz.map((v) => v.toFixed(2))}, ${(((after.yaw_rad - before.yaw_rad) * 180) / Math.PI).toFixed(0)}°`);
  check("내려놓은 뒤 손이 빔", !(await page.evaluate(() => document.getElementById("viewer").viewer.held())));
  // 방향키로 살짝 옮기기 (고른 상태). Shift는 1 cm씩, 옆 가구에 닿으면 그 자리에서 멈춘다
  await page.keyboard.press("Shift+ArrowRight");
  await page.keyboard.press("Shift+ArrowRight");
  await wait(1500);
  pj = await project(pid);
  const nud = pj.scene_state.placements[0];
  const nd = Math.hypot(nud.center_xz[0] - after.center_xz[0], nud.center_xz[1] - after.center_xz[1]);
  check("Shift+방향키로 1 cm씩 옮기기", nd > 0.005 && nd < 0.023, `${nd.toFixed(3)} m`);
  // 카메라 WASD
  const cam0 = await toScreen(nud.center_xz);
  await page.keyboard.down("d"); // 누르고 있는 동안 미끄러지듯 움직인다
  await wait(400);
  await page.keyboard.up("d");
  await wait(300);
  const cam1 = await toScreen(nud.center_xz);
  check("D 키로 카메라 이동", Math.abs(cam1[0] - cam0[0]) > 5);

  // 색·재질 (같은 모델의 LGE.COM 다른 SKU)
  await wait(1500); // 방향키로 옮긴 저장이 끝나 선택 칸이 다시 그려진 뒤에 누른다
  const sw = page.locator("#insp [data-variant]"), nsw = await sw.count();
  let want = null;
  if (nsw > 1) { want = await sw.nth(1).getAttribute("data-variant"); await sw.nth(1).click(); await wait(1500); pj = await project(pid); }
  check("같은 모델 안에서 색·재질 바꾸기", !want || pj.scene_state.placements[0].sku === want, `옵션 ${nsw}개`);
  const fams = await j("/api/catalog/families"), skus = await j("/api/catalog");
  const famOf = new Map(fams.flatMap((f) => f.variants.map((v) => [v.sku, f.family_id])));
  const cardSkus = await page.$$eval("#lib .prod", (els) => els.map((e) => e.dataset.sku));
  check("제품 목록은 모델 단위", cardSkus.length > 0 && new Set(cardSkus.map((x) => famOf.get(x))).size === cardSkus.length && fams.length < skus.length,
    `카드 ${cardSkus.length}개 · ${skus.length}개 SKU → ${fams.length}개 모델`);

  // 평면도 보기에서도 넣어 보기 (고른 제품 판을 닫아야 왼쪽이 제품 목록이다)
  if (await page.isVisible("#inspClose")) await page.click("#inspClose");
  await page.click('[data-swap="plan"]');
  await wait(700);
  await page.click("#lib .prod:not(.nosize) >> nth=1");
  await page.waitForSelector("#pdPlace", { state: "visible" });
  await page.click("#pdPlace");
  await require("./confirm_draft.js")(page);
  pj = await project(pid);
  // 미리 놓아 보기는 3D에서 하니 평면도 보기였어도 3D로 바뀐다. 확정하면 그 제품이 골라진 채로 남는다
  check("평면도 보기에서 넣어 보기 (3D로 바꿔 미리 놓기)", pj.scene_state.placements.length === 2 && (await page.getAttribute(".studio", "data-view")) === "3d");
  // 골라진 제품을 Delete로 빼기
  await page.keyboard.press("Delete");
  await wait(1500);
  pj = await project(pid);
  check("선택한 제품 빼기", pj.scene_state.placements.length === 1);

  // S4 스캔 가구: 누르면 고르기만 하고, '이동'으로 집어 옮긴 뒤 R로 돌려 내려놓기
  if ((await page.getAttribute(".studio", "data-view")) !== "3d") await page.click('[data-swap="3d"]');
  await wait(900);
  const ob = room.objects.find((o) => o.category === "table") || room.objects[0];
  [sx, sy] = await toScreen([ob.position[0], ob.position[2]], ob.bbox_m.h);
  await page.mouse.click(sx, sy);
  await wait(700);
  check("가구를 누르면 고르기만", !(await page.evaluate(() => document.getElementById("viewer").viewer.held())) && (await page.isVisible("#actMove")));
  await page.click("#actMove");
  const [fx, fy] = await toScreen([ob.position[0] + 0.7, ob.position[2] + 0.5], ob.bbox_m.h);
  await page.mouse.move(fx, fy, { steps: 8 });
  await page.keyboard.press("r");
  await page.mouse.click(fx, fy);
  await wait(2500);
  pj = await project(pid);
  const op = (pj.scene_state.object_poses || {})[ob.object_id];
  check("스캔 가구 집어 옮기고 돌리기", !!op && Math.hypot(op.center_xz[0] - ob.position[0], op.center_xz[1] - ob.position[2]) > 0.2
    && Math.abs(op.yaw_rad - ob.yaw_rad - Math.PI / 4) < 1e-3, op && `${ob.position[0].toFixed(2)},${ob.position[2].toFixed(2)} → ${op.center_xz.map((v) => v.toFixed(2))}, ${(((op.yaw_rad - ob.yaw_rad) * 180) / Math.PI).toFixed(0)}°`);
  // Delete로 가구 지우기 (고른 상태)
  await page.keyboard.press("Delete");
  await wait(2000);
  pj = await project(pid);
  check("Delete로 가구 지우기", (pj.scene_state.hidden_objects || []).includes(ob.object_id));

  // 스캔 가구 한꺼번에 치우기 → 되돌리기 (되돌리기는 한꺼번에 치운 것만 되살린다)
  const hidBefore = (pj.scene_state.hidden_objects || []).length;
  await page.click("#furn");
  await page.click("#furnAll");
  await wait(2500);
  pj = await project(pid);
  check("가구 모두 치우기", (pj.scene_state.hidden_objects || []).length === room.objects.length);
  await page.click("#furnAll");
  await wait(2500);
  pj = await project(pid);
  check("가구 되돌리기", (pj.scene_state.hidden_objects || []).length === hidBefore, `${hidBefore}개는 그대로`);
  await page.click("#furn");
  await wait(1500);
  const st = await page.evaluate(() => document.getElementById("viewer").viewer.stats());
  check("3D 가구를 Blender 모델로 그리기", st.furniture > room.objects.length, `부품 ${st.furniture}개`);

  // 벽지 색 (왼쪽 '벽지·바닥' 탭, 집 전체)
  await page.click('#libTabs [data-tab="finish"]');
  await page.waitForSelector("#decorLib [data-fin]");
  await page.click('#decorLib .dsec:has(h3:text-is("벽지")) [data-fin] >> nth=3');
  await wait(1500);
  pj = await project(pid);
  check("벽지 색 바꾸기", !!pj.scene_state.finish_ids?.wall, pj.scene_state.materials?.wall);
  // 가전이 아닌 탭에서도 탭 줄이 남아 다른 탭으로 돌아갈 수 있어야 한다 (탭 줄이 1px로 접히던 것)
  await page.click('#libTabs [data-tab="furniture"]');
  await wait(600);
  const tabsH = await page.$eval("#libTabs", (el) => el.getBoundingClientRect().height);
  await page.click('#libTabs [data-tab="lg"]', { timeout: 4000 }).catch(() => {});
  check("가구 탭에서 가전 탭으로 돌아가기", tabsH > 30 && (await page.$eval(".lib", (l) => l.dataset.tab)) === "lg", `탭 줄 높이 ${Math.round(tabsH)}px`);

  // 영역 그리기: 도면에 표시 창에서 영역 도구로 네 점을 찍고 첫 점을 다시 눌러 닫는다
  const zonesBefore = (await j(`/api/projects/${pid}/zones`)).length;
  await page.click("#pinBtn"); // 2D 평면도 창으로 열린다 (12-15)
  await page.waitForSelector("#hpPlan");
  await page.click('[data-tab="zone"]');
  await page.click('[data-purpose="kitchen"]');
  const hpAt = async (x, y) => {
    const [hx, hy] = await page.evaluate(([x, y]) => {
      const svg = document.querySelector("#hpPlan"), pt = svg.createSVGPoint();
      pt.x = x; pt.y = y;
      const s = pt.matrixTransform(svg.getScreenCTM());
      return [s.x, s.y];
    }, [x, y]);
    await page.mouse.click(hx, hy);
    await wait(250);
  };
  const zq = [[cx - 0.5, cy - 0.5], [cx + 0.5, cy - 0.5], [cx + 0.5, cy + 0.5], [cx - 0.5, cy + 0.5]];
  for (const [x, y] of zq) await hpAt(x, y);
  await hpAt(...zq[0]);
  await wait(800);
  await page.click("#hpClose");
  await wait(2000);
  const zones = await j(`/api/projects/${pid}/zones`);
  check("도면에 영역 그리기", zones.length === zonesBefore + 1, `${zonesBefore} → ${zones.length}`);

  // 벽 재기 (선택 입력): 벽 하나를 누르고 줄자로 잰 길이 넣기
  await page.click("#measureBtn");
  const w0m = room.walls[0];
  [sx, sy] = await toScreen([(w0m.start[0] + w0m.end[0]) / 2, (w0m.start[1] + w0m.end[1]) / 2], 1.2);
  await page.mouse.click(sx, sy);
  await page.waitForSelector("#measureCard:not([hidden]) #measureMm", { timeout: 5000 }).catch(() => {});
  const picked = await page.$eval("#measureMm", (e) => e.placeholder).catch(() => "");
  await page.fill("#measureMm", picked.replace(/[^\d]/g, "") || String(Math.round(w0m.scanned.length_m * 1000)));
  await page.click('#measureCard button[type="submit"]');
  await wait(2000);
  const room2 = await j(`/api/projects/${pid}/room`);
  check("벽 실측값 넣기", room2.walls.some((w) => w.measured?.by === "customer"), picked);
  await page.keyboard.press("Escape");

  // S6~S8 살아 보기: 켜면 채광은 큰 창 기준 방향을 잡고, 와이파이·동선은 놓을 자리부터 묻는다
  const res = (k) => page.textContent(`#simctl [data-sec="${k}"]`).catch(() => "");
  await page.click('[data-sim="daylight"]');
  await wait(3000);
  pj = await project(pid);
  check("채광: 방향 잡기", pj.site?.north_deg != null, pj.site?.north_deg);
  check("채광: 시간 바", await page.isVisible("#sunTime"));
  await page.click('[data-sim="daylight"]');

  await page.click('[data-sim="wifi"]');
  await wait(800);
  [sx, sy] = await toScreen([cx, cy]);
  await page.mouse.move(sx, sy, { steps: 4 });
  await page.mouse.click(sx, sy);
  await wait(4000);
  pj = await project(pid);
  check("와이파이: 공유기 놓기", !!pj.scene_state.router);
  check("와이파이: 세기 요약", /%|dB|좋/.test(await res("wifi")));
  await page.click('[data-sim="wifi"]');

  await page.click('[data-sim="flow"]');
  await wait(800);
  [sx, sy] = await toScreen([cx, cy]);
  await page.mouse.move(sx, sy, { steps: 4 });
  await page.mouse.click(sx, sy);
  await wait(3000);
  pj = await project(pid);
  check("동선: 출발 자리 놓기", !!pj.scene_state.marks?.start);
  check("동선: 걸어 보기", /앞까지|걸어/.test(await res("flow")));
  await page.click('[data-sim="flow"]');
  await wait(500);

  // 1인칭 둘러보기: 눈높이 1.6 m, WASD로 걷고, 벽·가구는 못 지나가고, 집어 들기는 꺼진다
  await page.$eval('[data-swap="3d"]', (b) => b.click());
  await page.click("#walk");
  await wait(800);
  const walkInfo = () => page.evaluate(() => document.getElementById("viewer").viewer.walkInfo());
  const w0 = await walkInfo();
  check("둘러보기: 눈높이 1.6 m", !!w0 && Math.abs(w0.pos[1] - 1.6) < 1e-6 && !w0.blocked);
  await page.keyboard.down("w"); await wait(1200); await page.keyboard.up("w");
  const w1 = await walkInfo();
  check("둘러보기: W로 걷기", Math.hypot(w1.pos[0] - w0.pos[0], w1.pos[2] - w0.pos[2]) > 0.3, `${Math.hypot(w1.pos[0] - w0.pos[0], w1.pos[2] - w0.pos[2]).toFixed(2)} m`);
  await page.keyboard.down("w"); await wait(9000); await page.keyboard.up("w");
  const w2 = await walkInfo();
  const [bx0, by0, bx1, by1] = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
  check("둘러보기: 벽·가구를 지나가지 않음", !w2.blocked && w2.pos[0] > bx0 && w2.pos[0] < bx1 && w2.pos[2] > by0 && w2.pos[2] < by1,
    w2.pos.map((v) => v.toFixed(2)).join(","));
  const vb = await page.$eval("#viewer canvas", (c) => { const r = c.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; });
  await page.mouse.click(vb[0] + vb[2] / 2, vb[1] + vb[3] / 2);
  await wait(400);
  check("둘러보기: 누르면 집어 들기 안 함", !(await page.evaluate(() => document.getElementById("viewer").viewer.held())));
  await page.keyboard.press("Escape");
  await page.evaluate(() => document.exitPointerLock?.()); // 사람은 Esc로 풀지만 자동 브라우저는 직접 푼다
  await page.click("#viewTop"); // '위에서'로 돌아가기
  await wait(500);
  check("둘러보기 끝내면 원래 보기", (await page.evaluate(() => document.getElementById("viewer").viewer.walking())) === false);

  // 렌더 이미지
  const shotRes = page.waitForResponse((r) => r.url().includes("/photoreal") && r.request().method() === "POST", { timeout: 300000 }).catch(() => null);
  await page.click("#render");
  // Blender(Cycles) 렌더는 CPU에서 1분 가까이 걸린다. BLENDER_TIMEOUT_S(300초) 안에 끝나면 통과.
  // 서버에 Blender도 AI 키도 없으면 503으로 '지금은 못 그려요' 안내만 뜬다: 그때는 건너뛴다
  const shotStatus = (await shotRes)?.status();
  if (shotStatus === 503) {
    console.log("SKIP  렌더 이미지  · 이 서버에는 Blender·AI 키가 없다 (503)");
  } else {
    await page.waitForSelector("#renderBox:not([hidden])", { timeout: 300000 }).catch(() => {});
    check("렌더 이미지", await page.isVisible("#renderBox"), `응답 ${shotStatus}`);
  }
  await page.click("#renderClose").catch(() => {});

  // 방문 신청 · 기사 화면 (희망 날짜는 첫날이 골라져 있다)
  const viewBefore = await page.getAttribute(".studio", "data-view");
  await page.goto(BASE + "/#/r");
  await wait(600);
  await page.fill('#req [name="name"]', "시연 고객");
  await page.fill('#req [name="contact"]', "010-0000-0000");
  await page.fill('#req [name="address"]', "서울시 강남구 테헤란로 123");
  await page.check("#vAgree");
  await page.click("#reqGo");
  await wait(1000);
  check("방문 스캔 신청", /요청 번호/.test(await page.textContent("#reqDone")));
  // 다른 화면에 다녀와도 내 집이 그대로: '꾸미던 집으로 돌아가기' → 꾸미던 집, 보던 보기도 그대로
  await page.click(".visit-back.alt");
  await page.waitForFunction((id) => location.hash.startsWith("#/c/" + id), pid, { timeout: 10000 }).catch(() => {});
  await page.waitForSelector("#lib .prod", { timeout: 20000 }).catch(() => {});
  check("방문 신청 다녀와도 내 집 그대로", page.url().includes("#/c/" + pid) && (await page.$$('[data-slot="scan"]')).length === 0);
  const viewNow = await page.getAttribute(".studio", "data-view");
  check("보던 보기 그대로", viewNow === viewBefore, viewNow);
  check("작은 화면은 오른쪽 패널 아래 미니맵", viewNow === "split" || (await page.$$("#minimap .pane")).length === 1);
  await page.goto(BASE + `/#/t/${pid}`);
  await wait(1500);
  // 기사 화면은 승인된 기사 계정으로만 열린다 (고객 링크로는 로그인부터 묻는다)
  check("기사 화면은 기사 로그인부터", /승인된 기사/.test(await page.textContent("#app")) && (await page.$$("#walls tr")).length === 0);

  // 웹앱 설치
  const swState = await page.evaluate(async () => (await navigator.serviceWorker.ready).active?.state);
  check("웹앱: 서비스 워커", swState === "activated");

  // 휴대폰 폭
  const phone = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  const pp = await phone.newPage();
  await pp.goto(BASE + `/#/c/${pid}?t=${pj.share_token}`);
  await pp.waitForSelector("#lib .prod", { state: "attached" });
  await pp.waitForTimeout(2000);
  check("휴대폰 390px 가로 스크롤 없음", (await pp.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);

  const errs = shotStatus === 503 ? errors.filter((e) => !/status of 503/.test(e)) : errors; // 건너뛴 렌더의 503은 빼고
  check("화면 오류 없음", errs.length === 0, errs.slice(0, 3).join(" | "));
  await browser.close();
  const failed = results.filter((r) => !r.ok);
  console.log(`\n${results.length - failed.length}/${results.length} 통과`);
  process.exit(failed.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
