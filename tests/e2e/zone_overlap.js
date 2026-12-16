// 겹친 영역 점검: 도면 방 이름으로 미리 채운 거실·주방 위에 거실을 새로 그리면, 새 거실이 그 자리를 차지하고
// 기존 거실에 남은 곳은 '기타', 옆 주방은 겹친 곳만 내주고 주방 그대로 (영역이 겹쳐 남지 않는다). Ctrl+Z 한 번이면 원래 거실·주방으로 돌아온다.
// 편집기 위 '영역·설비'(2D 평면도 창): 예전처럼 겹친 채 저장된 거실이 있으면 창을 열 때 나중에 그린 거실 기준으로 정리된다.
//   STORAGE_DIR=<빈 폴더> CATALOG_INCLUDE_DEMO=1 SHARE_GATE=0 DATABASE_URL= uv run python tests/e2e/area_zones_server.py 8097   (다른 창)
//   node tests/e2e/zone_overlap.js http://127.0.0.1:8097 [스크린샷 폴더]
// playwright가 없으면 playwright-core + CHROME_PATH(설치된 크롬)로 돈다.
let pw;
try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const path = require("path");

const BASE = process.argv[2] || "http://127.0.0.1:8097";
const SHOTS = process.argv[3] || path.join(__dirname, "out");
const PLAN = path.join(__dirname, "out", "area_zones_plan.png");
const fail = (m) => { throw new Error(m); };
const NEW = [[3, 0.5], [7, 0.5], [7, 2.5], [3, 2.5]]; // 거실(0~5 m)과 주방(5~8 m, 위 칸)에 걸친다
const NEW_3D = [[1, 1], [4, 1], [4, 3], [1, 3]]; // 3D는 오른쪽 창이 주방을 가려서 거실 한가운데에 (둘레에 남은 거실은 이어져 있으니 기타 하나)

const toScreen = (page, x, y) => page.evaluate(([x, y]) => {
  const svg = document.querySelector("#hpPlan"), pt = svg.createSVGPoint();
  pt.x = x; pt.y = y;
  const s = pt.matrixTransform(svg.getScreenCTM());
  return [s.x, s.y];
}, [x, y]);
const area = (poly) => Math.abs(poly.reduce((a, p, i) => { const q = poly[(i + 1) % poly.length]; return a + p[0] * q[1] - q[0] * p[1]; }, 0)) / 2;

/** 5 cm 간격 점마다 덮은 영역 수를 세서 겹친 곳이 있는지 */
function overlaps(zones) {
  const inside = (p, poly) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [a, b] = [poly[i], poly[j]]; if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < ((b[0] - a[0]) * (p[1] - a[1])) / (b[1] - a[1]) + a[0]) c = !c; } return c; };
  for (let x = 0.026; x < 8; x += 0.05) for (let y = 0.026; y < 6; y += 0.05) if (zones.filter((z) => inside([x, y], z.polygon_m)).length > 1) return [x, y];
  return null;
}

async function check(req, pid, label, drawn, kitchen, others) {
  const zones = await req(`/api/projects/${pid}/zones`);
  const desc = zones.map((z) => `${z.name}(${area(z.polygon_m).toFixed(1)}㎡)`).join(", ");
  console.log(`${label}:`, desc);
  const o = overlaps(zones);
  if (o) fail(`${label}: 영역이 겹쳐 남았다 (${o.map((v) => v.toFixed(2))})`);
  const living = zones.filter((z) => z.purpose === "living");
  if (living.length !== 1 || Math.abs(area(living[0].polygon_m) - area(drawn)) > 0.05) fail(`${label}: 거실은 새로 그린 하나만 남아야 한다`);
  // 옆 주방은 겹친 곳만 내주고 이름은 그대로 (절반 넘게 덮이지 않았으니)
  const k = zones.filter((z) => z.purpose === "kitchen");
  if (k.length !== 1 || Math.abs(area(k[0].polygon_m) - kitchen) > 0.05) fail(`${label}: 주방은 겹친 곳만 내주고 주방으로 남아야 한다`);
  if (zones.filter((z) => z.name === "기타").length !== others) fail(`${label}: 기존 거실의 남은 곳이 기타 ${others}개가 되어야 한다`);
  return zones;
}

