// 3D에서 영역·설비 고치기 점검: 편집기 '영역·설비'를 누르면 3D 오른쪽에 창이 붙고, 3D 바닥을 눌러 영역을 고르고
// 꼭짓점을 끌어 고치고(되돌리기까지), 콘센트를 찍는다. 평면도로 바꿔도 판이 그대로다 (평면도에서 고치기는 edit_in_place.js).
//   STORAGE_DIR=<빈 폴더> uv run python -c "from core.service import Service; print(Service().create_project_from_usdz(open('data/samples/apt_living_kitchen.usdz','rb').read())['share_token'])"
//   STORAGE_DIR=<같은 폴더> SHARE_GATE=0 API_PORT=8062 uv run lgb-api   (다른 창)
//   node tests/e2e/area_zones_3d.js http://127.0.0.1:8062 p_001 [스크린샷 폴더]
// playwright가 없으면 playwright-core + CHROME_PATH(설치된 크롬)로 돈다. 영역은 이 점검이 만들고 끝에 지운다.
let pw;
try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const path = require("path");

const BASE = process.argv[2] || "http://127.0.0.1:8062";
const PID = process.argv[3] || "p_001";
const SHOTS = process.argv[4] || path.join(__dirname, "out");
const fail = (m) => { throw new Error(m); };

(async () => {
  require("fs").mkdirSync(SHOTS, { recursive: true });
  const req = (p, opt = {}) => fetch(BASE + p, { ...opt, headers: { "content-type": "application/json" } }).then((r) => r.json());
  await req(`/api/projects/${PID}/home/skip`, { method: "POST", body: "{}" });
  const z = await req(`/api/projects/${PID}/zones`, { method: "POST", body: JSON.stringify({ purpose: "kitchen", polygon_m: [[0.3, 0.3], [3, 0.3], [3, 2.5], [0.3, 2.5]] }) });
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.on("pageerror", (e) => console.log("pageerror", e.stack));
  try {
    await page.goto(`${BASE}/#/c/${PID}`, { waitUntil: "domcontentloaded" });
    await page.waitForSelector("#lib .prod", { timeout: 60000 });
    await page.waitForTimeout(5000);
    for (let i = 0; i < 3 && (await page.locator(".tour").count()); i++) { await page.locator(".tour button", { hasText: "건너뛰기" }).first().click().catch(() => {}); await page.waitForTimeout(400); }
    const at = (x, y) => page.evaluate(([x, y]) => window.__lgbToScreen([x, y]), [x, y]);

    await page.click("#pinBtn");
    await page.waitForSelector(".hp-dock .hp-zone-btn", { timeout: 10000 });
    if (await page.locator(".hp:not(.hp-dock)").count()) fail("영역·설비는 3D 오른쪽 창으로 열려야 한다 (평면도 창이 떴다)");
    const box = await page.locator(".hp-dock .hp-card").boundingBox();
    const side = await page.locator(".side-body").boundingBox();
    if (box.x < side.x - 1 || box.x + box.width > side.x + side.width + 1) fail("창 내용이 오른쪽 칸 밖으로 넘친다");

    // 3D 바닥을 눌러 영역 고르기 → 꼭짓점 손잡이가 생긴다
    const [cx, cy] = await at(1.65, 1.4);
    await page.mouse.click(cx, cy);
    await page.waitForSelector(".hp-dock #hpZName", { timeout: 5000 });
    // 오른쪽 위 꼭짓점 (3, 2.5)를 (3.4, 3.2)쪽으로 끈다
    const [vx, vy] = await at(3, 2.5), [tx, ty] = await at(3.4, 3.2);
    await page.mouse.move(vx, vy);
    await page.mouse.down();
    for (let i = 1; i <= 8; i++) await page.mouse.move(vx + ((tx - vx) * i) / 8, vy + ((ty - vy) * i) / 8);
    await page.mouse.up();
    await page.waitForTimeout(1500);
    const moved = (await req(`/api/projects/${PID}/zones`)).find((q) => q.zone_id === z.zone_id).polygon_m;
    console.log("끈 뒤 영역:", JSON.stringify(moved));
    if (Math.hypot(moved[2][0] - 3.4, moved[2][1] - 3.2) > 0.2) fail("꼭짓점이 끈 자리로 옮겨지지 않았다");
    await page.screenshot({ path: path.join(SHOTS, "area3d_1_vertex.png") });
    await page.mouse.click(cx, cy); // 3D에 키보드 자리를 두고 Ctrl+Z (창이 되돌린다. 편집기 되돌리기는 같이 돌지 않는다)
    await page.keyboard.press("Control+z");
    await page.waitForTimeout(1200);
    const back = (await req(`/api/projects/${PID}/zones`)).find((q) => q.zone_id === z.zone_id).polygon_m;
    if (JSON.stringify(back) !== JSON.stringify([[0.3, 0.3], [3, 0.3], [3, 2.5], [0.3, 2.5]])) fail("되돌리기로 원래 영역이 돌아와야 한다");

    // 콘센트 탭에서 바닥을 누르면 핀이 찍힌다
    const pins0 = (await req(`/api/projects/${PID}/home`)).pins.length;
    await page.click('.hp-dock [data-tab="power"]');
    const [px, py] = await at(5, 1);
    await page.mouse.click(px, py);
    await page.waitForTimeout(1500);
    const pins1 = (await req(`/api/projects/${PID}/home`)).pins;
    if (pins1.length !== pins0 + 1) fail("3D 바닥을 눌러 콘센트가 찍혀야 한다");
    await page.screenshot({ path: path.join(SHOTS, "area3d_2_pin.png") });
    await req(`/api/projects/${PID}/pins/${pins1[pins1.length - 1].pin_id}`, { method: "DELETE" });

    // 평면도로 바꿔도 판은 그대로고 따로 창이 뜨지 않는다. Esc로 찍기를 끝내고 한 번 더 누르면 닫힌다
    await page.click('[data-swap="plan"]');
    await page.waitForTimeout(800);
    if (!(await page.locator(".hp-dock").count()) || (await page.locator(".hp:not(.hp-dock)").count())) fail("평면도로 바꿔도 영역·설비 판이 그대로여야 한다");
    for (let i = 0; i < 3 && (await page.locator(".hp-dock").count()); i++) { await page.keyboard.press("Escape"); await page.waitForTimeout(300); }
    await page.waitForSelector(".hp-dock", { state: "detached", timeout: 5000 });
    console.log("OK");
  } finally {
    await req(`/api/projects/${PID}/zones/${z.zone_id}`, { method: "DELETE" }).catch(() => {});
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
