// 영역 점검: 도면으로 집을 만들면 중간 창 없이 바로 본 화면이 열리고, 오른쪽 아래 '우리 집 맞추기' 안내가 뜬다 (지예 12-15).
// 안내에서 벽 수정 → 영역·설비(2D 평면도 창, 도면 방 이름으로 미리 채움) → 우리 집 질문을 차례로 한다.
// 영역 창에서 영역을 하나 더 그리고 콘센트를 찍는다. (배치하기가 주방에 놓던 점검은 12-11 가운데 미리 보기로 바뀐 뒤 맞지 않아 뺐다)
// 위 '영역·설비' 버튼도 같은 2D 평면도 창을 열고(3D에 붙는 창이 아니다), 그동안 벽은 잡히지 않는다.
//   STORAGE_DIR=<빈 폴더> CATALOG_INCLUDE_DEMO=1 uv run python tests/e2e/area_zones_server.py 8053   (다른 창)
//   node tests/e2e/area_zones.js http://127.0.0.1:8053 [스크린샷 폴더]
// playwright가 없으면 playwright-core + CHROME_PATH(설치된 크롬)로 돈다.
let pw;
try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const path = require("path");

const BASE = process.argv[2] || "http://127.0.0.1:8053";
const SHOTS = process.argv[3] || path.join(__dirname, "out");
const PLAN = path.join(__dirname, "out", "area_zones_plan.png");
const fail = (m) => { throw new Error(m); };

/** 집 좌표(m) → 화면 좌표: 창 안 평면도 svg의 변환 행렬로 */
const toScreen = (page, x, y) => page.evaluate(([x, y]) => {
  const svg = document.querySelector("#hpPlan"), pt = svg.createSVGPoint();
  pt.x = x; pt.y = y;
  const s = pt.matrixTransform(svg.getScreenCTM());
  return [s.x, s.y];
}, [x, y]);
const clickAt = async (page, x, y) => { const [sx, sy] = await toScreen(page, x, y); await page.mouse.click(sx, sy); await page.waitForTimeout(250); };

