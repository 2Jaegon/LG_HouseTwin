// 고른 방·영역 풀기 점검: 같은 것을 다시 누르기, 빈 곳 누르기, Esc. 끌어서 옮겨 보면 고른 것이 그대로.
//   편집기 벽지 탭(3D에서 방 누르기)과 영역·설비 판(본 화면 평면도에서 영역 누르기) 두 곳을 본다. 집은 바꾸지 않는다.
//   uv run lgb-api            (다른 창)
//   node tests/e2e/deselect_room.js [http://localhost:8000] [pid] [스크린샷 폴더]
//   pid는 방이 둘 이상인 집 (도면으로 만든 집 등). 영역·설비 창은 그 집 방 모양을 영역으로 보여 준다 (서버에 쓰지 않음)
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); } // playwright-core면 CHROME_PATH로 깔린 크롬을 쓴다
const { chromium } = pw;
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const PID = process.argv[3];
const SHOTS = process.argv[4] || "";
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: SHOTS ? 2 : 1 });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e)));
  const shot = async (name) => { if (SHOTS) await page.screenshot({ path: path.join(SHOTS, name) }); };
  const get = (url) => page.evaluate(async (u) => (await fetch(u)).json(), url);

  await page.goto(`${BASE}/#/c/${PID}`, { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.getElementById("plan")?.children.length > 0, null, { timeout: 90000 });
  await page.waitForTimeout(4000);
  await page.evaluate(() => document.querySelector("section.onb")?.remove()); // 가구원 설문은 이 점검과 상관없다
  const { rooms } = await get(`/api/projects/${PID}/rooms`);
  check("방이 둘 이상", rooms.length > 1, rooms.map((r) => r.name).join(", "));

  // ---- 편집기 벽지 탭: 3D에서 방 누르기 ----
  await page.click('#libTabs [data-tab="finish"]');
  await page.waitForTimeout(800);
  const room = rooms.find((r) => r.name === "거실") || rooms[0];
  const c = room.polygon.reduce((a, p) => [a[0] + p[0] / room.polygon.length, a[1] + p[1] / room.polygon.length], [0, 0]);
  const at = async () => page.evaluate((c) => document.getElementById("viewer").viewer.toScreen(c, 0), c);
  const picked = async () => (await page.locator("#decorLib .room-pick .chip.on").textContent()).trim();
  const clickRoom = async () => { const xy = await at(); await page.mouse.click(xy[0], xy[1]); await page.waitForTimeout(900); };
  await clickRoom();
  check("3D에서 누른 방이 골라진다", (await picked()) === room.name, await picked());
  check("푸는 방법을 알려 준다", /Esc/.test(await page.locator("#decorLib .room-tip").textContent()));
  await shot("1-room-picked.png");
  await clickRoom(); // 같은 방 다시
  check("같은 방을 다시 누르면 풀린다", (await picked()) === "집 전체", await picked());
  await clickRoom();
  const box = await page.locator("#viewer").boundingBox();
  await page.mouse.click(box.x + 12, box.y + box.height - 12); // 집 밖 빈 곳
  await page.waitForTimeout(600);
  check("집 밖 빈 곳을 누르면 풀린다", (await picked()) === "집 전체", await picked());
  await clickRoom();
  await page.keyboard.press("Escape");
  await page.waitForTimeout(300);
  check("Esc로 풀린다", (await picked()) === "집 전체", await picked());
  await shot("2-room-released.png");

  // ---- 영역·설비 창: 도면에서 영역 누르기 (방 모양을 영역으로 보여 준다) ----
  const fake = rooms.map((r, i) => ({ zone_id: `z_t${i}`, purpose: i ? "bedroom" : "living", name: r.name, polygon_m: r.polygon }));
  await page.route(`**/api/projects/${PID}/zones`, (route) => (route.request().method() === "GET" ? route.fulfill({ json: fake }) : route.continue()));
  await page.click("#pinBtn"); // 옆 판 → 본 화면을 평면도로
  if ((await page.evaluate(() => document.querySelector(".studio").dataset.view)) !== "plan") await page.click('[data-swap="plan"]');
  await page.waitForSelector(".hp-dock [data-pick-zone]");
  await page.waitForSelector("#plan polygon.zone");
  await page.waitForTimeout(1500);
  const hint = async () => (await page.locator(".hp .hp-detail").textContent()).trim();
  const zoneOn = async () => page.locator("#plan .he-zone").count();
  const zid = fake[0].zone_id;
  const zxy = async () => page.evaluate((id) => { // 영역 안에서 그 영역 자체가 눌리는 점
    const g = document.querySelector(`#plan [data-zone="${id}"]`), b = g.getBoundingClientRect();
    for (let fy = 0.3; fy < 0.8; fy += 0.05) for (let fx = 0.3; fx < 0.8; fx += 0.05) {
      const x = b.left + b.width * fx, y = b.top + b.height * fy;
      if (document.elementFromPoint(x, y)?.closest('#plan') && g.isPointInFill(new DOMPoint(x, y).matrixTransform(g.getScreenCTM().inverse()))) return [x, y];
    }
    return null;
  }, zid);
  const clickZone = async () => { const xy = await zxy(); await page.mouse.click(xy[0], xy[1]); await page.waitForTimeout(400); };
  await clickZone();
  check("영역을 누르면 골라지고 도면에서 진해진다", /^영역/.test(await hint()) && (await zoneOn()) === 1, await hint());
  await shot("3-zone-picked.png");
  await clickZone();
  check("같은 영역을 다시 누르면 풀린다", /영역을 누르면 이름을/.test(await hint()) && (await zoneOn()) === 0, await hint());
  await clickZone();
  const pb = await page.locator("#plan").boundingBox();
  await page.mouse.click(pb.x + 6, pb.y + 6); // 도면 구석 빈 곳
  await page.waitForTimeout(400);
  check("빈 곳을 누르면 풀린다", /영역을 누르면 이름을/.test(await hint()), await hint());
  await clickZone();
  const [x, y] = await zxy();
  await page.mouse.move(x, y); await page.mouse.down(); await page.mouse.move(x + 60, y + 30, { steps: 6 }); await page.mouse.up();
  await page.waitForTimeout(400);
  check("영역 위에서 끌어 옮겨 보면 고른 것이 그대로", /^영역/.test(await hint()), await hint());
  await page.keyboard.press("Escape");
  await page.waitForTimeout(300);
  check("Esc 한 번은 고른 것만 푼다 (창은 그대로)", (await page.locator(".hp").count()) === 1 && /영역을 누르면 이름을/.test(await hint()));
  await page.keyboard.press("Escape");
  await page.waitForTimeout(300);
  check("Esc를 한 번 더 누르면 창이 닫힌다", (await page.locator(".hp").count()) === 0);
  await page.click("#pinBtn"); // 옆 판 → 본 화면을 평면도로
  if ((await page.evaluate(() => document.querySelector(".studio").dataset.view)) !== "plan") await page.click('[data-swap="plan"]');
  await page.waitForSelector(".hp-dock [data-pick-zone]");
  await page.waitForSelector("#plan polygon.zone");
  await page.waitForTimeout(1500);
  await page.click(`.hp [data-pick-zone="${zid}"]`);
  await page.click(`.hp [data-pick-zone="${zid}"]`);
  check("목록에서 같은 영역을 다시 누르면 풀린다", /영역을 누르면 이름을/.test(await hint()));
  check("페이지 오류 없음", errors.length === 0, errors.slice(0, 2).join(" / "));
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
