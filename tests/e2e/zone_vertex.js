// 영역·설비 창에서 고른 영역의 꼭짓점 끌기·점 더하기·점 지우기를 실제 크롬으로 해 본다.
//   node tests/e2e/zone_vertex.js "<집 화면 주소 #/c/p_…?t=…>" [스크린샷 폴더]
//   배포 전: LOCAL_WEB=apps/web 을 붙이면 운영 집 화면에 이 폴더의 CSS·JS를 끼워 본다
// 집에 영역이 없으면 '도면 방 이름으로 채우기'로 채운 뒤 거실(없으면 첫 영역)을 고친다. 고친 집은 시험용 집이어야 한다.
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const URL_ = process.argv[2], SHOT = process.argv[3] || "";
const ok = (c, m) => { console.log(`${c ? "PASS" : "FAIL"} ${m}`); if (!c) process.exitCode = 1; };
(async () => {
  const b = await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, headless: true });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  p.on("pageerror", (e) => console.log("PAGEERR", e.message));
  if (process.env.LOCAL_WEB) await p.route(/\.(css|js)(\?|$)/, async (rt) => {
    const u = new URL(rt.request().url()), f = require("path").join(process.env.LOCAL_WEB, u.pathname);
    if (u.host === new URL(URL_).host && !/config\.js$/.test(f) && require("fs").existsSync(f)) return rt.fulfill({ path: f });
    return rt.continue();
  });
  const zonesNow = () => p.evaluate(async () => {
    const m = location.hash.match(/#\/c\/(p_[\w-]+)\?t=([^&]+)/), api = window.LGB_API || "";
    return (await fetch(`${api}/api/projects/${m[1]}/zones`, { headers: { "x-share-token": decodeURIComponent(m[2]) } })).json();
  });
  await p.goto(URL_, { waitUntil: "domcontentloaded" });
  await p.waitForSelector(".studio .canvas", { timeout: 60000 }); await p.waitForTimeout(8000);
  await p.evaluate(() => { document.querySelector(".tour")?.remove(); const pf = document.querySelector(".pf"); if (pf) [...pf.querySelectorAll("button")].find((x) => /닫기|취소/.test(x.textContent))?.click(); });
  await p.click("#pinBtn"); await p.waitForTimeout(4000);
  if (await p.$("#hpFill")) { await p.click("#hpFill"); await p.waitForTimeout(5000); }
  const zs = await zonesNow(), z = zs.find((q) => q.purpose === "living") || zs[0];
  ok(!!z, `고칠 영역 ${z?.name}`);
  await p.click(`[data-pick-zone="${z.zone_id}"]`); await p.waitForTimeout(800);
  const n0 = await p.$$eval("[data-vtx]", (a) => a.length); // 일직선 위 점은 빼고 모서리만
  ok(n0 >= 3 && n0 <= z.polygon_m.length, `꼭짓점 손잡이 ${n0}개 (저장된 점 ${z.polygon_m.length}개)`);
  if (SHOT) await p.screenshot({ path: `${SHOT}/zv0.png`, animations: "disabled" });
  const center = async (sel) => { const r = await (await p.$(sel)).boundingBox(); return [r.x + r.width / 2, r.y + r.height / 2]; };
  const dragBy = async (sel, dx, dy) => {
    const [x, y] = await center(sel);
    await p.mouse.move(x, y); await p.mouse.down();
    for (let k = 1; k <= 8; k++) await p.mouse.move(x + dx * k / 8, y + dy * k / 8);
    await p.mouse.up(); await p.waitForTimeout(3500);
  };
  // 1) 변 가운데 점을 바깥으로 끌면 점이 하나 는다
  await dragBy('[data-vmid="0"]', 0, 0); // 움직이지 않으면 그대로
  ok((await zonesNow()).find((q) => q.zone_id === z.zone_id).polygon_m.length === z.polygon_m.length, "누르기만 하면 그대로");
  await dragBy('[data-vmid="0"]', 25, 25);
  const z1 = (await zonesNow()).find((q) => q.zone_id === z.zone_id);
  ok(z1.polygon_m.length === n0 + 1, `변 가운데를 끌어 점 ${n0} → ${z1.polygon_m.length}`);
  // 2) 더한 꼭짓점을 끌어 옮긴다
  await p.click(`[data-pick-zone="${z.zone_id}"]`).catch(() => {}); await p.waitForTimeout(500);
  if (!(await p.$("[data-vtx]"))) { await p.click(`[data-pick-zone="${z.zone_id}"]`); await p.waitForTimeout(500); }
  await dragBy('[data-vtx="1"]', -12, -12);
  const z2 = (await zonesNow()).find((q) => q.zone_id === z.zone_id);
  ok(JSON.stringify(z2.polygon_m[1]) !== JSON.stringify(z1.polygon_m[1]) && z2.polygon_m.length === n0 + 1, "꼭짓점을 끌어 옮김");
  if (SHOT) await p.screenshot({ path: `${SHOT}/zv1.png`, animations: "disabled" });
  // 3) 그 꼭짓점을 눌러 고르고 '꼭짓점 지우기'
  if (!(await p.$("[data-vtx]"))) { await p.click(`[data-pick-zone="${z.zone_id}"]`); await p.waitForTimeout(500); }
  const [vx, vy] = await center('[data-vtx="1"]');
  await p.mouse.click(vx, vy); await p.waitForTimeout(600);
  ok(!!(await p.$("#hpVDel")), "꼭짓점을 누르면 지우기 단추");
  await p.click("#hpVDel"); await p.waitForTimeout(3500);
  const z3 = (await zonesNow()).find((q) => q.zone_id === z.zone_id);
  ok(z3.polygon_m.length === n0, `꼭짓점 지우기 ${n0 + 1} → ${z3.polygon_m.length}`);
  if (SHOT) await p.screenshot({ path: `${SHOT}/zv2.png`, animations: "disabled" });
  await b.close();
})();