(async () => {
  require("fs").mkdirSync(SHOTS, { recursive: true });
  const req = (p, opt = {}) => fetch(BASE + p, { ...opt, headers: { "content-type": "application/json" } }).then((r) => r.json());
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.on("pageerror", (e) => console.log("pageerror", e.stack));
  let pid = null; // 영역 창 주소에는 집 번호가 없어 요청 주소에서 찾는다
  page.on("request", (r) => { pid = pid || (r.url().match(/\/api\/projects\/(p_\w+)/) || [])[1] || null; });
  try {
    await page.goto(BASE + "/#/new", { waitUntil: "domcontentloaded" });
    await page.setInputFiles('[data-slot="plan"] input', PLAN);
    await page.click("#go");
    await page.waitForSelector(".setup-guide", { timeout: 120000 }); // 만든 뒤 본 화면 안내에서 영역·설비를 연다 (12-15)
    await page.waitForSelector(".mk", { state: "detached", timeout: 60000 });
    await page.click('.setup-guide [data-guide-step="zone"]');
    await page.waitForSelector(".hp-first .hp-zone-btn", { timeout: 60000 });
    if (!pid) fail("집 번호를 못 찾았다");
    const before = await req(`/api/projects/${pid}/zones`);
    console.log("미리 채운 영역:", before.map((z) => z.name).join(", "));

    // 2D 평면도 창에서 거실을 그린다
    await page.click('[data-purpose="living"]');
    for (const [x, y] of [...NEW, NEW[0]]) { const [sx, sy] = await toScreen(page, x, y); await page.mouse.click(sx, sy); await page.waitForTimeout(250); }
    await page.waitForFunction(() => [...document.querySelectorAll(".hp-zone-btn")].some((b) => b.textContent.includes("기타")), null, { timeout: 10000 });
    await page.screenshot({ path: path.join(SHOTS, "overlap_1_plan.png") });
    await check(req, pid, "2D로 그린 뒤", NEW, 9 - 4, 1);

    // 되돌리기: 기존 거실·주방이 원래 모양으로
    await page.keyboard.press("Escape");
    await page.click("#hpUndo");
    await page.waitForFunction(() => ![...document.querySelectorAll(".hp-zone-btn")].some((b) => b.textContent.includes("기타")), null, { timeout: 10000 });
    const undone = await req(`/api/projects/${pid}/zones`);
    const same = JSON.stringify(undone.map((z) => [z.zone_id, z.name, z.polygon_m]).sort()) === JSON.stringify(before.map((z) => [z.zone_id, z.name, z.polygon_m]).sort());
    if (!same) fail("되돌리기로 원래 영역이 돌아와야 한다: " + undone.map((z) => z.name).join(", "));
    console.log("되돌린 뒤:", undone.map((z) => z.name).join(", "));

    // 편집기 위 '영역·설비'(2D 평면도 창)를 열 때도 같은 정리
    await page.click("#hpDone").catch(() => {});
    await page.goto(`${BASE}/#/c/${pid}`, { waitUntil: "domcontentloaded" });
    await req(`/api/projects/${pid}/home/skip`, { method: "POST", body: "{}" });
    await page.reload({ waitUntil: "domcontentloaded" });
    await page.waitForSelector("#lib .prod", { timeout: 60000 });
    await page.waitForTimeout(4000);
    for (let i = 0; i < 3 && (await page.locator(".tour").count()); i++) { await page.locator(".tour button", { hasText: "건너뛰기" }).first().click().catch(() => {}); await page.waitForTimeout(400); }
    // 고치기 전 방식(겹침 정리 없이)으로 거실을 하나 더 저장해 둔다
    await req(`/api/projects/${pid}/zones`, { method: "POST", body: JSON.stringify({ purpose: "living", polygon_m: NEW_3D, name: "거실" }) });
    if (!overlaps(await req(`/api/projects/${pid}/zones`))) fail("시험 준비: 겹친 거실이 있어야 한다");
    await page.click("#pinBtn");
    await page.waitForSelector(".hp .hp-zone-btn", { timeout: 10000 });
    await page.waitForFunction(() => [...document.querySelectorAll(".hp .hp-zone-btn")].filter((b) => b.textContent.includes("기타")).length === 1, null, { timeout: 10000 });
    await page.screenshot({ path: path.join(SHOTS, "overlap_2_3d.png") });
    await check(req, pid, "편집기에서 창을 열어 정리한 뒤", NEW_3D, 9, 1);
    console.log("ok");
  } catch (e) {
    await page.screenshot({ path: path.join(SHOTS, "overlap_fail.png") }).catch(() => {});
    console.error(e.message);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
})();