(async () => {
  require("fs").mkdirSync(SHOTS, { recursive: true });
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.on("pageerror", (e) => console.log("pageerror", e.stack));
  await page.goto(BASE + "/#/new", { waitUntil: "domcontentloaded" });
  await page.setInputFiles('[data-slot="plan"] input', PLAN);
  await page.click("#go");
  // 만드는 중 화면이 닫히면 바로 본 화면. 벽 확인·영역·설문 창은 그 사이에 뜨지 않는다
  await page.waitForSelector(".setup-guide", { timeout: 120000 });
  await page.waitForSelector(".mk", { state: "detached", timeout: 60000 });
  if (await page.locator(".wc, .hp, .onb").count()) fail("3D로 만들기 뒤 본 화면 전에 창이 떴다");
  const guideKeys = await page.$$eval(".setup-guide [data-guide-step]", (bs) => bs.map((b) => b.dataset.guideStep));
  if (guideKeys.join() !== "wall,zone,survey") fail(`안내 단계가 벽 수정·영역·질문 차례여야 한다: ${guideKeys}`);
  await page.screenshot({ path: path.join(SHOTS, "area_0_guide.png") });
  // 1단계 벽 수정: 도면 집이라 평면도 벽 확인 창이 열린다. 그대로 닫으면 ✓
  await page.click('.setup-guide [data-guide-step="wall"]');
  await page.waitForSelector(".wc", { timeout: 30000 });
  await page.click("#wcDone");
  await page.waitForSelector('.setup-guide li.done [data-guide-step="wall"]', { timeout: 30000 });
  // 2단계 영역·설비: 2D 평면도 창
  await page.click('.setup-guide [data-guide-step="zone"]');
  await page.waitForSelector(".hp-first .hp-zone-btn", { timeout: 60000 });
  const names = await page.locator(".hp-zone-btn").allInnerTexts();
  console.log("미리 채운 영역:", names.map((t) => t.replace(/\s+/g, " ")).join(" | "));
  if (!names.some((t) => t.includes("주방")) || !names.some((t) => t.includes("발코니"))) fail("도면 방 이름으로 영역이 채워지지 않았다");
  await page.screenshot({ path: path.join(SHOTS, "area_1_prefilled.png") });

  // 영역 하나 더: 거실 안 왼쪽 아래 구석을 드레스룸으로. 용도는 드롭다운이 아니라 늘 보이는 칩
  // 새 영역이 그 자리를 차지하고, 거실은 겹친 곳만 내준다 (구멍은 못 두니 거실 조각 둘, 영역이 겹쳐 남지 않는다)
  if (await page.locator(".hp select").count()) fail("영역·설비 창에 드롭다운이 남아 있으면 안 된다");
  for (const k of ["bedroom", "room", "bathroom", "dressroom"]) if (!(await page.locator(`[data-purpose="${k}"]`).count())) fail(`영역 용도 칩에 ${k}가 없다`);
  await page.click('[data-purpose="dressroom"]');
  // 조금씩 비뚤게 눌러도 10 cm 격자·앞 점과 수평·수직에 붙어 반듯한 사각형이 된다
  for (const [x, y] of [[0.53, 4.47], [2.04, 4.52], [1.97, 5.63], [0.48, 5.58]]) await clickAt(page, x, y);
  // 잘못 찍은 점은 Ctrl+Z로 하나 지운다
  await clickAt(page, 3.5, 3.5);
  await page.keyboard.press("Control+z");
  await page.waitForTimeout(250);
  { const [hx, hy] = await toScreen(page, 3.03, 5.64); await page.mouse.move(hx, hy); await page.waitForTimeout(150); } // 붙을 자리·안내선 미리보기
  if (!(await page.locator(".hp-snap .hp-guide").count())) fail("앞 점과 수평이면 안내선이 보여야 한다")
  await page.screenshot({ path: path.join(SHOTS, "area_2_drawing.png") });
  await clickAt(page, 0.52, 4.49); // 첫 점 = 닫기
  await page.waitForFunction(() => document.querySelectorAll(".hp-zone-btn").length === 5, null, { timeout: 10000 });
  const polys = await page.evaluate(() => [...document.querySelectorAll("#hpPlan polygon.zone")].map((g) => g.getAttribute("points")));
  console.log("그린 영역:", polys.join(" | "));
  if (!polys.includes("0.5,4.5 2,4.5 2,5.6 0.5,5.6")) fail("비뚤게 누른 점이 격자·수평·수직에 붙어야 한다");
  // 영역을 닫아도 그리기는 그대로: 같은 용도 칩이 눌린 채, 고르기·옮기기로 넘어가지 않는다
  if (!(await page.locator('[data-purpose="dressroom"][aria-pressed="true"]').count()) || (await page.locator('[data-tool="select"].on').count())) fail("영역 하나를 닫은 뒤에도 영역 그리기가 이어져야 한다");
  await page.screenshot({ path: path.join(SHOTS, "area_2b_keep_drawing.png") });
  if ((await page.locator(".hp-zone-btn", { hasText: "거실" }).count()) !== 2 || (await page.locator(".hp-zone-btn", { hasText: "기타" }).count())) fail("거실 구석에 다른 영역을 그리면 거실은 겹친 곳만 내주고 거실로 남아야 한다");
  // 잘못 정한 용도는 영역을 골라 칩으로 바꾼다: 드레스룸 → 욕실 → 기타
  await page.locator(".hp-zone-btn", { hasText: "드레스룸" }).click();
  if (await page.locator('[data-tool="select"]:not(.on)').count()) fail("목록에서 영역을 고르면 그리기를 끝내야 한다");
  await page.click('[data-purpose="bathroom"]');
  await page.waitForFunction(() => [...document.querySelectorAll(".hp-zone-btn")].some((b) => b.textContent.includes("욕실")), null, { timeout: 10000 });
  await page.screenshot({ path: path.join(SHOTS, "area_2c_switched.png") });
  await page.click('[data-purpose="other"]');
  await page.waitForFunction(() => ![...document.querySelectorAll(".hp-zone-btn")].some((b) => b.textContent.includes("욕실")), null, { timeout: 10000 });
  // 이름 바꾸기
  await page.fill("#hpZName", "창고");
  await page.locator("#hpZName").dispatchEvent("change");
  await page.waitForFunction(() => [...document.querySelectorAll(".hp-zone-btn")].some((b) => b.textContent.includes("창고")), null, { timeout: 10000 });
  // 주방 벽에 콘센트·급수
  // 같은 도구로 이어서 찍는다: 콘센트 두 개를 도구를 다시 고르지 않고 연달아
  await page.click('[data-tab="power"]');
  await clickAt(page, 7.0, 0.12);
  await page.waitForFunction(() => document.querySelectorAll("#hpPlan .hp-pin").length === 1, null, { timeout: 10000 });
  if (!(await page.locator('[data-tab="power"].on').count()) || !(await page.locator(".hp-chips.st .on").count())) fail("핀 하나를 찍은 뒤에도 콘센트 찍기가 그대로여야 한다");
  await clickAt(page, 7.6, 0.12);
  await page.waitForFunction(() => document.querySelectorAll("#hpPlan .hp-pin").length === 2, null, { timeout: 10000 });
  await page.click('[data-tab="water"]');
  await clickAt(page, 6.0, 0.12);
  await page.waitForFunction(() => document.querySelectorAll("#hpPlan .hp-pin").length === 3, null, { timeout: 10000 });
  // Esc로 찍기를 끝내면 고르기·옮기기로 돌아간다 (창은 닫히지 않는다)
  await page.keyboard.press("Escape");
  await page.waitForSelector('[data-tool="select"].on', { timeout: 5000 });
  if (!(await page.locator(".hp-first").count())) fail("Esc 한 번은 도구만 끝내고 창은 그대로여야 한다");
  // 되돌리기: 방금 찍은 급수 핀이 지워진다
  await page.keyboard.press("Control+z");
  await page.waitForFunction(() => document.querySelectorAll("#hpPlan .hp-pin").length === 2, null, { timeout: 10000 });
  // 확대·축소: 휠과 버튼, 전체 보기로 처음 크기
  const vbW = () => page.evaluate(() => document.querySelector("#hpPlan").viewBox.baseVal.width);
  const w0 = await vbW();
  const [mx, my] = await toScreen(page, 6.5, 1.5);
  await page.mouse.move(mx, my);
  await page.mouse.wheel(0, -400);
  await page.waitForTimeout(250);
  const w1 = await vbW();
  if (!(w1 < w0 * 0.9)) fail(`휠을 올리면 커져야 한다 (${w0} → ${w1})`);
  await page.screenshot({ path: path.join(SHOTS, "area_3b_zoomed.png") });
  await page.click('[data-hpzoom="0.8"]');
  if (!((await vbW()) < w1)) fail("+ 버튼으로 더 커져야 한다");
  await page.click('[data-hpzoom="fit"]');
  if (Math.abs((await vbW()) - w0) > 1e-6) fail("전체 보기로 처음 크기로 돌아와야 한다");
  await page.screenshot({ path: path.join(SHOTS, "area_3_pins.png") });
  await page.click("#hpDone");
  await page.waitForSelector('.setup-guide li.done [data-guide-step="zone"]', { timeout: 30000 });

  // 3단계 설문은 '나중에'로 넘긴다 → 안내가 다 끝났다고 바뀌고, 닫는다
  await page.click('.setup-guide [data-guide-step="survey"]');
  await page.waitForSelector(".onb", { timeout: 30000 });
  await page.click("#onbSkip");
  await page.waitForSelector('.setup-guide li.done [data-guide-step="survey"]', { timeout: 30000 });
  await page.screenshot({ path: path.join(SHOTS, "area_3c_guide_done.png") });
  await page.click(".setup-guide [data-guide-close]");
  await page.waitForSelector(".setup-guide", { state: "detached", timeout: 5000 });
  const pid = await page.evaluate(() => location.hash.match(/#\/c\/([^?/]+)/)[1]);
  const zones = await page.evaluate(async (pid) => (await fetch(`/api/projects/${pid}/zones`)).json(), pid);
  console.log("저장된 영역:", zones.map((z) => `${z.name}(${z.purpose})`).join(", "));
  if (zones.length !== 5) fail("영역이 5개여야 한다 (그린 것, 남은 거실 둘, 주방, 발코니)");

  await page.waitForSelector("#lib .prod", { timeout: 60000 });
  await page.waitForTimeout(4000);
  for (let i = 0; i < 3 && (await page.locator(".tour").count()); i++) { await page.locator(".tour button", { hasText: "건너뛰기" }).first().click().catch(() => {}); await page.waitForTimeout(500); }

  // 위 '영역·설비' 버튼: 2D 평면도 창으로 열리고(3D 오른쪽 창 아님), 벽 자리를 눌러도 벽이 아니라 영역 점이 찍힌다
  await page.click("#pinBtn");
  await page.waitForSelector(".hp:not(.hp-dock) #hpPlan", { timeout: 10000 });
  if (await page.locator(".hp-dock").count()) fail("영역·설비가 3D 오른쪽 창으로 열렸다");
  await page.click('[data-purpose="room"]');
  const dots = () => page.evaluate(() => document.querySelectorAll("#hpPlan circle").length);
  const dots0 = await dots();
  for (const [x, y] of [[5.0, 3.2], [8.0, 3.2], [8.0, 5.8]]) await clickAt(page, x, y); // 안쪽 벽·바깥벽 위를 눌러도 점
  const drawn = (await dots()) - dots0;
  const wallPicked = await page.evaluate(() => document.querySelector(".studio").classList.contains("wall-sel") || !!document.querySelector("#wmPlan:not([hidden])"));
  console.log("벽 위를 누른 뒤 점:", drawn, "벽 고름:", wallPicked);
  if (drawn < 3) fail(`평면도 창에서 벽 위를 누른 세 번 모두 영역 점이 찍혀야 한다 (늘어난 점 ${drawn})`);
  if (wallPicked) fail("영역을 찍는 동안 벽이 골라졌다");
  await page.screenshot({ path: path.join(SHOTS, "area_4b_pin_plan.png") });
  await page.keyboard.press("Escape"); // 그리던 점 버리기
  await page.keyboard.press("Escape"); // 창 닫기
  await page.waitForSelector(".hp", { state: "detached", timeout: 5000 });

  // 스캔만 올려도 바로 본 화면과 같은 안내. 첫 단계는 벽 치수 입력 (평면도 벽 확인은 도면 벽만)
  const SCAN = path.join(__dirname, "..", "..", "data", "samples", "apt_living_kitchen.usdz");
  await page.goto(BASE + "/#/new", { waitUntil: "domcontentloaded" });
  await page.setInputFiles('[data-slot="scan"] input', SCAN);
  await page.click("#go");
  await page.waitForSelector(".setup-guide", { timeout: 120000 });
  await page.waitForSelector(".mk", { state: "detached", timeout: 60000 });
  if (await page.locator(".wc, .hp, .onb").count()) fail("스캔으로 만든 뒤에도 본 화면 전에 창이 떴다");
  await page.screenshot({ path: path.join(SHOTS, "area_5_scan_guide.png") });
  if ((await page.locator('.setup-guide [data-guide-step="wall"] b').textContent()) !== "벽 치수 입력") fail("스캔 집 첫 단계는 '벽 치수 입력'이어야 한다");
  await page.click('.setup-guide [data-guide-step="wall"]');
  await page.waitForSelector('.mv [data-tab="wall"]', { timeout: 10000 }); // 평면도 치수 재기 창, 벽 길이 탭부터
  if (await page.locator(".wc").count()) fail("스캔 집에서 평면도 벽 확인이 열렸다");
  // 줄자로 잰 길이를 넣으면 그 값으로 집 전체 크기를 맞춘다
  const spid = await page.evaluate(() => location.hash.match(/#\/c\/([^?/]+)/)[1]);
  const wid = await page.locator("[data-pick-wall]").first().getAttribute("data-pick-wall");
  const before = (await page.evaluate(async (pid) => (await fetch(`/api/projects/${pid}/room`)).json(), spid)).walls.find((w) => w.wall_id === wid);
  const len0 = Math.hypot(before.end[0] - before.start[0], before.end[1] - before.start[1]);
  await page.click(`[data-pick-wall="${wid}"]`);
  const want = Math.round(len0 * 1000 * 1.02);
  await page.fill("#mvMm", String(want));
  for (let i = 0; i < 2; i++) { // 많이 다르면 한 번 더 묻는다
    const [r] = await Promise.all([page.waitForResponse((r) => r.request().method() === "PUT" && r.url().includes(`/walls/${wid}/measured`)), page.click("#mvTape button[type=submit]")]);
    if (r.ok()) break;
  }
  await page.waitForTimeout(1500);
  const after = await page.evaluate(async (pid) => [(await (await fetch(`/api/projects/${pid}`)).json()).scene_state.house_scale, (await (await fetch(`/api/projects/${pid}/room`)).json()).walls], spid);
  const taped = after[1].find((w) => w.wall_id === wid);
  console.log("스캔 집 잰 벽:", wid, Math.round(len0 * 1000), "→", want, "mm · 집 배율", after[0], "· 잰 값", taped?.measured?.length_m);
  if (!taped?.measured || Math.abs(taped.measured.length_m * 1000 - want) > 1) fail("잰 벽 길이가 저장되지 않았다");
  await page.screenshot({ path: path.join(SHOTS, "area_6_scan_measure.png") });
  await page.click("#mvClose");
  await page.waitForSelector('.setup-guide li.done [data-guide-step="wall"]', { timeout: 10000 });
  await browser.close();
  console.log("OK", pid);
})().catch((e) => { console.error(e); process.exit(1); });
